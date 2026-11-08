-- Un envío simultáneo al retiro no sobrevive (0020).
--
-- La carrera en sí necesita dos sesiones y se prueba en
-- backend/tests_integracion/test_carrera_retiro.py. Aquí, con una sola sesión:
-- que el trigger rechaza aunque se salte la comprobación de fn_publicar_evento,
-- que deja pasar lo que produce Supabase y que corre antes que el UPDATE de 0019.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Inserta como lo haría fn_publicar_evento después de su comprobación inicial,
-- es decir, como si el retiro hubiera llegado entre medio.
create function insertar_como_app(uid uuid, origen text default 'real')
returns void language sql as $fn$
  insert into public.eventos_entrada (id, participante_id, tipo, sobre, recibido_en)
  values (gen_random_uuid(), uid, 'pe.uni.contextapp.uso.registrado.v1',
          jsonb_set(test_sobre('uso.registrado.v1'), '{origen}', to_jsonb(origen))
            || jsonb_build_object('subject', uid, 'recibidoen', now()),
          now());
$fn$;

-- Un participante activo publica con normalidad -------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-11');
select fn_publicar_evento(test_sobre('uso.registrado.v1'));
reset role;
select test_igual(
  (select count(*)::text from public.eventos_entrada
   where participante_id = '11111111-1111-1111-1111-111111111111'
     and tipo = 'pe.uni.contextapp.uso.registrado.v1'),
  '1', 'un participante activo sigue publicando');

-- Retirado: el trigger rechaza aunque el evento no pase por fn_publicar_evento -
update public.participantes set retirado_en = now()
where id = '22222222-2222-2222-2222-222222222222';

select test_falla(
  $$select insertar_como_app('22222222-2222-2222-2222-222222222222')$$,
  'participante_retirado',
  'lo que manda la app de un retirado se rechaza al insertar');
select test_falla(
  $$select insertar_como_app('22222222-2222-2222-2222-222222222222', 'prueba')$$,
  'participante_retirado',
  'también con origen prueba: el retiro no depende del origen');

-- Lo que produce Supabase pasa siempre, como el aviso del propio retiro.
insert into public.eventos_entrada (id, participante_id, tipo, sobre, recibido_en)
values (gen_random_uuid(), '22222222-2222-2222-2222-222222222222',
        'pe.uni.contextapp.participante.retirado.v1',
        jsonb_build_object('source', '/contextapp/supabase'), now());
select test_igual(
  (select count(*)::text from public.eventos_entrada
   where participante_id = '22222222-2222-2222-2222-222222222222'),
  '1', 'un evento del servidor de un retirado no se rechaza');

-- Orden: corre antes que el UPDATE de 0019 ------------------------------------
-- Los triggers del mismo momento corren en orden alfabético por nombre. Si este
-- corriera después de controlar_recoleccion, dos primeros envíos simultáneos
-- podrían trabarse (ver el encabezado de 0020).
select test_igual(
  (select string_agg(tgname, ',' order by tgname) from pg_trigger
   where tgrelid = 'public.eventos_entrada'::regclass
     and not tgisinternal
     and tgname in ('bloquear_participante', 'controlar_recoleccion', 'limitar_eventos')),
  'bloquear_participante,controlar_recoleccion,limitar_eventos',
  'el bloqueo va antes que el día 1 y el límite de eventos');
select test_cierto(
  (select tgenabled = 'O' and (tgtype & 2) = 2 and (tgtype & 4) = 4
   from pg_trigger where tgname = 'bloquear_participante'
     and tgrelid = 'public.eventos_entrada'::regclass),
  'es BEFORE INSERT y está activo');

-- La app no puede llamar a la función del trigger ------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select test_falla($$select public.fn_bloquear_participante()$$, null,
  'authenticated no ejecuta la función del trigger');
reset role;

select test_ok('carrera entre envío y retiro');
rollback;
