-- El historial no guarda el alias del QR (0013).
begin;

select test_como('service_role');

-- La ruta por commit sí entra: es inmutable.
select fn_registrar_apk('recoleccion', 'aaaa1111', 'arm64-v8a',
  'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/aaaa1111/ContextApp-recoleccion-arm64-v8a.apk',
  21000000, repeat('a', 64));

-- El alias, no: publicar_apk.sh lo sobrescribe en cada compilación, así que su
-- sha256 dejaría de describir lo que la URL entrega.
select test_falla(
  $$select fn_registrar_apk('recoleccion', 'bbbb2222', 'arm64-v8a',
      'https://yjz.supabase.co/storage/v1/object/public/apk/recoleccion/ultima/ContextApp-recoleccion-arm64-v8a.apk',
      21000000, repeat('b', 64))$$,
  null,
  'el alias mutable del QR no entra en el historial');

-- Y por tanto la retención nunca puede devolver su ruta para borrarla: lo que
-- se borra sale de este historial. Si el alias cupiera aquí, una retención
-- agresiva dejaría el QR impreso apuntando a un 404.
select fn_apk_vigente('recoleccion', 'aaaa1111');
select test_cierto(
  not exists (select 1 from fn_apk_a_retirar('recoleccion', 1) where objeto like '%/ultima/%'),
  'la retención no puede llevarse el enlace del QR');

reset role;
select test_ok('el alias del QR fuera del historial');
rollback;
