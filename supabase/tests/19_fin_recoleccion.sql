-- 30 días de recolección desde el primer envío (0019).
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

create function evento_en(momento timestamptz, origen text default 'real')
returns jsonb language sql as $fn$
  select jsonb_set(jsonb_set(test_sobre('uso.registrado.v1'),
    '{time}', to_jsonb(to_char(momento at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'))),
    '{origen}', to_jsonb(origen));
$fn$;
grant execute on function evento_en(timestamptz, text) to authenticated;

create function fin_de(inicio timestamptz)
returns timestamptz language sql security definer as $fn$
  select public.fn_fin_recoleccion(inicio);
$fn$;

-- El último día se cuenta en hora de Lima ------------------------------------
select test_igual(
  (fin_de('2026-11-03 19:37:00-05') at time zone 'America/Lima')::text,
  '2026-12-03 00:00:00',
  'empezar el 03/11 a las 19:37 de Lima (ya 04/11 en UTC) termina el 02/12');
select test_igual(
  (fin_de('2026-11-06 15:48:00-05') at time zone 'America/Lima')::text,
  '2026-12-06 00:00:00',
  'empezar el 06/11 termina el 05/12');

-- Las pruebas no dependen de la fecha de hoy: 00_ayudas deja el tope lejos.
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$ select date '2026-12-15' $$;
select test_igual(
  (fin_de('2026-11-16 08:00:00-05') at time zone 'America/Lima')::text,
  '2026-12-16 00:00:00', 'registrarse el 16/11 todavía da los 30 días');
select test_igual(
  (fin_de('2026-11-20 08:00:00-05') at time zone 'America/Lima')::text,
  '2026-12-16 00:00:00', 'el tope del 15/12 acorta a quien empieza después');
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$ select date '2099-12-31' $$;

-- Antes del primer envío ------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-11');
select test_igual((select fn_estado_recoleccion() ->> 'inicio'), null,
  'aceptar el consentimiento no empieza a contar');
select test_igual((select fn_estado_recoleccion() ->> 'terminada'), 'false',
  'sin envíos no está terminada');

-- Una prueba del equipo tampoco empieza a contar.
select fn_publicar_evento(evento_en(now(), 'prueba'));
select test_igual((select fn_estado_recoleccion() ->> 'inicio'), null,
  'un evento de prueba no fija el día 1');

-- El primer envío real fija el día 1 -----------------------------------------
select fn_publicar_evento(evento_en(now()));
select test_cierto((select (fn_estado_recoleccion() ->> 'inicio') is not null),
  'el primer evento real fija el día 1');
select test_igual(
  (select fn_estado_recoleccion() ->> 'ultimo_dia'),
  ((now() at time zone 'America/Lima')::date + 29)::text,
  'el último día es el día 30');

-- El celular no puede moverlo.
select test_falla(
  $$update participantes set inicio_recoleccion = now() + interval '1 year'
    where id = '11111111-1111-1111-1111-111111111111'$$,
  null, 'el participante no puede cambiar su día 1');

-- Un segundo evento no lo mueve.
reset role;
update participantes set inicio_recoleccion = now() - interval '10 days'
where id = '11111111-1111-1111-1111-111111111111';
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_publicar_evento(evento_en(now()));
select test_cierto(
  (select (fn_estado_recoleccion() ->> 'inicio')::timestamptz < now() - interval '9 days'),
  'otro evento no mueve el día 1');

-- Dentro de los 30 días, y al terminar ----------------------------------------
reset role;
update participantes set inicio_recoleccion = now() - interval '31 days'
where id = '11111111-1111-1111-1111-111111111111';
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_igual((select fn_estado_recoleccion() ->> 'terminada'), 'true',
  'a los 31 días figura como terminada');

select test_falla(
  $$select fn_publicar_evento(evento_en(now()))$$,
  'recoleccion_terminada', 'lo capturado después del último día se rechaza');

-- Capturado a tiempo y enviado dentro de la gracia: es un celular sin red.
select fn_publicar_evento(evento_en(now() - interval '5 days'));
select test_cierto(true, 'lo capturado a tiempo entra dentro de los 3 días de gracia');

-- Lo que no se frena: simulacros, reintentos y el servidor.
select fn_publicar_evento(evento_en(now(), 'simulacro'));
select fn_revocar_consentimiento('uso_apps');
select fn_otorgar_consentimiento('uso_apps', '2026-11');

-- Pasada la gracia, tampoco lo capturado a tiempo.
reset role;
update participantes set inicio_recoleccion = now() - interval '34 days'
where id = '11111111-1111-1111-1111-111111111111';
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla(
  $$select fn_publicar_evento(evento_en(now() - interval '10 days'))$$,
  'recoleccion_terminada', 'pasada la gracia se rechaza aunque se haya capturado a tiempo');

-- Cada uno lleva su cuenta ------------------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_igual((select fn_estado_recoleccion() ->> 'inicio'), null,
  'la cuenta es por participante');
select fn_otorgar_consentimiento('uso_apps', '2026-11');
select fn_publicar_evento(evento_en(now()));
select test_igual((select fn_estado_recoleccion() ->> 'terminada'), 'false',
  'otro participante sigue capturando');

-- Permisos ----------------------------------------------------------------------
select test_falla($$select fn_controlar_recoleccion()$$, null,
  'el participante no llama al trigger');
select test_falla($$select fn_fin_recoleccion(now())$$, null,
  'el participante no llama a la función interna');
reset role;
set local role anon;
select test_falla($$select fn_estado_recoleccion()$$, null, 'anon no consulta el estado');
reset role;

select test_ok('fin de la recolección');
rollback;
