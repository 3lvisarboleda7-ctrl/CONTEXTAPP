-- Catálogo de apps y apps críticas propias (0003).
-- Que la clave pública no escriba en catalogo_apps se prueba en 05_seguridad.sql.
begin;

-- Aislar las cinco filas de esta prueba del catalogo inicial de J3.
-- ROLLBACK restaura las filas de la migracion al finalizar.
delete from public.catalogo_apps;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- El equipo llena el catálogo con service_role.
select test_como('service_role');
insert into catalogo_apps (paquete, nombre, categoria, es_critica) values
  ('com.bcp.innovacxion.yapeapp', 'Yape',          'billetera',      true),
  ('pe.com.bcp.bank.bcp',         'BCP',           'banca',          true),
  ('com.google.android.gm',       'Gmail',         'correo',         true),
  ('com.whatsapp',                'WhatsApp',      'mensajeria',     false),
  ('com.google.android.youtube',  'YouTube',       'entretenimiento', false);

reset role;
select test_igual((select count(*) from catalogo_apps where es_critica)::text, '3',
  'bancos, billeteras y correo son críticas');

select test_cierto(
  exists (select 1 from pg_publication_tables
          where pubname = 'supabase_realtime' and tablename = 'catalogo_apps'),
  'el catálogo va por Realtime: la app recibe los cambios sin reinstalar');

-- La app lee el catálogo completo --------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_igual((select count(*) from catalogo_apps)::text, '5',
  'la app lee todo el catálogo: es la lista blanca de nombres que pueden viajar en claro');

select test_falla(
  $$insert into catalogo_apps (paquete, nombre, categoria, es_critica)
    values ('com.propia', 'Propia', 'banca', true)$$, null,
  'la app no agrega apps al catálogo público');
select test_falla($$update catalogo_apps set es_critica = false$$, null,
  'la app no cambia la criticidad del catálogo');

-- Apps críticas propias ------------------------------------------------------
insert into apps_criticas_participante (paquete) values ('com.inversiones.propia');
select test_igual((select count(*) from apps_criticas_participante)::text, '1',
  'el participante marca apps críticas propias');
select test_cierto(
  (select participante_id from apps_criticas_participante) = '11111111-1111-1111-1111-111111111111',
  'participante_id sale de auth.uid(): la app no lo envía');

delete from apps_criticas_participante where paquete = 'com.inversiones.propia';
select test_igual((select count(*) from apps_criticas_participante)::text, '0',
  'y puede quitarlas');

insert into apps_criticas_participante (paquete) values ('com.whatsapp');
select test_falla(
  $$insert into apps_criticas_participante (participante_id, paquete)
    values ('22222222-2222-2222-2222-222222222222', 'com.whatsapp')$$, null,
  'nadie marca apps críticas a nombre de otro');
select test_falla(
  $$insert into apps_criticas_participante (paquete) values ('no-es-un-paquete')$$, null,
  'el paquete tiene forma de paquete de Android');

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_igual((select count(*) from apps_criticas_participante)::text, '0',
  'nadie ve las apps críticas de otro');

-- Sin sesión -----------------------------------------------------------------
select test_como('anon');
select test_falla($$select * from catalogo_apps$$, null, 'anon no lee el catálogo');
select test_falla($$select * from apps_criticas_participante$$, null,
  'anon no lee las apps críticas de nadie');

select test_ok('catálogo de apps y apps críticas propias');
rollback;
