-- ============================================================================
-- 0001 · Perfiles y consentimientos (PLAN §7 y §10)
--
-- perfiles: una fila por usuario de Supabase Auth, creada por un trigger al
-- registrarse. No guarda nombres ni correos: el resto del sistema solo conoce
-- el uid seudónimo.
--
-- consentimientos: granular por tipo de dato, con la versión del texto
-- aceptado. Es un historial: revocar no borra la fila, la cierra. La app solo
-- lee la tabla y otorga o revoca con las funciones de abajo, así las fechas
-- las pone el servidor y no el celular.
-- ============================================================================

create domain public.tipo_consentimiento as text
  check (value in ('uso_apps', 'ubicacion', 'movimiento'));

comment on domain public.tipo_consentimiento is
  'Tipos de dato con consentimiento propio (PLAN §10). Agregar uno requiere una migración.';

-- Perfiles -------------------------------------------------------------------

create table public.perfiles (
  id        uuid primary key references auth.users (id) on delete cascade,
  creado_en timestamptz not null default now()
);

comment on table public.perfiles is
  'Un perfil por usuario de Auth (trigger crear_perfil). Sin datos personales.';

alter table public.perfiles enable row level security;

create policy "cada usuario lee su perfil"
  on public.perfiles for select to authenticated
  using (id = (select auth.uid()));

grant select on public.perfiles to authenticated;

-- Corre con los permisos de postgres porque Auth inserta en auth.users con su
-- propio rol, que no tiene permisos sobre public.
create function public.fn_crear_perfil()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.perfiles (id) values (new.id) on conflict (id) do nothing;
  return new;
end;
$$;

revoke execute on function public.fn_crear_perfil()
  from public, anon, authenticated, service_role;

create trigger crear_perfil
  after insert on auth.users
  for each row execute function public.fn_crear_perfil();

-- Usuarios que ya existían antes de esta migración.
insert into public.perfiles (id)
select id from auth.users
on conflict (id) do nothing;

-- Consentimientos ------------------------------------------------------------

create table public.consentimientos (
  id            bigint generated always as identity primary key,
  usuario_id    uuid not null references public.perfiles (id) on delete cascade,
  tipo          public.tipo_consentimiento not null,
  version_texto text not null check (length(btrim(version_texto)) between 1 and 40),
  otorgado_en   timestamptz not null default now(),
  revocado_en   timestamptz,
  check (revocado_en is null or revocado_en >= otorgado_en)
);

comment on table public.consentimientos is
  'Historial de consentimientos. Vigente = revocado_en nulo. revocado_en también se llena cuando el usuario acepta una versión nueva del texto.';

-- A lo más un consentimiento vigente por usuario y tipo.
create unique index consentimientos_vigente
  on public.consentimientos (usuario_id, tipo)
  where revocado_en is null;

alter table public.consentimientos enable row level security;

create policy "cada usuario lee sus consentimientos"
  on public.consentimientos for select to authenticated
  using (usuario_id = (select auth.uid()));

grant select on public.consentimientos to authenticated;

-- Uso interno: la llama fn_publicar_evento (0005). La app no la ejecuta.
create function public.fn_consentimiento_vigente(
  p_usuario uuid,
  p_tipo public.tipo_consentimiento
)
returns boolean
language sql
stable
set search_path = ''
as $$
  select exists (
    select 1
    from public.consentimientos c
    where c.usuario_id = p_usuario
      and c.tipo = p_tipo
      and c.revocado_en is null
  );
$$;

revoke execute on function public.fn_consentimiento_vigente(uuid, public.tipo_consentimiento)
  from public, anon, authenticated, service_role;

-- La app la llama en el onboarding, una vez por tipo. Con la misma versión ya
-- vigente no hace nada (se puede reintentar). Con otra versión cierra la
-- anterior y abre una nueva, para que conste qué texto aceptó y cuándo.
create function public.fn_otorgar_consentimiento(
  tipo public.tipo_consentimiento,
  version_texto text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := auth.uid();
begin
  if v_uid is null then
    raise exception 'Hace falta una sesión iniciada' using hint = 'no_autenticado';
  end if;

  if exists (
    select 1
    from public.consentimientos c
    where c.usuario_id = v_uid
      and c.tipo = fn_otorgar_consentimiento.tipo
      and c.version_texto = fn_otorgar_consentimiento.version_texto
      and c.revocado_en is null
  ) then
    return;
  end if;

  update public.consentimientos c
  set revocado_en = now()
  where c.usuario_id = v_uid
    and c.tipo = fn_otorgar_consentimiento.tipo
    and c.revocado_en is null;

  insert into public.consentimientos (usuario_id, tipo, version_texto)
  values (v_uid, fn_otorgar_consentimiento.tipo, fn_otorgar_consentimiento.version_texto);
end;
$$;

-- Botón "Revocar" de ui/privacidad/. Sin consentimiento vigente no hace nada.
create function public.fn_revocar_consentimiento(tipo public.tipo_consentimiento)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := auth.uid();
begin
  if v_uid is null then
    raise exception 'Hace falta una sesión iniciada' using hint = 'no_autenticado';
  end if;

  update public.consentimientos c
  set revocado_en = now()
  where c.usuario_id = v_uid
    and c.tipo = fn_revocar_consentimiento.tipo
    and c.revocado_en is null;
end;
$$;

revoke execute on function
  public.fn_otorgar_consentimiento(public.tipo_consentimiento, text),
  public.fn_revocar_consentimiento(public.tipo_consentimiento)
from public, anon;

grant execute on function
  public.fn_otorgar_consentimiento(public.tipo_consentimiento, text),
  public.fn_revocar_consentimiento(public.tipo_consentimiento)
to authenticated;
