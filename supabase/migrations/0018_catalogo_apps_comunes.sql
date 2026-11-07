-- ============================================================================
-- 0018 · Apps comunes en el catálogo (decisión F, 06/11; hallazgo M1)
--
-- Con solo 9 apps de banca y billetera, el resto usa la categoría que declara
-- Android: WhatsApp e Instagram caían juntas en `redes`, y `mensajeria`,
-- `correo` y `navegador` no podían aparecer nunca.
--
-- Ninguna es crítica para todos: cada participante puede marcarlas. Entrar al
-- catálogo hace que su nombre viaje en claro, como permite el consentimiento
-- para las «apps comunes». Por eso solo van apps de uso general, y ninguna de
-- salud, religión o citas (PLAN §7.2).
--
-- No necesita APK: la app descarga el catálogo en cada sincronización. Los usos
-- anteriores conservan la categoría de Android y su hash, que no se puede
-- revertir. Las variables del modelo usan la categoría, nunca el paquete.
--
-- Paquetes contrastados con Google Play Perú el 06/11: ver
-- docs/CATALOGO_APPS_CRITICAS.md. TikTok publica dos paquetes según la región.
-- ============================================================================

insert into public.catalogo_apps (paquete, nombre, categoria, es_critica)
values
  ('com.facebook.katana', 'Facebook', 'redes', false),
  ('com.instagram.android', 'Instagram', 'redes', false),
  ('com.zhiliaoapp.musically', 'TikTok', 'redes', false),
  ('com.ss.android.ugc.trill', 'TikTok', 'redes', false),
  ('com.twitter.android', 'X', 'redes', false),
  ('com.instagram.barcelona', 'Threads', 'redes', false),
  ('com.snapchat.android', 'Snapchat', 'redes', false),
  ('com.pinterest', 'Pinterest', 'redes', false),
  ('com.linkedin.android', 'LinkedIn', 'redes', false),
  ('com.whatsapp', 'WhatsApp', 'mensajeria', false),
  ('com.whatsapp.w4b', 'WhatsApp Business', 'mensajeria', false),
  ('com.facebook.orca', 'Messenger', 'mensajeria', false),
  ('org.telegram.messenger', 'Telegram', 'mensajeria', false),
  ('com.google.android.youtube', 'YouTube', 'entretenimiento', false),
  ('com.google.android.gm', 'Gmail', 'correo', false),
  ('com.android.chrome', 'Google Chrome', 'navegador', false)
on conflict (paquete) do update
set nombre = excluded.nombre,
    categoria = excluded.categoria,
    es_critica = excluded.es_critica
where (catalogo_apps.nombre, catalogo_apps.categoria, catalogo_apps.es_critica)
  is distinct from (excluded.nombre, excluded.categoria, excluded.es_critica);
