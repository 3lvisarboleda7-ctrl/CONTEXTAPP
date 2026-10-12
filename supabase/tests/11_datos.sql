-- Datos normalizados: sesiones, usos y movimiento (0011).
--
-- Las dos reglas que esta suite protege son las mismas que las de
-- ubicaciones: solo escribe el servicio de ingesta, y el participante NO lee
-- nada de aquí, ni lo suyo.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

select test_como('service_role');

insert into catalogo_apps (paquete, nombre, categoria, es_critica)
values ('com.bcp.innovacxion.yapeapp', 'Yape', 'billetera', true)
on conflict (paquete) do update
set nombre = excluded.nombre,
    categoria = excluded.categoria,
    es_critica = excluded.es_critica;

insert into sesiones (participante_id, sesion_id, iniciada_en, terminada_en,
                      duracion_s, apps_abiertas, apps_criticas_abiertas)
values ('11111111-1111-1111-1111-111111111111',
        '7f3a1c20-0000-4000-8000-000000000001',
        '2026-10-20T08:15:00-05:00', '2026-10-20T08:18:04-05:00', 184, 5, 2);

-- Una sesión abierta: el evento de cierre no llegó. No es un error.
insert into sesiones (participante_id, sesion_id, iniciada_en)
values ('11111111-1111-1111-1111-111111111111',
        '7f3a1c20-0000-4000-8000-000000000002',
        '2026-10-20T09:00:00-05:00');
select test_igual((select count(*) from sesiones where terminada_en is null)::text, '1',
  'una sesión sin cerrar se guarda igual: el celular se apagó o el evento se perdió');

-- El mismo sesion_id de otro participante no choca: la PK es compuesta.
insert into sesiones (participante_id, sesion_id, iniciada_en)
values ('22222222-2222-2222-2222-222222222222',
        '7f3a1c20-0000-4000-8000-000000000001',
        '2026-10-20T08:15:00-05:00');
select test_igual((select count(*) from sesiones)::text, '3',
  'dos participantes pueden usar el mismo sesion_id sin pisarse');

select test_falla(
  $$insert into sesiones (participante_id, sesion_id, iniciada_en, terminada_en)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
            '2026-10-20T10:00:00-05:00', '2026-10-20T09:00:00-05:00')$$, null,
  'una sesión no puede terminar antes de empezar');

-- Usos: la regla del paquete ---------------------------------------------------
insert into usos (participante_id, evento_id, sesion_id, paquete, categoria,
                  es_critica, abierta_en, duracion_s, posicion_en_sesion,
                  segundos_desde_desbloqueo, latitud, longitud, actividad)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '7f3a1c20-0000-4000-8000-000000000001', 'com.bcp.innovacxion.yapeapp',
        'billetera', true, '2026-10-20T08:15:04-05:00', 73, 2, 4,
        -12.0464, -77.0428, 'quieto');

insert into usos (participante_id, evento_id, sesion_id, paquete_hash, categoria,
                  es_critica, abierta_en, duracion_s, posicion_en_sesion,
                  segundos_desde_desbloqueo)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '7f3a1c20-0000-4000-8000-000000000001',
        '9f2c4b1ea7d8365c0b4e19af63d2718c5a0e8b47f1c92d6380a5be74d291c3fa',
        'otro', false, '2026-10-20T08:16:20-05:00', 12, 3, 80);
select test_igual((select count(*) from usos)::text, '2',
  'una app del catálogo va con paquete; una de fuera, con hash');

select test_falla(
  $$insert into usos (participante_id, evento_id, sesion_id, paquete, paquete_hash,
                      categoria, es_critica, abierta_en, duracion_s,
                      posicion_en_sesion, segundos_desde_desbloqueo)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
            '7f3a1c20-0000-4000-8000-000000000001', 'com.whatsapp',
            '9f2c4b1ea7d8365c0b4e19af63d2718c5a0e8b47f1c92d6380a5be74d291c3fa',
            'mensajeria', false, now(), 1, 1, 0)$$, null,
  'el paquete y el hash no pueden venir los dos: revelaría el nombre que el hash oculta');

select test_falla(
  $$insert into usos (participante_id, evento_id, sesion_id, categoria, es_critica,
                      abierta_en, duracion_s, posicion_en_sesion,
                      segundos_desde_desbloqueo)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
            '7f3a1c20-0000-4000-8000-000000000001', 'mensajeria', false,
            now(), 1, 1, 0)$$, null,
  'tiene que venir uno de los dos');

