-- ============================================================================
-- 0008 · Registro de modelos (PLAN §9.7 y §9.8)
--
-- Un modelo POR PARTICIPANTE: el sistema aprende el patrón de su dueño, así
-- que no hay un modelo global. Cada fila es una versión publicada por
-- backend/registro_modelos/ con service_role, y el launcher del participante
-- descarga su ONNX de Storage y lo evalúa en el celular.
--
-- Los umbrales viven aquí y no dentro del ONNX porque se fijan por percentil
-- de los propios puntajes del participante (PLAN §9.7) y se recalibran cada
-- semana sin reentrenar: así una recalibración es un UPDATE, no un modelo nuevo.
--
-- El participante lee SOLO su fila. Si pudiera leer las de otros vería sus
-- métricas, que son información del estudio, y el tamaño del historial de cada
-- uno.
-- ============================================================================

create domain public.nivel_riesgo as text
  check (value in ('bajo', 'medio', 'alto'));

comment on domain public.nivel_riesgo is
  'Niveles de la política de protección (PLAN §10): bajo = normal, medio = PIN, alto = ocultar.';

create table public.modelos (
  id              uuid primary key default gen_random_uuid(),
  participante_id uuid not null references public.participantes (id) on delete cascade,
  version         text not null check (length(btrim(version)) between 1 and 40),
  -- Ruta dentro del bucket de Storage, no una URL: la firma se pide al
  -- descargar y no queda guardada.
  ruta_onnx       text not null check (length(btrim(ruta_onnx)) between 1 and 300),
  familia         text not null check (familia in (
                    'regresion_logistica', 'arbol', 'random_forest',
                    'mlp', 'knn', 'isolation_forest', 'autoencoder')),
  -- Grupo de variables con el que se entrenó: la ablación de H1.
  grupo_variables text not null check (grupo_variables in ('T', 'LT', 'LTM')),
  umbral_medio    numeric(8,6) not null,
  umbral_alto     numeric(8,6) not null,
  -- FAR, FRR, EER, AUC-ROC y AUC-PR por escenario, tal como las deja evaluar.py.
  metricas        jsonb not null default '{}',
  vigente         boolean not null default false,
  publicado_en    timestamptz not null default now(),
  check (umbral_alto >= umbral_medio)
);

comment on table public.modelos is
  'Una versión de modelo por participante (PLAN §9.8). La publica registro_modelos con service_role; el participante lee solo la suya.';

comment on column public.modelos.grupo_variables is
  'T (tiempo + app), LT (+ ubicación) o LTM (+ movimiento). Es la ablación de H1 (PLAN §9.5).';

comment on column public.modelos.umbral_medio is
  'Percentil 95 de los puntajes del propio participante: pide PIN. El alto es el percentil 99: oculta las apps críticas.';

create unique index modelos_version_por_participante
  on public.modelos (participante_id, version);

-- Un solo modelo vigente por participante: con dos, el launcher no sabría cuál
-- bajar y dos celulares del mismo dueño podrían quedar con modelos distintos.
create unique index modelos_vigente_por_participante
  on public.modelos (participante_id)
  where vigente;

alter table public.modelos enable row level security;

create policy "cada participante lee su modelo"
  on public.modelos for select to authenticated
  using (participante_id = (select auth.uid()));

grant select on public.modelos to authenticated;
grant select, insert, update on public.modelos to service_role;
