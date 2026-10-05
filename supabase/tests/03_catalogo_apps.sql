-- Catálogo de apps y correcciones del usuario (0003).
-- Que la clave pública no escriba en el catálogo se prueba en 05_seguridad.sql.
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

insert into catalogo_apps (paquete, nombre, categoria, doble_uso) values
  ('com.google.android.youtube', 'YouTube', 'entretenimiento', true),
  ('com.whatsapp', 'WhatsApp', 'comunicacion', false);

select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria) values ('com.ejemplo.juego', 'Juego', 'juegos')$$, null,
  'solo las cuatro categorías del proyecto');
select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria) values ('whatsapp', 'WhatsApp', 'comunicacion')$$, null,
  'el paquete tiene formato de Android');
select test_cierto(
  exists (select 1 from pg_publication_tables
          where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'catalogo_apps'),
  'los cambios del catálogo llegan por Realtime');

-- Ana ------------------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_igual(
  (select string_agg(nombre, ', ' order by nombre) from catalogo_apps
   where paquete in ('com.google.android.youtube', 'com.whatsapp')),
  'WhatsApp, YouTube',
  'la app lee el catálogo');

insert into preferencias_app (paquete, categoria)
values ('com.google.android.youtube', 'educacion');

-- Lo mismo que hace un upsert de supabase-dart sobre (usuario_id, paquete).
insert into preferencias_app (paquete, categoria)
values ('com.google.android.youtube', 'productividad')
on conflict (usuario_id, paquete) do update set categoria = excluded.categoria;

select test_igual(
  (select categoria::text from preferencias_app where paquete = 'com.google.android.youtube'),
  'productividad',
  'el usuario corrige la categoría de una app de doble uso');

select test_falla(
  $$insert into preferencias_app (paquete, categoria) values ('com.whatsapp', 'social')$$, null,
  'una corrección también usa las cuatro categorías');
select test_falla(
  $$insert into preferencias_app (usuario_id, paquete, categoria)
    values ('22222222-2222-2222-2222-222222222222', 'com.whatsapp', 'educacion')$$, null,
  'nadie corrige categorías a nombre de otro');

-- Beto -----------------------------------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');

select test_igual((select count(*) from preferencias_app)::text, '0', 'nadie ve las correcciones de otro');

select test_como('anon');
select test_falla($$select * from catalogo_apps$$, null, 'anon no lee el catálogo');
select test_falla($$select * from preferencias_app$$, null, 'anon no lee correcciones');

select test_ok('catálogo de apps y correcciones');
rollback;
