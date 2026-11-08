-- 0021: los simulacros solo se abren en los días 24 a 30 de cada participante.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

create function inicio_simulacros_de(inicio timestamptz)
returns timestamptz language sql security definer as $fn$
  select public.fn_inicio_simulacros(inicio);
$fn$;

-- Abre como lo hace la app y deja la tabla vacía para el caso siguiente. Devuelve
-- la pista del error, o 'aceptado'.
create function abrir_en_dia(uid uuid, dia int)
returns text language plpgsql as $fn$
declare
  v_pista text;
begin
  if dia is null then
    update public.participantes set inicio_recoleccion = null where id = uid;
  else
    perform test_dia_de_recoleccion(uid, dia);
  end if;
  perform test_como('authenticated', uid);
  begin
    insert into public.simulacros (escenario, iniciado_en) values ('A', now() - interval '30 seconds');
    v_pista := 'aceptado';
  exception when others then
    get stacked diagnostics v_pista = pg_exception_hint;
  end;
  perform set_config('role', 'none', true);
  delete from public.simulacros where participante_id = uid;
  return v_pista;
end;
$fn$;

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('simulacros', '2026-11');
reset role;

-- El día 24 empieza a las 00:00 de Lima ---------------------------------------
select test_igual(
  (inicio_simulacros_de('2026-11-03 19:37:00-05') at time zone 'America/Lima')::text,
  '2026-11-26 00:00:00',
  'empezar el 03/11 a las 19:37 de Lima (ya 04/11 en UTC) abre los simulacros el 26/11');
select test_igual(
  (inicio_simulacros_de('2026-11-06 23:30:00-05') at time zone 'America/Lima')::text,
  '2026-11-29 00:00:00',
  'empezar el 06/11 los abre el 29/11: P21 abrió el suyo el 07/11, su día 2');
select test_igual(
  (inicio_simulacros_de('2026-11-16 08:00:00-05') at time zone 'America/Lima')::text,
  '2026-12-09 00:00:00',
  'quien se registra el último día de instalación tiene su semana antes del 15/12');

-- Los bordes ------------------------------------------------------------------
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', null),
  'fuera_de_ventana_simulacros', 'sin día 1 (nunca envió un dato) no hay simulacros');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 1),
  'fuera_de_ventana_simulacros', 'el día 1 no: es lo que hicieron P15 y P22 probando la app');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 23),
  'fuera_de_ventana_simulacros', 'el día 23 todavía no');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 24),
  'aceptado', 'el día 24 sí');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 30),
  'aceptado', 'el día 30 sí');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 31),
  'fuera_de_ventana_simulacros', 'el día 31 ya no: terminó su recolección');

-- El tope del 15/12 también cierra la ventana --------------------------------
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$
  select (now() at time zone 'America/Lima')::date - 1
$$;
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 24),
  'fuera_de_ventana_simulacros', 'pasado el tope no se abre, aunque sea su día 24');
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$ select date '2099-12-31' $$;

-- Las otras reglas siguen primero --------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_falla($$insert into simulacros (escenario) values ('A')$$, 'sin_consentimiento',
  'sin consentimiento, la pista sigue siendo esa aunque esté fuera de la ventana');
reset role;

-- Cerrar no mira la ventana ---------------------------------------------------
select test_dia_de_recoleccion('11111111-1111-1111-1111-111111111111', 30);
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
insert into simulacros (escenario, iniciado_en) values ('B', now() - interval '5 minutes');
reset role;
select test_dia_de_recoleccion('11111111-1111-1111-1111-111111111111', 31);
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
update simulacros set terminado_en = now();
select test_cierto((select terminado_en is not null from simulacros),
  'uno abierto el día 30 se cierra aunque ya sea el día 31');
reset role;
delete from simulacros;

-- El servicio no pasa por la ventana -----------------------------------------
-- Ingesta reconcilia con la hora del evento, que puede llegar días después.
select test_dia_de_recoleccion('22222222-2222-2222-2222-222222222222', 1);
select test_como('service_role');
reset role;
insert into simulacros (participante_id, escenario, iniciado_en)
values ('22222222-2222-2222-2222-222222222222', 'A', now() - interval '3 days');
select test_igual((select count(*) from simulacros)::text, '1',
  'la reconciliación de ingesta no pasa por la ventana');

select test_ok('ventana de simulacros');
rollback;
