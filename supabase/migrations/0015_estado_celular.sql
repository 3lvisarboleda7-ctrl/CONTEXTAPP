-- ============================================================================
-- 0015 · celular.muestreado.v1: batería y tipo de conexión (PLAN §7.1)
--
-- El consentimiento (docs/CONSENTIMIENTO.md, versión 2026-10) ya lista el
-- «Estado del celular: nivel de batería y tipo de conexión» entre lo que
-- recoge la app, pero la app no lo capturaba. Esta migración solo agrega el
-- tipo a la lista blanca de fn_publicar_evento.
--
-- Exige uso_apps: el consentimiento no le da una casilla propia, lo lista
-- junto a los datos de la app, y uso_apps es el único obligatorio. Revocarlo
-- detiene también este evento.
--
-- No necesita permisos nuevos en el celular: la batería se lee sin permiso y
-- el tipo de red con ACCESS_NETWORK_STATE, que el manifiesto fusionado ya
-- trae por WorkManager (permiso normal, concedido al instalar).
--
-- Va como 0015 porque 0014 (límite de eventos) entra en otro PR; el orden de
-- aplicación entre las dos no importa.
-- ============================================================================

insert into public.tipos_evento (tipo, desde_app, consentimiento) values
  ('pe.uni.contextapp.celular.muestreado.v1', true, 'uso_apps');
