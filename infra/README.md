# infra/ — la PC del equipo

**Dueño:** Elvis.

Todo lo que corre en la PC con Docker Desktop (WSL2). La PC solo hace conexiones **de salida** (a Supabase); ningún puerto se expone fuera de `127.0.0.1`.

```
infra/
├── docker-compose.fase1.yml      # RabbitMQ, Postgres de servicios, Prometheus, Grafana (+ relay y backend con --profile servicios)
├── docker-compose.fase2.yml      # S8: un contenedor y una BD por servicio
├── .env.example                  # copiar a .env (no se versiona)
├── rabbitmq/
│   ├── definitions.json          # exchanges, colas quorum, DLX, políticas de reintento
│   └── enabled_plugins           # management + prometheus
├── postgres/init/                # esquemas por servicio (se ejecuta al crear el volumen)
├── respaldos/respaldar.sh        # respaldo diario del histórico (Postgres de servicios)
├── prometheus/prometheus.yml
└── grafana/
    ├── provisioning/             # datasources y proveedor de paneles
    └── dashboards/
        ├── cobertura.json        # el panel que hay que mirar todos los días
        ├── verificar.py          # corre las consultas de los paneles de verdad
        └── verificar.sh
```

La infraestructura se conserva de la v1 sin cambios: lo único que cambió con la v2 son los **nombres de las colas y de los esquemas**, porque cambiaron los servicios ([PLAN §17](../docs/PLAN.md#17-estructura-del-repositorio)).

## Arrancar y parar

**La primera vez**, o después de cambiar `infra/.env`:

```powershell
Copy-Item infra/.env.example infra/.env   # solo la primera vez, y completar
docker compose -f infra/docker-compose.fase1.yml up -d
```

**El día a día**, para retomar y dejar, con el script `infra/proyecto.ps1`:

```powershell
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 prender   # al prender la PC
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 apagar    # antes de apagarla
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 estado    # chequeo, sin cambiar nada
```

| Acción | Qué hace |
|---|---|
| `prender` | Abre Docker Desktop si no responde (y avisa si está colgado), hace `start` de todo, incluido el perfil `servicios`, y espera a que Postgres y RabbitMQ estén *healthy*. Después sigue el vaciado tramo por tramo (outbox de Supabase → `ingesta.q` → `ingesta.eventos`): si un tramo no avanza en ~1,5 min, reinicia una vez ese servicio. Al final compara los conteos de las últimas 48 h entre Supabase y la PC, revisa las DLQ y respalda si el último respaldo tiene más de 12 h |
| `apagar` | Respalda si hace falta y hace `stop` de todo: conserva datos y colas, y Postgres no arranca en recuperación la próxima vez |
| `estado` | Contenedores, colas, DLQ, pendientes en Supabase, último guardado en la PC, conteos comparados, **quién quedó sin sesión** y edad del último respaldo |

En el arranque del 28/11, pasaron 44 s entre la lectura de 1 063 pendientes en el outbox
y la primera en cero. La primera lectura con ambas colas en cero llegó 7 min 20 s después.
El tiempo total observado entre lecturas fue de 8 min 4 s. [Registro de la medición](../docs/HALLAZGOS.md#registro)

`prender` y `estado` avisan, con su código y desde cuándo, a los participantes en recolección que se quedaron sin sesión: Supabase revocó todos sus tokens (S16 en [HALLAZGOS](../docs/HALLAZGOS.md)) y su celular captura sin enviar. Mira solo la sesión más reciente de cada uno (una vieja abandonada puede conservar tokens sin revocar). Solo lee Supabase real; no cuenta a quien se retiró, a quien terminó sus 30 días ni a quien nunca inició sesión. La consulta se prueba con `bash infra/test_sesiones_caidas.sh`, en un Postgres desechable con participantes inventados (necesita Docker), a mano y en el CI (`infra.yml`).

`-ExecutionPolicy Bypass` hace falta porque Windows no deja correr scripts sin firmar por defecto. El archivo va en UTF-8 **con BOM**: sin él, PowerShell 5.1 rompe las tildes.

A mano, el núcleo son estos dos comandos, con `--profile servicios` para incluir al relay y al backend:

```powershell
docker compose -f infra/docker-compose.fase1.yml --profile servicios start   # volver
docker compose -f infra/docker-compose.fase1.yml --profile servicios stop    # dejar
```

| Comando | Qué hace |
|---|---|
| `stop` / `start` | Para y arranca los contenedores conservándolo todo. Es lo normal |
| `up -d` | Los **crea** si no existen, o los **recrea** si cambió el compose o `.env` |
| `down` | Borra los contenedores. **Conserva los volúmenes**: no se pierden datos |
| `down -v` | Borra también los volúmenes. **Esto sí borra todo** |

> **Si cambias una variable de `infra/.env`, `start` no basta.** Las variables se fijan al crear el contenedor, así que hay que recrearlo con `up -d`. Con `start` arrancaría con el valor viejo y parecería que el servicio está roto.

**Apagar la PC no pierde nada.** Los eventos se acumulan en el outbox de Supabase con `publicado_en` nulo, y al volver el relay hace un barrido por `seq` y recupera todo en orden. Es el motivo de que el relay esté diseñado así ([ADR 0001](../docs/adr/0001-supabase-entrada-rabbitmq-bus.md)). Con 80 participantes, el margen es de **unos 7 días** apagada antes de que el outbox se acerque a los 500 MB del plan gratuito ([PLAN §8.5](../docs/PLAN.md#85-capacidad-hasta-80-participantes-en-el-plan-gratuito)).

## El histórico vive aquí: respaldo diario

Desde la versión 2.2 del plan, `usos`, `sesiones`, `movimiento` y una copia de cada evento (`ingesta.eventos`) están **solo** en el Postgres de los servicios: la ingesta borra del outbox de Supabase lo que ya está aquí y tiene más de 3 días. Si este disco falla sin respaldo, se pierde el dataset.

```bash
bash infra/respaldos/respaldar.sh
```

Hace un `pg_dump` de `contextapp_servicios` a `C:\respaldos\contextapp\servicios_AAAAMMDD_HHMM.dump`, comprueba que se pueda leer y guarda los 14 más recientes (`RESPALDOS_DIR` y `RESPALDOS_CONSERVAR` los cambian). Necesita la Fase 1 corriendo.

**Van en `C:` a propósito.** Los datos de Docker están en `D:` (`D:\Docker\wsl\disk\docker_data.vhdx`), y `C:` es otro disco físico: si falla uno, queda el otro. `G:` es Google Drive: no sirve, porque el respaldo lleva coordenadas.

Para que corra solo cada día, hay una tarea en el **Programador de tareas** de Windows (creada el 03/11). Para rehacerla:

1. Abrir **Programador de tareas** → **Crear tarea básica**.
2. Nombre: `ContextApp respaldo`. Desencadenador: **Diariamente**, a una hora en que la PC suela estar prendida.
3. Acción: **Iniciar un programa**. Programa, **con las comillas** (sin ellas, Windows corta la ruta en `C:\Program` y la tarea falla con `0x80070002`): `"C:\Program Files\Git\bin\bash.exe"`. Argumentos: `-lc "mkdir -p /c/respaldos/contextapp && bash /d/3lvix/CONTEXTAPP/infra/respaldos/respaldar.sh >> /c/respaldos/contextapp/respaldo.log 2>&1"`.
4. Al terminar, en sus propiedades: en **Configuración**, marcar **Ejecutar la tarea lo antes posible si no hubo un inicio programado**; en **Condiciones**, desmarcar **Iniciar la tarea solo si el equipo está conectado a la corriente alterna** (la PC es portátil). Dejar **Ejecutar solo cuando el usuario haya iniciado sesión**, porque Docker Desktop necesita la sesión.
5. Probarla: clic derecho → **Ejecutar**. El resultado debe ser `0x0`, y `respaldo.log` debe terminar en `== Listo`. La tarea se ve en **Biblioteca del Programador de tareas**; el resumen inicial solo lista las que ya corrieron.

**Restaurar** en una base vacía: `docker compose -f infra/docker-compose.fase1.yml exec -T postgres-servicios pg_restore -U contextapp -d contextapp_servicios --clean --if-exists < servicios_AAAAMMDD_HHMM.dump`.

El respaldo lleva coordenadas a 4 decimales: no copiarlo a una nube ni a un pendrive sin cifrarlo antes.

**Solo la cuenta de Elvis los puede leer.** Desde el 04/11, `infra/.env` y `C:\respaldos\contextapp` dan acceso únicamente a esa cuenta, a `SYSTEM` y a los administradores, porque la PC tiene otras cuentas de Windows. Si se rehace el equipo o se crea la carpeta de nuevo, en PowerShell (el `*S-1-5-…` es `SYSTEM` y Administradores, sin depender del idioma de Windows):

```powershell
icacls infra\.env /inheritance:r /grant:r "${env:USERNAME}:F" "*S-1-5-18:F" "*S-1-5-32-544:F"
icacls C:\respaldos\contextapp /inheritance:r /grant:r "${env:USERNAME}:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F"
```

**`rellenar` vuelve a normalizar todo lo que sigue en el outbox, en la PC y en Supabase.** Se usó al pasar a la versión 2.2 y sirve para recuperar datos que se perdieron en el camino (incidente del 01/11). Es idempotente: repetirlo no duplica nada. Para saber si hace falta, comparar los conteos por tipo del outbox (`eventos_entrada`) con `ingesta.usos`/`sesiones` en la PC y `ubicaciones` en Supabase:

```bash
cd backend
uv run --env-file ../infra/.env python -m ingesta_svc.rellenar
```

## La reducción de coordenadas del 31/12

El consentimiento promete que el 31/12/2026 las ubicaciones pasan de ~11 m a ~110 m (de 4 a 3 decimales). `ingesta_svc.reduccion` lo hace en la PC y en Supabase a la vez: encuentra solo toda columna de coordenadas y todo JSON, también en tablas que se agreguen después, y si al final queda algo con 4 decimales deshace todo. Antes del 31/12 se niega a aplicar.

1. Con la Fase 1 prendida, contar lo que queda. No cambia nada:
   ```powershell
   cd backend; uv run --env-file ../infra/.env python -m ingesta_svc.reduccion
   ```
2. El 31/12, aplicar. **Es irreversible:**
   ```powershell
   uv run --env-file ../infra/.env python -m ingesta_svc.reduccion --aplicar
   ```
   Tiene que terminar con «no quedó ninguna coordenada con más de 3 decimales en las dos bases».
3. Hacer un respaldo nuevo (`bash infra/respaldos/respaldar.sh`) y borrar los anteriores de `C:\respaldos\contextapp`: tienen 4 decimales.
4. Borrar las colas v1 de RabbitMQ si siguen (S4), y los parquet de `ml/datos` en cada máquina (decisión D).

## Si un participante pide sus datos o se retira

**Copia completa.** El botón de la app solo trae lo que está en Supabase y avisa que el resto se pide por correo (`0016`). Al recibir el pedido, confirmar que quien escribe es esa persona y generar la copia con su código:

```bash
cd backend
uv run --env-file ../infra/.env python -m ingesta_svc.copia --codigo P02 --resumen                # solo cuenta
uv run --env-file ../infra/.env python -m ingesta_svc.copia --codigo P02 --salida C:/ruta/P02.json
```

Solo lee las bases. Rehúsa escribir dentro del repositorio o sobre otra copia, y deja las coordenadas a 3 decimales. **Entregar el archivo solo a esa persona y borrarlo después.**

**Retiro.** La app dispara el borrado y la ingesta lo hace en las dos bases, salvo `participantes` (su código no se reutiliza) y `consentimientos` (la prueba de lo que aceptó). Fuera de esas bases quedan:

- Los parquet de `ml/datos/`: la próxima `extraccion` borra la carpeta de quien se retiró. **Correrla en cada máquina que tenga el dataset.**
- Los respaldos: desaparece de ellos cuando rotan, en 14 respaldos.

## Levantar todo, de cero

1. Abrir **Docker Desktop** y esperar a que diga *Engine running*.
2. La infraestructura:
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml up -d
   ```
3. Los servicios propios (relay, ingesta, calidad), desde la raíz del repo:
   ```powershell
   docker build -t contextapp-backend -f backend/Dockerfile .
   docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d
   ```
4. Comprobar que están los seis arriba:
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml --profile servicios ps
   ```
5. Abrir el panel: http://localhost:3000 → usuario `admin`, contraseña de `GRAFANA_ADMIN_PASSWORD` en `infra/.env` → carpeta *ContextApp* → **Cobertura de captura**.
6. Si el panel sale vacío, mirar el log del relay: es quien saca los eventos del outbox.
   ```powershell
   docker compose -f infra/docker-compose.fase1.yml logs -f relay
   ```

**El paso 3 necesita que `SUPABASE_DB_URL` apunte al proyecto correcto.** Es la única pieza con la clave de Supabase: si apunta al proyecto real y los datos están en dev, el relay no encuentra nada que publicar y el panel se queda vacío sin dar error.

| Servicio | URL local |
|---|---|
| RabbitMQ (consola) | http://localhost:15672 (vhost `contextapp`) |
| Grafana | http://localhost:3000 (usuario `admin`) |
| Prometheus | http://localhost:9090 |
| Postgres de servicios | `localhost:5433`, base `contextapp_servicios` |

El contenedor `rabbitmq-topologia` importa `definitions.json` por la API HTTP y termina. Si cambias la topología, vuelve a ejecutarlo: `docker compose -f infra/docker-compose.fase1.yml up rabbitmq-topologia`. La importación es idempotente, pero **no borra** lo que ya no está en el archivo: las colas de la v1 (`contexto.q`, `prediccion.q`, `recomendaciones.q`, `historial.q` y sus DLQ) siguen ahí hasta que se eliminen a mano desde la consola o con `rabbitmqctl delete_queue`.

> **`postgres/init/` solo se ejecuta al crear el volumen.** Si ya levantaste la Fase 1 con los esquemas de la v1, los nuevos no aparecen solos. Para aplicarlos sin borrar nada:
>
> ```powershell
> docker compose -f infra/docker-compose.fase1.yml exec -T postgres-servicios `
>   psql -U contextapp -d contextapp_servicios -f /docker-entrypoint-initdb.d/01_esquemas.sql
> ```
>
> Los esquemas viejos (`contexto`, `prediccion`, `recomendaciones`, `historial`) quedan vacíos y se pueden borrar con `drop schema … cascade`. No hay datos de participantes todavía, así que también vale recrear el volumen: `docker compose -f infra/docker-compose.fase1.yml down -v`.

## El panel de cobertura

Es **el** panel del proyecto: dice si los participantes están capturando o no. Hasta el 15/12 hay que abrirlo todos los días, porque un participante cuya captura se rompió no avisa, y con 30 días el margen es de solo 2 ([PLAN §6.1](../docs/PLAN.md#61-muestra)).

Se abre en http://localhost:3000 → carpeta *ContextApp* → **Cobertura de captura**.

**Desde el 08/11 cuenta por la hora del evento (S14), así que hoy y ayer siempre se ven más bajos de lo que van a quedar:** los eventos llegan en tandas, y al 08/11 el 10 % tardaba más de 13 h y el 1 %, más de 23,6 h. Las alertas revisan anteayer por eso. Para un día, la cifra buena es la de dos días después. El historial anterior se recalculó con `cd backend; uv run --env-file ../infra/.env python -m calidad_svc.recalcular --aplicar` (sin `--aplicar`, solo muestra el antes y el después).

| Fila | Qué mirar |
|---|---|
| De un vistazo | Participantes con datos hoy, válidos (≥ 28 días y ≥ 70 %), cobertura media de 7 días, alertas de ayer |
| A quién llamar | Tabla ordenada de **peor a mejor**: a quien hay que llamar está arriba. «Sin datos (días)» en 2 o más casi siempre es la optimización de batería de su marca |
| Tendencia | Una línea por participante. Lo que se busca a ojo es una línea que cae a cero **y se queda** |
| Salud del backend | Outbox pendiente, descartados a la DLQ, y los mensajes de cada cola |

Dos umbrales están puestos a propósito en el número de [PLAN §6.1](../docs/PLAN.md#61-muestra) y no en uno «de aviso temprano»: 70 % de cobertura y 28 días. Avisar antes llena el panel de rojo por un día flojo y la gente deja de mirarlo.

**Los identificadores son texto: en un panel con unidad, la columna del participante va con unidad `string`.** Grafana le aplica la unidad del panel también a las columnas de texto que parecen números, y hasta el 08/12 «Días con datos» mostraba un identificador como `12345678` con la forma «12.3», y uno como `12e45678` (12 × 10⁴⁵⁶⁷⁸) con la forma «∞». Con la unidad `string`, Grafana no los convierte a número.

### Verificar los paneles

```powershell
bash infra/grafana/dashboards/verificar.sh
```

Un panel con un error de SQL **no falla al provisionarse**: aparece en el tablero con un aspa roja y, si nadie lo abre ese día, nadie se entera. Esto levanta un Postgres desechable, crea el esquema `calidad` con tres participantes sintéticos —uno sano, uno cuya captura se rompió y uno al límite— y ejecuta cada consulta.

También comprueba que cada métrica que citan los paneles de Prometheus **exista con ese nombre exacto**. `prometheus_client` le agrega `_total` al nombre de todo `Counter`, así que una consulta a `contextapp_eventos_procesados` no encuentra nada: la serie se llama `contextapp_eventos_procesados_total`. Un panel así sale vacío y parece «todavía no hay datos». Tres paneles tenían ese error cuando se escribieron.

## El reporte visual para el profesor

Un PDF con formato APA 7 que reúne lo importante del estudio: participación, avance de cada uno en sus 30 días, eventos por día, cobertura por participante, muestreo de GPS (M15), patrones de uso, ubicación y movimiento, perfil de la muestra, pruebas del CI y avance frente al plan. Desde el 11/11, como pidió el docente, trae también **resultados por participante**: tres tablas (captura, uso y contexto de cada uno, con el estado de su último envío), el uso por app con su nombre, por hora, el cruce de app y hora, y por categoría, más el **Anexo A con una ficha por participante**. Desde el 12/11 trae además la **movilidad** de cada uno, sin coordenadas: km por día, radio de giro, lugares por día, entropía, tiempo en casa y en tránsito, dónde está a cada hora y dónde abre las apps. Al 03/12 tiene unas 73 páginas, 26 figuras y 23 tablas, más una figura por participante en el anexo: el texto va en negro y los gráficos, en color. Sirve como **informe de calidad semanal** (S7).

Junto al PDF queda el **cuaderno Jupyter** `participantes.ipynb` ejecutado con los mismos datos: tablas con todas las métricas, las mismas gráficas y la ficha de cada uno. Para ver un solo participante, se pone su código en `PARTICIPANTE` y se vuelve a ejecutar. Las cifras salen del mismo código (`participantes.py` y `graficos.py`), así que coinciden con el PDF.

```bash
powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 prender   # primero: que lo acumulado llegue a la PC
bash infra/reporte/generar.sh                                         # → infra/reporte/salida/, con la fecha y hora en el nombre
bash infra/reporte/generar.sh --docente "Nombre del docente"          # con el docente en la portada
bash infra/reporte/generar.sh --datos infra/reporte/salida/datos_<fecha>.json   # solo el PDF, sin la Fase 1
```

**Para escribir el texto sin extraer cada vez (02/12).** Las cifras se extraen una vez por corte (el 03/12 para el ensayo y el 06/12 para el oficial). Mientras tanto, se edita el texto en `reporte.py` y se rehace solo el PDF con `--datos`. Así no consulta las bases ni ejecuta el cuaderno, tarda unos 40 s y no necesita la Fase 1. El PDF se llama `Reporte_ContextApp_<fecha de los datos>_texto_<ahora>.pdf`, así no se confunde con uno de datos nuevos. Conviene abrirlo en un lector que recargue solo al cambiar el archivo, como SumatraPDF o una extensión de PDF de VS Code. Desde el 02/12 las imágenes van en binario (`rl_config.useA85 = 0`): el PDF pasó de 81 a 42 s y de 7,2 a 5,9 MB, con las mismas 66 páginas, el mismo texto y las mismas 40 imágenes.

- **Qué deja en `salida/`**, todo con la fecha y hora de Lima en el nombre (`AAAA-MM-DD_HHMM`), para no pisar los anteriores y poder compararlos: `Reporte_ContextApp_<fecha>.pdf`, `Participantes_ContextApp_<fecha>.ipynb` (el cuaderno con resultados, para abrir en Jupyter o VS Code), `Participantes_ContextApp_<fecha>.html` (el mismo cuaderno, para quien no tiene Jupyter) y `datos_<fecha>.json`. Para volver a ejecutar un reporte anterior, se pone su `datos_<fecha>.json` en `DATOS`.
- **El cuaderno se sube sin resultados.** Un `.ipynb` ejecutado guarda sus tablas y gráficas dentro del archivo, así que subirlo sería subir datos de participantes. `.github/workflows/reporte.yml` rechaza cualquier `.ipynb` del repo con resultados, prueba las métricas con datos sintéticos (`test_participantes.py`), ejecuta el cuaderno con ellos y arma ocho PDF: un caso normal, todos en su día 1, alguien que ya terminó sus 30 días, nadie con día 1, después del tope del 02/12, movilidad con varios participantes, movilidad con empate y un caso donde las reglas de validez vigente y original dan conteos distintos. En Linux usa Liberation Serif, con las mismas métricas que Times. `revisar_pdf.py` verifica el texto esperado de cada escenario.
- **Después del día 30, «terminó».** La cobertura, los días vacíos y los promedios se cuentan solo hasta el día 30 de cada uno, o el 15/12 si llega antes (el corte de la migración 0019). Después el servidor rechaza sus datos a propósito: esos días no son vacíos ni falta de envío, y el estado pasa a «terminó» en vez de «sin enviar».
- **`extraer.py` se detiene si se cuela un dato personal.** `participantes.anonimizar()` cambia el UUID por el código y revisa todo `datos.json` contra una **lista blanca** (`participantes.ESQUEMA`): solo pueden salir esas tablas y esas columnas, con valores sueltos (texto, número, booleano o nulo). Una tabla o columna que no está ahí, una lista o un objeto dentro de una fila, o un texto con forma de UUID, hash, correo o coordenada detienen la extracción antes de escribir el archivo. Una lista negra (buscar coordenadas o UUID en todas sus formas) dejaba pasar formas nuevas: el probador encontró 11 el 12/11. Un paquete que no está en el catálogo pasa a nulo aunque el celular lo haya mandado en claro, porque el celular nunca es autoridad sobre la privacidad. Del modelo del celular solo sale la marca, si está en `participantes.MARCAS` («Otra» si no), y del consentimiento solo si existe (sí o no, sin la versión), porque el participante puede editar esos textos. Además, cada columna de texto tiene una forma cerrada en `participantes.FORMATOS` (fecha, código, enum, paquete…), así que ningún texto libre puede viajar en ninguna columna. Las pruebas exigen además que cada consulta del histórico filtre `origen = 'real'` y cuente fechas y horas en `America/Lima`.
- **Los gráficos se entienden solos (pedido del profesor, 01/12).** Cada figura lleva dentro un título y una línea de cómo leerla (`graficos.LEYENDAS`, que aplica `_guardar`), así se entiende también fuera del PDF. Una figura nueva sin su entrada en `LEYENDAS` hace fallar `test_graficos.py`.
- **Aporte de cada variable (01/12).** Si la corrida de `ml/` se hizo con `pipeline --analisis`, `extraer.leer_modelos()` trae `importancias.csv` del modelo elegido de cada dueño: la caída de AUC-ROC en validación al desordenar cada variable y cada bloque (T, L, M), calculada por `ml/contextapp_ml/interpretabilidad.permutacion`. El PDF y el cuaderno la muestran por bloque y con las variables que más aportan; sin análisis, se omite.
- **Índice y método detallado (01/12).** El PDF abre con un índice de secciones y subsecciones (con enlaces y marcadores en el lector de PDF; `reporte.Documento` lo arma con `multiBuild`). El Método explica los grupos de variables T, LT y LTM, especifica las 49 variables (`reporte.VARIABLES`, que `test_reporte.py` compara con `ml/contextapp_ml/features.py`: una variable nueva en el modelo hace fallar el CI hasta agregarla aquí) y trae las tablas de algoritmos y de métricas. Las tablas de más de 14 filas se parten entre páginas con el encabezado repetido.
- **Criterio de las variables, regla de solo ubicación y escala (05/12, pedidos del profesor).** El Método trae la tabla de qué se descartó o se ajustó al preparar las variables y por qué (`reporte.CRITERIO_VARIABLES`, del criterio de Juan en `ml/README`). Si sobre la corrida elegida se corrió `contextapp_ml.regla_ubicacion`, los resultados del modelo comparan el modelo con la regla «fuera de un lugar habitual → PIN» en sus dos variantes, también a igual PIN al dueño. Si la corrida trae `tiempos.csv` (el pipeline lo escribe desde el 05/12), Implementación y mantenimiento estima cuánto tardaría actualizar los modelos de 1000 usuarios (`participantes.resumen_escala`): con una muestra fija de impostores por dueño y con todas las aperturas de los demás, y el peso de lo que baja cada celular. Las frases que comparan cifras solo salen cuando los datos las respaldan.
- **Correlación entre las variables y modelo de datos (05/12).** Si sobre la corrida elegida se corrió `contextapp_ml.correlaciones`, los resultados del modelo traen, después de la importancia, el mapa de calor de la correlación de Spearman entre las 17 variables con nombre (`graficos.calor_correlacion`), el de las 49 del modelo en el orden de `ml/contextapp_ml/features.py` y separadas por grupo (`graficos.calor_correlacion_todas`, `participantes.VARIABLES_LTM` y `GRUPOS_LTM`; `test_las_49_de_la_correlacion_son_las_del_modelo_en_su_orden` falla si cambian en `ml/`), las variables que no cambiaron en ningún dueño, la tabla de los pares con \|ρ\| ≥ 0,7 y si van juntos por su cálculo o por los datos (`participantes.resumen_correlacion` y `POR_CONSTRUCCION`). El Método trae, tras la arquitectura, el **modelo de datos**: el diagrama relacional `docs/arquitectura/modelo_datos.png` y la tabla de qué guarda cada tabla (`reporte.TABLAS_DATOS`). El diagrama se escribe en PlantUML: al cambiar `modelo_datos.puml`, volver a renderizarlo con `java -jar plantuml.jar -tpng -charset UTF-8 docs/arquitectura/modelo_datos.puml` (el `plantuml.jar` viene con la extensión de VS Code; no hace falta Graphviz, usa el motor Smetana) y commitear los dos. PlantUML guarda la fuente dentro del PNG: `test_el_png_del_diagrama_es_el_del_puml` falla en el CI si el PNG quedó viejo, y `test_cada_tabla_del_modelo_de_datos_existe`, si una tabla del reporte ya no está en las migraciones ni en el backend.
- **Implementación y mantenimiento (03/12, pedido del profesor).** Una sección entre la validación técnica y el avance: los 5 pasos de la puesta en marcha con su responsable, el mantenimiento de rutina y cada cuánto, las fallas más frecuentes (resumen de la tabla de abajo; una prueba exige que la cifra de fallas del PDF sea la de esa tabla) y qué pasa al terminar el estudio. Es texto fijo, en `reporte.seccion_implementacion`: si cambia la operación, se cambia ahí.
- **Lo que pidió el profesor en la demo del 01/12.** La introducción dice cuándo interviene ContextApp (después del desbloqueo, al abrir una crítica) y qué pasa en sus dos casos: el tercero que ya desbloqueó y el dueño en un lugar nuevo. El Método trae los estudios previos con sus variables y métricas, «Dónde está la aplicación» (en los tres grupos, como categoría; «tiempo» es el momento de la apertura) y «Cómo se personaliza y se actualiza el modelo», separando lo que ya hace el prototipo de lo diseñado. Los resultados explican cómo leer el AUC-ROC (no es un porcentaje de aciertos) y suman la **matriz de confusión al umbral de la app**, en aperturas (`reporte.filas_errores`). En las figuras, los grupos se rotulan «T tiempo y app», «LT + lugar» y «LTM + movimiento» (`reporte.ETIQUETAS_GRUPO`). Lo que todavía no existe está en [PENDIENTES](../docs/PENDIENTES.md#pedidos-del-profesor-demo-del-0112).
- **Resultados preliminares del modelo (desde el 01/12).** `extraer.leer_modelos()` toma la última corrida de `ml/` entre las de control, el ensayo del corte y la oficial (`ml/datos/corridas/control_*`, `ensayo_*` y `oficial_*`, la de corte más reciente; hasta el 03/12 solo leía `control_*`, y la oficial del 06/12 habría quedado fuera sin aviso). El título de la sección dice cuál es: preliminares, provisionales o del modelo, y el cuaderno lo dice con las mismas palabras (`participantes.TITULO_MODELO` y `NOMBRE_CORRIDA`) y pasa solo métricas por código Pxx: validez de cada candidato, AUC-ROC, AUC-PR, EER, FAR/FRR y umbrales de validación y de la prueba con impostores cruzados. Si existe `infra/.env.dev`, `extraer.DEV` agrega la prueba de campo del launcher en las cuentas de prueba (evaluaciones por día, latencia, «Fui yo» y modelos vigentes); sus códigos son los de dev, no los de la recolección. El PDF suma la sección «Resultados preliminares del modelo» (validez, mapa de calor por algoritmo y grupo, ablación de H1, modelo elegido por dueño y prueba de campo; desde el 08/12, también «Cada algoritmo con cada grupo de variables»: las figuras de `analisis/` de ml/ redibujadas con media y desviación entre dueños, AUC-ROC, EER y el FRR junto al FAR al umbral medio, porque un FRR bajo solo no dice nada, y la tabla del cambio de AUC de H1 por algoritmo, como `analisis/h1.csv`; lo calculan `participantes.resumen_modelos` → `por_metrica` y `h1_por_algoritmo`, y lo dibuja `graficos.barras_algoritmos`), una línea del modelo en la ficha de cada participante, y el cuaderno, su sección 9. Sin corrida ni `.env.dev`, la sección se omite. Las tablas nuevas están en `participantes.ESQUEMA` y pasan por la misma revisión de privacidad.
- **La movilidad se calcula dentro de la base, con las coordenadas que nunca salen de ella.** Las tres consultas de `extraer.GEOMETRICAS` (`movilidad_dia`, `estado_hora`, `aperturas_lugar`) limpian los puntos con las reglas del resto del sistema: una muestra por instante, sin los saltos de más de 55 m/s al llegar y al salir (por participante, sin cortar en la medianoche, como `ml/contextapp_ml/limpieza.quitar_saltos`; `paradas_svc` limpia día por día), y un punto está en un lugar habitual si queda a 65 m o menos (la variable `en_lugar_habitual` de `ml/`). De la base salen solo km, metros, conteos y categorías. Dos controles lo vigilan:
  - `test_movilidad_no_saca_coordenadas`: en el select principal, una coordenada solo aparece dentro de una distancia.
  - `participantes.SIN_NEGATIVOS`: en esas tablas ningún número puede ser negativo, y en el Perú toda coordenada lo es.

  Reglas del cálculo:
  - **Días que cuentan:** los completos con GPS en al menos 12 horas distintas (`MIN_HORAS_GPS`). El 12/11, los días tenían de 13 a 24 horas con GPS o de 1 a 8, sin nada en medio.
  - **Kilómetros:** dentro de una parada, el punto cuenta en el centro de la parada, para que el ruido de quien está quieto no sume. El 12/11 eso quitaba de 0,1 a 0,4 km por día (mediana de cada participante, en los mismos días).
  - **Ubicación de una apertura:** el último punto de los 15 minutos previos, como en el entrenamiento. La parte en un lugar habitual se da con 20 aperturas con ubicación o más (`MIN_APERTURAS_UBICADAS`).
  - **Las consultas SQL se prueban contra un Postgres de verdad** (`test_movilidad_sql.py`), con recorridos inventados de resultado conocido, y las figuras, sin taparse con 1 a 11 participantes (`test_graficos.py`). En el CI hay un servicio `postgres:17`, y una prueba saltada hace fallar el paso. En la PC:
    ```bash
    docker run --rm -d --name contextapp-reporte-sql -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:5435:5432 postgres:17
    REPORTE_PRUEBA_DB_URL=postgresql://postgres:postgres@127.0.0.1:5435/postgres uv run --no-project --python 3.12 --with "numpy==2.5.4" --with "matplotlib==3.11.2" --with pytest --with "psycopg[binary]==3.3.6" pytest -q infra/reporte
    docker rm -f contextapp-reporte-sql
    ```
    La prueba se niega a correr si la base ya tiene los esquemas `paradas` o `ingesta`, así que nunca toca la Fase 1.
- **Las apps se nombran solo desde el 08/11.** Solo viajan con nombre las apps del catálogo, y el catálogo de apps comunes se aplicó el 07/11: antes, WhatsApp o Facebook llegaban como un código cifrado. Las demás se agrupan como «Fuera del catálogo», y su código no sale de la base. El modelo no usa el nombre, solo la categoría.
- **Los umbrales van en `infra/.env`** (`REPORTE_HORAS_ATENCION=6`, `REPORTE_HORAS_SIN_ENVIO=24`, `REPORTE_CATALOGO_DESDE=2026-11-08`; ver `infra/.env.example`). Sin valor, el reporte usa esos mismos; uno mal escrito (o atención ≥ sin enviar) detiene el reporte antes de consultar las bases. Se leen al generar, sin `up -d`, y se guardan en `datos_<fecha>.json`: el cuaderno muestra con cuáles se hizo y un reporte viejo se recalcula con los suyos. Para probar otro valor una sola vez: `REPORTE_HORAS_SIN_ENVIO=48 bash infra/reporte/generar.sh`. La meta del 70 % de cobertura no es configurable: es el criterio de validez del plan y está fija también en Grafana.
- **Solo lectura.** `extraer.py` consulta Supabase real y el Postgres de la PC sin escribir nada.
- **Solo agregados.** El archivo `salida/datos.json` guarda conteos por código `Pxx`, por día y por categoría. No guarda coordenadas ni UUID, y el perfil va sin código. `salida/` está en el `.gitignore`: el PDF se entrega a mano.
- **Las cifras se recalculan en cada corrida.** El texto del PDF se arma con los datos, con el «Avance frente al plan» de [PENDIENTES](../docs/PENDIENTES.md#avance-frente-al-plan) y con el conteo de las pruebas del repo. Si el avance no está al día, el PDF tampoco. Si la tabla del avance cambia de forma, `leer_avance()` se detiene con un error en vez de inventar cifras.
- **La cobertura se cuenta en días completos:** sin el día 1, que empieza a medio día, y sin hoy ni ayer, por la misma razón que las alertas (ver el apartado anterior). Si se cuentan, la cobertura sale más baja de lo que va a quedar.
- **Pide Times New Roman** (`C:\Windows\Fonts`), así que se genera en la PC del equipo. Las versiones de las bibliotecas están fijas en `generar.sh`.
- **Revisar el PDF antes de entregarlo,** página por página: el texto se escribe solo, pero algunas frases dependen de la fecha (el cierre de la instalación el 16/11, los simulacros desde el 26/11 y el corte oficial del 06/12). Desde el 06/12, los criterios de éxito toman sus cifras de la corrida y de la prueba de campo (`filas_criterios`): el AUC, el FRR y H1 salen de la última corrida, «Provisional» si no es la oficial, y la latencia de la prueba de campo. Cada estado se decide con la cifra redondeada que se lee. La batería y el estado del artículo no están en los datos: son las constantes `BATERIA` y `ARTICULO`, que se cambian a mano. Los riesgos y los hitos siguen siendo tablas fijas, con frases que cambian después del tope del 02/12.

## Los servicios en Docker

```powershell
docker build -t contextapp-backend -f backend/Dockerfile .
docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d
```

**No usar `up -d --build`** (desde el 21/11): Docker Compose v5 construye siempre con *bake*, que pide `--allow=fs.read=backend\Dockerfile` y falla con `failed to execute bake: exit status 1`; `COMPOSE_BAKE=false` ya no lo evita. `docker build` arma la misma imagen (mismo Dockerfile, contexto y nombre) y `up -d` recrea los contenedores que usan la imagen nueva.

**Antes de desplegar:** el build usa la carpeta tal como está, así que hay que estar en `main` y al día. No basta con recrear `backend`: `relay` usa la misma imagen y se quedaría con el código viejo. Después, comprobar que los eventos llegan: los recibidos en Supabase deben coincidir con los guardados en la PC, con las colas en 0.

**Desde el 08/11, el lanzador también levanta el consumidor de `registro.q`**, que borra del bucket los modelos de quien se retira. Necesita `SUPABASE_URL` y `SUPABASE_SERVICE_ROLE_KEY` en el contenedor: el compose las toma de `infra/.env` y no arranca si faltan. El consumidor las pide recién con el primer retiro: si faltaran, ese retiro fallaría con el error en el log y se reintentaría, pero la ingesta y los demás seguirían (lo comprueba `tests_integracion/test_lanzador.py`). Al primer arranque procesa los 74 `consentimiento.cambiado` que se acumularon en `registro.q` sin hacer nada con ellos (revocar no borra, decisión E), y la cola queda en 0.

Una sola imagen ([backend/Dockerfile](../backend/Dockerfile)) para el relay y el lanzador: cambia el `command`, no la imagen. Tres cosas que no son obvias:

- **El contexto de build es la raíz del repo**, no `backend/`. La imagen necesita también `contracts/`, porque `sobre.py` valida cada evento contra esos JSON Schema y sin ellos el servicio arranca y se cae al primer mensaje. Se copian **dentro** de la imagen y no se montan: montados, el contenedor podría estar validando contra una versión distinta de la que se probó.
- **`HOST_METRICAS=0.0.0.0` solo en el compose.** Por defecto los servicios escuchan en `127.0.0.1`, porque la PC no debe ser alcanzable desde la red. Dentro de Docker eso no sirve —Prometheus corre en otro contenedor— y ahí es seguro porque esos puertos no se publican al host.
- **No se hace `chown -R` del venv.** Costaba 394 segundos en Docker Desktop sobre Windows y duplicaba el venv en otra capa. El servicio solo necesita leer, y que los archivos sean de `root` y el proceso no es además mejor: no puede modificar su propio código. Un build limpio tarda ~50 s y la imagen pesa 385 MB.

### Puertos de métricas

| Puerto | Quién |
|---|---|
| 9110 | `lanzador_fase1` — los consumidores comparten proceso y registro, así que un solo endpoint los expone a todos |
| 9101 | relay |
| 9102–9106 | ingesta, calidad, paradas, registro_modelos, adaptacion (solo en la Fase 2) |

**9100 no se usa a propósito.** Es el puerto por defecto de **Flutter DevTools**, y la PC del equipo es también donde se desarrolla la app: chocaban cada vez que alguien tenía la app corriendo en VS Code. Es además el puerto convencional de `node_exporter` de Prometheus. El mapa vive en [comun/salud.py](../backend/comun/contextapp_comun/salud.py); al agregar un servicio, mirarlo antes.

Si un puerto está ocupado, el servicio **no arranca** y dice por qué. Es a propósito: antes el servidor de métricas moría solo y el servicio seguía corriendo sin exponer nada, así que el panel salía a medias y nada lo explicaba.

### Fase 2

```powershell
docker compose -f infra/docker-compose.fase2.yml up -d
```

[docker-compose.fase2.yml](docker-compose.fase2.yml) pasa cada consumidor a su propio contenedor. **No cambia una línea de código**: cada servicio tiene su `correr(parar)` y no sabe nada de los demás, así que la Fase 2 es un cambio de despliegue y nada más — que es justo lo que el diseño buscaba demostrar ([PLAN §8.4](../docs/PLAN.md#84-de-eventos-a-microservicios)).

Reutiliza la red y la infraestructura de la Fase 1, así que esa tiene que estar levantada. Lo que se puede demostrar ahí y no en la Fase 1: reiniciar un consumidor sin tocar los demás, ver su cola acumularse mientras está caído, y escalar uno solo con `--scale`.

## Topología de RabbitMQ

- Exchange `contextapp.eventos` (*topic*). Routing key = `type` sin prefijo ni versión (`uso.registrado`).
- Una *quorum queue* por consumidor. Reintentos y DLQ se configuran por **política** (`reintentos-<servicio>`), no por argumentos de cola: así el código puede declarar la cola solo con `x-queue-type: quorum` sin chocar (`PRECONDITION_FAILED`) y los límites se cambian sin recrear colas.
- A la DLQ solo llega lo rechazado sin reencolar (sobre inválido o `Permanente`). **El `delivery-limit: 5` de la política no frena los transitorios:** en RabbitMQ 4 un `nack` con `requeue` no cuenta para ese límite (medido el 03/11, `test_un_transitorio_sigue_en_la_cola_y_no_va_a_la_dlq`), así que se quedan en la cola reintentando cada 5 s hasta que se puedan procesar.
- De ahí el mensaje va a `contextapp.dlx` (*direct*) → `<servicio>.dlq`, con `dead-letter-strategy: at-least-once` (requiere `overflow: reject-publish`) para no perder mensajes al moverlos a la DLQ.

| Cola | Bindings |
|---|---|
| `ingesta.q` | `sesion.iniciada`, `sesion.terminada`, `uso.registrado`, `ubicacion.muestreada`, `movimiento.cambiado`, `celular.muestreado`, `simulacro.iniciado`, `simulacro.terminado` |
| `calidad.q` | `uso.registrado`, `sesion.iniciada`, `sesion.terminada`, `celular.muestreado` (llega cada 15 min aunque no se use el celular: es la mejor señal de que la captura sigue viva) |
| `paradas.q` | `ubicacion.muestreada` |
| `registro.q` | (solo los comunes) |
| `adaptacion.q` | `riesgo.evaluado`, `riesgo.confirmado` |
| `relay.salida.q` | `modelo.publicado`, `calidad.alerta` |

Las cinco colas de servicio reciben además `consentimiento.cambiado` y `participante.retirado`, que en [PLAN §8.3](../docs/PLAN.md#83-catálogo-de-eventos-cloudevents-10-prefijo-peunicontextapp) van a "todos": el primero para dejar de usar un tipo de dato revocado, el segundo como coreografía de borrado.

Dos detalles que no son obvios:

- **`registro.q` no recibe `modelo.publicado`:** es quien lo produce. Suscribirse a su propio evento haría un ciclo. Lo consume el relay, para dejar la fila en la tabla `modelos` que la app lee.
- **Ya no hay una cola con `#`** como la `historial.q` de la v1. En la v2 cada servicio declara los eventos que entiende, y la persistencia completa la hace `ingesta`. Una cola con comodín en un bus donde cualquiera puede publicar acumula mensajes que nadie sabe procesar y termina llenando la DLQ.

### Pendiente para la Fase 2

Con varias réplicas de un consumidor, una cola compartida reparte los mensajes entre réplicas. Para `adaptacion` eso está bien (cada mensaje lo procesa una sola réplica), pero si alguna réplica necesitara recargar el modelo vigente, cada una tendría que declarar su propia cola exclusiva (*auto-delete*) y, al arrancar, leer la versión vigente del registro de modelos.

## Fallas conocidas y qué hacer

Cada fila es algo que ya pasó o que se vio venir. **Antes de tocar nada, mirar el síntoma en esta tabla.** Al aparecer una falla nueva, agregarla aquí y al registro de abajo; si cambia un riesgo del estudio, también a [PLAN §16](../docs/PLAN.md#16-riesgos-y-mitigaciones).

| Falla | Síntoma | Cómo se detecta | Qué hacer | Prevención |
|---|---|---|---|---|
| **Docker Desktop colgado** | La interfaz abre, pero `docker ps` se queda esperando sin error. Relay e ingesta parados: el outbox de Supabase crece y nada llega a la PC | `docker info` con tiempo límite (en PowerShell, dentro de `Start-Job` + `Wait-Job -Timeout 30`). Los procesos `com.docker.backend` llevan días abiertos | Reiniciar Docker Desktop (ícono de la bandeja → *Restart*, o cerrarlo y abrirlo). Después, revisar las filas siguientes: es lo que suele venir detrás | Reiniciar Docker Desktop una vez por semana. Mirar el panel de Grafana a diario: si no se mueve, sospechar de esto. Con 80 participantes hay unos 7 días de margen antes de llenar Supabase (PLAN §8.5) |
| **`postgres-servicios` en recuperación** tras un apagado sucio | Log: `database system was not properly shut down; automatic recovery in progress` y `FATAL: the database system is in recovery mode`. El `backend` se reinicia en bucle porque no puede conectarse | `docker compose ... ps`: `postgres-servicios` *unhealthy* y `backend` *restarting* | **Esperar.** La recuperación es automática (el 01/11 tardó ~3 min en sincronizar el disco). Cuando el chequeo diga *accepting connections*, el backend se levanta solo. **Nunca** `down -v` ni borrar el volumen para "arreglarlo" | Apagar con `docker compose ... stop` antes de apagar la PC. Respaldo diario (sección de respaldos) |
| **Mensajes procesados en paralelo sobre una sola conexión** | Log del backend: `se reintenta ...: OutOfOrderTransactionNesting: transaction commit at the wrong nesting level`. Aparece cuando la cola trae muchos mensajes juntos (por ejemplo, después de una caída) | `docker logs contextapp-fase1-backend-1` con avisos que se repiten; `ingesta.q` no baja | **Detener solo el backend** (`docker compose -f infra/docker-compose.fase1.yml --profile servicios stop backend`) para que los mensajes no sigan reintentando en bucle. **Además puede perder datos sin avisar:** una transacción mezclada deshace las escrituras de otra y el evento queda marcado igual. Después de corregir, comparar conteos del outbox contra las tablas y reponer con `rellenar` (sección de respaldos). Corregido en el PR #57 (`bus.consumir` atiende de a uno) | La prueba `test_el_consumidor_atiende_de_a_uno_y_en_orden`. Todo servicio nuevo usa `bus.consumir`, nunca su propio `q.consume()` |
| **Se corta la conexión de la ingesta o de calidad a una base** (internet, Supabase, reinicio de Postgres) | Log: `consuming input failed` o `the connection is lost`, seguido de `se cortó la conexión a Supabase: reconectando`. Los eventos llegan a Supabase y a RabbitMQ, pero no a `ingesta.eventos`; el contenedor sigue *healthy* | `ingesta.q` con mensajes sin confirmar que no bajan; `se reintenta` repetido en el log | Nada si se recupera: la ingesta reconecta sola al siguiente intento y procesa lo acumulado. Si el corte sigue, reintenta cada 5 s sin perder nada. Si ves `the connection is lost` sin `reconectando`, el contenedor corre una imagen vieja: reconstruirla con `--build` | Las pruebas `test_la_ingesta_se_recupera_si_se_corta_la_conexion`, `test_calidad_se_recupera_si_se_corta_la_conexion` y `test_el_consumidor_lee_de_la_cola_y_se_recupera_si_se_corta_la_conexion` (paradas) |
| **Se corta internet mientras los servicios arrancan** (o justo después de `prender`) | Log del `backend` y del `relay`: `failed to resolve host 'aws-0-sa-east-1.pooler.supabase.com': Name or service not known`. Los dos mueren al conectarse y Docker los reinicia en bucle; `prender` termina con «sigue sin avanzar tras reiniciarlo» y «no pude leer Supabase tras 3 intentos» | `docker ps`: `backend` en *restarting* con `RestartCount` alto; `ingesta.q` sin consumidor; «último guardado en la PC» quieto | **Esperar a que vuelva internet; no tocar nada.** Docker los levanta solos en su siguiente reinicio con DNS (el 10/11, sin intervención). Comprobar con `proyecto.ps1 estado`: colas con 1 consumidor y «último guardado» al minuto. Los eventos esperan en el outbox; no se pierde nada | El reinicio automático de Docker ya lo cubre. Si el corte es largo, el `backend` puede quedar varios minutos en espera entre reinicios: un `docker restart contextapp-fase1-backend-1` lo acelera, sin riesgo (deduplica por id) |
| **Mensajes en una DLQ** | `<servicio>.dlq` con mensajes: eran inválidos o no cumplían su contrato (`Permanente`). Los fallos pasajeros no llegan aquí: se quedan en la cola | `rabbitmqctl -q -p contextapp list_queues name messages` (ver abajo) | Leer el motivo en el log del servicio. Si era una falla de entorno ya resuelta, devolverlos a su cola (procedimiento abajo). Si el sobre era inválido, **no** devolverlo: corregir la app | Revisar las DLQ en el chequeo diario |
| **El broker cancela el consumidor** (visto al despertar la PC de una suspensión) | `ingesta.q` crece con 1 consumidor y 0 sin confirmar; el contenedor sigue *healthy*; el relay publica con normalidad y `publicado_en` se llena. Log: `Consumer ... cancelled by the broker` | Medir `messages_ready` dos veces y mirar `max(guardado_en)` en `ingesta.eventos`. `consumers = 1` no prueba que esté consumiendo | Desde que se corrigió, el servicio muere con `ConsumidorCancelado` y Docker lo reinicia. Si no: `docker restart contextapp-fase1-backend-1`. Los mensajes esperan en la cola, y los consumidores deduplican por `id` | No suspender la PC. Tras moverla, comprobar la cola |
| **Un participante deja de enviar** | Sin eventos nuevos de un código en el outbox. Un envío suelto no significa que volvió: mirar también `celular.muestreado`, que llega cada 15 min aunque no se use el celular | Panel de cobertura → «A quién llamar»; o `supabase db query --linked --project-ref <real> "..."` con el último `recibido_en` por código | Contactarlo: que abra la app y mire el semáforo (permisos, optimización de batería, autoencendido en Xiaomi, sin internet). Si desinstaló, preguntar si quiere seguir | Guía de instalación por marca; el aviso de autoencendido de la app |
| **Supabase revocó la sesión de un participante** (S16) | El celular sigue capturando (`Sincronización terminada: 0 enviados (sin sesión)` en `adb logcat`) pero no envía nada. La app vuelve a la pantalla de ingreso | `proyecto.ps1 estado` → «Sesiones de los participantes en recolección». En Supabase real: todos sus `auth.refresh_tokens` con `revoked = true` | Pedirle que abra ContextApp y vuelva a entrar **con su misma cuenta**. Lo capturado no se pierde: el 14/11, P02 envió al entrar los 922 eventos de 40 h sin sesión | Intervalo de reutilización de tokens en 300 s, el máximo (`supabase/config.toml`; en dev desde el 14/11 y en real desde el 15/11). Cubre solo las caídas rápidas: 2 de las 8 medidas. La causa en la app se busca con el registro de renovaciones de la APK dev |
| **La contraseña de la tarjeta no entra** | La app dice «Correo o contraseña incorrectos» y la cuenta nunca registra un ingreso | `auth.users.last_sign_in_at` nulo. Supabase da el mismo error si la cuenta no existe en ese proyecto (por ejemplo, ContextApp Dev con una cuenta del real) | Revisar que sea ContextApp sin cinta DEV y el correo exacto. Sin cambiar nada, en el SQL Editor del proyecto real: `select encrypted_password = extensions.crypt('CLAVE', encrypted_password) from auth.users where email = 'pNN@contextapp.uni'`. Si da `false`, cambiarla con `update auth.users set encrypted_password = extensions.crypt('NUEVA', extensions.gen_salt('bf', 10)), updated_at = now() where email = 'pNN@contextapp.uni'`. El correo de recuperación no sirve: `@contextapp.uni` no recibe correos. Lo hace Elvis, y las consultas no se guardan en el editor | Comprobar la contraseña antes de entregar cada tarjeta. Contraseñas sin caracteres confusos (`o`, `0`, `l`, `1`) |
| **La tarea de respaldo no corre** | Sin `.dump` nuevo; la tarea existe pero `LastTaskResult` no es 0. `0x80070002`: la ruta quedó cortada en `C:\Program` por falta de comillas. `267011`: todavía no se ha ejecutado. Con `LastTaskResult` en 0, el `.dump` puede salir tarde: con la condición de corriente alterna activa, la tarea espera a que la PC esté enchufada | **Programador de tareas** → **Biblioteca del Programador de tareas** (el resumen solo lista las que ya corrieron), o `Get-ScheduledTask` imprimiendo `Execute` y `Arguments` por separado | Corregir en **Propiedades** → **Acciones**, con la ruta entre comillas, y ejecutarla a mano hasta ver `0x0` y el `.dump`. `Set-ScheduledTask` da «Acceso denegado» sin administrador: usar **Propiedades** | Mirar en el chequeo diario que el último `.dump` sea de hoy o de ayer. En **Propiedades** → **Condiciones**, desmarcar **Iniciar la tarea solo si el equipo está conectado a la corriente alterna** |
| **Una cuenta en dos celulares** | Dos modelos de celular para el mismo código, o el modelo guardado no coincide con el que el participante dice tener | `participantes.modelo_celular` distinto del real | En dev, cerrar la sesión en el celular sobrante. En `recoleccion`, avisar al equipo: los datos de ese código mezclan dos aparatos | Una cuenta por celular. Propuesta en PLAN §16: el servidor acepta una sola instalación por cuenta |
| **Colas sin consumidor que acumulan** | `registro.q` y `adaptacion.q` crecen (sus servicios aún no están escritos). Colas de la v1 (`historial.q`, `contexto.q`, `recomendaciones.q`, `prediccion.q`) siguen en el volumen de RabbitMQ y reciben copias | `list_queues`: colas que solo suben | Purgar `registro.q` y `adaptacion.q` mientras no exista su servicio. **`paradas.q` no se purga:** su servicio la vacía al desplegarse. Borrar las colas de la v1: importar `definitions.json` agrega, pero no borra lo viejo | Al cambiar la topología, borrar a mano lo que salió de `definitions.json` |
| **`psql` no está en el PATH** | `command not found` al intentar consultar Supabase | — | Leer con `supabase db query --linked "..."` (dev) o `--linked --project-ref yjzbktkovfjwdsxdmhst` (real). Escribir en el real lo decide Elvis | — |
| **El despliegue falla al construir la imagen** | `docker compose ... up -d --build` termina con `additional privileges requested: pass "--allow=fs.read=backend\\Dockerfile"` y `failed to execute bake: exit status 1`; los contenedores siguen con la imagen vieja | El mensaje al construir. `docker compose version` da v5 o más | Construir aparte: `docker build -t contextapp-backend -f backend/Dockerfile .` y después `docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d`. Comprobar con `proyecto.ps1 estado` | Compose v5 usa siempre *bake* y no deja pasar el permiso de lectura que pide; `COMPOSE_BAKE=false` ya no lo desactiva (visto al desplegar #161, 21/11) |
| **Vaciar lo acumulado tarda (disco HDD)** | Al prender tras varios días apagada, el outbox se vacía en minutos pero `ingesta.q` baja de a ~200 por minuto; `prender` puede terminar su espera de 20 min con avisos aunque todo funcione | `estado`: `ingesta.q` baja de forma pareja y la DLQ sigue en 0. En Prometheus, `contextapp_ingesta_paso_segundos` (paso `pc` ~0,3 s) | Nada: es la velocidad del disco. Volver a mirar con `estado` hasta que Supabase = PC | El disco de datos de Docker Desktop (`D:\Docker\wsl\disk\docker_data.vhdx`) está en el HDD por espacio, decisión del 21/11 (S17 en [HALLAZGOS](../docs/HALLAZGOS.md)): cada escritura confirmada tarda ~100–140 ms. Moverlo al SSD sería Docker Desktop → Settings → Resources → Advanced → Disk image location, con la Fase 1 apagada y un respaldo antes |

### Chequeo diario (2 minutos)

```powershell
docker compose -f infra/docker-compose.fase1.yml --profile servicios ps     # todo healthy
docker exec contextapp-fase1-rabbitmq-1 rabbitmqctl -q -p contextapp list_queues name messages messages_unacknowledged
docker logs --since 24h contextapp-fase1-backend-1 2>&1 | Select-String "WARNING|ERROR"
```

Lo normal: servicios *healthy*, `ingesta.q` y `calidad.q` cerca de 0, todas las `.dlq` en 0 y ningún `ERROR`. **_Healthy_ no basta:** solo dice que el proceso responde, no que las bases estén al alcance; una cola que no baja es la señal que cuenta. Después, el panel de cobertura en Grafana.

### Devolver mensajes de una DLQ a su cola

Solo cuando la causa ya está resuelta: si no, los inválidos regresan a la DLQ.

1. Activar el plugin de *shovel* (no viene activo): `docker exec contextapp-fase1-rabbitmq-1 rabbitmq-plugins enable rabbitmq_shovel rabbitmq_shovel_management`.
2. Abrir `http://127.0.0.1:15672` → **Queues** → la `.dlq` → **Move messages** → destino: la cola del servicio (por ejemplo, `ingesta.q`).
3. Comprobar con `list_queues` que la DLQ quedó en 0 y que la cola del servicio se vacía.
4. Los consumidores deduplican por el `id` del evento: devolver un mensaje que ya se había procesado no duplica nada.

### Registro de incidentes

| Fecha | Qué pasó | Impacto | Qué se hizo |
|---|---|---|---|
| 25/10 – 01/11/2026 | Docker Desktop colgado una semana | Relay e ingesta parados; los eventos esperaron en la cola de RabbitMQ y en el outbox. Sin pérdida | Reinicio de Docker Desktop el 01/11 |
| 01/11/2026 | `postgres-servicios` arrancó en recuperación por el apagado sucio | El backend se reinició en bucle ~3 min | Nada: recuperación automática correcta |
| 01/11/2026 | La ingesta procesaba hasta 20 mensajes a la vez sobre una conexión (`OutOfOrderTransactionNesting`); error latente desde el principio, visible solo con cola acumulada | Eventos reintentados en bucle; ninguno llegó a la DLQ | Se detuvo el backend, se corrigió (PR #57, de a uno y en orden), se redesplegó: cola en 0, DLQ en 0 |
| 01/11/2026 | Al desplegar la ingesta nueva y correr `rellenar`, se vio que ese mismo error **había perdido datos sin avisar** en las tablas de Supabase: 28 de 38 usos, 5 de 15 sesiones y 2 de 10 ubicaciones de P11, aunque los eventos figuraban como procesados | Pérdida temporal; el outbox conservaba todo | `rellenar` repuso todo desde el outbox: la PC coincide con el outbox (81 eventos) y Supabase tiene las 10 ubicaciones. Desde el PR de recuperación, `rellenar` repone en las dos bases |
| 03/11/2026 | Los respaldos estaban en `D:`, el mismo disco físico que los datos de Docker, y no había tarea automática. Además, la guía daba la ruta de `bash.exe` sin comillas, y la tarea falló con `0x80070002` | Sin pérdida, pero un fallo del disco se habría llevado la base y sus copias | Tarea diaria con la ruta entre comillas y respaldos en `C:`. Primer respaldo comprobado: `pg_restore --list` muestra las 6 tablas del histórico |
| 03/11/2026 | La contraseña de una tarjeta no coincidía con la de la cuenta | Un participante no pudo entrar. 16 cuentas siguen sin estrenar, y sus contraseñas no se han comprobado | Se cambió esa contraseña y entró. Pendiente: comprobar las demás antes de repartirlas |
| 12–14/11/2026 | Supabase revocó entera la sesión de P02 el 12/11 a las 19:44 (y antes, 6 veces la de P04 y una la de P11). Nadie se enteró hasta el 14/11 | P02 pasó 40 h sin enviar. Sin pérdida: lo capturado esperó en el celular | P02 volvió a entrar y salieron sus 922 eventos. Aviso nuevo en `proyecto.ps1`; intervalo de 300 s en dev; causa en investigación (S16) |
| 03/11/2026 | A las 17:39 se cortó la conexión con Supabase. El relay se cayó y se reinició solo; la ingesta abría esa conexión una sola vez y se quedó reintentando con ella muerta, unas 10 veces por segundo, con el contenedor en *healthy*. Se notó esa noche, al llegar los primeros eventos reales de P02 | 9 eventos tardaron unos 10 minutos en entrar a la PC. Sin pérdida: esperaron en la cola y en el outbox | Reinicio del `backend`. Después, reconexión y pausa de 5 s en los reintentos. Se comprobó además que el `delivery-limit` no aplica a los `nack` |
| 06/11/2026 | Tras varias suspensiones de la PC, por moverla de escritorio, el broker canceló el consumidor de la ingesta. Nadie atendía ese aviso: el proceso siguió vivo y el contenedor en *healthy* (#89) | La PC no guardó eventos de 13:33 a 18:17 (754 en cola). Sin pérdida: al reiniciar, la PC quedó igual que el outbox y P01 recibió sus `ubicaciones`. El respaldo del 06/11 no corrió a su hora | `docker restart` del backend. Corregido para que el servicio muera y Docker lo reinicie. Se quitó la condición de corriente de la tarea de respaldo |
| 03–04/11/2026 | La PC se apagó a las 21:47 con la Fase 1 corriendo y volvió a las 07:23. `postgres-servicios` arrancó en recuperación, y la ingesta y el relay murieron al arrancar y se reiniciaron solos. El respaldo de las 00:00 no corrió con la PC apagada: salió a las 07:38, 5 s después de enchufarla, lo que apunta a la condición de corriente alterna | Sin pérdida: 0 eventos pendientes en el outbox y conteos que cuadran (646 = 81 + 565). El histórico se actualizó con retraso | Nada en la PC. Pendiente: desmarcar la condición de la tarea y hacer `stop` antes de apagar |
| 28/10 – 04/11/2026 | P11 dejó de enviar. Ese mismo minuto revocó `movimiento`. El 03/11 llegó un envío (19:55–19:58) y el 04/11 volvió a dar el permiso y a enviar | Una semana casi sin datos de ese participante | Volvió sin que hiciera falta contactarlo. Seguir su cobertura |
| 10/11/2026 | Al prender el proyecto (Docker Desktop estaba colgado y respondió a los 2 min) se cortó internet unos minutos, hacia las 10:44. El `backend` y el `relay` no podían resolver el host de Supabase y se reiniciaron en bucle (18 veces el `backend`); `prender` terminó con avisos porque su único reinicio cayó dentro del corte | La PC no guardó eventos de 10:44 a 10:58. Sin pérdida: esperaron en el outbox (5003 pendientes), DLQ en 0, y a las 11:06 ya bajaban a ~110/min | Nada: Docker los levantó solos al volver la red (relay 10:57, backend 10:58). Se agregó la fila «Se corta internet mientras los servicios arrancan» |
