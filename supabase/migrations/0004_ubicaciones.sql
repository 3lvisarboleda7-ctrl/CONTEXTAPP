-- ============================================================================
-- 0004 · Ubicaciones (PLAN §7.2, ADR 0004)
--
-- El activo más sensible del proyecto: coordenadas de ~20 personas durante
-- 34 días. En la v1 las coordenadas NO salían del celular y al servidor solo
-- llegaba el zonaId. La v2 invierte esa decisión porque los lugares habituales
-- ya no los declara el participante: se infieren con detección de paradas y
-- DBSCAN sobre su historial completo, y dos variables del modelo son
-- distancias continuas que no se pueden derivar de un identificador de zona.
-- El razonamiento completo, con las alternativas descartadas, está en ADR 0004.
--
-- Restricciones que la decisión exige y que esta migración hace cumplir:
--   - 4 decimales (~11 m). Es lo que necesita un radio de paradas de 65 m;
--     más decimales solo añadirían riesgo. El tipo numeric(_,4) lo IMPONE:
--     un insert con más decimales se redondea, no se guarda tal cual.
--   - Nadie con la clave pública lee esta tabla, ni sus propias filas. El
--     celular ya tiene su ubicación; no necesita pedírsela al servidor, y que
--     no pueda leerla quita una vía de fuga si el celular se pierde.
--   - Solo escribe el servicio de ingesta (service_role), desde los eventos
--     del outbox. El celular nunca escribe aquí directamente.
--   - fn_reducir_precision_ubicaciones() cumple el compromiso con fecha del
--     22/12 (PLAN §13.2, S11): bajar a 3 decimales (~110 m).
--
-- Reemplaza a 0004_recursos.sql de la v1, que era del recomendador.
-- ============================================================================

create domain public.fuente_ubicacion as text
  check (value in ('fused', 'gps', 'red', 'desconocida'));

create table public.ubicaciones (
  id              bigint generated always as identity primary key,
  participante_id uuid not null references public.participantes (id) on delete cascade,
  -- El id del evento que la trajo: hace idempotente al consumidor de ingesta.
  evento_id       uuid not null unique,
  capturado_en    timestamptz not null,
  -- Latitud -90..90 y longitud -180..180, ambas con 4 decimales exactos.
  latitud         numeric(6,4) not null check (latitud  between -90  and 90),
  longitud        numeric(7,4) not null check (longitud between -180 and 180),
  precision_m     numeric(7,1) check (precision_m >= 0),
  fuente          public.fuente_ubicacion not null default 'desconocida',
  origen          text not null default 'real' check (origen in ('real', 'simulacro', 'prueba')),
  recibido_en     timestamptz not null default now()
);

comment on table public.ubicaciones is
  'Coordenadas a 4 decimales (~11 m). Tabla restringida: la clave pública NO lee aquí (ADR 0004). Se reducen a 3 decimales el 22/12.';

comment on column public.ubicaciones.evento_id is
  'id del evento CloudEvents que la trajo. UNIQUE: reprocesar el mismo evento no duplica la fila.';

comment on column public.ubicaciones.origen is
  'real | simulacro | prueba. Las de simulacro SÍ entran al análisis: son los conjuntos de prueba A y B.';

create index ubicaciones_participante_tiempo
  on public.ubicaciones (participante_id, capturado_en);

-- Sin políticas para anon ni authenticated: con RLS activa y sin política, no
-- devuelve ninguna fila a nadie que no sea service_role (que se salta RLS).
alter table public.ubicaciones enable row level security;

grant select, insert on public.ubicaciones to service_role;

-- Compromiso con fecha del 22/12 (PLAN §13.2, S11 y ADR 0004). Deja las
-- coordenadas en 3 decimales (~110 m), que es lo que queda publicable con el
-- dataset. No se puede deshacer: se corre una vez, con el análisis terminado.
create function public.fn_reducir_precision_ubicaciones()
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_filas bigint;
begin
  update public.ubicaciones
  set latitud  = round(latitud,  3),
      longitud = round(longitud, 3)
  where latitud  <> round(latitud,  3)
     or longitud <> round(longitud, 3);
  get diagnostics v_filas = row_count;
  return v_filas;
end;
$$;

comment on function public.fn_reducir_precision_ubicaciones() is
  'Minimización final del 22/12: baja las coordenadas a 3 decimales. Irreversible. Devuelve cuántas filas cambió.';

revoke execute on function public.fn_reducir_precision_ubicaciones()
  from public, anon, authenticated, service_role;
