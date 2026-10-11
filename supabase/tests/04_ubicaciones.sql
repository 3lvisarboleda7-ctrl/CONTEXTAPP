-- Ubicaciones (0004). El activo más sensible del proyecto (ADR 0004).
--
-- Las dos reglas que esta suite protege:
--   1. Nadie con la clave pública lee esta tabla, ni sus propias filas.
--   2. Se guardan 4 decimales, no más. No es una convención: el tipo lo impone.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Escribe el servicio de ingesta, desde los eventos del outbox.
select test_como('service_role');
insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud, precision_m, fuente)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '2026-10-20T08:15:00-05:00', -12.0464, -77.0428, 12.5, 'fused');

-- Precisión: 4 decimales y ni uno más -----------------------------------------
insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '2026-10-20T08:30:00-05:00', -12.04641234, -77.04289876);

select test_igual(
  (select latitud::text from ubicaciones where capturado_en = '2026-10-20T08:30:00-05:00'),
  '-12.0464',
  'guardar 8 decimales deja 4: el tipo numeric(6,4) lo impone, no una convención');

select test_falla(
  $$insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), -91, 0)$$,
  null,
  'la latitud está entre -90 y 90');
select test_falla(
  $$insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), 0, 181)$$,
  null,
  'la longitud está entre -180 y 180');

-- Idempotencia del consumidor de ingesta --------------------------------------
select test_falla(
  $$insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
    select participante_id, evento_id, capturado_en, latitud, longitud
    from ubicaciones limit 1$$,
  null,
  'reprocesar el mismo evento no duplica la fila: evento_id es UNIQUE');

-- Los de simulacro entran igual: son los conjuntos de prueba A y B.
insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud, origen)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '2026-11-10T20:00:00-05:00', -12.1000, -77.0300, 'simulacro');
select test_igual((select count(*) from ubicaciones where origen = 'simulacro')::text, '1',
  'una ubicación de simulacro se guarda: no se filtra, es la evaluación');
select test_falla(
  $$insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud, origen)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), 0, 0, 'simulado')$$,
  null,
  'el vocabulario de origen es real | simulacro | prueba');

-- EL NÚCLEO DE ESTA SUITE -----------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla($$select * from ubicaciones$$, null,
  'el participante NO lee sus propias ubicaciones: el celular ya las tiene');
select test_falla(
  $$insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), -12, -77)$$,
  null,
  'el celular no escribe aquí: la vía es fn_publicar_evento');

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_falla($$select * from ubicaciones$$, null,
  'y mucho menos las de otro');

select test_como('anon');
select test_falla($$select * from ubicaciones$$, null, 'anon no lee ubicaciones');

-- Minimización del 22/12 ------------------------------------------------------
reset role;
-- De las 3 filas, solo 2 tienen un 4.o decimal distinto de cero: la de
-- -12.1000/-77.0300 ya cabe en 3 decimales y el UPDATE no la toca.
select test_igual(fn_reducir_precision_ubicaciones()::text, '2',
  'la minimización del 22/12 toca solo las filas con más de 3 decimales');
select test_cierto(
  (select bool_and(latitud = round(latitud, 3) and longitud = round(longitud, 3)) from ubicaciones),
  'después quedan 3 decimales (~110 m)');
select test_igual(fn_reducir_precision_ubicaciones()::text, '0',
  'correrla de nuevo no cambia nada');

select test_ok('ubicaciones');
rollback;
