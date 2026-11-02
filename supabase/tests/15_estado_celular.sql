-- celular.muestreado.v1 (0015): entra con el consentimiento de uso de apps y
-- solo con él.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

select test_falla(
  $$select fn_publicar_evento(test_sobre('celular.muestreado.v1',
      '{"bateriaPct": 64, "cargando": true, "ahorroEnergia": false, "red": "wifi"}'))$$,
  'sin_consentimiento',
  'sin el consentimiento de uso de apps no se acepta el estado del celular');

select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_publicar_evento(test_sobre('celular.muestreado.v1',
  '{"bateriaPct": 64, "cargando": true, "ahorroEnergia": false, "red": "wifi"}',
  '0f000000-0000-4000-8000-000000000001'));

reset role;
select test_cierto(
  exists (select 1 from eventos_entrada where id = '0f000000-0000-4000-8000-000000000001'),
  'con uso_apps, el estado del celular entra al outbox');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_revocar_consentimiento('uso_apps');
select test_falla(
  $$select fn_publicar_evento(test_sobre('celular.muestreado.v1',
      '{"bateriaPct": 20, "cargando": false, "ahorroEnergia": true, "red": "movil"}'))$$,
  'sin_consentimiento',
  'revocar el uso de apps detiene también el estado del celular');

select test_ok('estado del celular');
rollback;
