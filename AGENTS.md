# AGENTS.md — cómo trabajar en ContextApp con cualquier IDE o LLM

Para Codex (VS Code o CLI), Gemini en Antigravity u otro agente, y para Elvis cuando los orquesta. Desde el 27/11/2026 el trabajo sigue sin Claude Code: este archivo es el traspaso. Si una regla de aquí choca con lo que pide la persona en el chat, pregunta antes de actuar.

## 0. Antes de tocar nada

1. Lee [CLAUDE.md](CLAUDE.md) entero: qué es el proyecto, la arquitectura, los comandos y los gotchas que ya costaron tiempo. Vale para cualquier agente, no solo para Claude.
2. Lee el `CLAUDE.md` de la carpeta que vas a tocar (`mobile/`, `ml/`, `backend/`, `supabase/`, `infra/`) y su `README.md`.
3. Lee [docs/PENDIENTES.md](docs/PENDIENTES.md) (qué falta) y [docs/HALLAZGOS.md](docs/HALLAZGOS.md) (qué ya se probó y descartó).
4. `git fetch` y mira `origin/main`, no el `main` local: el estado se informa desde ahí.

## 1. Reglas que no se negocian

1. **Los datos de participantes nunca entran a git**, ni a un chat, ni a un LLM: nada de `ml/datos/`, parquet, exportaciones, `infra/.env*`, `mobile/env.json`, `C:\respaldos`, capturas con coordenadas. Un agente no los lee. El hook `pre-commit` frena los más comunes.
2. **Los commits y los PR van a nombre de Elvis, sin coautor**: ninguna línea `Co-Authored-By`, ni «Generated with…», ni firmas de ninguna herramienta. El hook `commit-msg` los rechaza.
3. **Un solo PR abierto a la vez.** El siguiente se abre recién cuando Elvis fusiona el anterior (los apilados chocan, sobre todo en `docs/PENDIENTES.md`).
4. **Ramas `<nombre>/<tema>` → PR a `main`.** Nunca push a `main` ni a `recoleccion` (producción: actualiza la APK de los participantes reales).
5. **No crear `.md` nuevos:** se actualizan los que existen, en el mismo PR que el cambio (`docs/PENDIENTES.md`, `docs/HALLAZGOS.md` y el README de lo que se tocó).
6. **Nada irreversible sin preguntar:** borrar, `git reset --hard` (nunca con trabajo sin commitear), escribir en el Supabase **real** (`yjzbktkovfjwdsxdmhst`), publicar en `recoleccion`, avisar a participantes.
7. **No exponer secretos:** ni contraseñas ni claves en el chat, en el código ni en un comando que quede en un registro. La de dev está en `infra/.env.dev` (ignorado) y se usa con `uv run --env-file`.
8. **Toda prueba nueva se comprueba rompiendo el código** (paso 6): si no falla con el código roto, no prueba nada.
9. A Elvis: en español, con tablas y pasos numerados, una acción por paso. Para terceros, neutro o they/them.

**Una vez por clon**, para que los hooks valgan con cualquier IDE: `git config core.hooksPath .githooks`.

## 2. Quién hace qué

| Quién | Hace | No hace |
|---|---|---|
| **Elvis** | Decide, orquesta a los agentes, fusiona los PR, toca el celular y lo que es real | — |
| **Agente obrero** (Codex, Gemini…) | Código, pruebas, ataques y mutaciones, en una rama o en el clon `D:\3lvix\contextapp-gpt` | Leer datos o `.env`; fusionar; tocar la base real |
| **Agente revisor** (otro agente, o el mismo en una sesión nueva) | La pasada del paso 6 sobre el diff, sin saber por qué el autor cree que está bien | Corregir el código: solo informa |

Que el revisor no sea la misma conversación que escribió el código: se le pasa solo el alcance (rama y archivos), nunca la explicación del autor.

## 3. El flujo de una tarea, paso a paso

