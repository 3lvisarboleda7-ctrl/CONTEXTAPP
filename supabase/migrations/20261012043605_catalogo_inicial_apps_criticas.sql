-- J3 de Juan (PLAN v2, secciones 7.4 y 14.1).
-- Borrador para revision de Elvis: los paquetes se contrastaron con sus fichas
-- oficiales de Google Play. Falta la comprobacion en los celulares con ADB.
-- Evidencia y pendientes: docs/CATALOGO_APPS_CRITICAS.md.
-- Solo datos publicos del catalogo; no modifica esquema, RLS ni permisos.

insert into public.catalogo_apps (paquete, nombre, categoria, es_critica)
values
  ('com.bcp.bank.bcp', 'Banca Movil BCP', 'banca', true),
  ('pe.com.interbank.mobilebanking', 'Interbank APP', 'banca', true),
  ('com.bbva.nxt_peru', 'BBVA Peru', 'banca', true),
  ('pe.com.scotiabank.blpm.android.client', 'Scotiabank Peru', 'banca', true),
  ('pe.com.banbif.pnappmobile', 'Nueva BanBif App', 'banca', true),
  ('pe.com.bn.app.bancodelanacion', 'Banco de la Nacion', 'banca', true),
  ('com.cajahuancayo.cajahuancayo.appcajahuancayo', 'Caja Huancayo', 'banca', true),
  ('com.bcp.innovacxion.yapeapp', 'Yape', 'billetera', true),
  ('com.pdp.bim', 'Bim', 'billetera', true)
on conflict (paquete) do update
set nombre = excluded.nombre,
    categoria = excluded.categoria,
    es_critica = excluded.es_critica
where (catalogo_apps.nombre, catalogo_apps.categoria, catalogo_apps.es_critica)
  is distinct from (excluded.nombre, excluded.categoria, excluded.es_critica);
