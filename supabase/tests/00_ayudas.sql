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

-- preparar_base.sql quita el EXECUTE por defecto, igual que en la nube. Las
-- ayudas se pueden llamar con cualquier rol, también después de test_como().
grant execute on function
  test_igual(text, text, text),
  test_cierto(boolean, text),
  test_falla(text, text, text),
  test_ok(text),
  test_como(text, uuid)
to public;
