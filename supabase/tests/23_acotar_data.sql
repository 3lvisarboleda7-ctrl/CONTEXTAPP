-- data plano y números que caben (0023, S18).
--
-- Los casos pasan por fn_publicar_evento, como los mandaría la app, para ver
-- que el hint que le llega es sobre_invalido (la app lo descarta y sigue) y
-- que lo válido sigue entrando. Los ejemplos de contracts/ se cargan directo
-- en el outbox como postgres: el trigger corre igual y así no dependen de
-- consentimientos. Están copiados de contracts/ejemplos/validos (los de
-- source /contextapp/mobile) el 21/11.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_otorgar_consentimiento('ubicacion', '2026-10');
select fn_otorgar_consentimiento('movimiento', '2026-10');

-- Se rechaza ----------------------------------------------------------------
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "appsAbiertas": 0, "appsCriticasAbiertas": 0, "duracionS": 1e5000}'))$$,
  'sobre_invalido',
  'un 1e5000 en data se rechaza');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "appsAbiertas": 0, "appsCriticasAbiertas": 0, "duracionS": 3000000000}'))$$,
  'sobre_invalido',
  'un duracionS que no cabe en integer se rechaza');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "duracionS": 1, "appsAbiertas": 3000000000}'))$$,
  'sobre_invalido',
  'también appsAbiertas');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"posicionEnSesion": 1e5000}'))$$,
  'sobre_invalido',
  'también posicionEnSesion');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"segundosDesdeDesbloqueo": -2147483648}'))$$,
  'sobre_invalido',
  'también en negativo');
select test_falla(
  $$select fn_publicar_evento(test_sobre('movimiento.cambiado.v1', '{"actividad": "en_vehiculo", "velocidadMs": 10000.5}'))$$,
  'sobre_invalido',
  'velocidadMs no cabe en numeric(6,2)');
select test_falla(
  $$select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"latitud": -12.05, "longitud": -77.04, "precisionM": 1000000}'))$$,
  'sobre_invalido',
  'precisionM no cabe en numeric(7,1)');
select test_falla(
  $$select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"latitud": 91, "longitud": -77.04}'))$$,
  'sobre_invalido',
  'latitud pasa de 90');
select test_falla(
  $$select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"latitud": -12.05, "longitud": -181}'))$$,
  'sobre_invalido',
  'longitud pasa de 180');
select test_falla(
  $$select fn_publicar_evento(test_sobre('celular.muestreado.v1', '{"bateriaPct": 101}'))$$,
  'sobre_invalido',
  'bateriaPct pasa de 100');
select test_falla(
  $$select fn_publicar_evento(test_sobre('riesgo.evaluado.v1', '{"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "nivel": "alto", "accion": "oculto", "modo": "activo", "esCritica": true, "categoria": "banca", "latenciaMs": 38, "puntaje": 1e16}'))$$,
  'sobre_invalido',
  'un número sin tope propio pasa de 10^15');
select test_falla(
  $$select fn_publicar_evento(test_sobre('riesgo.evaluado.v1', '{"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "nivel": "alto", "accion": "oculto", "modo": "activo", "esCritica": true, "categoria": "banca", "latenciaMs": 38, "puntaje": 1, "x": -1e16}'))$$,
  'sobre_invalido',
  'también un campo desconocido, en negativo');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.iniciada.v1', '{"sesionId": [0]}'))$$,
  'sobre_invalido',
  'una lista en data se rechaza');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"categoria": ["banca"]}'))$$,
  'sobre_invalido',
  'una lista en otro campo');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.iniciada.v1', '{"x": {}}'))$$,
  'sobre_invalido',
  'un objeto en data se rechaza, aunque esté vacío');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "duracionS": 1, "metricas": {"auc": 1}}'))$$,
  'sobre_invalido',
  'un objeto en otro campo');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.iniciada.v1', '{"x": [1e5000]}'))$$,
  'sobre_invalido',
  'un número enorme dentro de una lista');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"duracionS": 2147483648}'))$$,
  'sobre_invalido',
  'duracionS justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"appsAbiertas": 2147483648}'))$$,
  'sobre_invalido',
  'appsAbiertas justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"appsCriticasAbiertas": 2147483648}'))$$,
  'sobre_invalido',
  'appsCriticasAbiertas justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"posicionEnSesion": 2147483648}'))$$,
  'sobre_invalido',
  'posicionEnSesion justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"segundosDesdeDesbloqueo": 2147483648}'))$$,
  'sobre_invalido',
  'segundosDesdeDesbloqueo justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('movimiento.cambiado.v1', '{"velocidadMs": 9999.991}'))$$,
  'sobre_invalido',
  'velocidadMs justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"precisionM": 999999.91}'))$$,
  'sobre_invalido',
  'precisionM justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('celular.muestreado.v1', '{"bateriaPct": 100.001}'))$$,
  'sobre_invalido',
  'bateriaPct justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"latitud": 90.00001}'))$$,
  'sobre_invalido',
  'latitud justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"longitud": -180.00001}'))$$,
  'sobre_invalido',
  'longitud justo por encima de su tope');
