-- ============================================================================
-- 0007 · Simulacros (PLAN §6.5 y §9.4)
--
-- No hay robos reales, así que las etiquetas de "otra persona" salen de dos
-- fuentes: impostores cruzados (se arman en ml/, no hacen falta tablas) y
-- estos simulacros, que son la prueba que realmente valida el sistema.
--
-- El dueño activa "Modo simulacro" en la APK y todo lo capturado mientras está
-- activo queda con origen = 'simulacro' y el escenario. Lo que marca el
-- periodo es esta fila: un evento es de simulacro si su hora cae entre
-- iniciado_en y terminado_en de alguna fila del participante.
--
-- Por qué el escenario se guarda aquí y no en cada evento: el escenario lo
-- elige la persona al empezar, y guardarlo en cada evento permitiría que una
-- app con un error marcara la mitad de una sesión como A y la otra como B.
--
-- Escenarios (PLAN §3.1):
--   A  lugar u hora inusual  → detección alta esperada
--   B  ruta y hora habituales → detección baja; se declara como limitación
-- ============================================================================

create table public.simulacros (
  id              uuid primary key default gen_random_uuid(),
  participante_id uuid not null default auth.uid()
                  references public.participantes (id) on delete cascade,
  escenario       text not null check (escenario in ('A', 'B')),
  iniciado_en     timestamptz not null default now(),
  terminado_en    timestamptz,
  nota            text check (length(nota) <= 280),
  check (terminado_en is null or terminado_en >= iniciado_en)
);

comment on table public.simulacros is
  'Periodos marcados como simulacro, con su escenario (PLAN §6.5). Delimitan los conjuntos de prueba A y B.';

comment on column public.simulacros.nota is
  'Opcional, del propio participante: dónde fue, quién hizo de impostor. Sin nombres completos.';

-- Un solo simulacro abierto por participante: si hubiera dos, un evento
-- quedaría en dos escenarios a la vez y la etiqueta sería ambigua.
create unique index simulacros_abierto_por_participante
  on public.simulacros (participante_id)
  where terminado_en is null;

create index simulacros_participante_tiempo
  on public.simulacros (participante_id, iniciado_en);

alter table public.simulacros enable row level security;

create policy "cada participante gestiona sus simulacros"
  on public.simulacros for select to authenticated
  using (participante_id = (select auth.uid()));

create policy "cada participante abre su simulacro"
  on public.simulacros for insert to authenticated
  with check (participante_id = (select auth.uid()));

create policy "cada participante cierra su simulacro"
  on public.simulacros for update to authenticated
  using (participante_id = (select auth.uid()))
  with check (participante_id = (select auth.uid()));

grant select, insert on public.simulacros to authenticated;
-- Solo el cierre y la nota. El escenario y la hora de inicio no se reescriben:
-- cambiarlos después movería la etiqueta de datos ya capturados.
grant update (terminado_en, nota) on public.simulacros to authenticated;

grant select on public.simulacros to service_role;