1. **Elegir** una tarea de `docs/PENDIENTES.md` (o de la cola de la sección 7). Una por PR.
2. **Rama:** `git fetch && git checkout -b elvis/<tema> origin/main`.
3. **Escribir** el cambio y sus pruebas. Mismo estilo que el archivo: español, nombres de prueba que dicen la regla, comentarios que explican el *porqué*. Líneas de 100 caracteres en Dart, Kotlin y `ml/`; mira el `ruff` de cada `pyproject.toml`.
4. **Correr las pruebas** de lo que se tocó (sección 5). Todas en verde, y `flutter analyze` / `ruff check` limpios.
5. **Actualizar la documentación** del cambio en el mismo PR: marcar en `PENDIENTES.md` lo terminado (`- [x] … (dd/mm, quién)`), anotar lo nuevo, el README de la carpeta y `HALLAZGOS.md` si es un hallazgo que resistió pruebas. **Ojo:** `infra/reporte/reporte.py` lee la tabla «Por semana» de `PENDIENTES.md`: no cambies su forma (`| **S8** 01–07/12 | … |`).
6. **Pasada del revisor** (sección 4). Con fallos, se corrige con una prueba que lo reproduzca y, en ruta crítica, se repite la pasada.
7. **Commit** (sin coautor) y **push**: `git push -u origin elvis/<tema>`.
8. **PR:** `gh pr create --base main` con *Qué cambia*, *Pruebas* (números: cuántas pasan, mutaciones detectadas/total) y *Para probarlo*. Sin «Generated with».
9. **Esperar el CI** (`gh pr checks <n>`). Si falla, se arregla en la misma rama.
10. **Avisar a Elvis** que puede fusionar. Después: `git checkout main && git pull`, borrar la rama local y seguir con la siguiente.

## 4. El revisor sin Claude: la pasada de mutaciones

Reemplaza al agente `probador` de `.claude/agents/probador.md` (léelo: es la especificación completa).

1. Foto del árbol: `git status --short > antes.txt` y el hash de `git diff`.
2. Escribir un `mutaciones.json` **fuera del repo** (carpeta temporal) con 8 a 20 mutaciones sobre las líneas del diff: cada una rompe una regla concreta (un `>=` por `>`, quitar un filtro, cambiar una fecha, llamar a otra función…).
3. Correrlas: `python .github/probador/mutar.py mutaciones.json` (formato y detalles en su encabezado). Restaura y comprueba cada archivo.
4. Buscar fallos con entradas difíciles (bordes de fechas en hora de Lima, listas vacías, `null`, texto con ñ, CRLF, carreras al volver al launcher…), en archivos temporales, sin tocar el repo.
5. Comparar el árbol con la foto: tiene que ser idéntico.
6. Informe: tabla `# | archivo:línea | mutación | regla | DETECTADA/VIVA | prueba` y `RESULTADO: detectadas=<n> total=<n> fallos=<n>`.

**Umbral:** en rutas críticas (`mobile/`, `supabase/`, `contracts/`, `backend/`, `ml/paridad/`, `extraer.py`) 0 fallos y ≥ 90 % de mutaciones detectadas. En lo demás (reporte, scripts, documentación) 0 fallos.

**Que no se vuelva infinito** (pasó el 27/11: 6 rondas sobre el lector de una tabla): cuenta como fallo solo lo que el cambio rompe o empeora frente a `origin/main`. Lo que ya estaba igual antes y los detalles de formato se anotan en `PENDIENTES.md`, no se arreglan agrandando el PR.

**Nunca detengas al revisor a mitad de la pasada:** puede dejar una mutación aplicada en el código (pasó el 27/11: «Abrir ContextApp» quedó sin abrir nada). Si hubo que detenerlo, compara cada archivo con su versión buena antes de seguir.

## 5. Comandos por carpeta (Windows, en esta PC)

