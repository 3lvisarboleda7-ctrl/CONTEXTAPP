-- ============================================================================
-- 0004 · Recursos del usuario (PLAN §7 y §8)
--
-- Los accesos que cada usuario configura por categoría: una app (paquete) o
-- un enlace (https). Una recomendación muestra hasta tres, y el bandit de
-- recomendaciones/ los ordena con una Beta por (usuario, recurso), así que el
-- id no cambia nunca. Para dejar de recibir un recurso se marca activo = false.
-- ============================================================================

create table public.recursos_usuario (
  id         uuid primary key default gen_random_uuid(),
  usuario_id uuid not null default auth.uid() references public.perfiles (id) on delete cascade,
  categoria  public.categoria_app not null,
  etiqueta   text not null check (length(btrim(etiqueta)) between 1 and 60),
  paquete    public.paquete_android,
  url        text check (url ~ '^https://[^[:space:]]+$' and length(url) <= 2000),
  activo     boolean not null default true,
  creado_en  timestamptz not null default now(),
  check (num_nonnulls(paquete, url) = 1),
  unique (usuario_id, categoria, paquete),
  unique (usuario_id, categoria, url)
);

comment on table public.recursos_usuario is
  'Accesos por categoría: paquete (abre una app) o url (abre un enlace), nunca los dos.';

alter table public.recursos_usuario enable row level security;

create policy "cada usuario gestiona sus recursos"
  on public.recursos_usuario for all to authenticated
  using (usuario_id = (select auth.uid()))
  with check (usuario_id = (select auth.uid()));

grant select, insert, delete on public.recursos_usuario to authenticated;
grant update (categoria, etiqueta, paquete, url, activo) on public.recursos_usuario to authenticated;

-- recomendaciones/ elige entre los recursos activos de la categoría predicha.
grant select on public.recursos_usuario to service_role;
