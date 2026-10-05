-- Recursos del usuario (0004).
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Ana ------------------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

insert into recursos_usuario (categoria, etiqueta, paquete)
values ('comunicacion', 'WhatsApp', 'com.whatsapp');
insert into recursos_usuario (categoria, etiqueta, url)
values ('educacion', 'Aula virtual', 'https://aulavirtual.uni.edu.pe');

select test_igual(
  (select count(*) from recursos_usuario)::text,
  '2',
  'el usuario configura apps y enlaces');

select test_falla(
  $$insert into recursos_usuario (categoria, etiqueta) values ('educacion', 'Nada')$$, null,
  'un recurso abre una app o un enlace');
select test_falla(
  $$insert into recursos_usuario (categoria, etiqueta, paquete, url)
    values ('educacion', 'Ambos', 'com.whatsapp', 'https://uni.edu.pe')$$, null,
  'pero no las dos cosas a la vez');
select test_falla(
  $$insert into recursos_usuario (categoria, etiqueta, url) values ('educacion', 'Sin cifrar', 'http://uni.edu.pe')$$, null,
  'los enlaces son https');
select test_falla(
  $$insert into recursos_usuario (categoria, etiqueta, url) values ('educacion', 'Script', 'javascript:alert(1)')$$, null,
  'un enlace no puede ejecutar código');
select test_falla(
  $$insert into recursos_usuario (categoria, etiqueta, paquete) values ('comunicacion', 'Otra vez', 'com.whatsapp')$$, null,
  'la misma app no se repite en una categoría');
select test_falla(
  $$insert into recursos_usuario (usuario_id, categoria, etiqueta, paquete)
    values ('22222222-2222-2222-2222-222222222222', 'educacion', 'Ajeno', 'com.ejemplo.app')$$, null,
  'nadie crea recursos a nombre de otro');

update recursos_usuario set activo = false where paquete = 'com.whatsapp';
select test_igual(
  (select activo::text from recursos_usuario where paquete = 'com.whatsapp'),
  'false',
  'el usuario desactiva un recurso sin perder su historial');

select test_falla(
  $$update recursos_usuario set id = gen_random_uuid() where paquete = 'com.whatsapp'$$, null,
  'el id de un recurso no cambia: el bandit lo usa');
select test_falla(
  $$update recursos_usuario set usuario_id = '22222222-2222-2222-2222-222222222222'$$, null,
  'un recurso no cambia de dueño');

-- Beto -----------------------------------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');

select test_igual((select count(*) from recursos_usuario)::text, '0', 'nadie ve los recursos de otro');
update recursos_usuario set etiqueta = 'Cambiada';
delete from recursos_usuario;

reset role;
select test_igual(
  (select count(*) from recursos_usuario
   where usuario_id = '11111111-1111-1111-1111-111111111111' and etiqueta <> 'Cambiada')::text,
  '2',
  'nadie edita ni borra los recursos de otro');

select test_como('anon');
select test_falla($$select * from recursos_usuario$$, null, 'anon no lee recursos');

select test_ok('recursos del usuario');
rollback;
