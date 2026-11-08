-- Simulacros (0007). Delimitan los conjuntos de prueba A y B (PLAN §9.4).
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');
-- Los simulacros solo se abren en los días 24 a 30 (0021); 21_ventana_simulacros.sql
-- prueba esa regla.
select test_dia_de_recoleccion('11111111-1111-1111-1111-111111111111', 24);
select test_dia_de_recoleccion('22222222-2222-2222-2222-222222222222', 24);

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select fn_otorgar_consentimiento('simulacros', '2026-10');
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('simulacros', '2026-10');

-- Abrir y cerrar -------------------------------------------------------------
insert into simulacros (escenario) values ('A');
select test_igual((select count(*) from simulacros where terminado_en is null)::text, '1',
  'el participante abre su simulacro desde la APK');
select test_cierto(
  (select participante_id from simulacros) = '11111111-1111-1111-1111-111111111111',
  'participante_id sale de auth.uid(): la app no lo envía');

select test_falla(
  $$insert into simulacros (escenario) values ('B')$$, null,
  'no puede haber dos simulacros abiertos: un evento quedaría en dos escenarios a la vez');

update simulacros set terminado_en = now(), nota = 'Puerta de la facultad, Beto hizo de impostor'
where terminado_en is null;
select test_igual((select count(*) from simulacros where terminado_en is null)::text, '0',
  'cerrarlo libera el hueco para el siguiente');

insert into simulacros (escenario) values ('B');
select test_igual((select count(*) from simulacros)::text, '2',
  'y entonces sí se puede abrir otro');

-- Lo que no se puede cambiar -------------------------------------------------
select test_falla($$update simulacros set escenario = 'A' where escenario = 'B'$$, null,
  'el escenario no se reescribe: movería la etiqueta de datos ya capturados');
select test_falla($$update simulacros set iniciado_en = now() - interval '1 day'$$, null,
  'la hora de inicio tampoco');
select test_falla($$delete from simulacros$$, null,
  'un simulacro no se borra: es parte de la evaluación');

select test_falla($$insert into simulacros (escenario) values ('C')$$, null,
  'los escenarios son A y B (PLAN §3.1)');
select test_falla(
  $$insert into simulacros (escenario, iniciado_en, terminado_en)
    values ('A', now(), now() - interval '1 hour')$$, null,
  'no puede terminar antes de empezar');

-- Aislamiento ----------------------------------------------------------------
select test_falla(
  $$insert into simulacros (participante_id, escenario)
    values ('22222222-2222-2222-2222-222222222222', 'A')$$, null,
  'nadie abre un simulacro a nombre de otro');

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_igual((select count(*) from simulacros)::text, '0',
  'nadie ve los simulacros de otro');
-- Que el índice de "uno abierto" sea por participante y no global.
insert into simulacros (escenario) values ('A');
select test_igual((select count(*) from simulacros where terminado_en is null)::text, '1',
  'dos participantes pueden tener un simulacro abierto cada uno');

reset role;
select test_igual((select count(*) from simulacros)::text, '3',
  'el servicio de análisis ve los simulacros de todos');

select test_como('anon');
select test_falla($$select * from simulacros$$, null, 'anon no lee simulacros');

select test_ok('simulacros');
rollback;
