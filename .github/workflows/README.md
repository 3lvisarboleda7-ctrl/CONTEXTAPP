# Workflows de CI/CD

**Dueño:** Elvis. GitHub Actions solo ejecuta los `.yml` de esta carpeta; este README es solo referencia. El flujo de ramas está en el [README principal](../../README.md#ramas-y-flujo-de-trabajo).

| Workflow | Origen | Cuándo corre | Qué hace |
|---|---|---|---|
| `apk.yml` | Heredado, adaptado a flavors. **La distribución cambió en la v2** (issue #20) | PR para cambios de app, contratos o flujo de APK. Publicación automática al integrar cambios publicables a `main` o `recoleccion`. Ejecución manual disponible | PR: `flutter analyze` + `flutter test`. La publicación automática excluye documentación, pruebas y ejemplos de contratos. Merge publicable a `main`: APK **dev**. Merge publicable a `recoleccion`: APK **recoleccion**. La release `<rama>-latest` queda en GitHub y la APK pública en Supabase, donde `app_config` anuncia la versión |
| `supabase-sql.yml` | Heredado. **Sin cambios** | PR, merge que toque `supabase/`; manual | Aplica las migraciones sobre una base limpia (`supabase/postgres`, la misma versión que los proyectos) y corre `supabase/tests/` con `ROLLBACK`. No usa secretos |
| `supabase-keepalive.yml` | Heredado. **Sin cambios** | Todos los días a las 07:00 (Lima); manual | `select now()` en cada proyecto para que el plan gratuito no los pause |
| `permisos.yml` | Nuevo, **hecho** | PR y push a `main` o `recoleccion` que toque `mobile/android/` | Compara los permisos del manifiesto con la lista congelada y **falla** si se agregó, se quitó uno o apareció `QUERY_ALL_PACKAGES` |
| `contratos.yml` | Nuevo, **hecho** | PR y push que toque `contracts/` | Valida los ejemplos contra los JSON Schema en las dos capas, exige que cada schema tenga ejemplos, que los inválidos sigan siendo rechazados y que cada tipo del outbox tenga su schema |
| `backend.yml` | Nuevo, **hecho** | PR y push que toque `backend/`, `contracts/`, las migraciones o la topología | `ruff` + unitarias, y el flujo completo contra RabbitMQ y una base con la misma imagen de Supabase y las migraciones aplicadas. Además comprueba que `lanzador_fase1.py` arranca de verdad |
| `kotlin.yml` | Nuevo (07/11) | PR y push a `main` o `recoleccion` que toque `mobile/android/`, el `pubspec` o `ml/paridad/features_demo.json`; manual | Las pruebas JVM de la app con el flavor dev (`src/test` y `src/testDev`): captura, política del launcher y paridad de `Features.kt` con `features.py` (M7). Va aparte de `apk.yml` para que un cambio en `ml/paridad/` no compile ni publique una APK |
| `vigilar-recoleccion.yml` | Nuevo (07/11) | Al borrarse `recoleccion` (o la rama de prueba `prueba/vigilante-recoleccion`); manual con el nombre de la rama | Busca en el registro de actividad el commit que tenía e intenta recrearla con el `GITHUB_TOKEN`, que no dispara otros workflows: no publica ninguna APK. GitHub responde 403 si los workflows de esa rama difieren de los de `main`, lo normal en `recoleccion`; entonces el job sale en rojo y la issue (asignada a Elvis, siempre se abre) trae el commit y los comandos para restaurarla a mano con el workflow APK apagado. Existe porque `recoleccion` se borró el 07/11 y la protección de ramas no está en este plan |
| `reporte.yml` | Nuevo (11/11) | PR y push a `main` o `recoleccion` que toque `infra/reporte/`, cualquier `.ipynb` o el workflow; manual | Falla si algún `.ipynb` del repo tiene resultados guardados (serían datos de participantes), prueba las métricas por participante con datos sintéticos, ejecuta `participantes.ipynb` con ellos y arma el PDF con `reporte.py` en cinco escenarios (normal, todos en su día 1, alguien que terminó, nadie con día 1 y después del 15/12), con Liberation Serif, y revisa su texto con `revisar_pdf.py`. No usa secretos ni lee ninguna base |
| `infra.yml` | Nuevo (15/11) | PR y push a `main` o `recoleccion` que toque `infra/proyecto.ps1`, `infra/test_sesiones_caidas.sh` o el workflow; manual | Corre `infra/test_sesiones_caidas.sh`: el aviso de sesiones caídas de `proyecto.ps1` (S16), con un Postgres desechable en Docker y el mensaje con `pwsh`. No usa secretos ni toca Supabase |
| `ml.yml` | Nuevo, **hecho para el pipeline** | PR y push a `main` o `recoleccion` que toque `ml/` o el workflow; manual | Instala con `uv sync --locked`, ejecuta `ruff`, las pruebas con datos sintéticos, la paridad Python–ONNX CPU sobre 200 vectores y la ayuda de los comandos. La ejecución de esas referencias en Kotlin/Android sigue pendiente |

**Minutos de Actions:** la compilación de release tarda unos 10 minutos. Los cambios de documentación, pruebas y del propio workflow de APK se pueden revisar por PR sin publicar otra versión al fusionar.

## Por qué `permisos.yml` existe

Desde el 13/10 la rama `recoleccion` se instala en celulares de 20+ personas que firmaron un consentimiento por un conjunto concreto de permisos. Android permite que una actualización amplíe permisos **sin volver a preguntar** si pertenecen a un grupo ya concedido (Akanji et al. 2026). Un `ACCESS_FINE_LOCATION` que aparece en una actualización, sin consentimiento nuevo, es un problema legal, no un descuido técnico.

El workflow guarda la lista de [PLAN §11.2](../../docs/PLAN.md#112-permisos-congelados-antes-de-reclutar) y falla si el manifiesto de `recoleccion` no coincide. Si un cambio es realmente inevitable, el procedimiento es: actualizar la lista congelada **y** el texto del consentimiento con una versión nueva **en el mismo pull request**, para que la app vuelva a pedirlo.

## Secretos

*Settings → Secrets and variables → Actions → New repository secret*. Nunca se pegan en el chat ni en el repo.

| Secreto | De dónde sale |
|---|---|
| `SUPABASE_URL` | `https://yjzbktkovfjwdsxdmhst.supabase.co` |
| `SUPABASE_URL_DEV` | `https://lkuetwpkobgjukeekkyq.supabase.co` |
| `SUPABASE_PUBLISHABLE_KEY` / `_DEV` | Dashboard del proyecto → *Project Settings → API Keys* → **Publishable key** (`sb_publishable_…`) |
| `SUPABASE_SERVICE_ROLE_KEY` / `_DEV` | Mismo lugar → **Secret key** (`sb_secret_…`) o, en la pestaña *Legacy*, `service_role`. **Las dos funcionan**, también con Storage (comprobado contra dev el 12/10), siempre que la clave viaje además en `Authorization`: con solo `apikey`, Storage responde `400 headers must have required property 'authorization'`. `publicar_apk.sh` la manda en las dos |
| `SUPABASE_DB_URL` / `_DEV` | Botón **Connect** → *Direct* → **Session pooler** → URI, con `[YOUR-PASSWORD]` reemplazado. Los símbolos de la contraseña van codificados (`#` → `%23`, `$` → `%24`, `@` → `%40`, `/` → `%2F`) |
| `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD` | La clave de firma (ver abajo) |

`apk.yml` comprueba que `SUPABASE_URL` apunte al proyecto real y que `SUPABASE_URL_DEV` **no** apunte a él. Si alguien los cruza, falla antes de compilar: una APK `dev` escribiendo en el proyecto del dataset lo contaminaría con datos de prueba.

### Clave de firma (una sola vez, la genera Elvis)

Todas las APK deben firmarse con la misma clave. Si no, Android no instala una actualización encima de la anterior. En PowerShell, **fuera del repo**:

```powershell
New-Item -ItemType Directory -Force D:\3lvix\claves | Out-Null
keytool -genkeypair -v -keystore D:\3lvix\claves\contextapp-upload.jks -storetype PKCS12 `
  -alias contextapp -keyalg RSA -keysize 2048 -validity 10000
```

`keytool` pide una contraseña: esa es `ANDROID_KEYSTORE_PASSWORD`. El alias debe ser `contextapp`, porque lo usa `apk.yml`. Para copiar el `.jks` en base64 al portapapeles:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes('D:\3lvix\claves\contextapp-upload.jks')) | Set-Clipboard
```

y pegarlo como `ANDROID_KEYSTORE_BASE64`.

**Guardar el `.jks` y su contraseña en un gestor de contraseñas, con una copia aparte.** En la v2 esto es mucho más grave que en la v1: si se pierde durante la recolección, las APK nuevas no se podrán instalar encima de las viejas y habría que pedirle a **cada uno de los 20+ participantes** que desinstale, vuelva a instalar y vuelva a dar el consentimiento, perdiendo lo que el buffer no haya sincronizado. En la práctica, sería el fin del dataset.

## Instalar una APK

Hay dos sitios con dos públicos distintos, y conviene no confundirlos:

| Para quién | De dónde | Enlace |
|---|---|---|
| **El participante** | Bucket público `apk` del proyecto de esa rama | `…/storage/v1/object/public/apk/<rama>/ultima/ContextApp-<rama>-arm64-v8a.apk` |
| **El equipo** | *Releases* del repo (privado, hace falta sesión) | `main-latest`, `recoleccion-latest` |

El enlace del participante **no cambia nunca**, así que es el que va en el QR de la clase y el que se pasa por WhatsApp. Después de la primera instalación la app avisa sola cuando hay una versión nueva, con `app_config` (migración `0006`) y el servicio de actualización heredado en `mobile/`; para eso usa la URL **del commit**, no la de `ultima`, para entregar exactamente el binario que registró.

Esto era el [issue #20](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/issues/20): el aviso apuntaba a la release de GitHub y, como el repo es privado, al participante le llegaba un 404. Ya no hace falta probarlo a mano antes de cada clase: el paso *Publicar la APK y avisar a la app* **descarga el archivo sin ninguna credencial** y falla si no da 200, así que si el workflow está verde el enlace funciona para alguien de fuera.

### Si una APK sale rota

No hace falta recompilar ni esperar al CI. En el *SQL Editor* del proyecto, con el commit de la última versión que sí funcionaba:

```sql
select fn_apk_vigente('recoleccion', '<el sha del commit bueno>');
-- Para ver cuáles hay y de cuándo son:
select build_sha, abi, bytes, publicado_en from apk_publicadas
 where rama = 'recoleccion' order by publicado_en desc;
```

La app vuelve a ofrecer esa versión en cuanto alguien abra la pantalla de actualización. Funciona porque cada compilación se guarda en su propia ruta y nunca se sobrescribe; `publicar_apk.sh` conserva las 5 últimas de cada rama y no retira jamás la vigente.

La paridad de inferencia Kotlin/Android se verifica por separado en [paridad-android.yml](paridad-android.yml), sobre un emulador API 35. No valida las variables Kotlin ni la batería de los celulares físicos.
