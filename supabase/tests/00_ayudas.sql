-- ============================================================================
-- Ayudas para las pruebas SQL.
--
-- No hay framework: cada prueba es una sentencia que, si no se cumple, lanza
-- una excepcion. psql corre con -v ON_ERROR_STOP=1, asi que la primera
-- excepcion termina el proceso con codigo distinto de cero y CI se pone en
-- rojo. Es todo lo que hace falta para probar SQL.
--
-- Se aplica una sola vez, antes de los archivos de prueba.
-- ============================================================================

create or replace function test_igual(actual text, esperado text, que text)
returns void
language plpgsql
as $fn$
begin
  if actual is distinct from esperado then
    raise exception 'FALLO - %: se esperaba "%", se obtuvo "%"', que, esperado, actual;
  end if;
end;
$fn$;

create or replace function test_cierto(condicion boolean, que text)
returns void
language plpgsql
as $fn$
begin
  if condicion is not true then
    raise exception 'FALLO - %', que;
  end if;
end;
$fn$;

-- Ejecuta [sentencia] esperando que falle. Si [pista_esperada] no es nula,
-- ademas comprueba que el error traiga exactamente esa pista (el `hint` que
-- ponen las funciones de 0002 para poder distinguir "se agoto el stock" de un
-- fallo cualquiera sin depender del texto del mensaje).
--
-- El bloque interno crea un savepoint implicito: capturar la excepcion
-- deshace lo que la sentencia hubiera tocado, y la transaccion de la prueba
-- sigue viva.
create or replace function test_falla(
  sentencia text,
  pista_esperada text,
  que text
)
returns void
language plpgsql
as $fn$
declare
  v_pista text;
begin
  begin
    execute sentencia;
  exception when others then
    get stacked diagnostics v_pista = pg_exception_hint;
    if pista_esperada is not null and coalesce(v_pista, '') <> pista_esperada then
      raise exception 'FALLO - %: fallo, pero con pista "%" en vez de "%"',
        que, coalesce(v_pista, '(ninguna)'), pista_esperada;
    end if;
    return;
  end;
  raise exception 'FALLO - %: se esperaba un error y la sentencia paso', que;
end;
$fn$;

-- Deja constancia en la salida de psql de que un bloque de pruebas termino.
create or replace function test_ok(que text)
returns void
language plpgsql
as $fn$
begin
  raise notice 'OK - %', que;
end;
$fn$;

-- ContextApp: simula una sesión de Supabase, con el rol y el usuario que
-- PostgREST deriva del JWT. Usar dentro de la transacción de la prueba:
--
--     select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
--     select test_como('anon');
--
-- Fija las dos formas del claim: el auth.uid() de la imagen de pruebas solo lee
-- request.jwt.claim.sub, y el de Supabase en la nube también lee
-- request.jwt.claims. Primero vuelve al rol de la sesión, para poder pasar de
-- un rol a otro dentro de la misma prueba.
create or replace function test_como(rol text, uid uuid default null)
returns void
language plpgsql
as $fn$
begin
  perform set_config('role', 'none', true);
  perform set_config('request.jwt.claim.sub', coalesce(uid::text, ''), true);
  perform set_config('request.jwt.claims',
    json_build_object('sub', uid, 'role', rol)::text, true);
  perform set_config('role', rol, true);
end;
$fn$;

-- ContextApp: da de alta un usuario en Auth, como si se hubiera registrado.
-- El trigger de 0001 le crea el perfil. Llamar antes de test_como().
create or replace function test_usuario(uid uuid)
returns void
language sql
as $fn$
  insert into auth.users (id, aud, role) values (uid, 'authenticated', 'authenticated');
$fn$;

-- ContextApp: deja al participante en su día [dia] de recolección (día 1 = hoy,
-- en hora de Lima). Los simulacros solo se abren en los días 24 a 30 (0021), así
-- que toda prueba que abre uno con sesión de participante empieza con
--     select test_dia_de_recoleccion('1111…', 24);
-- Llamar antes de test_como(), o después de reset role.
create or replace function test_dia_de_recoleccion(uid uuid, dia int)
returns void
language sql
as $fn$
  update public.participantes
  set inicio_recoleccion = now() - make_interval(days => dia - 1)
  where id = uid;
$fn$;

-- ContextApp: un sobre válido, como lo arma la app antes de llamar a
-- fn_publicar_evento. [tipo] va sin el prefijo pe.uni.contextapp., p. ej.
-- 'uso.registrado.v1'. Para probar un sobre roto, modificar el resultado con
-- || (cambiar o agregar un campo) o con - (quitarlo).
create or replace function test_sobre(
  tipo text,
  data jsonb default '{}',
  id uuid default gen_random_uuid()
)
returns jsonb
language sql
as $fn$
  select jsonb_build_object(
    'specversion', '1.0',
    'id', id,
    'source', '/contextapp/mobile',
    'type', 'pe.uni.contextapp.' || tipo,
    'time', '2026-10-05T08:00:00-05:00',
    'datacontenttype', 'application/json',
    'dataschema', 'contracts/eventos/' || tipo || '.json',
    'correlationid', gen_random_uuid(),
    'origen', 'real',
    'data', data
  );
$fn$;

-- Las fechas de verdad, antes de que las cambien las pruebas: 24_corte_02_12.sql
-- comprueba que son las que dejó la migración.
do $do$
begin
  execute format(
    'create function test_fechas_originales(out tope date, out apertura date) '
    'language sql immutable as %L',
    format('select %L::date, %L::date',
           public.fn_tope_recoleccion(), public.fn_apertura_simulacros()));
end
$do$;

-- El tope real (02/12) haría fallar estas pruebas después de esa fecha, porque
-- usan eventos de origen real. 19_fin_recoleccion.sql y 24_corte_02_12.sql
-- prueban el tope de verdad.
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$ select date '2099-12-31' $$;

-- Lo mismo con la apertura de los simulacros para todos (24/11): con ella en el
-- pasado, 21_ventana_simulacros.sql no vería la regla de los días 24 a 30.
create or replace function public.fn_apertura_simulacros()
returns date language sql stable set search_path = '' as $$ select date '2099-12-31' $$;

-- preparar_base.sql quita el EXECUTE por defecto, igual que en la nube. Las
-- ayudas se pueden llamar con cualquier rol, también después de test_como().
grant execute on function
  test_igual(text, text, text),
  test_cierto(boolean, text),
  test_falla(text, text, text),
  test_ok(text),
  test_como(text, uuid),
  test_usuario(uuid),
  test_dia_de_recoleccion(uuid, int),
  test_sobre(text, jsonb, uuid),
  test_fechas_originales()
to public;
