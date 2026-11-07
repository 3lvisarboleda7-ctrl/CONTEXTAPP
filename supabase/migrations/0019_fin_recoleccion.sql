-- ============================================================================
-- 0019 · 30 días de recolección desde el primer envío (decisiones A y B, 06/11)
--
-- El día 1 es el del primer evento real que la app le manda al servidor, y lo
-- fija el servidor: el celular nunca es autoridad. El último día es el 30, con
-- tope el 15/12, contados en hora de Lima: en UTC, un primer envío a las 19:37
-- del 03/11 caería el 04/11 y le daría un día de más.
--
-- Después de eso, un evento real se rechaza con el hint `recoleccion_terminada`:
--   - si se capturó después del último día (por su `time`);
--   - o si llega pasados 3 días de gracia. Sin la gracia, un celular que estuvo
--     sin red al final perdería datos legítimos; sin el tope, un reloj atrasado
--     podría seguir enviando para siempre.
--
-- Solo cuenta lo que manda la app con origen `real`. No se frenan los simulacros
-- ni las pruebas del equipo, y tampoco lo que produce Supabase: retirarse o
-- revocar tiene que funcionar siempre.
--
-- La APK que reconoce el hint deja de capturar. Una APK anterior lo trata como
-- `reintentar`: sigue capturando en el celular, aunque el servidor ya no lo
-- guarde (publicador_eventos.dart).
--
-- Va en un trigger, como 0014, para no reescribir fn_publicar_evento (0005).
-- Un reintento de un evento que ya llegó no pasa por aquí.
--
-- `inicio_recoleccion` se rellena desde el outbox, que solo guarda 3 días. En el
-- proyecto real hay que corregirlo a mano con las fechas de la PC: ver el PR.
-- ============================================================================

alter table public.participantes
  add column inicio_recoleccion timestamptz;

comment on column public.participantes.inicio_recoleccion is
  'Primer envío real de datos: el día 1 de sus 30 días. Lo fija fn_controlar_recoleccion. El participante lo lee, pero no lo escribe.';

update public.participantes p
set inicio_recoleccion = primero.recibido_en
from (
  select e.participante_id, min(e.recibido_en) as recibido_en
  from public.eventos_entrada e
  where e.sobre ->> 'source' = '/contextapp/mobile'
    and e.sobre ->> 'origen' = 'real'
  group by e.participante_id
) primero
where primero.participante_id = p.id;

-- Una función aparte para que las pruebas no dejen de pasar después de esta fecha.
create function public.fn_tope_recoleccion()
returns date
language sql
stable
set search_path = ''
as $$
  select date '2026-12-15';
$$;

comment on function public.fn_tope_recoleccion() is
  'Último día de recolección para todos, en hora de Lima (PLAN §6.2).';

-- El primer instante después del último día. Exclusivo: se compara con >=.
create function public.fn_fin_recoleccion(inicio timestamptz)
returns timestamptz
language sql
stable
set search_path = ''
as $$
  select (least((inicio at time zone 'America/Lima')::date + 29, public.fn_tope_recoleccion()) + 1)::timestamp
         at time zone 'America/Lima';
$$;

comment on function public.fn_fin_recoleccion(timestamptz) is
  'Primer instante después del día 30, o del tope si llega antes. Día 1 = el día de inicio en hora de Lima.';

create function public.fn_controlar_recoleccion()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  c_gracia constant interval := interval '3 days';
  v_inicio timestamptz;
  v_fin    timestamptz;
begin
  if new.sobre ->> 'source' is distinct from '/contextapp/mobile'
     or new.sobre ->> 'origen' is distinct from 'real' then
    return new;
  end if;

  select p.inicio_recoleccion into v_inicio
  from public.participantes p
  where p.id = new.participante_id;

  if v_inicio is null then
    v_inicio := now();
    update public.participantes p
    set inicio_recoleccion = v_inicio
    where p.id = new.participante_id
      and p.inicio_recoleccion is null;
  end if;

  v_fin := public.fn_fin_recoleccion(v_inicio);
  if (new.sobre ->> 'time')::timestamptz >= v_fin or now() >= v_fin + c_gracia then
    raise exception 'La recolección de este participante terminó el %', v_fin
      using hint = 'recoleccion_terminada';
  end if;

  return new;
end;
$$;

comment on function public.fn_controlar_recoleccion() is
  'Trigger: fija el día 1 en el primer evento real y rechaza con hint recoleccion_terminada lo posterior al último día.';

create trigger controlar_recoleccion
  before insert on public.eventos_entrada
  for each row execute function public.fn_controlar_recoleccion();

-- Lo que la app muestra y usa para no volver a capturar al abrirse.
create function public.fn_estado_recoleccion()
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_inicio timestamptz;
  v_fin    timestamptz;
begin
  if auth.uid() is null then
    raise exception 'fn_estado_recoleccion necesita una sesión iniciada' using hint = 'no_autenticado';
  end if;

  select p.inicio_recoleccion into v_inicio
  from public.participantes p
  where p.id = auth.uid();

  if v_inicio is null then
    return jsonb_build_object('inicio', null, 'ultimo_dia', null, 'terminada', false);
  end if;

  v_fin := public.fn_fin_recoleccion(v_inicio);
  return jsonb_build_object(
    'inicio', v_inicio,
    'ultimo_dia', ((v_fin at time zone 'America/Lima')::date - 1),
    'terminada', now() >= v_fin
  );
end;
$$;

comment on function public.fn_estado_recoleccion() is
  'Inicio, último día y si ya terminó la recolección del participante de la sesión.';

revoke execute on function public.fn_tope_recoleccion() from public, anon, authenticated, service_role;
revoke execute on function public.fn_fin_recoleccion(timestamptz) from public, anon, authenticated, service_role;
revoke execute on function public.fn_controlar_recoleccion() from public, anon, authenticated, service_role;
revoke execute on function public.fn_estado_recoleccion() from public, anon;
grant execute on function public.fn_estado_recoleccion() to authenticated;
