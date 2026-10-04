# Workflows de CI/CD

**Dueño:** Elvis. GitHub Actions solo ejecuta los `.yml` de esta carpeta; este README es solo referencia. El flujo de ramas está en el [README principal](../../README.md#ramas-y-flujo-de-trabajo).

| Workflow | Origen | Cuándo corre | Qué hace |
|---|---|---|---|
| `apk.yml` | Heredado, adaptado a flavors | PR, merge a `main` o `recoleccion` que toque `mobile/` o `contracts/`; manual | PR: `flutter analyze` + `flutter test`. Merge a `main`: APK **dev**. Merge a `recoleccion`: APK **recoleccion**. Publica la release `<rama>-latest` y avisa en `app_config` del proyecto que corresponde |
| `supabase-sql.yml` | Heredado | PR, merge que toque `supabase/`; manual | Aplica las migraciones sobre una base limpia (`supabase/postgres`, la misma versión que los proyectos) y corre `supabase/tests/` con `ROLLBACK`. No usa secretos |
| `supabase-keepalive.yml` | Heredado, adaptado a dos proyectos | Todos los días a las 07:00 (Lima); manual | `select now()` en cada proyecto para que el plan gratuito no los pause |
| `backend.yml` | Nuevo (semana 3) | — | `ruff` + `pytest` + integración con RabbitMQ y Postgres reales |
| `contratos.yml` | Nuevo (semana 1–2) | — | Valida los ejemplos de `contracts/ejemplos/` contra los JSON Schema |

**Minutos de Actions:** en un repo privado gratuito hay 2000 minutos al mes. Una APK tarda unos 10 minutos y cada PR unos 3. Por eso los workflows solo corren cuando el cambio toca su carpeta, y la APK se compila una sola vez por merge.

## Secretos

*Settings → Secrets and variables → Actions → New repository secret*. Nunca se pegan en el chat ni en el repo.

| Secreto | De dónde sale |
|---|---|
| `SUPABASE_URL` | `https://yjzbktkovfjwdsxdmhst.supabase.co` |
| `SUPABASE_URL_DEV` | `https://lkuetwpkobgjukeekkyq.supabase.co` |
| `SUPABASE_PUBLISHABLE_KEY` / `_DEV` | Dashboard del proyecto → *Project Settings → API Keys* → **Publishable key** (`sb_publishable_…`) |
| `SUPABASE_SERVICE_ROLE_KEY` / `_DEV` | Mismo lugar → **Secret key** (`sb_secret_…`) o, en la pestaña *Legacy*, `service_role`. Las dos formas funcionan |
| `SUPABASE_DB_URL` / `_DEV` | Botón **Connect** → *Direct* → **Session pooler** → URI, con `[YOUR-PASSWORD]` reemplazado. Los símbolos de la contraseña van codificados (`#` → `%23`, `$` → `%24`, `@` → `%40`, `/` → `%2F`) |
| `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD` | La clave de firma (ver abajo) |

`apk.yml` comprueba que `SUPABASE_URL` apunte al proyecto real y que `SUPABASE_URL_DEV` **no** apunte a él. Si alguien los cruza, falla antes de compilar.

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

**Guardar el `.jks` y su contraseña en un gestor de contraseñas, con una copia aparte.** Si se pierde durante la recolección, las APK nuevas no se podrán instalar encima de las viejas. Habría que desinstalar la app en los tres celulares y se perdería lo que el buffer no haya sincronizado.

## Instalar una APK

La primera vez se descarga a mano desde *Releases*: `main-latest` para ContextApp Dev y `recoleccion-latest` para ContextApp, el archivo `…-arm64-v8a.apk`. Después, la app avisa sola cuando hay una versión nueva. Para eso necesita la tabla `app_config` (migración `0009`) y el servicio de actualización heredado en `mobile/`. Hasta que existan, el workflow publica la APK y deja una advertencia.
