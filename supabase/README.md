# supabase/ — la autoridad del sistema

**Dueño:** Elvis. Regla: **el celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad ([PLAN §7](../docs/PLAN.md#7-datos-qué-se-captura-y-cómo-se-protege)).

```
supabase/
├── migrations/      # 0001…, en orden
├── publicar_apk.sh  # sube la APK al bucket publico y mueve el aviso de la app
└── tests/           # 01…NN_*.sql + ejecutar.sh (heredado: cada suite corre dentro de ROLLBACK)
```

`config.toml` ya está generado (`supabase init`).

## Proyectos

Hay **dos proyectos**, los dos en São Paulo (`sa-east-1`) con Postgres 17. Las mismas migraciones se aplican a ambos: primero a dev, luego a recolección.

| Proyecto | Ref | URL | Lo usa |
|---|---|---|---|
| `contextapp` | `yjzbktkovfjwdsxdmhst` | https://yjzbktkovfjwdsxdmhst.supabase.co | *Flavor* `recoleccion` y el relay de la PC: **es el dataset** |
| `contextapp-dev` (en el dashboard: "contextapp dev") | `lkuetwpkobgjukeekkyq` | https://lkuetwpkobgjukeekkyq.supabase.co | *Flavor* `dev` y las pruebas |

Ambos deben tener *Enable automatic RLS* activado y *Automatically expose new tables* desactivado. Igual, cada migración activa RLS y da sus permisos (`grant`) de forma explícita, para no depender de esas casillas.

**Sesiones (S16 en [HALLAZGOS](../docs/HALLAZGOS.md)):** en **Authentication → Sessions**, la detección de tokens robados queda activada y el *Refresh token reuse interval* en **300** s, el máximo que acepta el panel, no en los 10 s de fábrica. Pasado el intervalo, Supabase revoca la sesión entera cuando la app presenta un token de dos o más renovaciones atrás, y el celular deja de enviar. Con 300 s se habrían evitado 2 de las 8 caídas medidas; el resto se arregla en la app. Dev desde el 14/11 y real desde el 15/11. Se pone en el panel: `supabase/config.toml` lo refleja, pero no se empuja con `config push`, que sobrescribiría toda la configuración de Auth.

**Desde la v2, el proyecto real contiene datos personales de terceros**: ubicación de ~20 personas durante 34 días, más su perfil (edad, estado civil, ingresos). Deja de ser "la base del proyecto" y pasa a ser un activo bajo la Ley 29733, con obligación de notificar un incidente en 48 h (D.S. 016-2024-JUS, art. 34).

## Acceso para el equipo

Cada integrante entra con **su propia cuenta** de Supabase. Nunca se comparten, ni por el repo ni por chat, la sesión de la CLI, la contraseña de la base ni las claves secretas (`secret` o `service_role`): dan control total sobre datos personales del dataset, aunque el repo sea privado. Las claves secretas solo existen en `infra/.env` de la PC del equipo y en los secretos de GitHub.

### 1. Invitación (la hace Elvis, una vez por persona)

Dashboard → organización → *Team* → *Invite member* → correo del integrante, con rol **Developer** (puede trabajar en los proyectos, pero no borrarlos ni cambiar la organización).

### 2. Qué necesita cada uno

| Para qué | Qué se necesita | CLI |
|---|---|---|
| Que la app `dev` hable con Supabase (Steven) | URL y clave **publishable** de `contextapp-dev` | No |
| Ver tablas, datos o logs | Solo el dashboard | No |
| Escribir o probar SQL: migraciones, `catalogo_apps`, pruebas | Pasos 3 y 4 | Sí |
| Exportar datos para el modelo (Juan) | Paso 4 y leer desde las vistas, nunca de las tablas crudas | Sí |

### 3. Clave publishable (para la app)

En el dashboard de `contextapp-dev` → *Project Settings → API Keys* → **Publishable key** (`sb_publishable_…`). Es pública por diseño: va dentro del APK y la protege RLS. Aun así no se sube al repo; la app la recibe al compilar con `--dart-define`, igual que en el CI. La del proyecto real (`contextapp`) solo la usa el CI para el *flavor* `recoleccion`.

### 4. Supabase CLI (solo para SQL)

La CLI no está en winget. En PowerShell (sin administrador):

```powershell
$dir = "$env:LOCALAPPDATA\supabase-cli"
New-Item -ItemType Directory -Force $dir | Out-Null
Invoke-WebRequest https://github.com/supabase/cli/releases/latest/download/supabase_windows_amd64.tar.gz -OutFile "$dir\cli.tar.gz"
tar -xzf "$dir\cli.tar.gz" -C $dir; Remove-Item "$dir\cli.tar.gz"
[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'User') + ";$dir", 'User')
```

Cerrar y volver a abrir VS Code. Después, en la terminal y desde la raíz del repo:

```powershell
supabase --version                                 # comprueba la instalación
supabase login                                     # abre el navegador; entra con TU cuenta
supabase link --project-ref lkuetwpkobgjukeekkyq   # enlaza con contextapp-dev; si pide la contraseña, dejar en blanco
supabase db push                                   # aplica supabase/migrations/ al proyecto enlazado
```

- El enlace se guarda en `supabase/.temp/`, que no se sube a git: cada uno enlaza en su PC.
- Se trabaja siempre enlazado a **dev**. Solo Elvis enlaza a recolección (`yjzbktkovfjwdsxdmhst`), para aplicar migraciones ya probadas en dev, y al terminar vuelve a enlazar dev.
- `supabase start` (una base local completa) necesita Docker Desktop.

## Migraciones

### El esquema se rehace para la v2

Las migraciones `0001`–`0006` eran del recomendador. **Se reescriben en vez de parchearse con un `0007`**, y la razón es una ventana que se cierra: dev tiene las seis aplicadas, el proyecto real **no tiene ninguna**, y **no existe todavía ningún dato de participante**. Rehacerlas deja el esquema como si la v2 hubiera sido el plan desde el inicio, en lugar de arrastrar `alter` y `drop` de tablas que nunca se usaron.

```powershell
supabase db reset     # en DEV: borra y vuelve a aplicar todas las migraciones
supabase db push      # luego, enlazado al proyecto real
```

> `db reset` **borra los datos del proyecto enlazado**. Es seguro solo mientras no haya datos de participantes, es decir, antes del 13/10. Después del primer participante instalado, cualquier cambio de esquema va en una migración nueva, nunca con un reset.

| Archivo | Contenido | Viene de la v1 |
|---|---|---|
| `0001_participantes.sql` | `participantes` (UUID, código `P01`…, modelo de celular, versión de Android, *flavor*) y `consentimientos` granulares con versión y `revocado_en`; `fn_otorgar_consentimiento`, `fn_revocar_consentimiento` | Casi igual a `0001_perfiles.sql`. El dominio `tipo_consentimiento` suma `perfil` y `simulacros` |
| `0002_perfil.sql` | `perfil_participante`: rango de edad, estado civil, rango de ingresos y ocupación ([PLAN §6.4](../docs/PLAN.md#64-variables-de-control-perfil-del-participante)). RLS estricta: el participante escribe una vez, **solo** el servicio de análisis lee | **Nueva.** Reemplaza a `0002_zonas.sql` |
| `0003_catalogo_apps.sql` | `catalogo_apps` con **`es_critica`** (con Realtime) y `apps_criticas_participante` para las que cada uno marca | Reencuadrada: el dominio `categoria_app` deja de tener 4 valores y la criticidad pasa a ser el eje |
| `0004_ubicaciones.sql` | `ubicaciones`: coordenadas a 4 decimales, precisión y fuente. Tabla restringida ([ADR 0004](../docs/adr/0004-coordenadas-en-el-servidor.md)) | **Nueva.** Reemplaza a `0004_recursos.sql` |
| `0005_outbox.sql` | `eventos_entrada` (PK = `id` del evento), lista blanca `tipos_evento`, `campos_con_consentimiento` y `fn_publicar_evento` | **Se conserva la estructura íntegra.** Solo cambian las filas de la lista blanca y el enum `origen` (`real \| simulacro \| prueba`) |
| `0006_actualizaciones.sql` | `app_config` (heredado): la escribe `apk.yml` con `service_role`; la app la lee, con sesión o sin ella | **Idéntica** |
| `0007_simulacros.sql` | `simulacros`: participante, escenario (A o B), inicio y fin | Nueva |
| `0008_modelos.sql` | `modelos`: versión, participante, ruta del ONNX en Storage, umbrales y métricas. El participante lee **solo el suyo** | Nueva |
| `0009_riesgo.sql` | `eventos_riesgo`: decisiones del launcher y confirmaciones "fui yo" | Nueva |
| `0010_privacidad.sql` | `fn_retirar_participante` (marca de retiro, publica `participante.retirado`, borra el outbox pendiente), `fn_exportar_datos` | Nueva |
| `0011_datos.sql` | `sesiones`, `usos` y `movimiento`, más la vista `v_usos_dataset` que exporta `ml/extraccion.py`. Mismo trato que `ubicaciones`: restringidas, el participante no las lee | Nueva (apareció al escribir la ingesta) |
| `0012_apk.sql` | `apk_publicadas` (historial de binarios, con `sha256` y tamaño) y las cuatro funciones que lo manejan: `fn_registrar_apk`, `fn_apk_vigente` (publicar **y** volver atrás), `fn_apk_a_retirar`, `fn_apk_retirar` | Nueva ([issue #20](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/issues/20)) |
| `0013_apk_alias.sql` | Un check: el historial no admite la URL del alias `<rama>/ultima/`, que se sobrescribe | Nueva |
| `0014_limite_eventos.sql` | Trigger en `eventos_entrada`: como máximo 5000 eventos de la app por participante en 24 h (≈ 7 veces lo normal). Evita que una cuenta llene la base gratuita | Nueva (auditoría del 27/10) |
| `0015_estado_celular.sql` | `celular.muestreado.v1` en la lista blanca, con el consentimiento de `uso_apps`: batería y tipo de conexión cada 15 min, el «Estado del celular» que el consentimiento ya prometía | Nueva |
| `0016_aviso_copia.sql` | `fn_exportar_datos` avisa que el historial está en la PC y cómo pedir la copia completa, sin necesitar una APK nueva | Nueva (escaneo del 04/11) |
| `0017_controles_servidor.sql` | Con sesión de participante, un simulacro exige el consentimiento y la hora de ahora, y el primer cierre gana. Un retirado no vuelve a escribir. Corrige el código del participante 100 y quita `TRUNCATE`, `TRIGGER` y `REFERENCES` a `anon` y `authenticated` | Nueva (escaneo del 04/11) |
| `0018_catalogo_apps_comunes.sql` | Carga 16 apps comunes, sobre todo redes sociales, sin marcarlas como críticas. No necesita APK: la app descarga el catálogo en cada sincronización | Nueva (06/11) |
| `0019_fin_recoleccion.sql` | 30 días desde el primer envío real, con tope el 15/12 y en hora de Lima. Lo posterior se rechaza con `recoleccion_terminada`; lo capturado a tiempo tiene 3 días de gracia. `fn_estado_recoleccion` le da a la app su último día. En el real, `inicio_recoleccion` se corrige a mano con las fechas de la PC | Nueva (06/11) |
| `0020_carrera_retiro.sql` | Un trigger toma la fila del participante con `for no key update` antes de insertar en el outbox y vuelve a mirar `retirado_en`: un envío simultáneo al retiro ya no sobrevive (punto 6 de #90). `for no key update` y no `for share`, porque con este el `update` de la `0019` podría trabar dos primeros envíos | Aplicada en dev y real (07/11) |
| `0021_ventana_simulacros.sql` | Con sesión de participante, un simulacro solo se abre entre el día 24 y el día 30 (`fn_inicio_simulacros` y `fn_fin_recoleccion`, en hora de Lima); fuera de esa semana, o sin día 1, se rechaza con `fuera_de_ventana_simulacros`. Cerrar no mira la ventana, y el servicio sigue sin pasar por estos controles. Las pruebas que abren simulacros fijan el día con `test_dia_de_recoleccion` (S13) | Aplicada en dev y real (08/11) |
| `0022_puntaje_y_modelos.sql` | `eventos_riesgo.puntaje` y los umbrales de `modelos` pasan a `double precision` sin tope, en la escala de cada modelo (#96); el puntaje admite `null`. `eventos_riesgo.modo` (`activo`, `sombra`, `pausado`) para la prueba de campo (#66), con `accion = 'permitio'` fuera de activo. `modelos.sha256` obligatorio y `ruta_onnx` dentro de la carpeta del participante. `fn_crear_bucket_modelos` crea el bucket privado `modelos` (5 MB) y la política que deja a cada participante leer solo su carpeta, si existe `storage` (decisión H) | Aplicada en dev (08/11) y real (21/11) |
| `0023_acotar_data.sql` | Trigger `acotar_data` en `eventos_entrada`, solo para lo que manda la app: rechaza con `sobre_invalido` un `data` con un objeto o una lista, con un campo acotado por encima de su máximo (`c_maximos`: los enteros que van a `integer`, `velocidadMs`, `precisionM`, `bateriaPct`, `latitud`, `longitud`) o con cualquier otro número de más de 10^15 en valor absoluto. `puntaje` no tiene tope propio a propósito. Si un contrato agrega un campo que va a una columna acotada, sumarlo a `c_maximos`. Un `1e5000` trababa el relay y un `duracionS` de 3 000 000 000 no cabe en la PC (S18). Medido el 21/11: ninguno de los 84 624 eventos de la PC traía `data` anidada y el mayor número fue 24 015. La app descarta lo rechazado y sigue. Corre antes que `limitar_eventos` (0014): lo inválido no cuenta como exceso | Aplicada en dev y real (21/11) |
| `0024_corte_02_12.sql` | Reajuste del 22/11 (presentación final el 08/12): `fn_tope_recoleccion()` pasa del 15/12 al **02/12**, y `fn_apertura_simulacros()` (nueva) abre los simulacros para todos desde el **24/11**, aunque no hayan llegado a su día 24. Solo cambian esas dos fechas: el corte sigue siendo el día 30 o el tope, lo que llegue primero, y la ventana sigue cerrando en `fn_fin_recoleccion`. Sin APK nueva. Pruebas: `24_corte_02_12.sql` (las fechas reales las guarda `00_ayudas.sql` en `test_fechas_originales()` antes de cambiarlas) |
| `0025_perfil_del_dueno.sql` | `modelos.ruta_perfil` y `modelos.sha256_perfil` (#172): el perfil del dueño (contrato `perfil_dueno.v1`) va en su carpeta del bucket, junto al ONNX, y el launcher comprueba su `sha256`. Juntos o ninguno, y la ruta solo en la carpeta del propio participante, como la del ONNX. Que un modelo LT o LTM lo tenga lo exigen los contratos, que el relay valida. Pruebas: `25_perfil_del_dueno.sql` |

La CLI no aplica una migración con un número menor que la última que ya está en el proyecto: por eso el reset en dev, y por eso los números siguen el orden en que se crean.

**Estado al 23/11/2026:** dev y real hasta la `0025`, aplicada en las dos el 23/11 por la mañana, después de fusionar el #177: `modelos` tiene `ruta_perfil` y `sha256_perfil` con sus dos restricciones, y 0 modelos publicados. La `0024`, aplicada en las dos el 23/11 a las 00:20 con `db push --include-all` (antes, `--dry-run`; en real, con `--db-url` de `infra/.env`). Comprobado después: el tope da `2026-12-02` y la apertura de los simulacros `2026-11-24`, y la cadena sigue al día (Supabase = PC).

**Estado al 21/11/2026:** dev y real hasta la `0023`. En real, la `0022` (con el visto bueno de Juan en #125) y la `0023` se aplicaron juntas a las 16:24, después de un ensayo en una transacción que termina en error (no dejó nada) y de un `--dry-run`. Para real se usó `--db-url` con la URL de `infra/.env`, sin cambiar el enlace de la CLI, que sigue en dev. **`db push` necesita `--include-all`** desde la `0023`: la migración del catálogo tiene número de fecha (`20261012043605_…`) y queda «después» de las `00NN` al ordenarlas, así que sin el flag se niega con `DbPushMissingRemoteError`. Antes, un `--dry-run --include-all` muestra qué aplicaría.

**Aplicar en el proyecto real sin el SQL Editor,** que tiene un límite de líneas y agrega saltos de línea de Windows al pegar:

1. Juntar las migraciones en un archivo que empiece con `begin;` y termine con `commit;`, con el registro en `supabase_migrations.schema_migrations`. En el real, el nombre registrado es el del archivo (`0019_fin_recoleccion.sql`).
2. Ensayarlo: el mismo archivo, pero terminando en un bloque que lance un error con lo que se quiere comprobar. Antes de hacerlo en real, comprobar en dev que ese error revierte todo.
3. Aplicarlo con `supabase db query --linked --project-ref yjzbktkovfjwdsxdmhst "<sql>"`.
4. Comprobar los **efectos** (triggers, permisos, datos), no solo el registro. Y seguir un evento real hasta la PC.

Si el SQL empieza con `--`, la CLI lo toma como una opción y no aplica nada: tiene que empezar con una sentencia.

Los valores fijos, que deben coincidir con `contracts/`:

| Dominio | Valores |
|---|---|
| `tipo_consentimiento` | `uso_apps`, `ubicacion`, `movimiento`, `perfil`, `simulacros` |
| `origen` (en el sobre) | `real`, `simulacro`, `prueba` |
| Escenario de simulacro | `A` (lugar u hora inusual), `B` (ruta y hora habituales) |
| Nivel de riesgo | `bajo`, `medio`, `alto` |

### La tarea con fecha del 31/12

`0004_ubicaciones.sql` deja `fn_reducir_precision_ubicaciones()`, que baja las coordenadas de 4 a 3 decimales (~110 m). Es el compromiso de [ADR 0004](../docs/adr/0004-coordenadas-en-el-servidor.md), del consentimiento y del cronograma (PLAN §13.2, S12). Los comentarios de la migración dicen 22/12, la fecha original: el cronograma se corrió y la migración ya aplicada no se edita. **Es irreversible y no la puede ejecutar nadie desde fuera**: ni `anon`, ni `authenticated`, ni `service_role`. Se corre desde el SQL Editor del dashboard, una sola vez, con el análisis terminado:

**Desde el 08/11 se usa el comando `ingesta_svc.reduccion`**, que hace lo mismo en todo el esquema `public` (también `usos` y los sobres del outbox, que esta función no toca) y en la base de la PC, y comprueba que no quede nada:

```powershell
cd backend; uv run --env-file ../infra/.env python -m ingesta_svc.reduccion            # solo cuenta
cd backend; uv run --env-file ../infra/.env python -m ingesta_svc.reduccion --aplicar  # el 31/12
```

La función sigue disponible, pero sola deja coordenadas precisas (S12 en HALLAZGOS). Si esto no se ejecuta, la decisión de ADR 0004 queda incumplida. `tests/05_seguridad.sql` comprueba que la función siga sin permisos para todos los roles.

### Cómo la usa la app

| Para qué | Cómo |
|---|---|
| Onboarding | `rpc('fn_otorgar_consentimiento', {tipo, version_texto})`, una vez por tipo. Repetirla con la misma versión no hace nada |
| Revocar | `rpc('fn_revocar_consentimiento', {tipo})` |
| Ver consentimientos | `select` en `consentimientos`; vigente = `revocado_en` nulo |
| Perfil | `insert` en `perfil_participante`, una vez. El participante **no puede volver a leerlo**: es solo para el análisis |
| ¿Ya envió el perfil? | `rpc('fn_tiene_perfil')`. Devuelve solo un booleano: la app sabe que no debe volver a pedirlo, sin poder ver qué respondió |
| Publicar un evento | `rpc('fn_publicar_evento', {evento})` con el sobre completo **sin** `subject` ni `recibidoen`: los pone Supabase. Reenviar un evento que ya llegó (mismo `id`) no es error |
| Apps críticas propias | *Upsert* en `apps_criticas_participante` sobre (`participante_id`, `paquete`) |
| Catálogo | `select` en `catalogo_apps` y suscripción por Realtime, agrupando ráfagas de 300 ms |
| Simulacro | `insert` en `simulacros` al activar el modo, `update` del fin al desactivarlo |
| Su modelo | `select` en `modelos` (solo el propio) + descarga del ONNX desde Storage y, en LT y LTM, de su perfil (`ruta_perfil`, con `sha256_perfil`; #172) |
| Pedir copia | `rpc('fn_exportar_datos')`. Incluye el perfil, que por RLS la app no puede leer: el derecho de acceso de la Ley 29733 está por encima de esa restricción. Las coordenadas salen a 3 decimales. **No trae lo que vive en la PC**: su `aviso` dice cómo pedirlo, y la copia completa la arma el equipo ([infra/README](../infra/README.md#si-un-participante-pide-sus-datos-o-se-retira)) |
| Retirarse | `rpc('fn_retirar_participante')`. El borrado lo hace la ingesta al recibir `participante.retirado`; quedan solo `participantes` y `consentimientos` |

`participante_id` toma `auth.uid()` por defecto: la app no lo envía.

Si `fn_publicar_evento` rechaza un evento, el `hint` del error dice qué hacer con él:

| `hint` | Qué hace la app |
|---|---|
| `no_autenticado` | Renueva la sesión y reintenta |
| `sin_consentimiento` | Descarta el evento: el usuario no autorizó ese dato |
| `sobre_invalido`, `tipo_no_permitido`, `subject_ajeno`, `id_repetido` | Error de la app: descarta el evento y lo registra en el log |
| `limite_excedido` | Más de 5000 eventos del participante en 24 h (`0014`). La app lo trata como cualquier pista desconocida: deja el evento en su cola y reintenta en la próxima sincronización, así que no se pierde nada |

**Consentimiento por campo.** Un evento puede exigir consentimiento como un todo (`uso.registrado` necesita `uso_apps`) o solo en algunos campos. `ubicacion.muestreada` exige `ubicacion` como evento completo, porque sin coordenadas no tiene contenido. En cambio `uso.registrado` se acepta sin el consentimiento de ubicación: el modelo T (tiempo + app) sigue funcionando sin ella, que es la degradación elegante de [PLAN §10](../docs/PLAN.md#10-capa-adaptativa-política-de-protección). Los nombres de los campos tienen que coincidir **exactamente** con los de `contracts/eventos/`; si el schema cambia un nombre, hay que cambiar `campos_con_consentimiento` con una migración.

### Cómo la usa el relay

- Se conecta como `postgres` por el *pooler* en modo sesión y escucha el canal `eventos_entrada` (`LISTEN eventos_entrada`). Cada `insert` en el outbox manda un `NOTIFY` a ese canal.
- `NOTIFY` solo **despierta** al relay: si la PC estaba apagada, las notificaciones se pierden. Por eso, al arrancar y cada minuto, publica las filas con `publicado_en IS NULL` en orden de `seq`.
- Publica la columna `sobre` tal cual: ya trae el `subject` de la sesión y el `recibidoen` de Supabase.
- Marca `publicado_en` cuando RabbitMQ confirma la publicación.
- **El outbox es una ventana de 3 días** (PLAN §8.5, desde la versión 2.2). La ingesta, que también entra como `postgres`, borra una vez por hora las filas publicadas hace más de 3 días cuya copia ya está en la PC (`ingesta.eventos`), y las de participantes retirados. Lo no publicado no se borra nunca. Un reintento de la app con un `id` ya barrido vuelve a entrar, y los consumidores lo deduplican.
- **De vuelta:** consume `relay.salida.q` (`modelo.publicado`, `calidad.alerta`) y escribe en las tablas que la app lee.

## Storage: el bucket `apk`

Cada proyecto tiene un bucket **público** llamado `apk` con las APK que descargan los participantes. Antes el aviso de actualización apuntaba a una release de GitHub; como el repo es privado, al participante le llegaba un 404 ([issue #20](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/issues/20)).

Que sea público no añade exposición: la URL del proyecto y la clave publishable **ya van compiladas dentro de la APK** —son públicas por diseño y lo que protege los datos es RLS—, así que quien tenga la app tiene esos dos valores de todas formas. Lo único que hay en el bucket son los binarios que queremos repartir.

**El bucket no se crea con una migración.** El esquema `storage` lo crea el servicio de Storage, no Postgres, y `tests/ejecutar.sh` y el CI aplican las migraciones contra la imagen `supabase/postgres` pelada, que no lo tiene: un `insert into storage.buckets` las pondría en rojo. Lo crea [`publicar_apk.sh`](publicar_apk.sh) por API en cada publicación, de forma idempotente, así que tampoco hay un paso manual en el dashboard al estrenar un proyecto.

Cada rama acaba con dos enlaces, para dos usos:

| Ruta | Se sobrescribe | Para qué |
|---|---|---|
| `<rama>/<commit>/ContextApp-<rama>-<abi>.apk` | **Nunca** | Es lo que guarda `app_config` y lo que la app ofrece al pulsar «Actualizar» |
| `<rama>/ultima/ContextApp-<rama>-<abi>.apk` | En cada publicación | El QR de la clase y los enlaces que se pasan por WhatsApp: no cambia, se puede imprimir una vez |

El aviso usa la ruta del commit y no la de `ultima` porque el CDN cachea los objetos públicos: al sobrescribir uno, durante un rato se siguen sirviendo los bytes viejos. Para una instalación desde cero da igual (la app ofrece la actualización al abrirse), pero para el aviso sería entregar algo distinto de lo que dice `app_config`. Por eso `0013` prohíbe que la URL de `ultima` entre en el historial: su `sha256` caducaría.

Publicar a mano, sin pasar por Actions:

```bash
SUPABASE_URL=https://xxxx.supabase.co \
SUPABASE_SERVICE_ROLE_KEY=... \
bash supabase/publicar_apk.sh recoleccion <commit> mobile/dist
```

Comprueba la descarga **sin ninguna credencial** antes de avisar a la app, así que si termina bien el enlace sirve para alguien de fuera. Conserva las 5 últimas versiones de cada rama (`APK_CONSERVAR` lo cambia) y nunca retira la vigente, aunque sea la más vieja.

Volver a una versión anterior es mover el puntero, sin recompilar:

```sql
select build_sha, abi, bytes, publicado_en from apk_publicadas
 where rama = 'recoleccion' order by publicado_en desc;
select fn_apk_vigente('recoleccion', '<el sha del commit bueno>');
```

Es el mismo camino que usa cada publicación, así que se prueba solo en cada compilación en vez de estrenarse el día que urge.

## Permisos: cada migración da los suyos

Como los proyectos se crearon sin *Automatically expose new tables*, lo que `postgres` crea en `public` nace **sin permisos** para `anon`, `authenticated` y también `service_role`. Está verificado en `pg_default_acl` del proyecto real. Cada migración tiene que:

- `alter table … enable row level security;` (además, el trigger `ensure_rls` del proyecto lo activa solo).
- `grant select/insert/update/delete on <tabla> to <rol>;` para cada rol que la use, **incluido `service_role`**. El relay y el CI escriben con ella; sin el `grant`, reciben `permission denied` aunque esa clave se salte RLS.
- `grant execute on function <fn> to authenticated;` para cada función que llame la app. Las funciones nuevas tampoco se pueden ejecutar por defecto.
- `grant usage on sequence …` si algún rol inserta en una columna con secuencia explícita.

## Pruebas SQL

```powershell
bash supabase/tests/ejecutar.sh     # o la tarea "Pruebas: SQL de Supabase" (necesita Docker)
```

Levanta una base desechable con la imagen `supabase/postgres` de la misma versión que los proyectos. Antes de las migraciones aplica `tests/preparar_base.sql`, que deja los permisos por defecto igual que en la nube. Después aplica todas las migraciones, corre cada `tests/NN_*.sql` dentro de su transacción con `ROLLBACK` y borra la base. El CI hace lo mismo (`supabase-sql.yml`).

**El arnés se conserva de la v1 sin cambios**; lo que se reescribe son las suites, porque cambiaron las tablas.

| Archivo | Prueba |
|---|---|
| `01_participantes.sql` | Participante automático, código único, otorgar, revocar y versiones del consentimiento |
| `02_perfil.sql` | El participante escribe su perfil una vez y **no puede volver a leerlo**; otro participante tampoco |
| `03_catalogo_apps.sql` | Lectura del catálogo, `es_critica`, Realtime y las apps críticas propias |
| `04_ubicaciones.sql` | Cada uno escribe solo las suyas; `anon` no lee nada; la precisión guardada es de 4 decimales |
| `05_seguridad.sql` | La suite de seguridad (abajo) |
| `06_outbox.sql` | `fn_publicar_evento`: reintentos, orden, `recibidoen`, validación del sobre y `origen: simulacro` |
| `07_actualizaciones.sql` | El aviso del CI reemplaza la versión de su rama; la app la lee |
| `08_simulacros.sql` | Marcar inicio y fin; el escenario solo acepta A o B |
| `09_modelos.sql` | Cada participante lee **solo su** modelo y sus umbrales |
| `10_privacidad.sql` | Retirarse borra el outbox pendiente y deja la marca de retiro |
| `11_datos.sql` | `paquete` XOR `paquete_hash`, latitud y longitud juntas, la vista excluye `prueba` y mantiene `simulacro`, y nadie lee estas tablas con la clave pública |

Las ayudas están en `tests/00_ayudas.sql`: `test_igual`, `test_cierto`, `test_falla` y `test_ok`, heredadas, más las de ContextApp. `test_usuario(uid)` da de alta un usuario en Auth. `test_sobre(tipo, data, id)` arma un sobre válido. `test_como(rol, uid)` simula la sesión que PostgREST arma con el JWT:

```sql
begin;
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
-- ... lo que haría ese participante ...
select test_como('anon');
select test_falla('select * from eventos_entrada', null, 'anon no lee el outbox');
rollback;
```

## Suite de seguridad (`tests/05_seguridad.sql`)

Debe fallar si:

- la clave pública puede escribir en `catalogo_apps`, `app_config`, `modelos` o `eventos_riesgo`;
- un participante puede publicar eventos a nombre de otro;
- se acepta un evento cuyo consentimiento fue revocado;
- **un participante puede leer el perfil o las ubicaciones de otro** — es la prueba que más importa en la v2, porque ahí están los datos de terceros;
- **un participante puede leer su propio `perfil_participante`** — no debe poder: es solo para el análisis, y dejarlo legible convertiría la app en una vía de fuga si alguien le roba el celular desbloqueado.

Además revisa cuatro reglas que valen para cualquier tabla o función nueva de `public`:

- Todas las tablas tienen RLS.
- `anon` no ejecuta ninguna función.
- `authenticated` solo ejecuta las funciones de una lista explícita. Una función nueva para la app hay que sumarla ahí a propósito.
- Toda función `security definer` fija su `search_path`.

Para comprobar que las pruebas detectan errores reales, al escribirlas se rompe a propósito cada regla: escritura de la clave pública en el catálogo, consentimientos desactivados, RLS apagado, permisos de más, sin el trigger del participante. Cada cambio tiene que hacer fallar la prueba esperada. Una suite que pasa sin haber sido rota nunca no prueba nada.
