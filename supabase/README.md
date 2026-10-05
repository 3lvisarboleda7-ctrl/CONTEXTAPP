# supabase/ — la autoridad del sistema

**Dueño:** Elvis. Regla: **el celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad ([PLAN §7](../docs/PLAN.md#7-supabase-la-autoridad-del-sistema)).

```
supabase/
├── migrations/      # 0001…0009, en orden
└── tests/           # 01…07_*.sql + ejecutar.sh (heredado: cada suite corre dentro de ROLLBACK)
```

`config.toml` ya está generado (`supabase init`).

## Proyectos

Hay **dos proyectos** ([PLAN §7](../docs/PLAN.md#7-supabase-la-autoridad-del-sistema)), los dos en São Paulo (`sa-east-1`) con Postgres 17. Las mismas migraciones se aplican a ambos: primero a dev, luego a recolección.

| Proyecto | Ref | URL | Lo usa |
|---|---|---|---|
| `contextapp` | `yjzbktkovfjwdsxdmhst` | https://yjzbktkovfjwdsxdmhst.supabase.co | *Flavor* `recoleccion` y el relay de la PC: **es el dataset** |
| `contextapp-dev` (en el dashboard: "contextapp dev") | `lkuetwpkobgjukeekkyq` | https://lkuetwpkobgjukeekkyq.supabase.co | *Flavor* `dev` y las pruebas |

Ambos deben tener *Enable automatic RLS* activado y *Automatically expose new tables* desactivado. Igual, cada migración activa RLS y da sus permisos (`grant`) de forma explícita, para no depender de esas casillas.

## Acceso para el equipo

Cada integrante entra con **su propia cuenta** de Supabase. Nunca se comparten, ni por el repo ni por chat, la sesión de la CLI, la contraseña de la base ni las claves secretas (`secret` o `service_role`): dan control total sobre datos personales del dataset (Ley 29733), aunque el repo sea privado. Las claves secretas solo existen en `infra/.env` de la PC del equipo y en los secretos de GitHub.

### 1. Invitación (la hace Elvis, una vez por persona)

Dashboard → organización → *Team* → *Invite member* → correo del integrante, con rol **Developer** (puede trabajar en los proyectos, pero no borrarlos ni cambiar la organización).

### 2. Qué necesita cada uno

| Para qué | Qué se necesita | CLI |
|---|---|---|
| Que la app `dev` hable con Supabase (Steven) | URL y clave **publishable** de `contextapp-dev` | No |
| Ver tablas, datos o logs | Solo el dashboard | No |
| Escribir o probar SQL: migraciones, `catalogo_apps`, pruebas | Pasos 3 y 4 | Sí |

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

| Archivo | Contenido | Estado |
|---|---|---|
| `0001_perfiles.sql` | `perfiles` (los crea un trigger en `auth.users`), `consentimientos` granulares con versión, fecha y `revocado_en`; `fn_otorgar_consentimiento`, `fn_revocar_consentimiento` | Lista |
| `0002_zonas.sql` | `zonas` sin coordenadas | Lista |
| `0003_catalogo_apps.sql` | `catalogo_apps` (con Realtime), `preferencias_app` | Lista |
| `0004_recursos.sql` | `recursos_usuario` | Lista |
| `0005_outbox.sql` | `eventos_entrada` (PK = `id` del evento), lista blanca `tipos_evento` y `campos_con_consentimiento`, `fn_publicar_evento` | Lista |
| `0006_actualizaciones.sql` | `app_config` (heredado): la escribe `apk.yml` con `service_role`; la app la lee, con sesión o sin ella | Lista |
| `0007_recomendaciones.sql` | `recomendaciones` con Realtime filtrado por RLS; solo escribe el relay | Pendiente |
| `0008_politica.sql` | `politica_usuario` | Pendiente |
| `0009_privacidad.sql` | `fn_eliminar_historial` (registra la marca de borrado), `fn_exportar_datos` | Pendiente |

Los números siguen el orden en que se crean, no un plan fijo. La CLI no aplica una migración con un número menor que la última que ya está en el proyecto: si una nueva necesita ir antes, se renumeran las pendientes.

Los valores fijos, que deben coincidir con `contracts/`:

| Dominio | Valores |
|---|---|
| `categoria_app` | `educacion`, `productividad`, `comunicacion`, `entretenimiento` |
| `tipo_consentimiento` | `uso_apps`, `ubicacion`, `movimiento` |
| Tipo de zona | `casa`, `universidad`, `trabajo`, `otro` |

### Cómo la usa la app

| Para qué | Cómo |
|---|---|
| Onboarding | `rpc('fn_otorgar_consentimiento', {tipo, version_texto})`, una vez por tipo. Repetirla con la misma versión no hace nada |
| Revocar | `rpc('fn_revocar_consentimiento', {tipo})` |
| Ver consentimientos | `select` en `consentimientos`; vigente = `revocado_en` nulo |
| Publicar un evento | `rpc('fn_publicar_evento', {evento})` con el sobre completo **sin** `subject` ni `recibidoen`: los pone Supabase. Reenviar un evento que ya llegó (mismo `id`) no es error |
| Zonas | La app genera el `id` y crea la zona con `insert`; después solo cambia `tipo` o `nombre` con `update`. No usar *upsert*: el `id` y el dueño no se pueden actualizar |
| Recursos | Igual que las zonas. Cada recurso tiene `paquete` (abre una app) o `url` (https), nunca los dos. Para quitarlo de las sugerencias: `activo = false` |
| Correcciones de categoría | *Upsert* en `preferencias_app` sobre (`usuario_id`, `paquete`) |
| Catálogo | `select` en `catalogo_apps` y suscripción por Realtime |

`usuario_id` toma `auth.uid()` por defecto: la app no lo envía.

Si `fn_publicar_evento` rechaza un evento, el `hint` del error dice qué hacer con él:

| `hint` | Qué hace la app |
|---|---|
| `no_autenticado` | Renueva la sesión y reintenta |
| `sin_consentimiento` | Descarta el evento: el usuario no autorizó ese dato |
| `sobre_invalido`, `tipo_no_permitido`, `subject_ajeno`, `id_repetido` | Error de la app: descarta el evento y lo registra en el log |

`contexto.actualizado` no exige consentimiento como evento completo: sin ubicación ni movimiento, la hora sigue sirviendo para pedir una recomendación (modelo A). Lo exigen sus campos: `zonaId` y `velocidad` piden `ubicacion`, y `actividad` pide `movimiento`. Si llegan con un valor no nulo y falta ese consentimiento, se rechaza el evento. Estos nombres tienen que coincidir con los de `contracts/eventos/contexto.actualizado.v1.json`; si el schema usa otros, se cambian en `campos_con_consentimiento` con una migración nueva.

### Cómo la usa el relay

- Se conecta como `postgres` por el *pooler* en modo sesión y escucha el canal `eventos_entrada` (`LISTEN eventos_entrada`). Cada `insert` en el outbox manda un `NOTIFY` a ese canal.
- `NOTIFY` solo **despierta** al relay: si la PC estaba apagada, las notificaciones se pierden. Por eso, al arrancar y cada minuto, publica las filas con `publicado_en IS NULL` en orden de `seq`. Así, el uso pendiente llega antes que el contexto que pide la recomendación (PLAN §9.5).
- Publica la columna `sobre` tal cual: ya trae el `subject` de la sesión y el `recibidoen` de Supabase (igual a `recibido_en`), que sirve para el corte de 120 s, la marca de borrado y la latencia en el servidor.
- Marca `publicado_en` cuando RabbitMQ confirma la publicación.

### Notas para `0009_privacidad.sql`

- `fn_eliminar_historial` borra también las filas del outbox aún sin publicar, registra `borrado_en = now()` y publica `historial.eliminado` con ese instante. Los servicios descartan los eventos con `recibidoen` ≤ `borrado_en` (PLAN §10.1).

## Permisos: cada migración da los suyos

Como los proyectos se crearon sin *Automatically expose new tables*, lo que `postgres` crea en `public` nace **sin permisos** para `anon`, `authenticated` y también `service_role`. Lo verifiqué en `pg_default_acl` del proyecto real. Cada migración tiene que:

- `alter table … enable row level security;` (además, el trigger `ensure_rls` del proyecto lo activa solo).
- `grant select/insert/update/delete on <tabla> to <rol>;` para cada rol que la use, **incluido `service_role`**. El relay y el CI escriben con ella; sin el `grant`, reciben `permission denied` aunque esa clave se salte RLS.
- `grant execute on function <fn> to authenticated;` para cada función que llame la app (p. ej. `fn_publicar_evento`). Las funciones nuevas tampoco se pueden ejecutar por defecto.
- `grant usage on sequence …` si algún rol inserta en una columna con secuencia explícita.

## Pruebas SQL

```powershell
bash supabase/tests/ejecutar.sh     # o la tarea "Pruebas: SQL de Supabase" (necesita Docker)
```

Levanta una base desechable con la imagen `supabase/postgres` de la misma versión que los proyectos. Antes de las migraciones aplica `tests/preparar_base.sql`, que deja los permisos por defecto igual que en la nube. Después aplica todas las migraciones, corre cada `tests/NN_*.sql` dentro de su transacción con `ROLLBACK` y borra la base. El CI hace lo mismo (`supabase-sql.yml`).

| Archivo | Prueba |
|---|---|
| `01_perfiles.sql` | Perfil automático, otorgar, revocar y versiones del consentimiento |
| `02_zonas.sql` | Zonas propias, sin coordenadas; el `id` y el dueño no cambian |
| `03_catalogo_apps.sql` | Lectura del catálogo, Realtime y correcciones del usuario |
| `04_recursos.sql` | Recursos propios: app o enlace https |
| `05_seguridad.sql` | La suite de seguridad del PLAN (abajo) |
| `06_outbox.sql` | `fn_publicar_evento`: reintentos, orden, `recibidoen` y validación del sobre |
| `07_actualizaciones.sql` | El aviso del CI reemplaza la versión de su rama; la app la lee |

Las ayudas están en `tests/00_ayudas.sql`: `test_igual`, `test_cierto`, `test_falla` y `test_ok`, heredadas, más tres de ContextApp. `test_usuario(uid)` da de alta un usuario en Auth. `test_sobre(tipo, data, id)` arma un sobre válido. `test_como(rol, uid)` simula la sesión que PostgREST arma con el JWT:

```sql
begin;
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
-- ... lo que haría ese usuario ...
select test_como('anon');
select test_falla('select * from eventos_entrada', null, 'anon no lee el outbox');
rollback;
```

## Suite de seguridad (`tests/05_seguridad.sql`)

Debe fallar si la clave pública puede escribir en `recomendaciones`, `politica_usuario`, `catalogo_apps` o `app_config`; si un usuario puede publicar eventos a nombre de otro; o si se acepta un evento cuyo consentimiento fue revocado. Por ahora cubre `catalogo_apps` y `app_config`; `recomendaciones` y `politica_usuario` se suman con 0007 y 0008.

Además revisa cuatro reglas que valen para cualquier tabla o función nueva de `public`:
- Todas las tablas tienen RLS.
- `anon` no ejecuta ninguna función.
- `authenticated` solo ejecuta las funciones de una lista explícita. Una función nueva para la app hay que sumarla ahí a propósito.
- Toda función `security definer` fija su `search_path`.

Para comprobar que las pruebas detectan errores reales, al escribirlas se rompió a propósito cada regla: escritura de la clave pública en el catálogo, consentimientos desactivados, RLS apagado, permisos de más, sin el trigger del perfil, etc. Cada cambio hizo fallar la prueba esperada.
