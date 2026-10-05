-- Outbox y fn_publicar_evento (0005): lo que no es de seguridad.
-- Lo de identidad y consentimiento está en 05_seguridad.sql.
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

-- Ana publica ----------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');

select fn_publicar_evento(
  test_sobre('uso.registrado.v1', '{"categoria": "educacion"}', 'aaaaaaaa-0000-4000-8000-000000000001'));
select fn_publicar_evento(
  test_sobre('contexto.actualizado.v1', '{}', 'aaaaaaaa-0000-4000-8000-000000000002'));
-- La app reintenta el primero porque no supo si llegó.
select fn_publicar_evento(
  test_sobre('uso.registrado.v1', '{"categoria": "educacion"}', 'aaaaaaaa-0000-4000-8000-000000000001'));

reset role;

select test_igual(
  (select count(*) from eventos_entrada
   where usuario_id = '11111111-1111-1111-1111-111111111111')::text,
  '2',
  'reintentar un evento no lo duplica');
select test_cierto(
  (select e2.seq > e1.seq from eventos_entrada e1, eventos_entrada e2
   where e1.id = 'aaaaaaaa-0000-4000-8000-000000000001'
     and e2.id = 'aaaaaaaa-0000-4000-8000-000000000002'),
  'seq sigue el orden de llegada: el uso pendiente sale antes que el contexto');
select test_igual(
  (select sobre ->> 'subject' from eventos_entrada where id = 'aaaaaaaa-0000-4000-8000-000000000001'),
  '11111111-1111-1111-1111-111111111111',
  'el subject sale de la sesión');
select test_cierto(
  (select (sobre ->> 'recibidoen')::timestamptz = recibido_en
   from eventos_entrada where id = 'aaaaaaaa-0000-4000-8000-000000000001'),
  'recibidoen del sobre es la hora en que lo recibió Supabase');
select test_igual(
  (select sobre ->> 'time' from eventos_entrada where id = 'aaaaaaaa-0000-4000-8000-000000000001'),
  '2026-10-05T08:00:00-05:00',
  'time del celular se guarda tal cual');
select test_cierto(
  (select publicado_en is null and tipo = 'pe.uni.contextapp.uso.registrado.v1'
   from eventos_entrada where id = 'aaaaaaaa-0000-4000-8000-000000000001'),
  'el evento queda pendiente para el relay');

-- Beto usa un id que ya existe -----------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_falla(
  $$select fn_publicar_evento(test_sobre('contexto.actualizado.v1', '{}', 'aaaaaaaa-0000-4000-8000-000000000001'))$$,
  'id_repetido',
  'un evento ajeno no se pisa');

-- Sobres inválidos -----------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_falla($$select fn_publicar_evento('[]')$$, 'sobre_invalido', 'el evento es un objeto');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') - 'correlationid'),
  'sobre_invalido', 'falta correlationid');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"id": "no-es-un-uuid"}'),
  'sobre_invalido', 'id no es un UUID');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"id": "AAAAAAAA-0000-4000-8000-000000000009"}'),
  'sobre_invalido', 'id en mayúsculas, como no lo acepta el schema');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('contexto.actualizado.v1') || '{"recibidoen": "2026-10-05T08:00:01-05:00"}'),
  'sobre_invalido', 'el celular no envía recibidoen');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"time": "2026-10-05T08:00:00"}'),
  'sobre_invalido', 'time sin zona horaria');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"time": "2026-13-45T08:00:00Z"}'),
  'sobre_invalido', 'time con una fecha imposible');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"source": "/contextapp/relay"}'),
  'sobre_invalido', 'la app solo publica como /contextapp/mobile');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"specversion": 1.0}'),
  'sobre_invalido', 'specversion es el texto "1.0"');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"origen": "inventado"}'),
  'sobre_invalido', 'origen es real, manual o simulado');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"data": [1, 2]}'),
  'sobre_invalido', 'data es un objeto');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1') || '{"lat": -12.02}'),
  'sobre_invalido', 'el sobre no admite campos de más');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('contexto.actualizado.v1') || '{"dataschema": "contracts/eventos/uso.registrado.v1.json"}'),
  'sobre_invalido', 'dataschema corresponde al type');
select test_falla(
  format($$select fn_publicar_evento(%L)$$,
    test_sobre('contexto.actualizado.v1', jsonb_build_object('relleno', repeat('x', 20000)))),
  'sobre_invalido', 'un evento no pasa de 16 KB');

-- Tipos fuera de la lista blanca ---------------------------------------------
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('historial.eliminado.v1')),
  'tipo_no_permitido', 'la app no publica eventos que produce Supabase');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('recomendacion.disponible.v1')),
  'tipo_no_permitido', 'ni eventos que producen los servicios');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v2')),
  'tipo_no_permitido', 'ni versiones que todavía no existen');

-- Sin usuario en el JWT ------------------------------------------------------
select test_como('authenticated');
select test_falla(
  format($$select fn_publicar_evento(%L)$$, test_sobre('contexto.actualizado.v1')),
  'no_autenticado', 'sin usuario en el JWT no se publica');

select test_ok('outbox');
rollback;