| Carpeta | Pruebas |
|---|---|
| `mobile/` | `cd mobile; flutter analyze; flutter test --no-pub` |
| `mobile/` Kotlin | `cd mobile/android; ./gradlew :app:testDevDebugUnitTest -Ptarget=lib/main_dev.dart -q` (resultados en `mobile/build/app/test-results/`) |
| APK de release (R8) | `cd mobile; flutter build apk --flavor dev -t lib/main_dev.dart --release` (unos 8 min) y `bash ../.github/r8/onnx.sh build/app/outputs/mapping/devRelease/mapping.txt` |
| `ml/` | `cd ml; uv sync --locked; uv run ruff check .; uv run python -m pytest -q tests` |
| `backend/` | `cd backend; uv sync; uv run ruff check .; uv run pytest` y, antes de un push, `bash backend/tests_integracion/levantar.sh` |
| `infra/reporte/` | la línea de `.github/workflows/reporte.yml` (pytest con versiones fijas), con `--with tzdata` en Windows; los 8 PDF sintéticos, con sus mismos pasos |
| `contracts/` | `uv run --with jsonschema --with rfc3339-validator contracts/validar.py` |
| `supabase/` | `bash supabase/tests/ejecutar.sh` (necesita Docker) |

Trampas de esta PC que ya costaron tiempo:
- **Bash:** usar el de Git (`C:\Program Files\Git\bin\bash.exe`), nunca el de WSL (no existe y todo «falla»).
- **`VIRTUAL_ENV`** puede apuntar a `backend/.venv`: `unset VIRTUAL_ENV` antes de `uv run` en otra carpeta.
- **Clon sin `gradlew`:** está ignorado por git; copiar `mobile/android/gradlew*` y `gradle/wrapper/gradle-wrapper.jar` desde el repo.
- **La APK de release usa R8, la de depuración no:** un fallo de R8 solo aparece en la APK del CI (pasó el 27/11 con ONNX: HALLAZGOS O3). Reglas en `mobile/android/app/proguard-rules.pro`.
- **Codex en su sandbox** (`codex exec … -s workspace-write`) no puede correr `flutter` ni `uv` (se cuelgan) ni a veces bash: escribe el código y las pruebas, y Elvis (o un agente con terminal) las corre. En la extensión de VS Code, con permiso para la terminal, sí puede.
- **El sandbox no limita la lectura:** revisa en el registro del agente (`--json`) que no abrió nada fuera de su carpeta.

## 6. Cómo orquesta Elvis

**Con Codex en VS Code (extensión):**
1. Abre la carpeta del repo o del clon. Codex lee este archivo solo.
2. Modelo y razonamiento: en el selector del chat; `gpt-6.2-astra` con razonamiento bajo para tareas acotadas, medio o alto para diseño o fallos difíciles.
3. Una tarea por conversación, con esta plantilla:

```
Tarea: <una frase>. Rama: elvis/<tema> desde origin/main.
Lee AGENTS.md, CLAUDE.md y mobile/CLAUDE.md (o la carpeta que toque).
Qué: <lo que debe hacer, con archivos y funciones si los sabes>.
Restricciones: no leas datos ni .env; no commitees; líneas de 100.
Pruebas: <qué deben comprobar>; cada una con la mutación que la hace fallar.
Al final: archivos tocados, pruebas nuevas, y lo que no hiciste o no estás seguro.
```

4. Cuando termine: corre las pruebas de la sección 5 (o pídeselo si tiene terminal) y, en **otra** conversación, la revisión del paso 6 con la plantilla de abajo.
5. Si está bien: commit, push y PR (pasos 7 a 10), o pídeselo indicando «sin coautor».

**Plantilla para el revisor:**

```
Revisa la rama elvis/<tema> (git diff origin/main). Archivos: <lista>.
Sigue AGENTS.md sección 4: 8 a 20 mutaciones con .github/probador/mutar.py y entradas difíciles.
Ruta <crítica / no crítica>. No corrijas nada: entrega la tabla y RESULTADO.
```

**Con Gemini en Antigravity:** abre el repo y, si no toma este archivo solo, pégale al empezar «Lee AGENTS.md y CLAUDE.md y síguelos». Vale la misma plantilla. Gemini CLI lo toma solo por `.gemini/settings.json`.

