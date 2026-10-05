-- ============================================================================
-- 0006 · Aviso de actualización (heredado del proyecto anterior, PLAN §13.1)
--
-- Una fila por rama con la última APK publicada. apk.yml escribe aquí con la
-- clave secreta del proyecto justo después de publicar la release; la app
-- compara su BUILD_SHA (compilado en la APK) con el de su rama y, si no
-- coinciden, muestra "Actualizar".
--
-- Lectura pública: que haya una versión nueva no es un secreto. Escritura solo
-- con service_role: la clave pública va dentro de la APK, y con ella nadie
-- debe poder mandarles a los celulares una URL de descarga propia.
--
-- Cambios respecto del original: el grant a service_role (aquí las tablas
-- nacen sin permisos) y que actualizado_en se renueve en cada aviso (el
-- upsert del workflow solo envía rama, build_sha y apk_url).
-- ============================================================================

create table public.app_config (
  rama           text primary key,
  build_sha      text not null,
  apk_url        text not null check (apk_url ~ '^https://'),
  actualizado_en timestamptz not null default now()
);

comment on table public.app_config is
  'Última APK por rama (main, recoleccion). La escribe apk.yml con service_role; la app la lee para ofrecer "Actualizar".';

alter table public.app_config enable row level security;

create policy "lectura pública de la versión vigente"
  on public.app_config for select to anon, authenticated
  using (true);

grant select on public.app_config to anon, authenticated;
grant select, insert, update on public.app_config to service_role;

create function public.fn_renovar_actualizado_en()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.actualizado_en := now();
  return new;
end;
$$;

revoke execute on function public.fn_renovar_actualizado_en()
  from public, anon, authenticated, service_role;

create trigger renovar_actualizado_en
  before update on public.app_config
  for each row execute function public.fn_renovar_actualizado_en();
