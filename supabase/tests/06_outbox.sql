-- fn_publicar_evento y el outbox (0005).
--
-- La app NO tiene permiso de lectura sobre eventos_entrada, así que cada
-- comprobación del contenido va con `reset role` (vuelve a postgres, dueño de
-- la tabla) y la siguiente acción de la app vuelve a test_como().
--
-- Los ids van fijos (0a00…0001 y siguientes) y no con gen_random_uuid(),
-- porque varias pruebas necesitan volver a nombrar un evento ya publicado.
--
-- Los conteos filtran por source = /contextapp/mobile: desde 0010,
-- fn_otorgar_consentimiento tambien deja consentimiento.cambiado.v1 en el
-- outbox, y contar filas a secas mezclaria los eventos del servidor con los
-- de la app.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_otorgar_consentimiento('ubicacion', '2026-10');

-- Camino feliz ---------------------------------------------------------------
select fn_publicar_evento(test_sobre('uso.registrado.v1',
  '{"sesionId": "s1", "categoria": "banca", "esCritica": true, "duracionS": 42}',
  '0a000000-0000-4000-8000-000000000001'));

reset role;
select test_igual((select count(*) from eventos_entrada where sobre ->> 'source' = '/contextapp/mobile')::text, '1',
  'un evento válido entra al outbox');
-- Acotadas al evento por su id: en el outbox tambien estan los
-- consentimiento.cambiado.v1 que emitio fn_otorgar_consentimiento.
select test_cierto(
  (select sobre ->> 'subject' = '11111111-1111-1111-1111-111111111111'
   from eventos_entrada where id = '0a000000-0000-4000-8000-000000000001'),
  'el subject lo pone Supabase desde auth.uid(), no el celular');
select test_cierto(
  (select (sobre ->> 'recibidoen')::timestamptz = recibido_en
   from eventos_entrada where id = '0a000000-0000-4000-8000-000000000001'),
  'recibidoen lo fija el reloj de Supabase');
select test_cierto(
  (select publicado_en is null
   from eventos_entrada where id = '0a000000-0000-4000-8000-000000000001'),
  'nace pendiente: publicado_en lo marca el relay cuando RabbitMQ confirma');

-- Reintento de la app: mismo id, mismo participante --------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_publicar_evento(test_sobre('uso.registrado.v1',
  '{"sesionId": "s1", "categoria": "banca", "esCritica": true, "duracionS": 42}',
  '0a000000-0000-4000-8000-000000000001'));
reset role;
select test_igual((select count(*) from eventos_entrada where sobre ->> 'source' = '/contextapp/mobile')::text, '1',
  'reenviar un evento que ya llegó no es error ni duplica');

-- El id de otro --------------------------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{}',
      '0a000000-0000-4000-8000-000000000001'))$$,
  'id_repetido',
  'un id que ya es de otro participante se rechaza');

-- Consentimiento -------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_falla(
  $$select fn_publicar_evento(test_sobre('movimiento.cambiado.v1', '{"actividad": "en_vehiculo"}'))$$,
  'sin_consentimiento',
  'sin el consentimiento de movimiento no se acepta movimiento.cambiado');

-- Degradación elegante: uso.registrado SÍ se acepta sin ubicación, porque el
-- modelo T (tiempo + app) funciona sin ella (PLAN §10).
select fn_revocar_consentimiento('ubicacion');
select fn_publicar_evento(test_sobre('uso.registrado.v1',
  '{"sesionId": "s2", "categoria": "banca", "esCritica": true}',
  '0a000000-0000-4000-8000-000000000002'));
reset role;
select test_igual((select count(*) from eventos_entrada where sobre ->> 'source' = '/contextapp/mobile')::text, '2',
  'uso.registrado se acepta sin el consentimiento de ubicación: degradación elegante');

-- …pero no con el campo de ubicación dentro.
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1',
      '{"sesionId": "s3", "latitud": -12.0464}'))$$,
  'sin_consentimiento',
  'el campo latitud sí exige el consentimiento de ubicación');

select fn_otorgar_consentimiento('ubicacion', '2026-10');
select fn_publicar_evento(test_sobre('uso.registrado.v1',
  '{"sesionId": "s3", "latitud": -12.0464, "longitud": -77.0428}',
  '0a000000-0000-4000-8000-000000000003'));
reset role;
select test_igual((select count(*) from eventos_entrada where sobre ->> 'source' = '/contextapp/mobile')::text, '3',
  'con el consentimiento otorgado, el mismo evento pasa');

-- Sobre inválido -------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"recibidoen": "2026-10-05T00:00:00Z"}')$$,
  'sobre_invalido', 'el celular no manda recibidoen');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"extra": 1}')$$,
  'sobre_invalido', 'el sobre no admite campos de más');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"time": "2026-10-05T08:00:00"}')$$,
  'sobre_invalido', 'time necesita zona horaria: sin ella la hora del día sale corrida 5 h');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"origen": "simulado"}')$$,
  'sobre_invalido', 'origen es real | simulacro | prueba; simulado era de la v1');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"source": "/contextapp/supabase"}')$$,
  'sobre_invalido', 'la app publica con source /contextapp/mobile');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"dataschema": "contracts/eventos/otro.json"}')$$,
  'sobre_invalido', 'dataschema tiene que corresponder al type');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1') || '{"id": "NO-ES-UUID"}')$$,
  'sobre_invalido', 'el id es un UUID en minúsculas');

-- Origen simulacro: se acepta y se guarda tal cual ---------------------------
select fn_otorgar_consentimiento('simulacros', '2026-10');
select fn_publicar_evento(
  test_sobre('simulacro.iniciado.v1', '{"escenario": "A"}',
             '0a000000-0000-4000-8000-000000000004')
  || '{"origen": "simulacro"}');
reset role;
select test_cierto(
  exists (select 1 from eventos_entrada where sobre ->> 'origen' = 'simulacro'),
  'un evento de simulacro entra al outbox con su origen');

-- Tipos no permitidos --------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$select fn_publicar_evento(test_sobre('recomendacion.disponible.v1'))$$,
  'tipo_no_permitido', 'los eventos del recomendador de la v1 ya no existen');
select test_falla(
  $$select fn_publicar_evento(test_sobre('participante.retirado.v1'))$$,
  'tipo_no_permitido', 'la app no publica los eventos que produce Supabase');

-- subject ajeno --------------------------------------------------------------
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1')
      || '{"subject": "22222222-2222-2222-2222-222222222222"}')$$,
  'subject_ajeno', 'nadie publica eventos a nombre de otro');

-- Participante retirado ------------------------------------------------------
-- Va al final: borra el outbox pendiente de Ana.
select fn_retirar_participante();
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"sesionId": "s9"}'))$$,
  'participante_retirado',
  'un participante retirado no manda más datos');

-- Nadie toca el outbox directamente ------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_falla($$select * from eventos_entrada$$, null,
  'la app no lee el outbox');
select test_falla($$update eventos_entrada set publicado_en = now()$$, null,
  'la app no marca eventos como publicados: eso es del relay');
select test_falla($$select * from tipos_evento$$, null,
  'la app no lee la lista blanca');

select test_como('anon');
select test_falla($$select fn_publicar_evento('{}')$$, null,
  'anon no publica eventos');

select test_ok('outbox y fn_publicar_evento');
rollback;
