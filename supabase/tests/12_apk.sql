-- Distribución de la APK por Storage (0012, issue #20).
--
-- La prueba que importa es la de "volver atrás": es la que convierte una APK
-- rota en un susto de treinta segundos en vez de una tarde.
--
-- Las URL van escritas enteras y no sacadas de una vista temporal a propósito:
-- `anon` no puede leer pg_temp, así que las últimas pruebas habrían pasado por
-- "permiso denegado" sobre la vista en vez de por lo que dicen probar.
begin;

select test_como('service_role');

select test_cierto(
  (select count(*) = 0 from apk_publicadas),
  'el historial empieza vacío');

-- Registrar y reintentar -----------------------------------------------------

select fn_registrar_apk('recoleccion', 'aaaa1111', 'arm64-v8a',
  'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/aaaa1111/ContextApp-recoleccion-arm64-v8a.apk',
  21000000, repeat('a', 64));

-- Un paso del CI que se reintenta no debe fallar.
select fn_registrar_apk('recoleccion', 'aaaa1111', 'arm64-v8a',
  'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/aaaa1111/ContextApp-recoleccion-arm64-v8a.apk',
  21000000, repeat('a', 64));
select test_igual(
  (select count(*)::text from apk_publicadas),
  '1',
  'registrar lo mismo dos veces no duplica');

-- Pero cambiarle el binario a un commit ya publicado sí falla: alguien ya pudo
-- haberlo instalado, y el sha256 dejaría de describir lo que tiene en la mano.
select test_falla(
  $$select fn_registrar_apk('recoleccion', 'aaaa1111', 'arm64-v8a',
      'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/aaaa1111/otra.apk',
      21000000, repeat('b', 64))$$,
  'apk_ya_registrada',
  'no se puede cambiar la APK de un commit ya registrado');

-- Lo que el issue #20 era ----------------------------------------------------

-- Una release de GitHub pasa el `^https://` de app_config. Aquí no pasa.
select test_falla(
  $$select fn_registrar_apk('recoleccion', 'bbbb2222', 'arm64-v8a',
      'https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/download/recoleccion-latest/ContextApp-recoleccion-arm64-v8a.apk',
      21000000, repeat('c', 64))$$,
  null,
  'una release de un repo privado no se puede registrar: es el 404 del #20');

-- Una URL firmada caduca, así que tampoco sirve para un aviso permanente.
select test_falla(
  $$select fn_registrar_apk('recoleccion', 'bbbb2222', 'arm64-v8a',
      'https://yjz.supabase.co/storage/v1/object/sign/apk/x.apk?token=ey',
      21000000, repeat('c', 64))$$,
  null,
  'una URL firmada caduca: tampoco vale');

select test_falla(
  $$select fn_registrar_apk('recoleccion', 'bbbb2222', 'x86_64',
      'https://yjz.supabase.co/storage/v1/object/public/apk/x.apk', 1, repeat('c', 64))$$,
  null,
  'solo se publican las dos arquitecturas que se compilan');

select test_falla(
  $$select fn_registrar_apk('recoleccion', 'bbbb2222', 'arm64-v8a',
      'https://yjz.supabase.co/storage/v1/object/public/apk/x.apk', 1, 'abc')$$,
  null,
  'el sha256 tiene que ser un sha256');

select test_falla(
  $$select fn_registrar_apk('recoleccion', 'bbbb2222', 'arm64-v8a',
      'https://yjz.supabase.co/storage/v1/object/public/apk/x.apk', 0, repeat('c', 64))$$,
  null,
  'una APK de cero bytes no se publica');

-- El puntero -----------------------------------------------------------------

select test_falla(
  $$select fn_apk_vigente('recoleccion', 'sha-que-nadie-subio')$$,
  'apk_no_registrada',
  'no se puede apuntar a un commit cuya APK no se subió');

-- Solo la de 32 bits registrada: el aviso ofrece arm64, así que no alcanza.
select fn_registrar_apk('main', 'cccc3333', 'armeabi-v7a',
  'https://yjz.supabase.co/storage/v1/object/public/apk/main/cccc3333/ContextApp-main-armeabi-v7a.apk',
  19000000, repeat('d', 64));
select test_falla(
  $$select fn_apk_vigente('main', 'cccc3333')$$,
  'apk_no_registrada',
  'con solo la APK de 32 bits no se publica la versión');

-- Publicar -------------------------------------------------------------------

select test_igual(
  fn_apk_vigente('recoleccion', 'aaaa1111'),
  'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/aaaa1111/ContextApp-recoleccion-arm64-v8a.apk',
  'publicar devuelve la URL que quedó vigente');
select test_igual(
  (select build_sha from app_config where rama = 'recoleccion'),
  'aaaa1111',
  'app_config queda apuntando al commit publicado');

-- Volver atrás ---------------------------------------------------------------

-- La versión del martes, que resulta estar rota.
select fn_registrar_apk('recoleccion', 'dddd4444', 'arm64-v8a',
  'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/dddd4444/ContextApp-recoleccion-arm64-v8a.apk',
  21500000, repeat('e', 64));
select fn_apk_vigente('recoleccion', 'dddd4444');
select test_igual(
  (select build_sha from app_config where rama = 'recoleccion'),
  'dddd4444',
  'la versión nueva se publica encima de la anterior');

-- Y el arreglo: una llamada, sin recompilar. La URL vieja sigue sirviendo
-- porque el binario anterior nunca se sobrescribió.
select test_igual(
  fn_apk_vigente('recoleccion', 'aaaa1111'),
  'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/aaaa1111/ContextApp-recoleccion-arm64-v8a.apk',
  'volver a la versión anterior es mover el puntero');
select test_igual(
  (select build_sha from app_config where rama = 'recoleccion'),
  'aaaa1111',
  'la app vuelve a ofrecer la versión que funcionaba');
select test_cierto(
  (select count(*) = 3 from apk_publicadas),
  'volver atrás no borra el historial');
select test_cierto(
  (select actualizado_en = now() from app_config where rama = 'recoleccion'),
  'el aviso se renueva al volver atrás, así que la app lo nota');

-- Retención ------------------------------------------------------------------

-- Con insert directo y no con fn_registrar_apk porque hace falta controlar
-- `publicado_en`: dentro de una transacción `now()` es constante, así que todo
-- lo registrado por la función queda con la misma hora y no se podría ordenar.
insert into apk_publicadas (rama, build_sha, abi, url, bytes, sha256, publicado_en) values
  ('recoleccion', 'old11111', 'arm64-v8a',
   'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/old11111/ContextApp-recoleccion-arm64-v8a.apk',
   20000000, repeat('1', 64), now() - interval '20 days'),
  ('recoleccion', 'old22222', 'arm64-v8a',
   'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/old22222/ContextApp-recoleccion-arm64-v8a.apk',
   20000000, repeat('2', 64), now() - interval '15 days');

select test_cierto(
  (select count(*) = 0 from fn_apk_a_retirar('recoleccion', 10)),
  'si caben todas, no se retira ninguna');

-- La vigente es la MÁS VIEJA de todas: es el caso de una rama que lleva
-- semanas sin tocarse, donde retirarla rompería el aviso de quien no se
-- actualizó todavía.
select fn_apk_vigente('recoleccion', 'old11111');
select test_igual(
  (select string_agg(build_sha, ',' order by build_sha) from fn_apk_a_retirar('recoleccion', 2)),
  'old22222',
  'se conservan las 2 más nuevas y la vigente aunque sea la más vieja');

select test_igual(
  (select objeto from fn_apk_a_retirar('recoleccion', 2)),
  'recoleccion/old22222/ContextApp-recoleccion-arm64-v8a.apk',
  'la ruta a borrar es la del objeto dentro del bucket, no la URL entera');

select test_falla(
  $$select fn_apk_retirar('recoleccion', 'old11111')$$,
  'apk_vigente',
  'la versión vigente no se puede retirar ni pidiéndolo a mano');

select test_igual(
  fn_apk_retirar('recoleccion', 'old22222')::text,
  '1',
  'retirar borra las filas de ese commit y dice cuántas');
select test_cierto(
  (select count(*) = 0 from apk_publicadas where build_sha = 'old22222'),
  'la versión retirada sale del historial');

-- Y la rama de al lado no se toca: cada una tiene su propia retención.
select test_cierto(
  (select count(*) = 1 from apk_publicadas where rama = 'main'),
  'retirar en una rama no toca las de otra');

-- Se deja a la app donde estaba antes de esta sección.
select fn_apk_vigente('recoleccion', 'aaaa1111');

-- Lo que la app ve -----------------------------------------------------------

reset role;
select test_como('anon');
select test_cierto(
  (select apk_url like 'https://%/storage/v1/object/public/apk/%'
     from app_config where rama = 'recoleccion'),
  'la app sin sesión lee una URL pública de Storage');
select test_falla(
  $$select count(*) from apk_publicadas$$,
  null,
  'el historial de versiones no es público');
select test_falla(
  $$select fn_apk_vigente('recoleccion', 'aaaa1111')$$,
  null,
  'la clave pública no puede cambiar la versión vigente');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$select count(*) from apk_publicadas$$,
  null,
  'tampoco con sesión de participante');
select test_falla(
  $$select fn_registrar_apk('recoleccion', 'eeee5555', 'arm64-v8a',
      'https://yjz.supabase.co/storage/v1/object/public/apk/x.apk', 1, repeat('f', 64))$$,
  null,
  'un participante no publica APK');

reset role;
select test_ok('distribución de la APK');
rollback;
