-- Suite de seguridad (PLAN §7). Falla si:
--   - la clave pública (anon o cualquier participante con sesión) puede
--     escribir en catalogo_apps, app_config, modelos o eventos_riesgo;
--   - un participante puede publicar eventos a nombre de otro;
--   - se acepta un evento cuyo consentimiento fue revocado o nunca se otorgó;
--   - un participante puede leer el perfil o las ubicaciones de OTRO;
--   - un participante puede leer su PROPIO perfil (no debe: es solo para el
--     análisis, y dejarlo legible haría de la app una vía de fuga si el
--     celular se pierde desbloqueado).
-- Al final revisa reglas que valen para toda tabla y función nueva de public.
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- La 0022 exige el sha256 del ONNX. Aquí no es lo que se prueba (lo prueba
-- 22_puntaje_y_modelos.sql): un valor por defecto solo dentro de esta transacción,
-- para que cada caso que debe fallar falle por su propia regla.
alter table modelos alter column sha256 set default repeat('a', 64);

insert into catalogo_apps (paquete, nombre, categoria, es_critica)
values ('com.whatsapp', 'WhatsApp', 'mensajeria', false)
on conflict (paquete) do nothing;  -- desde 0018 ya viene en el catálogo
insert into app_config (rama, build_sha, apk_url)
values ('recoleccion', 'sha', 'https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/download/recoleccion-latest/app.apk');
insert into modelos (participante_id, version, ruta_onnx, familia, grupo_variables,
                     umbral_medio, umbral_alto, vigente)
values ('22222222-2222-2222-2222-222222222222', 'v1', '22222222-2222-2222-2222-222222222222/v1.onnx',
        'random_forest', 'LT', 0.65, 0.85, true);
insert into eventos_riesgo (participante_id, evento_id, ocurrido_en, modelo_version,
                            puntaje, nivel, accion)
values ('22222222-2222-2222-2222-222222222222', gen_random_uuid(), now(), 'v1',
        0.91, 'alto', 'oculto');
insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
values ('22222222-2222-2222-2222-222222222222', '35-49', 'casado_o_conviviente', '5001_10000', 'trabaja');
insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
values ('22222222-2222-2222-2222-222222222222', gen_random_uuid(), now(), -12.0464, -77.0428);

-- La clave pública no escribe en las tablas del equipo -----------------------
select test_como('anon');
select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria, es_critica)
    values ('com.ejemplo.app', 'App', 'banca', true)$$, null,
  'anon no agrega apps al catálogo');
select test_falla($$update catalogo_apps set es_critica = false$$, null, 'anon no cambia el catálogo');
select test_falla($$delete from catalogo_apps$$, null, 'anon no borra el catálogo');
select test_falla(
  $$insert into app_config (rama, build_sha, apk_url) values ('main', 'sha', 'https://atacante.example/app.apk')$$, null,
  'anon no publica una versión');
select test_falla(
  $$update app_config set apk_url = 'https://atacante.example/app.apk'$$, null,
  'anon no cambia la URL de descarga');
select test_falla($$delete from app_config$$, null, 'anon no borra el aviso');
select test_falla($$update modelos set umbral_medio = 0$$, null, 'anon no baja los umbrales de nadie');
select test_falla($$insert into eventos_riesgo (participante_id, evento_id, ocurrido_en,
                     modelo_version, puntaje, nivel, accion)
                    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(),
                            'v1', 0, 'bajo', 'permitio')$$, null,
  'anon no inventa decisiones de riesgo');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria, es_critica)
    values ('com.ejemplo.app', 'App', 'banca', true)$$, null,
  'un participante no agrega apps al catálogo');
select test_falla($$update catalogo_apps set es_critica = false$$, null, 'ni lo cambia');
select test_falla($$delete from catalogo_apps$$, null, 'ni lo borra');
select test_falla(
  $$insert into app_config (rama, build_sha, apk_url) values ('main', 'sha', 'https://atacante.example/app.apk')$$, null,
  'un participante no publica una versión de la APK');
