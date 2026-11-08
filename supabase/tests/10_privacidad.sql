-- Derechos del participante (0010): acceso, cancelación y oposición.
--
-- Son las tres cosas que el consentimiento promete (PLAN §6.3, punto 6). Si
-- alguna de estas pruebas falla, el texto que firman los participantes dice
-- algo que el servidor no cumple.
begin;

select test_usuario('11111111-1111-1111-1111-111111111111');
select test_usuario('22222222-2222-2222-2222-222222222222');
-- Abre un simulacro más abajo: solo se puede en los días 24 a 30 (0021).
select test_dia_de_recoleccion('11111111-1111-1111-1111-111111111111', 24);

-- Oposición: revocar avisa al bus --------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');

reset role;
select test_cierto(
  exists (select 1 from eventos_entrada
          where tipo = 'pe.uni.contextapp.consentimiento.cambiado.v1'
            and sobre -> 'data' ->> 'tipo' = 'uso_apps'
            and sobre -> 'data' ->> 'vigente' = 'true'),
  'otorgar publica consentimiento.cambiado con vigente = true');
select test_cierto(
  (select sobre ->> 'source' = '/contextapp/supabase' from eventos_entrada
   where tipo = 'pe.uni.contextapp.consentimiento.cambiado.v1' limit 1),
  'el evento del servidor sale con source /contextapp/supabase');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
reset role;
select test_igual(
  (select count(*) from eventos_entrada
   where tipo = 'pe.uni.contextapp.consentimiento.cambiado.v1')::text,
  '1',
  'otorgar lo ya vigente no vuelve a avisar: no hubo cambio');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_revocar_consentimiento('uso_apps');
select fn_revocar_consentimiento('uso_apps');
reset role;
select test_igual(
  (select count(*) from eventos_entrada
   where tipo = 'pe.uni.contextapp.consentimiento.cambiado.v1'
     and sobre -> 'data' ->> 'vigente' = 'false')::text,
  '1',
  'revocar avisa una vez; pulsar "Revocar" dos veces no manda dos avisos');

-- Acceso: fn_exportar_datos ---------------------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_otorgar_consentimiento('uso_apps', '2026-10');
select fn_otorgar_consentimiento('ubicacion', '2026-10');
select fn_otorgar_consentimiento('perfil', '2026-10');
select fn_otorgar_consentimiento('simulacros', '2026-10');
insert into perfil_participante (participante_id, rango_edad, estado_civil, rango_ingresos, ocupacion)
values ('11111111-1111-1111-1111-111111111111', '25-34', 'soltero', '2501_5000', 'ambos');
insert into apps_criticas_participante (paquete) values ('com.inversiones.propia');
insert into simulacros (escenario) values ('A');

select test_como('service_role');
insert into ubicaciones (participante_id, evento_id, capturado_en, latitud, longitud)
values ('11111111-1111-1111-1111-111111111111', gen_random_uuid(),
        '2026-10-20T08:15:00-05:00', -12.0464, -77.0428);

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

-- El perfil se entrega aunque la app no pueda leer la tabla (0002): el derecho
-- de acceso de la Ley 29733 está por encima de esa restricción.
select test_igual(
  fn_exportar_datos() -> 'perfil' ->> 'rango_ingresos',
  '2501_5000',
  'la copia incluye el perfil, que por RLS la app no puede leer');

select test_igual(
  jsonb_array_length(fn_exportar_datos() -> 'appsCriticas')::text, '1',
  'la copia incluye las apps críticas propias');
select test_igual(
  jsonb_array_length(fn_exportar_datos() -> 'simulacros')::text, '1',
  'y los simulacros');

-- Coordenadas a 3 decimales: una exportación no deja un historial detallado
-- fuera del servidor.
select test_igual(
  fn_exportar_datos() -> 'ubicaciones' -> 0 ->> 'latitud',
  '-12.046',
  'las coordenadas de la copia van a 3 decimales, no a 4');

-- 0016: el grueso del histórico está en la PC, y la copia tiene que decirlo.
select test_cierto(
  fn_exportar_datos() ->> 'aviso' like '%computadora del equipo%',
  'la copia avisa que el historial está en la PC y cómo pedirlo');
select test_igual(
  (select k from jsonb_object_keys(fn_exportar_datos()) k limit 1),
  'aviso',
  'el aviso es lo primero que se lee en la pantalla de la copia');

select test_cierto(
  (fn_exportar_datos() -> 'participante' -> 'id') is null,
  'la copia no repite el uuid interno: el participante ya es su sesión');

select test_como('authenticated', '22222222-2222-2222-2222-222222222222');
select test_cierto(
  (fn_exportar_datos() -> 'perfil') = 'null'::jsonb
    and jsonb_array_length(fn_exportar_datos() -> 'simulacros') = 0,
  'cada uno exporta lo suyo y nada de lo ajeno');

-- Cancelación: fn_retirar_participante ---------------------------------------
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');

-- Un evento que ya salió y otro todavía pendiente.
select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"sesionId": "s1"}',
  '0b000000-0000-4000-8000-000000000001'));
-- eventos_entrada no da grants ni a service_role: el relay entra como
-- postgres, dueño de la tabla. Por eso aquí va reset role y no service_role.
reset role;
update eventos_entrada set publicado_en = now()
where id = '0b000000-0000-4000-8000-000000000001';
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_publicar_evento(test_sobre('uso.registrado.v1', '{"sesionId": "s2"}',
  '0b000000-0000-4000-8000-000000000002'));

select fn_retirar_participante();

reset role;
select test_cierto(
  (select retirado_en is not null from participantes
   where id = '11111111-1111-1111-1111-111111111111'),
  'queda la marca de retiro');
select test_cierto(
  not exists (select 1 from eventos_entrada
              where id = '0b000000-0000-4000-8000-000000000002'),
  'lo que no había salido del outbox se borra: ya no hay consentimiento que lo respalde');
select test_cierto(
  exists (select 1 from eventos_entrada
          where id = '0b000000-0000-4000-8000-000000000001'),
  'lo ya publicado no se borra aquí: lo borran los consumidores con el evento');
select test_cierto(
  not exists (select 1 from consentimientos
              where participante_id = '11111111-1111-1111-1111-111111111111'
                and revocado_en is null),
  'se cierran todos sus consentimientos');
select test_cierto(
  exists (select 1 from eventos_entrada
          where tipo = 'pe.uni.contextapp.participante.retirado.v1'
            and participante_id = '11111111-1111-1111-1111-111111111111'),
  'se publica participante.retirado para la coreografía de borrado');

select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
select fn_retirar_participante();
reset role;
select test_igual(
  (select count(*) from eventos_entrada
   where tipo = 'pe.uni.contextapp.participante.retirado.v1')::text,
  '1',
  'retirarse dos veces no emite dos eventos');

-- Sin sesión -----------------------------------------------------------------
select test_como('authenticated');
select test_falla($$select fn_exportar_datos()$$, 'no_autenticado',
  'sin usuario en el JWT no se exporta nada');
select test_falla($$select fn_retirar_participante()$$, 'no_autenticado',
  'ni se retira a nadie');

select test_como('anon');
select test_falla($$select fn_exportar_datos()$$, null, 'anon no exporta datos');
select test_falla($$select fn_retirar_participante()$$, null, 'anon no retira participantes');

select test_ok('derechos del participante');
rollback;
