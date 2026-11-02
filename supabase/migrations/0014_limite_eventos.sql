-- ============================================================================
-- 0014 · Límite de eventos por participante (auditoría de seguridad, 27/10)
--
-- fn_publicar_evento limita el tamaño de cada evento (16 KB) pero no cuántos
-- manda un participante. Con una sesión robada o una app modificada, una sola
-- cuenta podría llenar los 500 MB del plan gratuito en horas y dejar la base en
-- solo lectura para todos (PLAN §8.5, §16).
--
-- Regla: como máximo 5000 eventos de la app por participante en 24 horas,
-- contados por recibido_en. Un participante normal manda ~700 al día (medido
-- en dev con P05, 27/10–01/11), así que el margen es ~7 veces lo normal.
--
-- Por qué no se pierde nada legítimo: la app trata un hint desconocido como
-- "reintentar" (mobile/lib/datos/remoto/publicador_eventos.dart): deja el
-- evento en su cola local y lo vuelve a intentar en la próxima sincronización.
-- Un celular que estuvo una semana sin red (~4900 eventos) entra en un día; uno
-- que estuvo más, en dos o tres.
--
-- Solo cuenta lo que manda la app (source /contextapp/mobile). Los eventos que
-- produce Supabase (consentimiento.cambiado, participante.retirado) no se
-- limitan: retirarse o revocar tiene que funcionar siempre.
--
-- Va en un trigger y no dentro de fn_publicar_evento para no reescribir esa
-- función, que se conserva íntegra desde la v1 (0005). Un reintento de un
-- evento que ya llegó no pasa por aquí: fn_publicar_evento lo resuelve antes de
-- insertar.
-- ============================================================================

create index eventos_entrada_participante_recibido
  on public.eventos_entrada (participante_id, recibido_en);

create function public.fn_limitar_eventos()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  c_limite constant int := 5000;
  v_n      int;
begin
  if new.sobre ->> 'source' is distinct from '/contextapp/mobile' then
    return new;
  end if;

  -- El limit acota el conteo: aunque alguien insista, nunca recorre más de
  -- c_limite filas del índice.
  select count(*) into v_n
  from (
    select 1
    from public.eventos_entrada e
    where e.participante_id = new.participante_id
      and e.recibido_en > now() - interval '24 hours'
      and e.sobre ->> 'source' = '/contextapp/mobile'
    limit c_limite
  ) s;

  if v_n >= c_limite then
    raise exception 'El participante superó los % eventos en 24 horas', c_limite
      using hint = 'limite_excedido';
  end if;

  return new;
end;
$$;

comment on function public.fn_limitar_eventos() is
  'Trigger: rechaza con hint limite_excedido el evento de la app número 5000 de un participante en 24 h. La app lo reintenta más tarde.';

revoke execute on function public.fn_limitar_eventos()
  from public, anon, authenticated, service_role;

create trigger limitar_eventos
  before insert on public.eventos_entrada
  for each row execute function public.fn_limitar_eventos();
