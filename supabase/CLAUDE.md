# CLAUDE.md — supabase/

Dueño: Elvis. **El celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad. Ver `supabase/README.md` para el detalle de cada migración, el uso de cada función desde la app y la tarea irreversible del 31/12 (era 22/12; los comentarios de `0004` aún dicen 22/12 y no se editan).

## Comandos

```powershell
bash supabase/tests/ejecutar.sh     # pruebas SQL contra Postgres desechable (necesita Docker)
supabase db push                    # aplica supabase/migrations/ al proyecto ENLAZADO — confirmar el enlace antes
```
No hay `psql` local. Para **leer**: `supabase db query --linked "<sql>"` (dev, el enlazado) o `--linked --project-ref yjzbktkovfjwdsxdmhst` (real). Para escribir contra un proyecto real, la imagen `supabase/postgres` vía `docker run` (ver README → Storage), y lo decide Elvis.

**El outbox es una ventana de 3 días** desde el plan 2.2: la ingesta borra lo publicado que ya tiene copia en la PC. Contar filas de `eventos_entrada` ya no dice cuántos eventos mandó alguien en total (el histórico está en el esquema `ingesta` de la PC), y `fn_exportar_datos` → `eventosCapturados` cuenta solo los últimos días.

## Dos proyectos — confirmar el enlace antes de cualquier `db push`/`db reset`

| Proyecto | Ref | Uso |
|---|---|---|
| `contextapp` (real) | `yjzbktkovfjwdsxdmhst` | Flavor `recoleccion` — **es el dataset**, contiene datos personales de ~20 personas |
| `contextapp-dev` | `lkuetwpkobgjukeekkyq` | Flavor `dev` y pruebas |

El enlace vive en `supabase/.temp/` (no versionado). **Verificar `supabase/.temp/project-ref` antes de ejecutar cualquier comando destructivo o de despliegue** — el modo automático no debe correr `db push`/`db reset` sin que el usuario lo confirme.

**`db reset` borra los datos del proyecto enlazado.** Ya no hay ventana para usarlo contra ningún proyecto con datos de participantes (se cerró en 2026-10). Desde entonces, todo cambio de esquema es una migración nueva (la siguiente libre; `0014_limite_eventos.sql` es la del límite de 5000 eventos por participante en 24 h), nunca un reset.

## Invariantes al escribir una migración

- **Nada nace con permisos.** `enable_rls` + `grant select/insert/update/delete` explícito por rol **incluido `service_role`** (el relay y el CI lo necesitan: sin el grant, `permission denied` aunque esa clave se salte RLS) + `grant execute` por función que llame la app + `grant usage` en secuencias si aplica.
- Coordenadas: la regla de 4 decimales vive en `numeric(6,4)`/`numeric(7,4)`, no en JSON Schema (`multipleOf` falla por punto flotante).
- Un participante **no puede leer su propio `perfil_participante`** ni sus propias `ubicaciones` — son solo para el análisis del servicio. `fn_tiene_perfil()` devuelve solo un booleano.
- `eventos_riesgo` lo escribe el servicio desde el outbox, **nunca el participante directo** — si pudiera, un impostor podría insertar "nivel bajo, fui yo" y borrar la señal.
- Campos que exigen consentimiento (`campos_con_consentimiento`) deben coincidir **exactamente** con los nombres del schema en `contracts/eventos/`; si un schema renombra un campo, hay migración nueva.
- Toda función `security definer` fija su `search_path`.
- Cualquier tabla o función nueva en `public` pasa por `tests/05_seguridad.sql` (RLS activo, `anon` sin ejecutar funciones, `authenticated` solo las listadas explícitamente).

## Pruebas SQL — patrón obligatorio

```sql
begin;
select test_como('authenticated', '11111111-1111-1111-1111-111111111111');
-- ...
select test_como('anon');
select test_falla('select * from eventos_entrada', null, 'anon no lee el outbox');
rollback;
```
Usar `test_falla`, no contar filas: `authenticated` no tiene `grant select` en `perfil_participante` ni `ubicaciones`, así que el resultado esperado es `permission denied`, no "cero filas". `eventos_entrada` tampoco da grants a `service_role` (el relay entra como `postgres`): usar `reset role`. Desde la migración de privacidad, filtrar por `source` al contar filas de `eventos_entrada` (el otorgar consentimiento también deja un evento en el outbox).

**Una suite que nunca se rompió a propósito no prueba nada** — al escribir una nueva, romper deliberadamente la regla que debería atrapar y confirmar que falla antes de dejarla en verde.

## Storage (bucket `apk`)

Público a propósito (la URL y la clave publishable ya van compiladas en el APK). **No se crea con una migración** — lo crea `storage`, no Postgres, y `tests/ejecutar.sh`/CI corren contra la imagen pelada que no tiene ese esquema. Lo crea `publicar_apk.sh` por API, idempotente. Dos rutas por rama: `<rama>/<commit>/…` nunca se sobrescribe (lo que usa `app_config`), `<rama>/ultima/…` sí (QR de clase). El CDN cachea objetos públicos — un borrado reciente puede seguir devolviendo 200; comprobar con la lista autenticada del bucket, no con una descarga directa.
