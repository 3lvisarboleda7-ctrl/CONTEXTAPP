# Catálogo inicial de apps críticas (J3)

**Responsable:** Juan. **Revisión y aplicación:** Elvis. Preparado el 11/10/2026; estado actualizado el 13/10 para la entrega del 13/10.

La tabla ya existe en `0003_catalogo_apps.sql`. La nueva migración carga nueve apps públicas y conserva el esquema, los permisos y la RLS. Repetir el SQL no duplica filas y no actualiza filas idénticas. Se creó el archivo mediante `supabase migration new catalogo_inicial_apps_criticas`.

## Paquetes contrastados con Google Play

| App | Paquete oficial | Categoría | Evidencia pública |
|---|---|---|---|
| Banca Móvil BCP | `com.bcp.bank.bcp` | banca | [Ficha de BCP](https://play.google.com/store/apps/details?id=com.bcp.bank.bcp) |
| Interbank APP | `pe.com.interbank.mobilebanking` | banca | [Ficha de Interbank Perú](https://play.google.com/store/apps/details?id=pe.com.interbank.mobilebanking) |
| BBVA Perú | `com.bbva.nxt_peru` | banca | [Ficha de BBVA Perú](https://play.google.com/store/apps/details?id=com.bbva.nxt_peru) |
| Scotiabank Perú | `pe.com.scotiabank.blpm.android.client` | banca | [Ficha de Scotiabank](https://play.google.com/store/apps/details?id=pe.com.scotiabank.blpm.android.client) |
| Nueva BanBif App | `pe.com.banbif.pnappmobile` | banca | [Ficha de BanBif](https://play.google.com/store/apps/details?id=pe.com.banbif.pnappmobile) |
| Banco de la Nación | `pe.com.bn.app.bancodelanacion` | banca | [Ficha del BN](https://play.google.com/store/apps/details?id=pe.com.bn.app.bancodelanacion) |
| Caja Huancayo | `com.cajahuancayo.cajahuancayo.appcajahuancayo` | banca | [Ficha de Caja Huancayo](https://play.google.com/store/apps/details?id=com.cajahuancayo.cajahuancayo.appcajahuancayo) |
| Yape | `com.bcp.innovacxion.yapeapp` | billetera | [Ficha de Yape](https://play.google.com/store/apps/details?id=com.bcp.innovacxion.yapeapp) |
| Bim | `com.pdp.bim` | billetera | [Ficha de Bim](https://play.google.com/store/apps/details?id=com.pdp.bim) |

Las nueve filas llevan `es_critica = true`. La ficha pública verifica el identificador publicado; **la validación con ADB sigue pendiente** y no se reemplaza por esta consulta.

Plin se ofrece dentro de apps bancarias: no se inventa un paquete independiente. Véase [BBVA Perú](https://www.bbva.pe/personas/servicios-digitales/funcionalidad-app-bbva.html). Tunki/izipayYA y otras cajas pueden añadirse tras confirmar su ficha oficial y el paquete instalado.

## Apps comunes, no críticas (`0018_catalogo_apps_comunes.sql`)

Decisión F del 06/11: sobre todo redes sociales, más mensajería y las que permiten separar correo, navegador y entretenimiento. Sin ellas, WhatsApp e Instagram caían juntas en `redes`, el 66 % de los usos. Todas llevan `es_critica = false`: cada participante puede marcarlas. Paquetes contrastados el 06/11 con su ficha de Google Play para Perú (`hl=es&gl=PE`).

| Categoría | Apps | Paquetes |
|---|---|---|
| redes | Facebook, Instagram, TikTok, X, Threads, Snapchat, Pinterest, LinkedIn | `com.facebook.katana`, `com.instagram.android`, `com.zhiliaoapp.musically` y `com.ss.android.ugc.trill` (TikTok publica los dos según la región), `com.twitter.android`, `com.instagram.barcelona`, `com.snapchat.android`, `com.pinterest`, `com.linkedin.android` |
| mensajeria | WhatsApp, WhatsApp Business, Messenger, Telegram | `com.whatsapp`, `com.whatsapp.w4b`, `com.facebook.orca`, `org.telegram.messenger` |
| entretenimiento | YouTube | `com.google.android.youtube` |
| correo | Gmail | `com.google.android.gm` |
| navegador | Google Chrome | `com.android.chrome` |

Lo que conviene saber:

- **No necesita APK:** la app descarga el catálogo en cada sincronización.
- **Los usos anteriores no cambian:** conservan la categoría de Android y su *hash*, que no se puede revertir. Por eso conviene aplicarlo cuanto antes.
- **Nombres en claro:** desde que una app entra aquí, su nombre viaja en claro, como permite el consentimiento para las «apps comunes». No se agregan apps de salud, religión o citas.
- **El modelo no cambia de regla:** usa la categoría, nunca el paquete ni su *hash*.
- **Límite conocido de la APK actual:** quien ya marcó una de estas apps como crítica en su celular la conserva marcada, pero no puede desmarcarla, porque la app solo la quita del servidor. Se corrige en la próxima APK.

## Comprobación que debe realizar Juan

Con un celular propio que ya tenga esas apps, activar depuración USB, conectarlo y autorizar la computadora. Ejecutar:

```powershell
adb devices
adb shell pm list packages -3
```

Contrastar cada identificador de la tabla con el resultado; completar los que falten en otros celulares del equipo. No instalar apps bancarias solo para la prueba ni iniciar sesiones financieras. La lista personal completa no se sube al repositorio: registrar únicamente los paquetes públicos confirmados, fecha y versión de Android, sin seriales ni identidad del participante.

Confirmar la línea completa `package:<paquete oficial>`, no solo un prefijo. Si no está instalada, dejarla pendiente.

| App | Fecha ADB | Android / celular de prueba | Paquete confirmado |
|---|---|---|---|
| BCP | 27/10/2026 | Android 12 (MIUI 13), Xiaomi Redmi 9 | `package:com.bcp.bank.bcp` |
| Interbank | — | — | Pendiente |
| BBVA | — | — | Pendiente |
| Scotiabank | — | — | Pendiente |
| BanBif | — | — | Pendiente |
| Banco de la Nación | — | — | Pendiente |
| Caja Huancayo | — | — | Pendiente |
| Yape | — | — | Pendiente |
| Bim | — | — | Pendiente |

- [ ] Nueve paquetes comprobados con ADB (1 de 9 el 27/10: BCP). Ese día las nueve fichas de Google Play (`details?id=<paquete>&gl=PE`) respondieron 200 con el nombre esperado; los ocho restantes se confirman cuando aparezcan instalados en un celular del equipo.
- [x] Elvis revisa el SQL y el resultado de las pruebas (la suite SQL pasa completa el 25/10).
- [x] Juan carga el SQL manualmente en dev; se comprueban nueve filas críticas el 13/10.
- [x] Elvis registra la migración en el historial de dev el 27/10.
- [x] Elvis la aplica en `contextapp` (recolección) el 27/10: nueve filas críticas, migración registrada.

Archivo: [migración del catálogo inicial](../supabase/migrations/20261012043605_catalogo_inicial_apps_criticas.sql). Prueba: [11_catalogo_inicial.sql](../supabase/tests/11_catalogo_inicial.sql). La suite de catálogo existente aísla sus cinco filas dentro de una transacción con `ROLLBACK` para que la carga inicial no altere sus conteos.

## Estado de aplicación verificado el 13/10

La migración está en `main` del fork. **Juan ejecutó su SQL desde el editor de contextapp dev.** Una consulta de lectura confirmó nueve filas y nueve valores `es_critica = true`. El evento de Yape `seq = 871`, revisado por separado, contiene el paquete esperado y `esCritica = true`. Eso acredita clasificación en ese evento, no la validación ADB de los nueve paquetes.

La carga desde SQL Editor no registró el archivo como migración aplicada: el historial de dev todavía contiene solo `0001` a `0013`. Elvis revisa y coordina su registro con la CLI. El SQL admite repetirse sin duplicar filas, siempre que se aplique el mismo archivo.

Después se coordina su aplicación en `contextapp`, el proyecto de recolección. La comprobación en los celulares con ADB sigue pendiente. El asistente solo realizó consultas de lectura y no modificó ninguna base remota.

## Aplicación en recolección, 27/10

Elvis ejecutó el mismo SQL desde el SQL Editor de `contextapp` y anotó la versión `20261012043605` en `supabase_migrations.schema_migrations` de los dos proyectos. `select count(*) from catalogo_apps where es_critica` devuelve 9 en el real, y `supabase migration list` contra dev ya muestra la migración como aplicada. Sigue pendiente solo la comprobación con ADB: si un paquete resulta distinto, la corrección va en una migración nueva, no editando esta.