select test_falla(
  $$insert into usos (participante_id, evento_id, sesion_id, paquete, categoria,
                      es_critica, abierta_en, duracion_s, posicion_en_sesion,
                      segundos_desde_desbloqueo, latitud)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
            '7f3a1c20-0000-4000-8000-000000000001', 'com.whatsapp', 'mensajeria',
            false, now(), 1, 1, 0, -12.0464)$$, null,
  'la latitud sin la longitud no sirve de nada: van juntas o no van');

select test_falla(
  $$insert into usos (participante_id, evento_id, sesion_id, paquete, categoria,
                      es_critica, abierta_en, duracion_s, posicion_en_sesion,
                      segundos_desde_desbloqueo)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
            '7f3a1c20-0000-4000-8000-000000000001', 'com.whatsapp', 'mensajeria',
            false, now(), 1, 0, 0)$$, null,
  'la posición en la sesión empieza en 1');

-- Idempotencia del consumidor --------------------------------------------------
select test_falla(
  $$insert into usos (participante_id, evento_id, sesion_id, paquete, categoria,
                      es_critica, abierta_en, duracion_s, posicion_en_sesion,
                      segundos_desde_desbloqueo)
    select participante_id, evento_id, sesion_id, 'com.whatsapp', categoria,
           es_critica, abierta_en, duracion_s, posicion_en_sesion,
           segundos_desde_desbloqueo
    from usos limit 1$$, null,
  'reprocesar el mismo evento no duplica la fila: evento_id es UNIQUE');

-- Movimiento -------------------------------------------------------------------
insert into movimiento (participante_id, evento_id, cambiado_en, actividad,
                        transicion, velocidad_ms)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '2026-10-20T08:20:00-05:00', 'en_vehiculo', 'entro', 8.30);
select test_falla(
  $$insert into movimiento (participante_id, evento_id, cambiado_en, actividad, transicion)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(),
            'ON_BICYCLE', 'entro')$$, null,
  'los valores son los del modelo, no los de Android');

-- La vista del dataset ---------------------------------------------------------
insert into usos (participante_id, evento_id, sesion_id, paquete, categoria,
                  es_critica, abierta_en, duracion_s, posicion_en_sesion,
                  segundos_desde_desbloqueo, origen)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '7f3a1c20-0000-4000-8000-000000000001', 'com.whatsapp', 'mensajeria',
        false, now(), 1, 1, 0, 'prueba'),
       ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '7f3a1c20-0000-4000-8000-000000000001', 'com.whatsapp', 'mensajeria',
        false, now(), 1, 1, 0, 'simulacro');

select test_igual(
  (select count(*) from v_usos_dataset where origen = 'prueba')::text, '0',
  'la vista excluye origen=prueba: son los eventos del equipo al desarrollar');
select test_igual(
  (select count(*) from v_usos_dataset where origen = 'simulacro')::text, '1',
  'pero MANTIENE origen=simulacro: son los conjuntos de prueba A y B');
select test_cierto(
  not exists (
    select 1 from information_schema.columns
    where table_name = 'v_usos_dataset' and column_name in ('paquete', 'paquete_hash')),
  'la vista no expone la identidad de la app: no es variable del modelo (PLAN §9.2)');
select test_cierto(
  (select sesion_duracion_s from v_usos_dataset where posicion_en_sesion = 2) = 184,
  'la vista trae los agregados de la sesión ya unidos');

-- EL NÚCLEO DE ESTA SUITE ------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla($$select * from sesiones$$, null,
  'el participante NO lee sus sesiones');
select test_falla($$select * from usos$$, null,
  'el participante NO lee sus usos de app');
select test_falla($$select * from movimiento$$, null,
  'el participante NO lee su movimiento');
select test_falla($$select * from v_usos_dataset$$, null,
  'ni por la vista: security_invoker no otorga nada que el rol no tenga');
select test_falla(
  $$insert into usos (participante_id, evento_id, sesion_id, paquete, categoria,
                      es_critica, abierta_en, duracion_s, posicion_en_sesion,
                      segundos_desde_desbloqueo)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
            gen_random_uuid(), 'com.whatsapp', 'mensajeria', false, now(), 1, 1, 0)$$,
  null,
  'el celular no escribe aquí: la vía es fn_publicar_evento');

select test_como('anon');
select test_falla($$select * from sesiones$$, null, 'anon no lee sesiones');
select test_falla($$select * from usos$$, null, 'anon no lee usos');
select test_falla($$select * from movimiento$$, null, 'anon no lee movimiento');

select test_ok('datos normalizados');
rollback;