select test_falla(
  $$update app_config set apk_url = 'https://atacante.example/app.apk'$$, null,
  'ni cambia la URL de descarga');
select test_falla($$delete from app_config$$, null, 'ni borra el aviso');

-- Un celular en manos ajenas no puede desactivar su propia protección -------
select test_falla($$update modelos set umbral_medio = 0.999999, umbral_alto = 0.999999$$, null,
  'el celular no sube sus umbrales para que nunca salte el PIN');
select test_falla(
  $$insert into eventos_riesgo (participante_id, evento_id, ocurrido_en, modelo_version,
                                puntaje, nivel, accion, fui_yo, respondido_en)
    values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(), now(), 'v1',
            0.99, 'bajo', 'permitio', true, now())$$, null,
  'el celular no escribe "fui yo" por su cuenta: la vía es fn_publicar_evento');

-- Nadie lee los datos sensibles de otro --------------------------------------
-- Estas dos no dan ni el grant de SELECT: el intento muere antes de RLS.
select test_falla($$select * from perfil_participante$$, null,
  'un participante no lee el perfil de otro... ni el suyo');
select test_falla($$select * from ubicaciones$$, null,
  'un participante no lee las ubicaciones de nadie, ni las propias');
-- Las de abajo si dan SELECT, y es RLS la que deja la consulta en cero filas.
select test_igual((select count(*) from modelos)::text, '0',
  'un participante no ve los modelos ni las métricas de otro');
select test_igual((select count(*) from eventos_riesgo)::text, '0',
  'ni sus decisiones de riesgo');
select test_igual((select count(*) from participantes)::text, '1',
  'ni la fila de otro participante');

-- Nadie publica a nombre de otro ---------------------------------------------
select fn_otorgar_consentimiento('uso_apps', '2026-10');

select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('uso.registrado.v1') || '{"subject": "22222222-2222-2222-2222-222222222222"}'),
  'subject_ajeno',
  'un participante no publica eventos a nombre de otro');
select test_falla(
  $$insert into eventos_entrada (id, participante_id, tipo, sobre)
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
    test_sobre('ubicacion.muestreada.v1', '{"latitud": -12.0464, "longitud": -77.0428}')),
  'sin_consentimiento',
  'no se acepta una ubicación sin consentimiento de ubicación');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('movimiento.cambiado.v1', '{"actividad": "a_pie"}')),
  'sin_consentimiento',
  'ni un movimiento sin consentimiento de movimiento');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('simulacro.iniciado.v1', '{"escenario": "A"}')),
  'sin_consentimiento',
  'ni un simulacro sin el consentimiento de simulacros');

-- Con el consentimiento otorgado, los mismos eventos pasan.
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_otorgar_consentimiento('movimiento', '2026-10');
select fn_publicar_evento(test_sobre('movimiento.cambiado.v1', '{"actividad": "a_pie"}'));

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('uso.registrado.v1')),
  'sin_consentimiento',
  'no se acepta uso de apps de quien nunca dio su consentimiento');

select test_como('anon');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('uso.registrado.v1')), null,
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
  'fn_estado_recoleccion, fn_exportar_datos, fn_otorgar_consentimiento, fn_publicar_evento, '
    || 'fn_retirar_participante, fn_revocar_consentimiento, fn_tiene_perfil',
  'la app solo ejecuta las funciones pensadas para ella');

-- La minimización del 22/12 no la dispara nadie desde fuera.
select test_cierto(
  not has_function_privilege('service_role',
    'public.fn_reducir_precision_ubicaciones()', 'execute'),
  'ni service_role dispara la minimización irreversible del 22/12');

select test_igual(
  (select string_agg(p.proname, ', ') from pg_proc p
   where p.pronamespace = 'public'::regnamespace
     and p.prosecdef
     and coalesce(array_to_string(p.proconfig, ','), '') !~ 'search_path='),
  null,
  'toda función security definer fija su search_path');

select test_ok('seguridad');
rollback;
