-- Límite de eventos por participante (0014).
--
-- Para no publicar 5000 eventos uno por uno, se cargan 4999 directo en el
-- outbox como postgres (reset role) y los dos últimos pasan por
-- fn_publicar_evento, como los mandaría la app.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');

reset role;
insert into eventos_entrada (id, participante_id, tipo, sobre)
select gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
       'pe.uni.contextapp.uso.registrado.v1', '{"source": "/contextapp/mobile"}'
from generate_series(1, 4999);

-- El evento 5000 todavía entra -----------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_publicar_evento(test_sobre('uso.registrado.v1', '{}',
  '0e000000-0000-4000-8000-000000000001'));

-- El 5001 se rechaza, con la pista que la app trata como "reintentar" --------
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{}',
      '0e000000-0000-4000-8000-000000000002'))$$,
  'limite_excedido',
  'el evento 5001 en 24 horas se rechaza con limite_excedido');

-- Reenviar uno que ya llegó sigue sin ser error, aunque esté en el tope.
select fn_publicar_evento(test_sobre('uso.registrado.v1', '{}',
  '0e000000-0000-4000-8000-000000000001'));

-- Revocar emite consentimiento.cambiado desde Supabase: no lo frena el tope.
select fn_revocar_consentimiento('uso_apps');
select fn_otorgar_consentimiento('uso_apps', '2026-10');

reset role;
select test_igual(
  (select count(*) from eventos_entrada
   where participante_id = '11111111-1111-1111-1111-111111111111'
     and sobre ->> 'source' = '/contextapp/supabase')::text,
  '3',
  'los eventos del servidor no cuentan para el tope ni lo respetan');

-- El tope es por participante -----------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_publicar_evento(test_sobre('uso.registrado.v1'));

-- Pasadas 24 horas, la ventana se libera -------------------------------------
reset role;
update eventos_entrada
set recibido_en = now() - interval '25 hours'
where participante_id = '11111111-1111-1111-1111-111111111111';

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_publicar_evento(test_sobre('uso.registrado.v1', '{}',
  '0e000000-0000-4000-8000-000000000002'));

reset role;
select test_cierto(
  exists (select 1 from eventos_entrada where id = '0e000000-0000-4000-8000-000000000002'),
  'los eventos de hace más de 24 horas ya no cuentan');

select test_ok('límite de eventos por participante');
rollback;
