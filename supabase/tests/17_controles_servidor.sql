-- 0017: el servidor controla los simulacros y lo que escribe un retirado.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');
-- En su semana de simulacros (0021), para que cada caso pruebe solo su regla.
select test_dia_de_recoleccion('11111111-1111-1111-1111-111111111111', 24);
select test_dia_de_recoleccion('22222222-2222-2222-2222-222222222222', 24);

-- Sin consentimiento ---------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select test_falla($$insert into simulacros (escenario) values ('A')$$, 'sin_consentimiento',
  'sin aceptar los simulacros no se abre ninguno, aunque no pase por la app');

select fn_otorgar_consentimiento('simulacros', '2026-10');

-- Abrir ----------------------------------------------------------------------
select test_falla(
  $$insert into simulacros (escenario, iniciado_en)
    values ('A', now() - interval '30 days')$$,
  'sobre_invalido', 'un simulacro no se fecha días atrás');
select test_falla(
  $$insert into simulacros (escenario, iniciado_en)
    values ('A', now() + interval '2 hours')$$,
  'sobre_invalido', 'ni en el futuro');
select test_falla(
  $$insert into simulacros (escenario, iniciado_en, terminado_en)
    values ('A', now() - interval '10 minutes', now())$$,
  'sobre_invalido', 'no se crea uno ya cerrado: es la forma de etiquetar datos pasados');

-- Cerrar mal. Cada caso rompe una sola regla: con una fecha que rompiera las dos,
-- una taparía a la otra (lo mostró la prueba rompiendo el código).
insert into simulacros (escenario, iniciado_en) values ('B', now() + interval '50 minutes');
select test_falla(
  $$update simulacros set terminado_en = iniciado_en + interval '30 minutes'$$,
  'sobre_invalido', 'no se cierra en el futuro, aunque no pase del tope');
reset role;
delete from simulacros;
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

insert into simulacros (escenario, iniciado_en) values ('B', now() - interval '59 minutes');
select test_falla(
  $$update simulacros set terminado_en = iniciado_en + interval '90 minutes'$$,
  'sobre_invalido', 'ni después del tope de una hora, aunque no sea futuro');
reset role;
delete from simulacros;
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

-- Lo que hace la app: abre con la hora de su reloj, algo corrido.
insert into simulacros (escenario, iniciado_en) values ('A', now() - interval '30 seconds');
select test_igual((select count(*) from simulacros)::text, '1',
  'la app abre con la hora de su reloj, aunque esté algo corrido');

-- Cerrar ---------------------------------------------------------------------
-- Revocar a mitad no puede dejarlo abierto para siempre.
select fn_revocar_consentimiento('simulacros');
update simulacros set terminado_en = iniciado_en + interval '20 minutes';
select fn_otorgar_consentimiento('simulacros', '2026-10');
select test_cierto(
  (select terminado_en = iniciado_en + interval '20 minutes' from simulacros),
  'se puede cerrar aunque ya no esté vigente el consentimiento');

update simulacros set terminado_en = iniciado_en + interval '20 minutes';
select test_cierto(
  (select terminado_en = iniciado_en + interval '20 minutes' from simulacros),
  'repetir el cierre con la misma hora no es un error: la app reintenta');

update simulacros set terminado_en = iniciado_en + interval '50 minutes';
select test_cierto(
  (select terminado_en = iniciado_en + interval '20 minutes' from simulacros),
  'el primer cierre gana: no se puede estirar el periodo');

update simulacros set terminado_en = null;
select test_cierto(
  (select terminado_en is not null from simulacros),
  'ni reabrirlo');

update simulacros set nota = 'Puerta de la facultad';
select test_igual((select nota from simulacros), 'Puerta de la facultad',
  'la nota se sigue pudiendo escribir después de cerrar');

