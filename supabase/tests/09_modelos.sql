-- Registro de modelos (0008). Un modelo por participante (PLAN §9.8).
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- La 0022 exige el sha256 del ONNX. Aquí no es lo que se prueba (lo prueba
-- 22_puntaje_y_modelos.sql): un valor por defecto solo dentro de esta transacción,
-- para que cada caso que debe fallar falle por su propia regla.
alter table modelos alter column sha256 set default repeat('a', 64);

-- Los publica backend/registro_modelos/ con service_role.
select test_como('service_role');
insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                     umbral_medio, umbral_alto, metricas, vigente)
values ('11111111-1111-1111-1111-111111111111', 'v1', '11111111-1111-1111-1111-111111111111/v1.onnx',
        'regresion_logistica', 'LT', 0.712000, 0.904500,
        '{"cruzados": {"auc_roc": 0.78, "far": 0.21, "frr": 0.05}}', true),
       ('11111111-1111-1111-1111-111111111111', 'v2', '11111111-1111-1111-1111-111111111111/v2.onnx',
        'autoencoder', 'LTM', 0.680000, 0.880000, '{}', false),
       ('22222222-2222-2222-2222-222222222222', 'v1', '22222222-2222-2222-2222-222222222222/v1.onnx',
        'random_forest', 'T', 0.650000, 0.850000, '{}', true);

select test_falla(
  $$insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                         umbral_medio, umbral_alto, vigente)
    values ('11111111-1111-1111-1111-111111111111', 'v3', '11111111-1111-1111-1111-111111111111/v3.onnx',
            'mlp', 'LTM', 0.7, 0.9, true)$$,
  null,
  'un solo modelo vigente por participante: con dos, el launcher no sabría cuál bajar');

select test_falla(
  $$insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                         umbral_medio, umbral_alto)
    values ('11111111-1111-1111-1111-111111111111', 'v1', '11111111-1111-1111-1111-111111111111/otra.onnx',
            'mlp', 'LTM', 0.7, 0.9)$$,
  null,
  'la versión no se repite dentro del mismo participante');

select test_falla(
  $$insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                         umbral_medio, umbral_alto)
    values ('11111111-1111-1111-1111-111111111111', 'v9', '11111111-1111-1111-1111-111111111111/v9.onnx',
            'mlp', 'LTM', 0.9, 0.7)$$,
  null,
  'el umbral alto no puede estar por debajo del medio');

select test_falla(
  $$insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                         umbral_medio, umbral_alto)
    values ('11111111-1111-1111-1111-111111111111', 'v9', '11111111-1111-1111-1111-111111111111/v9.onnx',
            'gradient_boosting', 'LTM', 0.7, 0.9)$$,
  null,
  'las familias son las seis del PLAN §9.3; el gradient boosting era de la v1');

select test_falla(
  $$insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                         umbral_medio, umbral_alto)
    values ('11111111-1111-1111-1111-111111111111', 'v9', '11111111-1111-1111-1111-111111111111/v9.onnx',
            'mlp', 'LM', 0.7, 0.9)$$,
  null,
  'los grupos de variables son T, LT y LTM (la ablación de H1)');

-- Recalibrar es un UPDATE, no un modelo nuevo --------------------------------
update modelos set umbral_medio = 0.730000, umbral_alto = 0.915000
where participante_id = '11111111-1111-1111-1111-111111111111' and vigente;
select test_igual(
  (select umbral_medio::text from modelos
   where participante_id = '11111111-1111-1111-1111-111111111111' and vigente),
  '0.73',
  'la recalibración semanal cambia los umbrales sin reentrenar');

-- EL NÚCLEO DE ESTA SUITE ----------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_igual((select count(*) from modelos)::text, '2',
  'el participante lee solo sus modelos, no los de los demás');
select test_cierto(
  (select bool_and(participante_id = '11111111-1111-1111-1111-111111111111') from modelos),
  'y ninguna fila es de otro: las métricas de otro son información del estudio');

select test_igual(
  (select ruta_onnx from modelos where vigente),
  '11111111-1111-1111-1111-111111111111/v1.onnx',
  'el launcher sabe qué ONNX bajar de Storage');

select test_falla($$update modelos set umbral_medio = 0$$, null,
  'el celular no se baja sus propios umbrales');
select test_falla(
  $$insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                         umbral_medio, umbral_alto)
    values ('11111111-1111-1111-1111-111111111111', 'propio', '11111111-1111-1111-1111-111111111111/propio.onnx', 'mlp', 'T', 0.1, 0.2)$$,
  null,
  'el celular no publica modelos');
select test_falla($$delete from modelos$$, null, 'ni los borra');

select test_como('anon');
select test_falla($$select * from modelos$$, null, 'anon no lee modelos');

select test_ok('registro de modelos');
rollback;