## 7. Estado al 27/11/2026 y cola de trabajo

| # | Rama o archivo | Estado | Qué falta |
|---|---|---|---|
| 1 | `elvis/onnx-r8` | Fusionada en #191. El CI comprueba ONNX Runtime en la APK de release | Verificado en el Xiaomi con Dev 137 el 27/11 (HALLAZGOS O3) |
| 2 | ML, reporte y sustento | Fusionados #194 (pruebas y fechas), #195 (meta de validez) y #196 (sustento del plan 2.4) | Completado |
| 3 | `elvis/launcher-robusto` | Fusionada en #193. Incluye caché de íconos, enrutado de aperturas y aviso de error en Ajustes | Medir en el celular cuánto tarda el cajón al volver al inicio |
| 4 | Demo del launcher, **martes 01/12** | Ver la sección 8 | — |
| 5 | El resto de `docs/PENDIENTES.md` | — | En orden de camino crítico: lo que pide la demo y la prueba de campo primero |

Los stash del clon `D:\3lvix\contextapp-gpt` ya están en las ramas de las filas 2 y 3 o fusionados: se pueden borrar.

## 8. La demo del martes 01/12

### Antes de la presentación

1. Comprueba la compilación en **ContextApp Dev → Estado**. La [Dev 152](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/actions/runs/46182234959) es el respaldo firmado para ARM64. Si ya hay una versión más reciente instalada y probada, usa esa versión para el ensayo.
2. Selecciona **ContextApp Dev · Inicio** como pantalla de inicio predeterminada.
3. Mantén presionado el fondo del launcher, ingresa el PIN y selecciona **Pruebas: forzar nivel → Lo que diga el modelo**.
4. Comprueba en Ajustes que el estado sea «En observación» o «Protección activa». Si aparece «Todavía sin tu modelo», las aperturas aún no cuentan para la activación.
5. Abre una app crítica desde el launcher al menos **cinco veces en un mismo día de Lima**, a más tardar el lunes 30/11. Solo cuentan las evaluaciones con el modelo del dueño fuera de un simulacro. Con exactamente cinco, el modelo debe clasificar las cinco como normales. En observación la app se abre con cualquier nivel, pero los resultados medio y alto cuentan como PIN. La protección se activa al día siguiente del primer día que cumpla cinco o más evaluaciones y un máximo de 10 % de PIN.
6. Abre Ajustes al día siguiente y confirma si la protección ya está activa.

Si se necesita comprobar la recepción de eventos del ensayo, Elvis puede comparar los
conteos por tipo en el proyecto dev antes y después de la apertura:

```powershell
supabase db query --linked --project-ref lkuetwpkobgjukeekkyq "select tipo, count(*) from public.eventos_entrada e join public.participantes p on p.id = e.participante_id where p.codigo = 'P05' and tipo like '%riesgo%' group by 1"
```

### Durante la presentación

1. Abre una aplicación común desde el launcher para mostrar el inicio y el cajón.
2. Abre una aplicación crítica con **Lo que diga el modelo** y explica lo que ocurre según el modo que viste en Ajustes.
3. Si necesitas mostrar ambos comportamientos de forma reproducible, indica que activarás un **nivel forzado de prueba**. En Ajustes usa **Medio: pedir PIN** para mostrar el desafío y **Alto: ocultar las críticas** para mostrar que la aplicación crítica desaparece del cajón y del buscador. Los niveles forzados funcionan en observación y no cuentan como evaluaciones del modelo.
4. Al terminar, restaura **Lo que diga el modelo**.

Si Xiaomi vuelve a pedir la app de inicio, elige «ContextApp Dev · Inicio» → «Siempre». Con el teléfono conectado por USB también se puede restaurar con `adb shell cmd package set-home-activity pe.uni.contextapp.dev/pe.uni.contextapp.launcher.LauncherActivity`.
