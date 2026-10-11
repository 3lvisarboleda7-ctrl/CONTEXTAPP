-- ============================================================================
-- 0002 · Perfil de control del participante (PLAN §6.4)
--
-- Las variables de control de H2: rango de edad, estado civil, rango de
-- ingresos y ocupación. Son las más sensibles del estudio (el rango de
-- ingresos se trata como dato sensible) y NUNCA son entrada del modelo: son
-- constantes por persona, así que no distinguen un uso normal de uno anómalo
-- del mismo dueño. Solo sirven para ver si el modelo rinde distinto por grupo.
--
-- RLS estricta, distinta del resto de las tablas:
--   - el participante INSERTA su fila una vez (la PK lo garantiza);
--   - el participante NO PUEDE LEERLA, ni la suya. Si pudiera, un celular
--     desbloqueado en manos ajenas daría la edad, el estado civil y el rango
--     de ingresos de su dueño, que es justo el escenario contra el que se
--     construye el proyecto;
--   - solo el servicio de análisis (service_role) lee.
--
-- Para que la app sepa si ya lo envió sin poder leerlo, está
-- fn_tiene_perfil(), que devuelve solo un booleano.
--
-- Todos los campos aceptan 'prefiero_no_responder': la Ley 29733 exige que el
-- consentimiento sea libre, y un formulario obligatorio no lo es.
--
-- Reemplaza a 0002_zonas.sql de la v1: en la v2 los lugares habituales no los
-- declara el participante, se infieren de las coordenadas (ADR 0004).
-- ============================================================================

create domain public.rango_edad as text
  check (value in ('18-24', '25-34', '35-49', '50-64', '65+', 'prefiero_no_responder'));

create domain public.estado_civil as text
  check (value in ('soltero', 'casado_o_conviviente', 'divorciado_o_separado',
                   'viudo', 'prefiero_no_responder'));

-- Rangos en soles. El corte sigue a la remuneración mínima vital para que el
-- primer tramo signifique algo; los nombres no llevan montos para no tener que
-- migrar la tabla si cambia la RMV.
create domain public.rango_ingresos as text
  check (value in ('hasta_1025', '1026_2500', '2501_5000', '5001_10000',
                   'mas_de_10000', 'sin_ingresos', 'prefiero_no_responder'));

create domain public.ocupacion as text
  check (value in ('estudia', 'trabaja', 'ambos', 'otro', 'prefiero_no_responder'));

create table public.perfil_participante (
  participante_id uuid primary key references public.participantes (id) on delete cascade,
  rango_edad      public.rango_edad     not null,
  estado_civil    public.estado_civil   not null,
  rango_ingresos  public.rango_ingresos not null,
  ocupacion       public.ocupacion      not null,
  creado_en       timestamptz not null default now()
);

comment on table public.perfil_participante is
  'Variables de control de H2 (PLAN §6.4). El participante la escribe una vez y NO puede leerla; solo el servicio de análisis lee. Nunca es entrada del modelo.';

alter table public.perfil_participante enable row level security;

-- Solo INSERT, y solo el propio. No hay política de SELECT para authenticated:
-- sin política, RLS no devuelve ninguna fila.
create policy "cada participante escribe su perfil una vez"
  on public.perfil_participante for insert to authenticated
  with check (participante_id = (select auth.uid()));

grant insert on public.perfil_participante to authenticated;
grant select on public.perfil_participante to service_role;

-- La app necesita saber si ya envió el perfil para no volver a pedirlo, pero
-- sin poder ver lo que respondió. Esto devuelve solo la existencia.
create function public.fn_tiene_perfil()
returns boolean
language sql
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.perfil_participante p
    where p.participante_id = auth.uid()
  );
$$;

revoke execute on function public.fn_tiene_perfil() from public, anon;
grant execute on function public.fn_tiene_perfil() to authenticated;
