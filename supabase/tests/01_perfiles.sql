-- Perfiles y consentimientos (0001).
-- Ana = 1111…, Beto = 2222…
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');

select test_igual(
  (select count(*) from perfiles
   where id in ('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222'))::text,
  '2',
  'el alta en Auth crea el perfil');

-- Ana ------------------------------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_igual((select count(*) from perfiles)::text, '1', 'cada usuario ve solo su perfil');

select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_otorgar_consentimiento('ubicacion', '2026-10');
select fn_otorgar_consentimiento('ubicacion', '2026-10');
select test_igual(
  (select count(*) from consentimientos where tipo = 'ubicacion')::text,
  '1',
  'otorgar dos veces la misma versión no duplica');

select fn_otorgar_consentimiento('ubicacion', '2026-11');
select test_igual(
  (select string_agg(version_texto || ' vigente=' || (revocado_en is null), ', ' order by id)
   from consentimientos where tipo = 'ubicacion'),
  '2026-10 vigente=false, 2026-11 vigente=true',
  'una versión nueva del texto cierra la anterior y queda en el historial');

select fn_revocar_consentimiento('ubicacion');
select test_cierto(
  not exists (select 1 from consentimientos where tipo = 'ubicacion' and revocado_en is null),
  'revocar cierra el consentimiento vigente');
select fn_revocar_consentimiento('ubicacion');
select fn_revocar_consentimiento('movimiento');

select test_falla(
  $$select fn_otorgar_consentimiento('contactos', '2026-10')$$, null,
  'solo existen los tipos de dato del PLAN');
select test_falla(
  $$select fn_otorgar_consentimiento('uso_apps', '')$$, null,
  'la versión del texto es obligatoria');
select test_falla(
  $$insert into consentimientos (usuario_id, tipo, version_texto)
    values ('11111111-1111-1111-1111-111111111111', 'movimiento', 'x')$$, null,
  'la app no inserta consentimientos: las fechas las pone el servidor');
select test_falla(
  $$update consentimientos set revocado_en = null$$, null,
  'la app no reabre un consentimiento revocado');
select test_falla(
  $$delete from consentimientos$$, null,
  'la app no borra el historial de consentimientos');

-- Beto -----------------------------------------------------------------------
select test_como('authenticated', '22222222-2222-2222-2222-222222222222');

select test_igual((select count(*) from consentimientos)::text, '0', 'nadie ve los consentimientos de otro');
select fn_revocar_consentimiento('uso_apps');

reset role;
select test_cierto(
  exists (select 1 from consentimientos
          where usuario_id = '11111111-1111-1111-1111-111111111111'
            and tipo = 'uso_apps' and revocado_en is null),
  'revocar solo afecta a los consentimientos propios');

-- Sin sesión -----------------------------------------------------------------
select test_como('authenticated');
select test_falla(
  $$select fn_otorgar_consentimiento('uso_apps', '2026-10')$$, 'no_autenticado',
  'sin usuario en el JWT no se otorga nada');

select test_como('anon');
select test_falla(
  $$select fn_otorgar_consentimiento('uso_apps', '2026-10')$$, null,
  'anon no puede ejecutar fn_otorgar_consentimiento');
select test_falla($$select * from perfiles$$, null, 'anon no lee perfiles');
select test_falla($$select * from consentimientos$$, null, 'anon no lee consentimientos');

select test_ok('perfiles y consentimientos');
rollback;
