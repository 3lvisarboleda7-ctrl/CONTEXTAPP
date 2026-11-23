-- 0025: la ruta y el sha256 del perfil del dueño en modelos (#172).
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Inserta como el servicio y devuelve 'aceptado' o el código del error.
create function modelo_con_perfil(version text, ruta text, sha text)
returns text language plpgsql as $fn$
begin
  insert into public.modelos (participante_id, version, ruta_onnx, sha256, familia,
                              grupo_variables, umbral_medio, umbral_alto,
                              ruta_perfil, sha256_perfil)
  values ('11111111-1111-1111-1111-111111111111', version,
          '11111111-1111-1111-1111-111111111111/' || version || '.onnx', repeat('ab', 32),
          'knn', 'LTM', 2.7, 5.6, ruta, sha);
  return 'aceptado';
exception when others then
  return sqlstate;
end;
$fn$;

-- Juntos o ninguno ------------------------------------------------------------
select test_igual(
  modelo_con_perfil('v1', '11111111-1111-1111-1111-111111111111/v1.perfil.json', repeat('cd', 32)),
  'aceptado', 'el perfil junto al ONNX, con su sha256');
select test_igual(modelo_con_perfil('v2', null, null), 'aceptado',
  'sin perfil también: un modelo T no usa la ubicación (LT y LTM los exigen los contratos)');
select test_igual(
  modelo_con_perfil('v3', '11111111-1111-1111-1111-111111111111/v3.perfil.json', null),
  '23514', 'la ruta sin su sha256: el celular no podría comprobar el archivo');
select test_igual(modelo_con_perfil('v4', null, repeat('cd', 32)), '23514',
  'el sha256 sin la ruta no dice qué archivo bajar');

-- El sha256 y la carpeta, como los del ONNX ----------------------------------
select test_igual(
  modelo_con_perfil('v5', '11111111-1111-1111-1111-111111111111/v5.perfil.json', upper(repeat('cd', 32))),
  '23514', 'el sha256 va en hexadecimal en minúsculas');
select test_igual(
  modelo_con_perfil('v6', '11111111-1111-1111-1111-111111111111/v6.perfil.json', repeat('cd', 31)),
  '23514', 'y con sus 64 caracteres');
select test_igual(
  modelo_con_perfil('v7', '22222222-2222-2222-2222-222222222222/v7.perfil.json', repeat('cd', 32)),
  '23514', 'el perfil no puede apuntar a la carpeta de otro participante');
select test_igual(
  modelo_con_perfil('v8', '11111111-1111-1111-1111-111111111111/../2222/v8.perfil.json', repeat('cd', 32)),
  '23514', 'ni salir de su carpeta con ..');
select test_igual(
  modelo_con_perfil('v9', '11111111-1111-1111-1111-111111111111/v9.json', repeat('cd', 32)),
  '23514', 'y termina en .perfil.json');
select test_igual(
  modelo_con_perfil('v10', '11111111-1111-1111-1111-111111111111/..perfil.json', repeat('cd', 32)),
  '23514', 'un nombre con .. tampoco, aunque no tenga otra barra');

-- El participante lee su ruta y su sha256 --------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_igual(
  (select ruta_perfil || ' ' || sha256_perfil from modelos where version = 'v1'),
  '11111111-1111-1111-1111-111111111111/v1.perfil.json ' || repeat('cd', 32),
  'el launcher lee la ruta y el sha256 de su propio perfil');
reset role;
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_igual((select count(*) from modelos where ruta_perfil is not null)::text, '0',
  'otro participante no ve ese perfil');
reset role;

select test_ok('perfil del dueño en modelos');
rollback;
