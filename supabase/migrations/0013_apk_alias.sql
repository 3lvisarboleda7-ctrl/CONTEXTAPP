-- ============================================================================
-- 0013 · El historial de APK no guarda el alias del QR
--
-- Va aparte y no reescribiendo 0012 porque 0012 ya está aplicada en dev y en
-- el proyecto real, y la regla del repo desde 0011 es no rehacer migraciones
-- aplicadas: dev lo lleva por `supabase db push`, así que editarla dejaría el
-- archivo diciendo una cosa y la base otra.
--
-- Qué cambia. publicar_apk.sh publica cada APK dos veces:
--
--   <rama>/<commit>/...  inmutable, es lo que guarda app_config
--   <rama>/ultima/...    se sobrescribe, es lo que se imprime en el QR
--
-- El segundo no puede entrar en `apk_publicadas`: en cuanto se sobrescriba, el
-- sha256 guardado dejaría de describir lo que esa URL entrega, y saber qué
-- binario exacto pudo instalar cada participante es justo para lo que está el
-- historial. El check lo vuelve imposible en vez de dejarlo a la disciplina de
-- quien edite el script.
-- ============================================================================

alter table public.apk_publicadas
  drop constraint apk_publicadas_url_check;

alter table public.apk_publicadas
  add constraint apk_publicadas_url_check check (
    url ~ '^https://.+/storage/v1/object/public/apk/'
    and url !~ '/ultima/'
  );
