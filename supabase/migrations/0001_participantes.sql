-- ============================================================================
-- 0001 · Participantes y consentimientos (PLAN §6.3, §7.3 y §7.5)
--
-- participantes: una fila por usuario de Supabase Auth, creada por un trigger
-- al registrarse. No guarda nombres ni correos ni IMEI: el resto del sistema
-- solo conoce el uid seudónimo y el código P01, P02… (ADR 0005). La
-- correspondencia código ↔ contacto vive FUERA de Supabase, en una hoja del
-- equipo.
--
-- consentimientos: granular por tipo de dato, con la versión del texto
-- aceptado. Es un historial: revocar no borra la fila, la cierra. La app solo
-- lee la tabla y otorga o revoca con las funciones de abajo, así las fechas
-- las pone el servidor y no el celular.
--
-- Cambios respecto de la v1 (0001_perfiles.sql):
--   - `perfiles` pasa a `participantes` y suma código, modelo de celular,
--     versión de Android, flavor y la marca de retiro.
--   - tipo_consentimiento suma `perfil` y `simulacros`.
-- ============================================================================

create domain public.tipo_consentimiento as text
  check (value in ('uso_apps', 'ubicacion', 'movimiento', 'perfil', 'simulacros'));

comment on domain public.tipo_consentimiento is
  'Tipos de dato con consentimiento propio (PLAN §6.3). Agregar uno requiere una migración.';

-- Participantes ---------------------------------------------------------------

-- El código es correlativo y lo asigna el servidor, no el celular: dos
-- participantes que se registran a la vez no pueden quedar con el mismo.
create sequence public.participantes_codigo_seq;

create table public.participantes (
  id               uuid primary key references auth.users (id) on delete cascade,
  codigo           text not null unique
                   check (codigo ~ '^P[0-9]{2,4}$'),
  modelo_celular   text check (length(btrim(modelo_celular)) between 1 and 60),
  version_android  int  check (version_android between 29 and 99),
  flavor           text check (flavor in ('recoleccion', 'dev')),
  creado_en        timestamptz not null default now(),
  retirado_en      timestamptz,
  check (retirado_en is null or retirado_en >= creado_en)
);

comment on table public.participantes is
  'Un participante por usuario de Auth (trigger crear_participante). Sin datos personales: solo el uid seudónimo y el código P01, P02… (ADR 0005).';

comment on column public.participantes.version_android is
  'API level. Mínimo 29 (Android 10): antes no existe el evento ACTIVITY_RESUMED (PLAN §4.1).';

comment on column public.participantes.retirado_en is
  'No nulo = se retiró del estudio. fn_publicar_evento deja de aceptarle eventos (0005).';

alter table public.participantes enable row level security;

create policy "cada participante lee su fila"
  on public.participantes for select to authenticated
  using (id = (select auth.uid()));

-- Solo las tres columnas que la app completa en el onboarding. El código, el
-- id y la marca de retiro no se pueden cambiar desde el celular.
create policy "cada participante describe su celular"
  on public.participantes for update to authenticated
  using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

grant select on public.participantes to authenticated;
grant update (modelo_celular, version_android, flavor) on public.participantes to authenticated;

-- El servicio de análisis necesita la lista de participantes válidos.
grant select on public.participantes to service_role;

-- Corre con los permisos de postgres porque Auth inserta en auth.users con su
-- propio rol, que no tiene permisos sobre public.
create function public.fn_crear_participante()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.participantes (id, codigo)
  values (
    new.id,
    'P' || lpad(nextval('public.participantes_codigo_seq')::text, 2, '0')
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

revoke execute on function public.fn_crear_participante()
  from public, anon, authenticated, service_role;

create trigger crear_participante
  after insert on auth.users
  for each row execute function public.fn_crear_participante();

-- Usuarios que ya existían antes de esta migración.
insert into public.participantes (id, codigo)
select id, 'P' || lpad(nextval('public.participantes_codigo_seq')::text, 2, '0')
from auth.users
on conflict (id) do nothing;

-- Consentimientos -------------------------------------------------------------

create table public.consentimientos (
  id            bigint generated always as identity primary key,
  participante_id uuid not null references public.participantes (id) on delete cascade,
  tipo          public.tipo_consentimiento not null,
  version_texto text not null check (length(btrim(version_texto)) between 1 and 40),
  otorgado_en   timestamptz not null default now(),
  revocado_en   timestamptz,
  check (revocado_en is null or revocado_en >= otorgado_en)
);

comment on table public.consentimientos is
  'Historial de consentimientos. Vigente = revocado_en nulo. revocado_en también se llena cuando el participante acepta una versión nueva del texto.';

-- A lo más un consentimiento vigente por participante y tipo.
create unique index consentimientos_vigente
  on public.consentimientos (participante_id, tipo)
  where revocado_en is null;

alter table public.consentimientos enable row level security;

create policy "cada participante lee sus consentimientos"
  on public.consentimientos for select to authenticated
  using (participante_id = (select auth.uid()));

grant select on public.consentimientos to authenticated;
grant select on public.consentimientos to service_role;

-- Uso interno: la llama fn_publicar_evento (0005). La app no la ejecuta.
create function public.fn_consentimiento_vigente(
  p_participante uuid,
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
    where c.participante_id = p_participante
      and c.tipo = p_tipo
      and c.revocado_en is null
  );
$$;

revoke execute on function public.fn_consentimiento_vigente(uuid, public.tipo_consentimiento)
  from public, anon, authenticated, service_role;

-- La app la llama en el onboarding, una vez por tipo. Con la misma versión ya
-- vigente no hace nada (se puede reintentar). Con otra versión cierra la
-- anterior y abre una nueva, para que conste qué texto aceptó y cuándo.
--
-- 0010 la reemplaza para que además publique consentimiento.cambiado.v1 en el
-- outbox; aquí todavía no existe la tabla de eventos.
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
    where c.participante_id = v_uid
      and c.tipo = fn_otorgar_consentimiento.tipo
      and c.version_texto = fn_otorgar_consentimiento.version_texto
      and c.revocado_en is null
  ) then
    return;
  end if;

  update public.consentimientos c
  set revocado_en = now()
  where c.participante_id = v_uid
    and c.tipo = fn_otorgar_consentimiento.tipo
    and c.revocado_en is null;

  insert into public.consentimientos (participante_id, tipo, version_texto)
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
  where c.participante_id = v_uid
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
