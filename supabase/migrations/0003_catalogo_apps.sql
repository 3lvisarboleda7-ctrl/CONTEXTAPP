-- ============================================================================
-- 0003 · Catálogo de apps y apps críticas propias (PLAN §7.2 y §7.4)
--
-- catalogo_apps: paquete → categoría y es_critica, el mismo para todos. La app
-- lo lee y escucha sus cambios por Realtime, con agrupado de ráfagas de
-- 300 ms. Se llena desde el dashboard o con la clave service_role; la clave
-- pública nunca escribe aquí (tests/05_seguridad.sql).
--
-- Cumple dos funciones a la vez:
--   1. Marca qué apps son críticas, que es el eje del modelo en la v2.
--   2. Es la lista blanca de nombres que pueden viajar en claro. Un paquete
--      que NO está aquí se envía como hash con sal por participante, para no
--      revelar apps de salud, religión o citas (PLAN §7.2).
--
-- apps_criticas_participante: las que cada uno marca como críticas además del
-- catálogo. Es lo único que el participante puede añadir, y solo para sí.
--
-- Cambios respecto de la v1: el dominio categoria_app deja de tener cuatro
-- valores (educación, productividad, comunicación, entretenimiento) y aparece
-- es_critica. La tabla preferencias_app desaparece: en la v2 nadie corrige la
-- categoría de una app, porque la categoría ya no es la etiqueta a predecir.
-- ============================================================================

create domain public.categoria_app as text
  check (value in (
    'banca', 'billetera', 'pagos',           -- críticas por definición
    'correo', 'autenticador',                -- permiten recuperar cuentas
    'mensajeria', 'redes', 'entretenimiento',
    'productividad', 'navegador', 'compras',
    'transporte', 'utilidades', 'otro'
  ));

comment on domain public.categoria_app is
  'Categoría de la app. En la v2 es un ATRIBUTO, no la etiqueta a predecir: el eje es es_critica. Debe coincidir con contracts/.';

create domain public.paquete_android as text
  check (value ~ '^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$');

-- Catálogo --------------------------------------------------------------------

create table public.catalogo_apps (
  paquete    public.paquete_android primary key,
  nombre     text not null check (length(btrim(nombre)) between 1 and 60),
  categoria  public.categoria_app not null,
  es_critica boolean not null
);

comment on table public.catalogo_apps is
  'Paquete → categoría y es_critica. Es también la lista blanca de nombres que pueden viajar en claro (PLAN §7.2).';

comment on column public.catalogo_apps.es_critica is
  'Eje principal del modelo. Bancos, billeteras, pagos, correo y autenticadores son críticas.';

alter table public.catalogo_apps enable row level security;

create policy "la app lee el catálogo"
  on public.catalogo_apps for select to authenticated
  using (true);

grant select on public.catalogo_apps to authenticated;
grant select, insert, update, delete on public.catalogo_apps to service_role;

alter publication supabase_realtime add table public.catalogo_apps;

-- Apps críticas propias -------------------------------------------------------

create table public.apps_criticas_participante (
  participante_id uuid not null default auth.uid()
                  references public.participantes (id) on delete cascade,
  paquete         public.paquete_android not null,
  creado_en       timestamptz not null default now(),
  primary key (participante_id, paquete)
);

comment on table public.apps_criticas_participante is
  'Apps que cada participante marca como críticas además del catálogo (APK v1, PLAN §11).';

alter table public.apps_criticas_participante enable row level security;

create policy "cada participante gestiona sus apps críticas"
  on public.apps_criticas_participante for all to authenticated
  using (participante_id = (select auth.uid()))
  with check (participante_id = (select auth.uid()));

grant select, insert, delete on public.apps_criticas_participante to authenticated;
grant select on public.apps_criticas_participante to service_role;
