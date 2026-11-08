-- ============================================================================
-- 0020 · Un envío simultáneo al retiro no sobrevive (auditoría del 06/11, punto 6 de #90)
--
-- fn_publicar_evento (0005) lee `retirado_en` sin bloquear la fila. En READ
-- COMMITTED quedaban dos carreras de milisegundos:
--   1. El envío ya pasó la comprobación y todavía no confirma. El retiro marca
--      `retirado_en` y borra el outbox, pero no ve ese evento sin confirmar; al
--      confirmarse, sobrevive y la ingesta vuelve a crear datos de un retirado.
--   2. El retiro marcó `retirado_en` y todavía no confirma. El envío lee el valor
--      viejo (nulo), inserta, y el evento queda después del borrado.
--
-- Este trigger toma la fila del participante con FOR NO KEY UPDATE y vuelve a
-- mirar `retirado_en` ya con el bloqueo. El UPDATE del retiro choca con ese
-- bloqueo, así que uno de los dos espera al otro:
--   1. El retiro espera a que el envío confirme, y su DELETE (otra sentencia, otra
--      instantánea) ya ve el evento y lo borra.
--   2. El envío espera a que el retiro confirme, relee la fila y se rechaza con
--      `participante_retirado`, el mismo hint que ya reconoce la app.
--
-- Por qué FOR NO KEY UPDATE y no FOR SHARE, como sugería la auditoría: desde la
-- 0019, el primer evento real hace UPDATE de `participantes` en la misma
-- transacción. Con FOR SHARE, dos primeros envíos simultáneos tomarían los dos el
-- bloqueo compartido y después se trabarían al actualizar (deadlock). Con FOR NO
-- KEY UPDATE, el segundo envío del mismo participante espera al primero: la app
-- ya los manda de a uno. No choca con la clave foránea del INSERT (FOR KEY SHARE).
--
-- Va en un trigger, como 0014 y 0019, para no reescribir fn_publicar_evento. Los
-- triggers del mismo momento corren en orden alfabético: `bloquear_participante`
-- va antes de `controlar_recoleccion` (0019) y de `limitar_eventos` (0014), así
-- que el bloqueo se toma antes de ese UPDATE.
--
-- Solo mira lo que manda la app (`source` = /contextapp/mobile). Lo que produce
-- Supabase pasa siempre, incluido el propio evento `participante.retirado`, que
-- se emite dentro de la transacción del retiro.
-- ============================================================================

create function public.fn_bloquear_participante()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_retirado timestamptz;
begin
  if new.sobre ->> 'source' is distinct from '/contextapp/mobile' then
    return new;
  end if;

  select p.retirado_en into v_retirado
  from public.participantes p
  where p.id = new.participante_id
  for no key update;

  if v_retirado is not null then
    raise exception 'El participante se retiró del estudio el %', v_retirado
      using hint = 'participante_retirado';
  end if;

  return new;
end;
$$;

comment on function public.fn_bloquear_participante() is
  'Trigger: bloquea la fila del participante y rechaza con participante_retirado lo que llega durante o después del retiro.';

revoke execute on function public.fn_bloquear_participante() from public, anon, authenticated;

create trigger bloquear_participante
  before insert on public.eventos_entrada
  for each row execute function public.fn_bloquear_participante();
