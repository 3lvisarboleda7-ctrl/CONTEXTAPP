-- Apps comunes del catálogo (decisión F, 06/11). Ninguna es crítica para todos:
-- cada participante puede marcarlas por su cuenta.
begin;

create temporary table comunes_esperadas (paquete text primary key, categoria text);
insert into comunes_esperadas values
  ('com.facebook.katana', 'redes'),
  ('com.instagram.android', 'redes'),
  ('com.zhiliaoapp.musically', 'redes'),
  ('com.ss.android.ugc.trill', 'redes'),
  ('com.twitter.android', 'redes'),
  ('com.instagram.barcelona', 'redes'),
  ('com.snapchat.android', 'redes'),
  ('com.pinterest', 'redes'),
  ('com.linkedin.android', 'redes'),
  ('com.whatsapp', 'mensajeria'),
  ('com.whatsapp.w4b', 'mensajeria'),
  ('com.facebook.orca', 'mensajeria'),
  ('org.telegram.messenger', 'mensajeria'),
  ('com.google.android.youtube', 'entretenimiento'),
  ('com.google.android.gm', 'correo'),
  ('com.android.chrome', 'navegador');

select test_igual(
  (select count(*) from public.catalogo_apps c join comunes_esperadas e
    on c.paquete::text = e.paquete
    where c.categoria::text = e.categoria and not c.es_critica)::text,
  '16', 'las 16 apps comunes están con su categoría y ninguna es crítica');

select test_igual(
  (select count(*) from public.catalogo_apps where es_critica)::text,
  '9', 'las apps críticas para todos siguen siendo las 9 de banca y billetera');

select test_igual(
  (select count(*) from public.catalogo_apps
    where es_critica and categoria::text not in ('banca', 'billetera'))::text,
  '0', 'ninguna app común quedó marcada como crítica');

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_cierto(
  exists (select 1 from public.catalogo_apps
           where paquete::text = 'com.whatsapp' and categoria::text = 'mensajeria'),
  'el participante puede leer las apps comunes');

select test_ok('catálogo de apps comunes');
rollback;