-- El servicio ----------------------------------------------------------------
-- Ingesta entra sin usuario en el JWT y reconcilia con la hora del evento, que
-- puede llegar días después.
select test_como('service_role');
reset role;
insert into simulacros (id, participante_id, escenario, iniciado_en)
values ('0c000000-0000-4000-8000-000000000001', '22222222-2222-2222-2222-222222222222', 'B',
        now() - interval '3 days');
update simulacros set terminado_en = now() - interval '3 days' + interval '30 minutes'
where id = '0c000000-0000-4000-8000-000000000001';
select test_cierto(
  (select terminado_en is not null from simulacros
   where id = '0c000000-0000-4000-8000-000000000001'),
  'la reconciliación de ingesta no pasa por estos controles');

-- Después de retirarse --------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_retirar_participante();
select test_falla($$insert into simulacros (escenario) values ('B')$$, 'participante_retirado',
  'quien se retiró no abre simulacros');
select test_falla($$select fn_otorgar_consentimiento('ubicacion', '2026-10')$$,
  'participante_retirado', 'ni vuelve a dar consentimientos');
select test_falla(
  $$insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
    values ('11111111-1111-1111-1111-111111111111', '25-34', 'soltero', '2501_5000', 'ambos')$$,
  'participante_retirado', 'ni escribe su perfil');
select test_falla($$insert into apps_criticas_participante (paquete) values ('com.banco.prueba')$$,
  'participante_retirado', 'ni sus apps críticas');

-- Los que siguen, igual que antes.
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
insert into apps_criticas_participante (paquete) values ('com.banco.prueba');
select fn_otorgar_consentimiento('perfil', '2026-10');
insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
values ('22222222-2222-2222-2222-222222222222', '25-34', 'soltero', '2501_5000', 'ambos');
select test_cierto(fn_tiene_perfil(), 'quien sigue en el estudio escribe como siempre');

-- El código 100 ---------------------------------------------------------------
reset role;
select setval('public.participantes_codigo_seq', 99);
select test_usuario('33333333-3333-3333-3333-333333333333');
select test_igual(
  (select codigo from participantes where id = '33333333-3333-3333-3333-333333333333'),
  'P100',
  'lpad recorta: sin cuidado, el participante 100 recibiría P10 y su cuenta no se crearía');

-- El primer número de una cifra libre: los usuarios de arriba ya tomaron alguno,
-- y cuáles depende de cuántas pruebas corrieron antes.
select setval('public.participantes_codigo_seq',
  (select min(n) from generate_series(1, 9) n
   where not exists (select 1 from participantes where codigo = 'P0' || n)),
  false);
select test_usuario('44444444-4444-4444-4444-444444444444');
select test_cierto(
  (select codigo ~ '^P0[1-9]$' from participantes
   where id = '44444444-4444-4444-4444-444444444444'),
  'los códigos cortos siguen con dos cifras');
-- setval no se deshace con el rollback: se deja adelante, para no repetir códigos.
select setval('public.participantes_codigo_seq', 200);

-- Permisos --------------------------------------------------------------------
select test_igual(
  (select string_agg(format('%s:%s', r, t.tablename), ', ')
   from pg_tables t
   cross join unnest(array['anon', 'authenticated']) r
   where t.schemaname = 'public'
     and (has_table_privilege(r, format('public.%I', t.tablename), 'TRUNCATE')
       or has_table_privilege(r, format('public.%I', t.tablename), 'TRIGGER')
       or has_table_privilege(r, format('public.%I', t.tablename), 'REFERENCES'))),
  null,
  'anon y authenticated no tienen TRUNCATE, TRIGGER ni REFERENCES en ninguna tabla');

create table public.prueba_permisos_nuevos (id int);
select test_cierto(
  not has_table_privilege('anon', 'public.prueba_permisos_nuevos', 'TRUNCATE'),
  'una tabla nueva tampoco nace con TRUNCATE para anon');

select test_como('anon');
select test_falla($$truncate public.usos cascade$$, null, 'anon no vacía una tabla');

select test_ok('controles del servidor');
rollback;
