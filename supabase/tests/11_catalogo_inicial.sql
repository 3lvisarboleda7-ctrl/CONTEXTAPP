-- Verifica los datos publicos de J3 y su disponibilidad para la app.
begin;

create temporary table catalogo_esperado (paquete text primary key, categoria text);
insert into catalogo_esperado values
  ('com.bcp.bank.bcp', 'banca'),
  ('pe.com.interbank.mobilebanking', 'banca'),
  ('com.bbva.nxt_peru', 'banca'),
  ('pe.com.scotiabank.blpm.android.client', 'banca'),
  ('pe.com.banbif.pnappmobile', 'banca'),
  ('pe.com.bn.app.bancodelanacion', 'banca'),
  ('com.cajahuancayo.cajahuancayo.appcajahuancayo', 'banca'),
  ('com.bcp.innovacxion.yapeapp', 'billetera'),
  ('com.pdp.bim', 'billetera');

select test_igual(
  (select count(*) from public.catalogo_apps c join catalogo_esperado e
    on c.paquete::text = e.paquete
    where c.categoria::text = e.categoria and c.es_critica)::text,
  '9', 'el catalogo inicial contiene las nueve apps con su categoria y criticidad');

select test_cierto(
  not exists (select 1 from public.catalogo_apps where paquete::text = 'pe.com.bcp.bank.bcp'),
  'BCP usa com.bcp.bank.bcp: no agregar el paquete de ejemplo con prefijo pe');

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_cierto(
  exists (select 1 from public.catalogo_apps
           where paquete::text = 'com.bcp.innovacxion.yapeapp' and es_critica),
  'el participante puede leer Yape y su criticidad');

select test_ok('catalogo inicial J3');
rollback;
