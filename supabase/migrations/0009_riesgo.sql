-- ============================================================================
-- 0009 · Eventos de riesgo del launcher (PLAN §10)
--
-- Cada vez que el launcher evalúa una apertura de app crítica deja aquí su
-- decisión, y la confirmación "fui yo" cuando el dueño mete el PIN. De esto
-- salen tres cosas: el FRR real medido en campo (PLAN §15), la detección de
-- cambio de hábitos (más del 10 % de PIN en 3 días → recalibrar) y los
-- eventos que pasan al historial normal del dueño tras un "fui yo".
--
-- NOTA SOBRE EL CAMINO DE ESCRITURA. PLAN §7.5 resume esta tabla como "el
-- participante escribe; el servicio lee". Aquí está al revés a propósito:
-- escribe el servicio (service_role) desde riesgo.evaluado.v1 y
-- riesgo.confirmado.v1, y el participante solo LEE lo suyo. El motivo es la
-- regla de la que cuelga todo el diseño: el celular nunca es autoridad. Si el
-- celular insertara directo, un celular en manos ajenas podría escribir
-- "nivel: bajo, fui yo" sobre sus propias aperturas y borrar la señal del
-- impostor justo cuando importa. Pasando por el outbox, la decisión queda
-- firmada con el uid de la sesión, fechada por el reloj de Supabase y es
-- idempotente por el id del evento.
--
-- Que el participante lea lo suyo sí hace falta: es la transparencia del
-- PLAN §10 ("Lugar no habitual a esta hora") y le permite ver su propio
-- historial de decisiones.
-- ============================================================================

create table public.eventos_riesgo (
  id              bigint generated always as identity primary key,
  participante_id uuid not null references public.participantes (id) on delete cascade,
  -- id del evento CloudEvents: hace idempotente al consumidor de adaptacion.
  evento_id       uuid not null unique,
  ocurrido_en     timestamptz not null,
  modelo_version  text not null,
  puntaje         numeric(8,6) not null,
  nivel           public.nivel_riesgo not null,
  accion          text not null check (accion in ('permitio', 'pidio_pin', 'oculto')),
  -- Nulo hasta que el dueño responde. true = "fui yo".
  fui_yo          boolean,
  respondido_en   timestamptz,
  -- Estado de movimiento al evaluar: los umbrales son distintos quieto y en
  -- movimiento (Lee y Lee 2017).
  actividad       text check (actividad in ('quieto', 'a_pie', 'en_vehiculo', 'desconocida')),
  origen          text not null default 'real' check (origen in ('real', 'simulacro', 'prueba')),
  recibido_en     timestamptz not null default now(),
  check (respondido_en is null or respondido_en >= ocurrido_en),
  check ((fui_yo is null) = (respondido_en is null))
);

comment on table public.eventos_riesgo is
  'Decisiones del launcher y confirmaciones "fui yo" (PLAN §10). Las escribe adaptacion desde el outbox; el participante solo lee las suyas.';

comment on column public.eventos_riesgo.accion is
  'Lo que hizo el launcher: permitio (nivel bajo), pidio_pin (medio) u oculto (alto).';

comment on column public.eventos_riesgo.fui_yo is
  'Nulo = sin respuesta. true = el dueño confirmó; ese evento pasa a su historial normal.';

create index eventos_riesgo_participante_tiempo
  on public.eventos_riesgo (participante_id, ocurrido_en);

-- Para la detección de cambio de hábitos: cuántas veces pidió PIN en N días.
create index eventos_riesgo_con_pin
  on public.eventos_riesgo (participante_id, ocurrido_en)
  where accion <> 'permitio';

alter table public.eventos_riesgo enable row level security;

create policy "cada participante lee sus eventos de riesgo"
  on public.eventos_riesgo for select to authenticated
  using (participante_id = (select auth.uid()));

grant select on public.eventos_riesgo to authenticated;
grant select, insert, update on public.eventos_riesgo to service_role;
