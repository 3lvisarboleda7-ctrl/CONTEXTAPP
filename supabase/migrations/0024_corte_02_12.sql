-- ============================================================================
-- 0024 · La recolección termina el 02/12 para todos, y los simulacros se abren
--        desde el 24/11 (decisión M, 22/11)
--
-- El profesor adelantó la presentación final al 08/12. Con el tope del 15/12 y
-- los simulacros solo en los días 24 a 30 de cada uno, no alcanzaba: P09, P16 y
-- P19 llegan a su día 24 el 03/12, y no quedaba tiempo para entrenar ni evaluar.
-- Se corta a todos el miércoles 02/12, aunque no hayan cumplido sus 30 días
-- (P02, P04 y P11 justo los cumplen), y los simulacros se abren para todos desde
-- el martes 24/11: nueve días para hacerlos.
--
-- Solo cambian dos fechas. El corte sigue siendo «el día 30 o el tope, lo que
-- llegue antes» (0019), con sus 3 días de gracia para lo capturado antes, y la
-- ventana de simulacros sigue cerrando en fn_fin_recoleccion (0021): ahora abre
-- el 24/11 o el día 24, lo que llegue primero. Nadie tiene su día 24 antes del
-- 24/11 (el primer día 1 es el 03/11), así que para todos abre el 24/11.
--
-- Sin APK nueva: la pantalla de Estado lee el último día del servidor
-- (fn_estado_recoleccion), y la app ya trataba el rechazo de un simulacro fuera
-- de la ventana. El mensaje de ese rechazo todavía dice «entre el día 24 y el
-- día 30»: no lo ve el participante (la app muestra el suyo), y cambiarlo
-- obligaba a reescribir fn_controlar_simulacro entera.
-- ============================================================================

create or replace function public.fn_tope_recoleccion()
returns date
language sql
stable
set search_path = ''
as $$
  select date '2026-12-02';
$$;

comment on function public.fn_tope_recoleccion() is
  'Último día de recolección para todos, en hora de Lima: el 02/12 desde la 0024 (antes el 15/12; PLAN §6.2).';

-- Una función aparte, como el tope, para que las pruebas no dependan de la fecha.
create function public.fn_apertura_simulacros()
returns date
language sql
stable
set search_path = ''
as $$
  select date '2026-11-24';
$$;

comment on function public.fn_apertura_simulacros() is
  'Desde este día de Lima cualquiera puede abrir un simulacro, aunque no haya llegado a su día 24 (0024).';

create or replace function public.fn_inicio_simulacros(inicio timestamptz)
returns timestamptz
language sql
stable
set search_path = ''
as $$
  select (least((inicio at time zone 'America/Lima')::date + 23,
                public.fn_apertura_simulacros()))::timestamp
         at time zone 'America/Lima';
$$;

comment on function public.fn_inicio_simulacros(timestamptz) is
  'Primer instante en que se puede abrir un simulacro: las 00:00 de Lima del día 24 o de fn_apertura_simulacros(), lo que llegue primero. Van de aquí a fn_fin_recoleccion (0021, 0024).';

-- Como las demás funciones de la ventana: solo las usan los triggers.
revoke execute on function public.fn_apertura_simulacros() from public, anon, authenticated, service_role;
revoke execute on function public.fn_inicio_simulacros(timestamptz) from public, anon, authenticated, service_role;
revoke execute on function public.fn_tope_recoleccion() from public, anon, authenticated, service_role;
