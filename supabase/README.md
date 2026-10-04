# supabase/ — la autoridad del sistema

**Dueño:** Elvis. Regla: **el celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad ([PLAN §7](../docs/PLAN.md#7-supabase-la-autoridad-del-sistema)).

```
supabase/
├── migrations/      # 0001…0009, en orden
└── tests/           # 01…05_*.sql + ejecutar.sh (heredado: cada suite corre dentro de ROLLBACK)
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

## Migraciones planificadas

| Archivo | Contenido |
|---|---|
| `0001_perfiles.sql` | `perfiles`, `consentimientos` granulares con versión, fecha y `revocado_en` |
| `0002_zonas.sql` | `zonas` sin coordenadas |
| `0003_catalogo_apps.sql` | `catalogo_apps`, `preferencias_app` |
| `0004_recursos.sql` | `recursos_usuario` |
| `0005_outbox.sql` | `eventos_entrada` (PK = `id` del evento) y `fn_publicar_evento` |
| `0006_recomendaciones.sql` | `recomendaciones` con Realtime filtrado por RLS; solo escribe el relay |
| `0007_politica.sql` | `politica_usuario` |
| `0008_privacidad.sql` | `fn_eliminar_historial` (registra la marca de borrado), `fn_exportar_datos` |
| `0009_actualizaciones.sql` | `app_config` (heredado) |

### Notas para `0005_outbox.sql`

- Guardar `recibido_en timestamptz default now()` (reloj del servidor) además del `time` del celular, y copiarlo al sobre como `recibidoen` (el celular nunca lo envía). Sirve para el corte de 120 s, la marca de borrado y la latencia en el servidor sin depender del reloj del teléfono.
- Columna `seq` (`bigint generated always as identity`): el relay publica en ese orden, para que el uso pendiente llegue antes del contexto que pide la recomendación (PLAN §9.5).
- Columna `publicado_en` nula hasta que el relay confirme la publicación en RabbitMQ. `NOTIFY` solo **despierta** al relay: si la PC estaba apagada, las notificaciones se pierden, así que al arrancar (y cada minuto) el relay lee las filas con `publicado_en IS NULL`.

### Notas para `0008_privacidad.sql`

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

Las ayudas están en `tests/00_ayudas.sql`: `test_igual`, `test_cierto`, `test_falla` y `test_ok`, heredadas, más `test_como(rol, uid)`, que simula la sesión que PostgREST arma con el JWT:

```sql
begin;
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
-- ... lo que haría ese usuario ...
select test_como('anon');
select test_falla('select * from eventos_entrada', null, 'anon no lee el outbox');
rollback;
```

## Suite de seguridad (`tests/05_seguridad.sql`)

Debe fallar si la clave pública puede escribir en `recomendaciones`, `politica_usuario` o `catalogo_apps`; si un usuario puede publicar eventos a nombre de otro; o si se acepta un evento cuyo consentimiento fue revocado.
