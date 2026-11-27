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
| 1 | `elvis/onnx-r8` en `D:\3lvix\CONTEXTAPP` | Regla de R8 para ONNX Runtime + `.github/r8/onnx.sh` y `probar.sh` en el CI. Arregla que el launcher se cerrara al abrir una app crítica (HALLAZGOS O3) | Si no tiene PR: revisión del paso 6 (ruta crítica), commit, PR. **Es lo más urgente para la demo** |
| 2 | `elvis/pruebas-ml-reporte` (en GitHub, commit `7160b3b`, sin PR) | Pruebas de ML (medio par, `trazabilidad()`, `congelar --preliminar`), fechas 2.4, pruebas del reporte y `leer_avance` estricto. Revisor: 0 fallos, 38 de 40 | Cuando se fusione el 1: `git fetch; git checkout elvis/pruebas-ml-reporte; git rebase origin/main` (si `PENDIENTES.md` choca, conservar lo de `main` y volver a marcar las casillas de esta rama), `git push --force-with-lease`, PR |
| 3 | `elvis/launcher-robusto` (en GitHub, commit `a43fb71`, sin PR): launcher robusto y rápido | Kotlin enruta las órdenes de abrir desde `paqueteParaAbrir`; prueba de que ContextApp no sale en el cajón; aviso «No se pudo abrir.»; caché de íconos y el cajón sin círculo en cargas cortas (sin mostrar la lista vieja: delataría las críticas). Medido: 8/8 y 7/7 mutaciones, 470 pruebas Dart | Después del 2: rebase sobre `origin/main`, actualizar `mobile/README.md` y `PENDIENTES.md` (marcar lo del cajón lento y lo que dejó anotado el probador), revisión (ruta crítica), PR |
| 4 | Demo del launcher, **martes 01/12** | Ver la sección 8 | — |
| 5 | El resto de `docs/PENDIENTES.md` | — | En orden de camino crítico: lo que pide la demo y la prueba de campo primero |

Los stash del clon `D:\3lvix\contextapp-gpt` ya están en las ramas de las filas 2 y 3 o fusionados: se pueden borrar.

## 8. La demo del martes 01/12

1. **Con la APK del PR 1 instalada** (llega sola al fusionar; si no, ContextApp Dev → actualizar): en el launcher, mantener presionado el fondo → PIN → «Pruebas: forzar nivel» → **«Lo que diga el modelo»** (el 27/11 quedó en «Normal» para poder usar el celular).
2. Abrir una app crítica desde el launcher y comprobar en dev que llegan: `supabase db query --linked "select tipo, count(*) from public.eventos_entrada e join public.participantes p on p.id = e.participante_id where p.codigo = 'P05' and tipo like '%riesgo%' group by 1"` (solo lectura).
3. **Día de sombra:** lo cuenta el celular desde la primera crítica evaluada con el modelo del dueño. Se activa tras un día con **5 evaluaciones o más** y **10 % o menos de PIN**: abrir las críticas (Gmail…) desde el launcher al menos 5 veces en un día.
4. **Plan B** si no se activa a tiempo: «Pruebas: forzar nivel» → «PIN» u «Ocultar» para mostrar cada comportamiento.
5. Si al volver al inicio aparece «Seleccionar una aplicación de la pantalla principal»: elegir «ContextApp Dev · Inicio» → «Siempre». Si el inicio volvió al de Xiaomi: `adb shell cmd package set-home-activity pe.uni.contextapp.dev/pe.uni.contextapp.launcher.LauncherActivity`.
