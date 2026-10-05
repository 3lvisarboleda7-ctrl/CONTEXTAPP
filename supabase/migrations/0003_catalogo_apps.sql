-- ============================================================================
-- 0003 · Catálogo de apps y correcciones del usuario (PLAN §7 y §9.3)
--
-- catalogo_apps: paquete → categoría, el mismo para todos. La app lo lee y
-- escucha sus cambios por Realtime, con agrupado de ráfagas de 300 ms. Se
-- llena desde el dashboard o con la clave service_role; la clave pública
-- nunca escribe aquí (tests/05_seguridad.sql).
--
-- preferencias_app: la corrección de cada usuario para las apps de doble uso
-- (p. ej. YouTube como educación). La app aplica el catálogo y estas
-- correcciones en el celular, y al servidor solo viaja la categoría, nunca el
-- nombre del paquete (PLAN §10).
-- ============================================================================

create domain public.categoria_app as text
  check (value in ('educacion', 'productividad', 'comunicacion', 'entretenimiento'));

comment on domain public.categoria_app is
  'Las cuatro categorías del proyecto (PLAN §2). Deben coincidir con contracts/.';

create domain public.paquete_android as text
  check (value ~ '^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$');

-- Catálogo ------------------------------------------------------------------

create table public.catalogo_apps (
  paquete   public.paquete_android primary key,
  nombre    text not null check (length(btrim(nombre)) between 1 and 60),
  categoria public.categoria_app not null,
  doble_uso boolean not null default false
);

comment on table public.catalogo_apps is
  'Paquete → categoría. doble_uso marca las apps que el usuario suele corregir en preferencias_app.';

alter table public.catalogo_apps enable row level security;

create policy "la app lee el catálogo"
  on public.catalogo_apps for select to authenticated
  using (true);

grant select on public.catalogo_apps to authenticated;
grant select, insert, update, delete on public.catalogo_apps to service_role;

alter publication supabase_realtime add table public.catalogo_apps;

-- Correcciones del usuario --------------------------------------------------

create table public.preferencias_app (
  usuario_id uuid not null default auth.uid() references public.perfiles (id) on delete cascade,
  paquete    public.paquete_android not null,
  categoria  public.categoria_app not null,
  creado_en  timestamptz not null default now(),
  primary key (usuario_id, paquete)
);

comment on table public.preferencias_app is
  'Categoría que cada usuario asigna a una app; manda sobre catalogo_apps.';

alter table public.preferencias_app enable row level security;

create policy "cada usuario gestiona sus correcciones"
  on public.preferencias_app for all to authenticated
  using (usuario_id = (select auth.uid()))
  with check (usuario_id = (select auth.uid()));

-- UPDATE completo para que la app pueda usar upsert sobre (usuario_id, paquete).
grant select, insert, update, delete on public.preferencias_app to authenticated;
