-- ============================================================================
-- 0011 · Tablas de datos normalizados: sesiones, usos y movimiento
--
-- Hueco que apareció al escribir el consumidor de ingesta. El esquema v2 tenía
-- `ubicaciones` pero no dónde normalizar el resto, porque PLAN §7.5 no las
-- lista. Los eventos sí están guardados —`eventos_entrada` conserva el sobre
-- completo en jsonb y no se borra al publicarse— pero eso no alcanza:
--
--   1. `ml/extraccion.py` saca el dataset de Supabase a parquet. Hacerlo
--      recorriendo jsonb de ~20 participantes por 34 días es lento y obliga a
--      repetir en Python la forma de cada evento, que es justo lo que los
--      contratos existen para no duplicar.
--   2. La sesión es la unidad de decisión del modelo (PLAN §9.1). Sin una
--      tabla de sesiones, «los eventos de esta sesión» es un filtro sobre
--      jsonb en cada consulta.
--
-- Mismo trato que `ubicaciones` (ADR 0004): tabla restringida, la escribe solo
-- el servicio de ingesta con service_role, y **el participante no la lee**, ni
-- la suya. El celular ya tiene su propio historial en el buffer local; que no
-- pueda pedirlo al servidor quita una vía de fuga si el celular se pierde
-- desbloqueado.
--
-- Va como migración nueva y no reescribiendo las anteriores: el esquema ya
-- está aplicado en dev y en el proyecto real, así que desde aquí no hay más
-- `db reset`.
-- ============================================================================

-- Sesiones --------------------------------------------------------------------

create table public.sesiones (
  participante_id uuid not null references public.participantes (id) on delete cascade,
  -- Lo genera la app para poder citarlo en sus eventos aunque esté sin
  -- conexión. La PK compuesta hace que el id de un participante no pueda
  -- chocar con el de otro.
  sesion_id       uuid not null,
  iniciada_en     timestamptz not null,
  terminada_en    timestamptz,
  duracion_s      integer check (duracion_s >= 0),
  apps_abiertas   integer check (apps_abiertas >= 0),
  apps_criticas_abiertas integer check (apps_criticas_abiertas >= 0),
  origen          text not null default 'real'
                  check (origen in ('real', 'simulacro', 'prueba')),
  recibido_en     timestamptz not null default now(),
  primary key (participante_id, sesion_id),
  check (terminada_en is null or terminada_en >= iniciada_en)
);

comment on table public.sesiones is
  'Desbloqueo → bloqueo. Es la unidad de decisión del modelo (PLAN §9.1). terminada_en nulo = la sesión quedó abierta (el evento de cierre no llegó).';

comment on column public.sesiones.terminada_en is
  'Nulo no es un error: pasa si el celular se apagó o si el evento de cierre se perdió. ml/limpieza.py decide qué hacer con esas sesiones.';

create index sesiones_participante_tiempo
  on public.sesiones (participante_id, iniciada_en);

alter table public.sesiones enable row level security;
grant select, insert, update on public.sesiones to service_role;

-- Usos de app -----------------------------------------------------------------

create table public.usos (
  id              bigint generated always as identity primary key,
  participante_id uuid not null references public.participantes (id) on delete cascade,
  -- El id del evento: hace idempotente al consumidor de ingesta.
  evento_id       uuid not null unique,
  sesion_id       uuid not null,
  -- Uno de los dos, nunca los dos ni ninguno: el nombre en claro solo si la
  -- app está en catalogo_apps (PLAN §7.2). Es la misma regla que el `oneOf`
  -- de contracts/eventos/uso.registrado.v1.json.
  paquete         public.paquete_android,
  paquete_hash    text check (paquete_hash ~ '^[0-9a-f]{64}$'),
  categoria       public.categoria_app not null,
  es_critica      boolean not null,
  abierta_en      timestamptz not null,
  duracion_s      integer not null check (duracion_s >= 0),
  posicion_en_sesion integer not null check (posicion_en_sesion >= 1),
  segundos_desde_desbloqueo integer not null check (segundos_desde_desbloqueo >= 0),
  categoria_anterior public.categoria_app,
  -- Opcionales: cada uno exige su consentimiento. Sin ellos el modelo T sigue
  -- funcionando, que es la degradación elegante del PLAN §10.
  latitud         numeric(6,4) check (latitud between -90 and 90),
  longitud        numeric(7,4) check (longitud between -180 and 180),
  actividad       text check (actividad in ('quieto', 'a_pie', 'en_vehiculo', 'desconocida')),
  origen          text not null default 'real'
                  check (origen in ('real', 'simulacro', 'prueba')),
  recibido_en     timestamptz not null default now(),
  check (num_nonnulls(paquete, paquete_hash) = 1),
  check ((latitud is null) = (longitud is null))
);

