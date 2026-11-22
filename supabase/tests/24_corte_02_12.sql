-- 0024: la recolección termina el 02/12 para todos y los simulacros abren el 24/11.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');

create function inicio_simulacros_de(inicio timestamptz)
returns timestamptz language sql security definer as $fn$
  select public.fn_inicio_simulacros(inicio);
$fn$;

create function fin_de(inicio timestamptz)
returns timestamptz language sql security definer as $fn$
  select public.fn_fin_recoleccion(inicio);
$fn$;

-- Como en 21_ventana_simulacros.sql: abre como la app y deja la tabla vacía.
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

-- Las fechas que dejó la migración -------------------------------------------
select test_igual((select tope from test_fechas_originales())::text, '2026-12-02',
  'la recolección termina el 02/12 para todos');
select test_igual((select apertura from test_fechas_originales())::text, '2026-11-24',
  'los simulacros se abren para todos el 24/11');

-- Con esas fechas, sin depender de hoy ----------------------------------------
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$ select date '2026-12-02' $$;
create or replace function public.fn_apertura_simulacros()
returns date language sql stable set search_path = '' as $$ select date '2026-11-24' $$;

select test_igual((fin_de('2026-11-03 19:37:00-05') at time zone 'America/Lima')::text,
  '2026-12-03 00:00:00', 'P02, P04 y P11 (03/11) cumplen sus 30 días justo el 02/12');
select test_igual((fin_de('2026-11-10 09:00:00-05') at time zone 'America/Lima')::text,
  '2026-12-03 00:00:00', 'quien empezó el 10/11 se corta el 02/12, en su día 23');
select test_igual((fin_de('2026-10-20 09:00:00-05') at time zone 'America/Lima')::text,
  '2026-11-19 00:00:00', 'quien empezó antes sigue terminando en su día 30');

select test_igual((inicio_simulacros_de('2026-11-03 19:37:00-05') at time zone 'America/Lima')::text,
  '2026-11-24 00:00:00', 'quien empezó el 03/11 (día 24 el 26/11) puede desde el 24/11');
select test_igual((inicio_simulacros_de('2026-11-18 08:00:00-05') at time zone 'America/Lima')::text,
  '2026-11-24 00:00:00', 'quien empezó el 18/11 también, en su día 7');
select test_igual((inicio_simulacros_de('2026-10-20 08:00:00-05') at time zone 'America/Lima')::text,
  '2026-11-12 00:00:00', 'un día 24 anterior al 24/11 no se atrasa');

-- Abrir de verdad: la apertura y el tope, contados desde hoy ------------------
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$ select date '2099-12-31' $$;
create or replace function public.fn_apertura_simulacros()
returns date language sql stable set search_path = '' as $$
  select (now() at time zone 'America/Lima')::date
$$;
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 1),
  'aceptado', 'desde la apertura, también el día 1');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 23),
  'aceptado', 'desde la apertura, también el día 23');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', null),
  'fuera_de_ventana_simulacros', 'sin día 1 sigue sin haber simulacros');

create or replace function public.fn_apertura_simulacros()
returns date language sql stable set search_path = '' as $$
  select (now() at time zone 'America/Lima')::date + 1
$$;
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 1),
  'fuera_de_ventana_simulacros', 'antes de la apertura, el día 1 no');
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 24),
  'aceptado', 'antes de la apertura, el día 24 sí: la regla de la 0021 sigue');

create or replace function public.fn_apertura_simulacros()
returns date language sql stable set search_path = '' as $$
  select (now() at time zone 'America/Lima')::date
$$;
create or replace function public.fn_tope_recoleccion()
returns date language sql stable set search_path = '' as $$
  select (now() at time zone 'America/Lima')::date - 1
$$;
select test_igual(abrir_en_dia('11111111-1111-1111-1111-111111111111', 10),
  'fuera_de_ventana_simulacros', 'pasado el tope no se abre, aunque la apertura ya llegó');

-- Nadie las llama de afuera: solo los triggers -------------------------------
select test_cierto(not has_function_privilege(r, 'public.fn_apertura_simulacros()', 'execute'),
  r || ' no ejecuta fn_apertura_simulacros')
from unnest(array['anon', 'authenticated', 'service_role']) r;
select test_cierto(not has_function_privilege(r, 'public.fn_tope_recoleccion()', 'execute'),
  r || ' no ejecuta fn_tope_recoleccion')
from unnest(array['anon', 'authenticated', 'service_role']) r;

select test_ok('corte del 02/12 y simulacros desde el 24/11');
rollback;
