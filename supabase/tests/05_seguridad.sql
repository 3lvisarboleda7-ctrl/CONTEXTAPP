-- Suite de seguridad (PLAN §7). Falla si:
--   - la clave pública (anon o cualquier usuario con sesión) puede escribir en
--     catalogo_apps o en app_config (mandaría a los celulares una APK propia);
--     recomendaciones y politica_usuario se suman con 0007 y 0008;
--   - un usuario puede publicar eventos a nombre de otro;
--   - se acepta un evento cuyo consentimiento fue revocado o nunca se otorgó.
-- Al final revisa reglas que valen para toda tabla y función nueva de public.
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

insert into catalogo_apps (paquete, nombre, categoria)
values ('com.whatsapp', 'WhatsApp', 'comunicacion');
insert into app_config (rama, build_sha, apk_url)
values ('recoleccion', 'sha', 'https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/download/recoleccion-latest/app.apk');

-- La clave pública no escribe en el catálogo ni en app_config ----------------
select test_como('anon');
select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria) values ('com.ejemplo.app', 'App', 'educacion')$$, null,
  'anon no agrega apps al catálogo');
select test_falla($$update catalogo_apps set categoria = 'educacion'$$, null, 'anon no cambia el catálogo');
select test_falla($$delete from catalogo_apps$$, null, 'anon no borra el catálogo');
select test_falla(
  $$insert into app_config (rama, build_sha, apk_url) values ('main', 'sha', 'https://atacante.example/app.apk')$$, null,
  'anon no publica una versión');
select test_falla(
  $$update app_config set apk_url = 'https://atacante.example/app.apk'$$, null,
  'anon no cambia la URL de descarga');
select test_falla($$delete from app_config$$, null, 'anon no borra el aviso');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria) values ('com.ejemplo.app', 'App', 'educacion')$$, null,
  'un usuario no agrega apps al catálogo');
select test_falla($$update catalogo_apps set categoria = 'educacion'$$, null, 'un usuario no cambia el catálogo');
select test_falla($$delete from catalogo_apps$$, null, 'un usuario no borra el catálogo');
select test_falla(
  $$insert into app_config (rama, build_sha, apk_url) values ('main', 'sha', 'https://atacante.example/app.apk')$$, null,
  'un usuario no publica una versión');
select test_falla(
  $$update app_config set apk_url = 'https://atacante.example/app.apk'$$, null,
  'un usuario no cambia la URL de descarga');
select test_falla($$delete from app_config$$, null, 'un usuario no borra el aviso');

-- Nadie publica a nombre de otro ---------------------------------------------
select fn_otorgar_consentimiento('uso_apps', '2026-10');

select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('uso.registrado.v1') || '{"subject": "22222222-2222-2222-2222-222222222222"}'),
  'subject_ajeno',
  'un usuario no publica eventos a nombre de otro');
select test_falla(
  $$insert into eventos_entrada (id, usuario_id, tipo, sobre)
    values (gen_random_uuid(), '22222222-2222-2222-2222-222222222222',
            'pe.uni.contextapp.uso.registrado.v1', '{}')$$, null,
  'la app no escribe en el outbox sin pasar por fn_publicar_evento');
select test_falla($$select * from eventos_entrada$$, null, 'la app no lee el outbox');

-- Consentimiento revocado o nunca otorgado -----------------------------------
select fn_publicar_evento(test_sobre('uso.registrado.v1'));
select fn_revocar_consentimiento('uso_apps');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('uso.registrado.v1')),
  'sin_consentimiento',
  'no se acepta uso de apps con el consentimiento revocado');

select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('contexto.actualizado.v1', '{"zonaId": "aaaaaaaa-0000-4000-8000-000000000001"}')),
  'sin_consentimiento',
  'no se acepta una zona sin consentimiento de ubicación');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('contexto.actualizado.v1', '{"velocidad": 1.2}')),
  'sin_consentimiento',
  'ni una velocidad sin consentimiento de ubicación');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('contexto.actualizado.v1', '{"actividad": "caminando"}')),
  'sin_consentimiento',
  'ni una actividad sin consentimiento de movimiento');

-- Sin esos datos, el contexto con la hora sí se acepta (modelo A).
select fn_publicar_evento(test_sobre('contexto.actualizado.v1', '{"zonaId": null}'));

select fn_otorgar_consentimiento('movimiento', '2026-10');
select fn_publicar_evento(test_sobre('contexto.actualizado.v1', '{"actividad": "caminando"}'));

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('uso.registrado.v1')),
  'sin_consentimiento',
  'no se acepta uso de apps de quien nunca dio su consentimiento');

select test_como('anon');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('recomendacion.mostrada.v1')), null,
  'sin sesión no se publica nada');

-- Reglas generales -----------------------------------------------------------
reset role;

select test_igual(
  (select string_agg(tablename, ', ') from pg_tables
   where schemaname = 'public' and not rowsecurity),
  null,
  'todas las tablas de public tienen RLS');

select test_igual(
  (select string_agg(p.oid::regprocedure::text, ', ') from pg_proc p
   where p.pronamespace = 'public'::regnamespace
     and p.proname !~ '^test_'
     and has_function_privilege('anon', p.oid, 'execute')),
  null,
  'anon no ejecuta ninguna función de public');

-- Al agregar una función para la app, sumarla aquí a propósito.
select test_igual(
  (select string_agg(p.proname, ', ' order by p.proname) from pg_proc p
   where p.pronamespace = 'public'::regnamespace
     and p.proname !~ '^test_'
     and has_function_privilege('authenticated', p.oid, 'execute')),
  'fn_otorgar_consentimiento, fn_publicar_evento, fn_revocar_consentimiento',
  'la app solo ejecuta las funciones pensadas para ella');

select test_igual(
  (select string_agg(p.proname, ', ') from pg_proc p
   where p.pronamespace = 'public'::regnamespace
     and p.prosecdef
     and coalesce(array_to_string(p.proconfig, ','), '') !~ 'search_path='),
  null,
  'toda función security definer fija su search_path');

select test_ok('seguridad');
rollback;
