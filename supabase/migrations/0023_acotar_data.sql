-- ============================================================================
-- 0023 · `data` plano y números que caben (S18, 21/11)
--
-- fn_publicar_evento (0005) valida el sobre, pero no el contenido de `data`:
-- eso lo hace el backend contra contracts/. Dos cosas entraban igual y caben
-- en sus 16 KB:
--
--   - Un número enorme. `1e5000` se guarda en jsonb como un entero de 5001
--     cifras; Python no convierte enteros de más de 4300, y hasta el 21/11 esa
--     fila trababa el relay para todos. Un `duracionS` de 3 000 000 000 cumple
--     el contrato (no tiene máximo) y no cabe en la columna `integer` de la PC.
--   - Un JSON muy anidado (3000 niveles da RecursionError en Python en
--     Windows).
--
-- El backend ya los aparta sin trabarse (#161): la fila queda pendiente en el
-- outbox o el evento va a la DLQ. Pero Supabase es la autoridad, y lo que no
-- se puede usar no debería entrar.
--
-- Reglas, solo para lo que manda la app (source /contextapp/mobile):
--
--   1. Ningún valor de `data` es un objeto ni una lista. Todos los contratos
--      de la app tienen `data` plano; ninguno de los 84 624 eventos guardados
--      en la PC hasta el 21/11 traía uno anidado.
--   2. Los campos que terminan en una columna acotada, o que el contrato ya
--      acota, no pasan de su máximo en valor absoluto (c_maximos): los enteros
--      que van a `integer` (duraciones, apps abiertas, posición en la sesión),
--      `velocidadMs` (numeric(6,2)), `precisionM` (numeric(7,1)), `bateriaPct`,
--      `latitud` y `longitud`. El mayor valor recibido hasta el 21/11 fue un
--      `duracionS` de 24 015.
--   3. Ningún otro número pasa de 10^15. Basta para que Python lo lea, y no
--      toca valores sin tope en el contrato, como `puntaje` (double precision):
--      un puntaje muy alto es justo la señal de un impostor.
--
-- Si un contrato agrega un campo que va a una columna acotada, hay que
-- sumarlo a c_maximos.
--
-- Lo que se rechaza lleva el hint sobre_invalido: la app lo descarta y sigue
-- con lo siguiente (clasificarError en mobile/lib/datos/remoto/
-- publicador_eventos.dart), así que no traba su cola.
--
-- Los eventos del servidor no pasan por aquí: `modelo.publicado` lleva
-- `metricas` como objeto, a propósito.
--
-- Va en un trigger, como 0014, 0019 y 0020, para no reescribir
-- fn_publicar_evento. Los triggers BEFORE corren por orden alfabético:
-- `acotar_data` va antes que los demás, así que lo inválido se rechaza antes
-- de contar para el límite de 0014.
-- ============================================================================

create function public.fn_acotar_data()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  c_maximo_general constant numeric := 1e15;
  c_maximos constant jsonb := '{
    "duracionS": 2147483647,
    "appsAbiertas": 2147483647,
    "appsCriticasAbiertas": 2147483647,
    "posicionEnSesion": 2147483647,
    "segundosDesdeDesbloqueo": 2147483647,
    "velocidadMs": 9999.99,
    "precisionM": 999999.9,
    "bateriaPct": 100,
    "latitud": 90,
    "longitud": 180
  }';
  v_campo  text;
  v_maximo numeric;
begin
  if new.sobre ->> 'source' is distinct from '/contextapp/mobile'
     or jsonb_typeof(new.sobre -> 'data') is distinct from 'object' then
    -- Un `data` que no es objeto ya lo rechaza fn_publicar_evento.
    return new;
  end if;

  select d.key into v_campo
  from jsonb_each(new.sobre -> 'data') d
  where jsonb_typeof(d.value) in ('object', 'array')
  limit 1;
  if v_campo is not null then
    raise exception 'data.% no puede ser un objeto ni una lista', v_campo
      using hint = 'sobre_invalido';
  end if;

  -- El case asegura que solo se convierte a numeric lo que es número, sea
  -- cual sea el orden en que el planificador evalúe las condiciones.
  select d.key, coalesce((c_maximos ->> d.key)::numeric, c_maximo_general)
  into v_campo, v_maximo
  from jsonb_each(new.sobre -> 'data') d
  where case when jsonb_typeof(d.value) = 'number'
             then abs(d.value::numeric) > coalesce((c_maximos ->> d.key)::numeric, c_maximo_general)
             else false end
  limit 1;
  if v_campo is not null then
    raise exception 'data.% pasa de %', v_campo, v_maximo
      using hint = 'sobre_invalido';
  end if;

  return new;
end;
$$;

comment on function public.fn_acotar_data() is
  'Trigger: rechaza con hint sobre_invalido un evento de la app cuyo data tenga un objeto, una lista, un campo acotado por encima de su máximo o un número de más de 10^15 en valor absoluto (S18).';

revoke execute on function public.fn_acotar_data()
  from public, anon, authenticated, service_role;

create trigger acotar_data
  before insert on public.eventos_entrada
  for each row execute function public.fn_acotar_data();