select test_falla(
  $$select fn_publicar_evento(test_sobre('riesgo.evaluado.v1', '{"puntaje": 1000000000000001}'))$$,
  'sobre_invalido',
  'puntaje justo por encima de su tope');

select test_falla(
  format($$select fn_publicar_evento(test_sobre('sesion.iniciada.v1', %L))$$,
    '{"x": ' || repeat('[', 3000) || '0' || repeat(']', 3000) || '}'),
  'sobre_invalido',
  'un JSON anidado 3000 niveles se rechaza');

-- Entra ---------------------------------------------------------------------
select fn_publicar_evento(test_sobre('sesion.terminada.v1', '{"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "duracionS": 2147483647, "appsAbiertas": 0, "appsCriticasAbiertas": 0}', '0e230000-0000-4000-8000-000000000001')); -- el borde de integer entra
select fn_publicar_evento(test_sobre('riesgo.evaluado.v1', '{"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "nivel": "alto", "accion": "oculto", "modo": "activo", "esCritica": true, "categoria": "banca", "latenciaMs": 38, "puntaje": 3000000000.5}', '0e230000-0000-4000-8000-000000000002')); -- un puntaje alto entra: no tiene tope y es justo la señal de un impostor
select fn_publicar_evento(test_sobre('riesgo.evaluado.v1', '{"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "nivel": "alto", "accion": "oculto", "modo": "activo", "esCritica": true, "categoria": "banca", "latenciaMs": 38, "puntaje": 1e15}', '0e230000-0000-4000-8000-000000000003')); -- el borde general entra
select fn_publicar_evento(test_sobre('movimiento.cambiado.v1', '{"actividad": "en_vehiculo", "velocidadMs": 9999.99}', '0e230000-0000-4000-8000-000000000004')); -- el borde de velocidadMs entra
select fn_publicar_evento(test_sobre('ubicacion.muestreada.v1', '{"latitud": -90, "longitud": 180, "precisionM": 999999.9}', '0e230000-0000-4000-8000-000000000005')); -- los bordes de latitud, longitud y precisionM entran
select fn_publicar_evento(test_sobre('celular.muestreado.v1', '{"bateriaPct": 100, "red": "1e5000"}', '0e230000-0000-4000-8000-000000000006')); -- un texto que parece número no es número

reset role;
select test_igual(
  (select count(*) from eventos_entrada
   where participante_id = '11111111-1111-1111-1111-111111111111'
     and sobre ->> 'source' = '/contextapp/mobile')::text,
  '6',
  'entraron los 6 válidos y ninguno de los rechazados');

-- Todos los ejemplos válidos de la app siguen entrando ----------------------
insert into eventos_entrada (id, participante_id, tipo, sobre)
select gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
       'pe.uni.contextapp.uso.registrado.v1',
       jsonb_build_object('source', '/contextapp/mobile', 'data', d::jsonb)
