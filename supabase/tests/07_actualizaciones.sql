-- Aviso de actualización (0006).
-- Que la clave pública no escriba en app_config se prueba en 05_seguridad.sql.
begin;

-- Un aviso anterior, de hace un día.
insert into app_config (rama, build_sha, apk_url, actualizado_en)
values ('main', 'sha-viejo',
        'https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/download/main-latest/ContextApp-main-arm64-v8a.apk',
        now() - interval '1 day');

-- Lo mismo que hace apk.yml: POST con "Prefer: resolution=merge-duplicates".
select test_como('service_role');
insert into app_config (rama, build_sha, apk_url)
values ('main', 'sha-nuevo',
        'https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/download/main-latest/ContextApp-main-arm64-v8a.apk')
on conflict (rama) do update
  set build_sha = excluded.build_sha, apk_url = excluded.apk_url;
insert into app_config (rama, build_sha, apk_url)
values ('recoleccion', 'sha-recoleccion',
        'https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/download/recoleccion-latest/ContextApp-recoleccion-arm64-v8a.apk')
on conflict (rama) do update
  set build_sha = excluded.build_sha, apk_url = excluded.apk_url;

reset role;
select test_igual(
  (select build_sha from app_config where rama = 'main'),
  'sha-nuevo',
  'el aviso del CI reemplaza la versión de su rama');
select test_cierto(
  (select actualizado_en = now() from app_config where rama = 'main'),
  'actualizado_en se renueva con cada aviso');

select test_falla(
  $$insert into app_config (rama, build_sha, apk_url) values ('otra', 'sha', 'http://ejemplo.com/app.apk')$$, null,
  'la APK se descarga por https');

-- La app lee la versión de su rama, con sesión o sin ella.
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_igual(
  (select build_sha from app_config where rama = 'recoleccion'),
  'sha-recoleccion',
  'la app con sesión lee la versión vigente');

select test_como('anon');
select test_igual(
  (select build_sha from app_config where rama = 'main'),
  'sha-nuevo',
  'la app sin sesión también la lee');

select test_ok('aviso de actualización');
rollback;
