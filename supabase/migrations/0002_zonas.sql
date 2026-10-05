-- ============================================================================
-- 0002 · Zonas (PLAN §7, §10 y ADR 0003)
--
-- Solo el id, el tipo y el nombre. Las coordenadas y el radio de cada zona
-- viven únicamente en el celular (minimización): al servidor llega el zonaId.
--
-- La app genera el id al guardar la zona, así puede citarlo en sus eventos
-- aunque esté sin conexión. Por eso el id no cambia nunca: se crea con
-- INSERT y se edita con UPDATE de tipo o nombre (no con upsert).
--
-- El tipo, a diferencia del zonaId, significa lo mismo para todos los
-- usuarios.
-- ============================================================================

create table public.zonas (
  id         uuid primary key default gen_random_uuid(),
  usuario_id uuid not null default auth.uid() references public.perfiles (id) on delete cascade,
  tipo       text not null check (tipo in ('casa', 'universidad', 'trabajo', 'otro')),
  nombre     text not null check (length(btrim(nombre)) between 1 and 40),
  creado_en  timestamptz not null default now()
);

comment on table public.zonas is
  'Zonas frecuentes de cada usuario, sin coordenadas: esas viven solo en el celular.';

create unique index zonas_nombre_por_usuario
  on public.zonas (usuario_id, lower(nombre));

alter table public.zonas enable row level security;

create policy "cada usuario gestiona sus zonas"
  on public.zonas for all to authenticated
  using (usuario_id = (select auth.uid()))
  with check (usuario_id = (select auth.uid()));

grant select, insert, delete on public.zonas to authenticated;
grant update (tipo, nombre) on public.zonas to authenticated;

-- El explicador de recomendaciones muestra el nombre de la zona.
grant select on public.zonas to service_role;