from (values
  ($e${"bateriaPct": 64, "cargando": true, "ahorroEnergia": false, "red": "wifi"}$e$),
  ($e${"actividad": "en_vehiculo", "transicion": "entro", "velocidadMs": 8.3}$e$),
  ($e${"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "fuiYo": true, "segundosHastaResponder": 6}$e$),
  ($e${"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v2", "puntaje": 4.87, "nivel": "alto", "accion": "oculto", "modo": "activo", "esCritica": true, "categoria": "banca", "actividad": "en_vehiculo", "latenciaMs": 38, "latitud": -12.09, "longitud": -77.05}$e$),
  ($e${"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000002", "modeloVersion": "v3", "puntaje": 0.1203, "nivel": "bajo", "accion": "permitio", "modo": "activo", "esCritica": true, "categoria": "billetera", "latenciaMs": 41}$e$),
  ($e${"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "puntaje": 0.8412, "nivel": "medio", "accion": "pidio_pin", "modo": "activo", "esCritica": true, "categoria": "banca", "actividad": "en_vehiculo", "latenciaMs": 38, "latitud": -12.09, "longitud": -77.05}$e$),
  ($e${"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "puntaje": null, "nivel": "alto", "accion": "oculto", "modo": "activo", "esCritica": true, "categoria": "banca", "actividad": "en_vehiculo", "latenciaMs": 38, "latitud": -12.09, "longitud": -77.05}$e$),
  ($e${"eventoRiesgoId": "9e5f0000-0000-4000-8000-000000000001", "modeloVersion": "v3", "puntaje": 0.8412, "nivel": "medio", "accion": "permitio", "modo": "sombra", "esCritica": true, "categoria": "banca", "actividad": "en_vehiculo", "latenciaMs": 38, "latitud": -12.09, "longitud": -77.05}$e$),
  ($e${"sesionId": "7f3a1c20-0000-4000-8000-000000000001"}$e$),
  ($e${"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "duracionS": 184, "appsAbiertas": 5, "appsCriticasAbiertas": 2}$e$),
  ($e${"simulacroId": "5c1d0000-0000-4000-8000-000000000001", "escenario": "A"}$e$),
  ($e${"simulacroId": "5c1d0000-0000-4000-8000-000000000002", "escenario": "B"}$e$),
  ($e${"simulacroId": "5c1d0000-0000-4000-8000-000000000001"}$e$),
  ($e${"latitud": -12.0464, "longitud": -77.0428, "precisionM": 12.5, "fuente": "fused"}$e$),
  ($e${"latitud": -12.1, "longitud": -77.03, "precisionM": 180.0, "fuente": "red"}$e$),
  ($e${"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "paquete": "com.bcp.innovacxion.yapeapp", "categoria": "billetera", "esCritica": true, "abiertaEn": "2026-10-20T08:15:04-05:00", "duracionS": 73, "posicionEnSesion": 2, "segundosDesdeDesbloqueo": 4, "categoriaAnterior": "mensajeria", "latitud": -12.0464, "longitud": -77.0428, "actividad": "quieto"}$e$),
  ($e${"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "paqueteHash": "9f2c4b1ea7d8365c0b4e19af63d2718c5a0e8b47f1c92d6380a5be74d291c3fa", "categoria": "otro", "esCritica": false, "abiertaEn": "2026-10-20T08:16:20-05:00", "duracionS": 12, "posicionEnSesion": 3, "segundosDesdeDesbloqueo": 80, "categoriaAnterior": "billetera"}$e$),
  ($e${"sesionId": "7f3a1c20-0000-4000-8000-000000000001", "paquete": "com.whatsapp", "categoria": "mensajeria", "esCritica": false, "abiertaEn": "2026-10-20T08:15:00-05:00", "duracionS": 31, "posicionEnSesion": 1, "segundosDesdeDesbloqueo": 0, "categoriaAnterior": null}$e$)
) as v(d);

select test_igual(
  (select count(*) from eventos_entrada
   where participante_id = '11111111-1111-1111-1111-111111111111'
     and sobre ->> 'source' = '/contextapp/mobile')::text,
  '24',
  'los 18 ejemplos válidos de la app de contracts/ entran');

-- Lo que produce el servidor no pasa por aquí -------------------------------
insert into eventos_entrada (id, participante_id, tipo, sobre)
values (gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
        'pe.uni.contextapp.consentimiento.cambiado.v1',
        '{"source": "/contextapp/supabase", "data": {"metricas": {"auc": 0.9}, "n": 1e5000}}');

-- Un data que no es objeto ya lo rechaza fn_publicar_evento; el trigger lo deja
-- pasar sin error (sin data lo cargan otras pruebas, como 14_limite_eventos).
insert into eventos_entrada (id, participante_id, tipo, sobre)
values (gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
        'pe.uni.contextapp.uso.registrado.v1', '{"source": "/contextapp/mobile"}'),
       (gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
        'pe.uni.contextapp.uso.registrado.v1', '{"source": "/contextapp/mobile", "data": "texto"}'),
       (gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
        'pe.uni.contextapp.uso.registrado.v1', '{"source": "/contextapp/mobile", "data": [1e5000]}');

-- Va antes que el límite de 0014: lo inválido no se cuenta como exceso -------
insert into eventos_entrada (id, participante_id, tipo, sobre)
select gen_random_uuid(), '11111111-1111-1111-1111-111111111111',
       'pe.uni.contextapp.uso.registrado.v1', '{"source": "/contextapp/mobile"}'
from generate_series(1, 5000 - (
  select count(*) from eventos_entrada
  where participante_id = '11111111-1111-1111-1111-111111111111'
    and sobre ->> 'source' = '/contextapp/mobile'));

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"duracionS": 1e5000}'))$$,
  'sobre_invalido',
  'con el participante en el tope, un dato inválido da sobre_invalido y no limite_excedido');
select test_falla(
  $$select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"duracionS": 1}'))$$,
  'limite_excedido',
  'y uno válido sigue topando con el límite');

-- El trigger ------------------------------------------------------------------
-- (Que la app no pueda ejecutar su función lo comprueba 05_seguridad.sql.)
reset role;
select test_cierto(
  (select tgenabled = 'O' and (tgtype & 2) = 2 and (tgtype & 4) = 4
   from pg_trigger where tgname = 'acotar_data'
     and tgrelid = 'public.eventos_entrada'::regclass),
  'es BEFORE INSERT, por fila, y está activo');

select test_ok('data plano y números que caben');
rollback;
