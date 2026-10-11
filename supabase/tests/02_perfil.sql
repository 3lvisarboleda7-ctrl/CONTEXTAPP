-- Perfil de control (0002). Es la tabla más sensible del estudio.
--
-- La regla que esta suite protege: el participante lo escribe UNA vez y NO
-- puede leerlo, ni el suyo. Si alguna de estas pruebas pasa a estar en verde
-- por accidente, un celular desbloqueado en manos ajenas entregaría la edad,
-- el estado civil y el rango de ingresos de su dueño.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Ana ------------------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_cierto(not fn_tiene_perfil(), 'antes de responder, no tiene perfil');

insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
values ('11111111-1111-1111-1111-111111111111', '25-34', 'soltero', '2501_5000', 'ambos');

select test_cierto(fn_tiene_perfil(),
  'fn_tiene_perfil dice que ya respondió, sin revelar qué respondió');

-- EL NÚCLEO DE ESTA SUITE ----------------------------------------------------
-- Ni siquiera llega a RLS: a authenticated no se le dio el grant de SELECT,
-- asi que el intento muere antes, con permission denied. Es mas fuerte que
-- devolver cero filas.
select test_falla($$select * from perfil_participante$$, null,
  'el participante NO puede leer su propio perfil');

select test_falla(
  $$insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
    values ('11111111-1111-1111-1111-111111111111', '35-49', 'viudo', 'mas_de_10000', 'trabaja')$$,
  null,
  'el perfil se escribe una sola vez');

select test_falla($$update perfil_participante set rango_ingresos = 'sin_ingresos'$$, null,
  'el perfil no se corrige desde el celular');
select test_falla($$delete from perfil_participante$$, null,
  'el perfil no se borra desde el celular: para eso está fn_retirar_participante');

select test_falla(
  $$insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
    values ('22222222-2222-2222-2222-222222222222', '18-24', 'soltero', 'hasta_1025', 'estudia')$$,
  null,
  'nadie responde el perfil a nombre de otro');

-- "Prefiero no responder" en los cuatro campos: la Ley 29733 exige que el
-- consentimiento sea libre, y un formulario obligatorio no lo es.
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
values ('22222222-2222-2222-2222-222222222222',
        'prefiero_no_responder', 'prefiero_no_responder',
        'prefiero_no_responder', 'prefiero_no_responder');
select test_cierto(fn_tiene_perfil(), 'se acepta prefiero_no_responder en los cuatro campos');

select test_falla(
  $$insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
    values (gen_random_uuid(), '30-40', 'soltero', '2501_5000', 'trabaja')$$,
  null,
  'los rangos son los del PLAN §6.4: 30-40 no existe');

-- Solo el análisis lee -------------------------------------------------------
reset role;
select test_igual((select count(*) from perfil_participante)::text, '2',
  'el servicio de análisis sí lee los perfiles');

select test_como('anon');
select test_falla($$select * from perfil_participante$$, null, 'anon no lee perfiles');
select test_falla($$select fn_tiene_perfil()$$, null, 'anon no ejecuta fn_tiene_perfil');

select test_ok('perfil de control');
rollback;
