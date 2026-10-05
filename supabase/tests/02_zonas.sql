-- Zonas (0002).
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

select test_cierto(
  not exists (select 1 from information_schema.columns
              where table_schema = 'public' and table_name = 'zonas'
                and column_name ~ '(lat|lon|lng|coord|geo|punto)'),
  'zonas no guarda coordenadas');

-- Ana ------------------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

insert into zonas (id, tipo, nombre)
values ('aaaaaaaa-0000-4000-8000-000000000001', 'universidad', 'UNI');
insert into zonas (tipo, nombre) values ('casa', 'Casa');

select test_igual(
  (select usuario_id::text from zonas where nombre = 'UNI'),
  '11111111-1111-1111-1111-111111111111',
  'la zona queda a nombre de quien la crea');

select test_falla(
  $$insert into zonas (tipo, nombre) values ('otro', 'uni')$$, null,
  'no se repite el nombre de una zona, sin importar mayúsculas');
select test_falla(
  $$insert into zonas (tipo, nombre) values ('playa', 'Playa')$$, null,
  'solo los tipos de zona conocidos');
select test_falla(
  $$insert into zonas (tipo, nombre) values ('otro', '   ')$$, null,
  'el nombre no puede quedar vacío');
select test_falla(
  $$insert into zonas (usuario_id, tipo, nombre)
    values ('22222222-2222-2222-2222-222222222222', 'casa', 'Casa de Beto')$$, null,
  'nadie crea zonas a nombre de otro');

update zonas set nombre = 'FIIS' where nombre = 'UNI';
select test_igual(
  (select nombre from zonas where id = 'aaaaaaaa-0000-4000-8000-000000000001'),
  'FIIS',
  'el usuario renombra su zona');

select test_falla(
  $$update zonas set id = gen_random_uuid() where nombre = 'FIIS'$$, null,
  'el id de una zona no cambia: los eventos lo citan');
select test_falla(
  $$update zonas set usuario_id = '22222222-2222-2222-2222-222222222222'$$, null,
  'una zona no cambia de dueño');

delete from zonas where nombre = 'Casa';

-- Beto -----------------------------------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');

select test_igual((select count(*) from zonas)::text, '0', 'nadie ve las zonas de otro');
update zonas set nombre = 'Cambiada';
delete from zonas;

reset role;
select test_igual(
  (select string_agg(nombre, ', ') from zonas
   where usuario_id = '11111111-1111-1111-1111-111111111111'),
  'FIIS',
  'nadie edita ni borra las zonas de otro');

select test_como('anon');
select test_falla($$select * from zonas$$, null, 'anon no lee zonas');

select test_ok('zonas');
rollback;