comment on table public.usos is
  'Una apertura de app con su contexto. El evento central del dataset. Tabla restringida: el participante no la lee.';

comment on column public.usos.paquete_hash is
  'Hash con sal por participante, para las apps que no están en el catálogo público. No se puede revertir a un nombre (PLAN §7.2).';

comment on column public.usos.posicion_en_sesion is
  '1 = la primera app tras desbloquear. Variable del modelo: banca en la posición 1 es señal del escenario B.';

create index usos_participante_tiempo on public.usos (participante_id, abierta_en);
create index usos_sesion on public.usos (participante_id, sesion_id, posicion_en_sesion);
-- Para armar los conjuntos de prueba A y B (PLAN §9.4).
create index usos_criticas on public.usos (participante_id, abierta_en) where es_critica;

alter table public.usos enable row level security;
grant select, insert on public.usos to service_role;

-- Movimiento ------------------------------------------------------------------

create table public.movimiento (
  id              bigint generated always as identity primary key,
  participante_id uuid not null references public.participantes (id) on delete cascade,
  evento_id       uuid not null unique,
  cambiado_en     timestamptz not null,
  actividad       text not null
                  check (actividad in ('quieto', 'a_pie', 'en_vehiculo', 'desconocida')),
  transicion      text not null check (transicion in ('entro', 'salio')),
  velocidad_ms    numeric(6,2) check (velocidad_ms >= 0),
  origen          text not null default 'real'
                  check (origen in ('real', 'simulacro', 'prueba')),
  recibido_en     timestamptz not null default now()
);

comment on table public.movimiento is
  'Transiciones de la Activity Transition API, ya mapeadas a los valores del modelo (quieto, a_pie, en_vehiculo). Tabla restringida.';

create index movimiento_participante_tiempo
  on public.movimiento (participante_id, cambiado_en);

alter table public.movimiento enable row level security;
grant select, insert on public.movimiento to service_role;

-- Vista para ml/extraccion.py -------------------------------------------------

-- Lo que Juan exporta a parquet, con la sesión ya unida y los eventos de
-- `prueba` fuera. Los de `simulacro` SÍ quedan: son los conjuntos A y B.
create view public.v_usos_dataset
with (security_invoker = true)
as
select
  u.participante_id,
  p.codigo,
  u.evento_id,
  u.sesion_id,
  u.categoria,
  u.es_critica,
  u.abierta_en,
  u.duracion_s,
  u.posicion_en_sesion,
  u.segundos_desde_desbloqueo,
  u.categoria_anterior,
  u.latitud,
  u.longitud,
  u.actividad,
  u.origen,
  s.iniciada_en     as sesion_iniciada_en,
  s.duracion_s      as sesion_duracion_s,
  s.apps_abiertas   as sesion_apps_abiertas,
  s.apps_criticas_abiertas as sesion_apps_criticas
from public.usos u
join public.participantes p on p.id = u.participante_id
left join public.sesiones s
  on s.participante_id = u.participante_id and s.sesion_id = u.sesion_id
where u.origen <> 'prueba';

comment on view public.v_usos_dataset is
  'Lo que ml/extraccion.py exporta a parquet. Sin el paquete ni el hash: la identidad de la app NO es variable del modelo (PLAN §9.2). Excluye origen=prueba; mantiene simulacro.';

-- security_invoker: la vista no otorga más de lo que el rol ya tiene, así que
-- authenticated sigue sin poder leer usos a través de ella.
grant select on public.v_usos_dataset to service_role;
