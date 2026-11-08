-- 0022: puntaje sin tope (#96), modo de la prueba de campo (#66) y entrega de
-- modelos con sha256 y carpeta propia (decisión H).
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Inserta como el servicio y devuelve 'aceptado' o el código del error.
create function riesgo_con(puntaje double precision, modo text, accion text)
returns text language plpgsql as $fn$
begin
  insert into public.eventos_riesgo (participante_id, evento_id, ocurrido_en, modelo_version,
                                     puntaje, nivel, accion, modo)
  values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), 'v1',
          puntaje, 'alto', accion, modo);
  return 'aceptado';
exception when others then
  return sqlstate;
end;
$fn$;

create function modelo_con(version text, ruta text, sha text,
                           medio double precision, alto double precision)
returns text language plpgsql as $fn$
begin
  insert into public.modelos (participante_id, version, ruta_onnx, sha256, familia,
                              grupo_variables, umbral_medio, umbral_alto)
  values ('11111111-1111-1111-1111-111111111111', version, ruta, sha, 'knn', 'LTM', medio, alto);
  return 'aceptado';
exception when others then
  return sqlstate;
end;
$fn$;

-- El puntaje, en la escala de cada modelo ------------------------------------
select test_igual(riesgo_con(4.87, 'activo', 'oculto'), 'aceptado',
  'una distancia kNN de 4,87: el contrato viejo la rechazaba por pasar de 1');
select test_igual(riesgo_con(1234.5, 'activo', 'oculto'), 'aceptado',
  'un error de autoencoder de 1234,5: numeric(8,6) no llegaba a 100');
select test_igual(riesgo_con(null, 'activo', 'oculto'), 'aceptado',
  'nulo cuando el modelo no dio un número finito: JSON no admite NaN');
select test_igual(riesgo_con(-0.1, 'activo', 'permitio'), '23514',
  'nunca negativo: mayor = más anómalo, desde 0');
select test_igual(
  (select puntaje::text from eventos_riesgo where puntaje > 1000), '1234.5',
  'se guarda sin redondear a 6 decimales ni recortar');

-- El modo de la prueba de campo -----------------------------------------------
select test_igual(riesgo_con(0.3, 'sombra', 'permitio'), 'aceptado',
  'en sombra registra lo que habría hecho y deja pasar');
select test_igual(riesgo_con(0.3, 'pausado', 'permitio'), 'aceptado',
  'pausado también deja pasar');
select test_igual(riesgo_con(0.3, 'sombra', 'pidio_pin'), '23514',
  'en sombra no puede haber pedido el PIN');
select test_igual(riesgo_con(0.3, 'pausado', 'oculto'), '23514',
  'ni ocultado nada estando en pausa');
select test_igual(riesgo_con(0.3, 'otro', 'permitio'), '23514',
  'solo activo, sombra o pausado');
insert into eventos_riesgo (participante_id, evento_id, ocurrido_en, modelo_version, puntaje, nivel, accion)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), 'v1', 0.2, 'bajo', 'permitio');
select test_igual(
  (select modo from eventos_riesgo where puntaje = 0.2), 'activo',
  'sin modo, es activo: así se leen las filas de antes del cambio');

-- Modelos: umbrales, sha256 y carpeta propia ----------------------------------
select test_igual(
  modelo_con('v1', '11111111-1111-1111-1111-111111111111/v1.onnx', repeat('ab', 32), 2.7, 5.6),
  'aceptado', 'umbrales de kNN en su propia escala, por encima de 1');
select test_igual(
  modelo_con('v2', '11111111-1111-1111-1111-111111111111/v2.onnx', repeat('ab', 32), -1, 5.6),
  '23514', 'el umbral medio no es negativo');
select test_igual(
  modelo_con('v3', '11111111-1111-1111-1111-111111111111/v3.onnx', null, 2.7, 5.6),
  '23502', 'sin sha256 no se publica: el celular no podría comprobar el archivo');
select test_igual(
  modelo_con('v4', '11111111-1111-1111-1111-111111111111/v4.onnx', upper(repeat('ab', 32)), 2.7, 5.6),
  '23514', 'el sha256 va en hexadecimal en minúsculas');
select test_igual(
  modelo_con('v5', '11111111-1111-1111-1111-111111111111/v5.onnx', repeat('ab', 31), 2.7, 5.6),
  '23514', 'y con sus 64 caracteres');
select test_igual(
  modelo_con('v6', '22222222-2222-2222-2222-222222222222/v6.onnx', repeat('ab', 32), 2.7, 5.6),
  '23514', 'la ruta no puede apuntar a la carpeta de otro participante');
select test_igual(
  modelo_con('v7', '11111111-1111-1111-1111-111111111111/../2222/v7.onnx', repeat('ab', 32), 2.7, 5.6),
  '23514', 'ni salir de su carpeta con ..');
select test_igual(
  modelo_con('v8', '11111111-1111-1111-1111-111111111111/v8.onnx.exe', repeat('ab', 32), 2.7, 5.6),
  '23514', 'y es un .onnx');
select test_igual(
  modelo_con('v9', 'modelos/P01/v9.onnx', repeat('ab', 32), 2.7, 5.6),
  '23514', 'la convención vieja con el código y el nombre del bucket ya no vale');

-- El bucket y su política -------------------------------------------------------
-- Sin storage (la imagen de las pruebas) la función no hace nada.
select public.fn_crear_bucket_modelos();
select test_cierto(to_regclass('storage.buckets') is null,
  'en la imagen pelada no hay storage, y la migración no falló');

-- Un storage mínimo, con las mismas columnas y la misma foldername que usa la
-- política en Supabase. Va en otro esquema: en la imagen, storage es de
-- supabase_admin y postgres no puede crear nada ahí.
create schema storage_prueba;
create table storage_prueba.buckets (id text primary key, name text not null, public boolean,
                                     file_size_limit bigint);
create table storage_prueba.objects (id uuid primary key default gen_random_uuid(),
                                     bucket_id text, name text);
alter table storage_prueba.objects enable row level security;
create function storage_prueba.foldername(name text) returns text[] language plpgsql immutable as $fn$
declare _parts text[];
begin
  select string_to_array(name, '/') into _parts;
  return _parts[1:array_length(_parts, 1) - 1];
end;
$fn$;
grant usage on schema storage_prueba to authenticated;
grant select on storage_prueba.objects to authenticated;
grant execute on function storage_prueba.foldername(text) to authenticated;

select public.fn_crear_bucket_modelos('storage_prueba');
select public.fn_crear_bucket_modelos('storage_prueba');
select test_igual(
  (select public::text || ' ' || file_size_limit from storage_prueba.buckets where id = 'modelos'),
  'false 5242880', 'el bucket es privado y con el tope de 5 MB, y crearlo dos veces no falla');

insert into storage_prueba.objects (bucket_id, name) values
  ('modelos', '11111111-1111-1111-1111-111111111111/v1.onnx'),
  ('modelos', '22222222-2222-2222-2222-222222222222/v1.onnx'),
  ('apk', '11111111-1111-1111-1111-111111111111/v1.onnx');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_igual(
  (select string_agg(bucket_id || ':' || name, ',') from storage_prueba.objects),
  'modelos:11111111-1111-1111-1111-111111111111/v1.onnx',
  'cada participante ve solo el modelo de su carpeta, y la política no abre otros buckets');
select test_como('anon');
select test_falla($$select * from storage_prueba.objects$$, null, 'anon no lee ningún modelo');
reset role;

select test_ok('puntaje y modelos');
rollback;
