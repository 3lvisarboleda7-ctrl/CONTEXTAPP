# Workflows de CI/CD

**Dueño:** Elvis. GitHub Actions solo ejecuta los `.yml` de esta carpeta; este README es solo referencia. El flujo de ramas está en el [README principal](../../README.md#ramas-y-flujo-de-trabajo).

| Workflow | Origen | Cuándo corre | Qué hace |
|---|---|---|---|
| `apk.yml` | Heredado, adaptado a flavors. **Sin cambios en la v2** | PR, merge a `main` o `recoleccion` que toque `mobile/` o `contracts/`; manual | PR: `flutter analyze` + `flutter test`. Merge a `main`: APK **dev**. Merge a `recoleccion`: APK **recoleccion**. Publica la release `<rama>-latest` y avisa en `app_config` del proyecto que corresponde |
| `supabase-sql.yml` | Heredado. **Sin cambios** | PR, merge que toque `supabase/`; manual | Aplica las migraciones sobre una base limpia (`supabase/postgres`, la misma versión que los proyectos) y corre `supabase/tests/` con `ROLLBACK`. No usa secretos |
| `supabase-keepalive.yml` | Heredado. **Sin cambios** | Todos los días a las 07:00 (Lima); manual | `select now()` en cada proyecto para que el plan gratuito no los pause |
| `permisos.yml` | Nuevo, **hecho** | PR y push a `main` o `recoleccion` que toque `mobile/android/` | Compara los permisos del manifiesto con la lista congelada y **falla** si se agregó, se quitó uno o apareció `QUERY_ALL_PACKAGES` |
| `contratos.yml` | Nuevo, **hecho** | PR y push que toque `contracts/` | Valida los ejemplos contra los JSON Schema en las dos capas, exige que cada schema tenga ejemplos, que los inválidos sigan siendo rechazados y que cada tipo del outbox tenga su schema |
| `backend.yml` | Nuevo, **hecho** | PR y push que toque `backend/`, `contracts/`, las migraciones o la topología | `ruff` + unitarias, y el flujo completo contra RabbitMQ y una base con la misma imagen de Supabase y las migraciones aplicadas. Además comprueba que `lanzador_fase1.py` arranca de verdad |
| `ml.yml` | **Nuevo (S5)** | PR que toque `ml/` o `mobile/android/**/inferencia/` | Pruebas del pipeline + **paridad Python–Kotlin** sobre los 200 vectores de `ml/paridad/`, con tolerancia < 1e-4 |

**Minutos de Actions:** en un repo privado gratuito hay 2000 minutos al mes. Una APK tarda unos 10 minutos y cada PR unos 3. Por eso los workflows solo corren cuando el cambio toca su carpeta, y la APK se compila una sola vez por merge.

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
| `SUPABASE_SERVICE_ROLE_KEY` / `_DEV` | Mismo lugar → **Secret key** (`sb_secret_…`) o, en la pestaña *Legacy*, `service_role`. Las dos formas funcionan |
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

La primera vez se descarga a mano desde *Releases*: `main-latest` para ContextApp Dev y `recoleccion-latest` para ContextApp, el archivo `…-arm64-v8a.apk`. Después, la app avisa sola cuando hay una versión nueva, con `app_config` (migración `0006`) y el servicio de actualización heredado en `mobile/`.

Para la clase del 13/10, el QR apunta a la descarga de `recoleccion-latest`. Conviene probarlo desde un celular que no tenga acceso al repo: si el repo es privado, el enlace de *Releases* no se abre sin sesión, y hay que usar un enlace corto a un archivo público o repartir la APK por otro medio. **Hay que verificarlo antes de la clase, no en la clase.**
