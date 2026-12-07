# Informe técnico y de arquitectura — ContextApp v2

**BORRADOR EDITABLE** · 08/11/2026, actualizado el 06/12/2026 · Responsable: Elvis (con Steven y Juan en sus secciones)

> **Para el equipo.** Es el entregable del 06/12 (PLAN §13.4). El borrador de arquitectura se adelantó a S7. Reemplaza al `ARQUITECTURA.md` que figuraba como pendiente en el índice. Describe **cómo está hecho y por qué**; el detalle vivo sigue en los README de cada carpeta y en el código, así que aquí se resume y se enlaza, no se copia. Lo marcado **[PENDIENTE]** se completa con los datos o las pruebas finales.

## 1. Qué es

ContextApp es un **modelo predictivo de seguridad móvil**. Detecta si el uso del celular (dónde, cuándo y qué tipo de app) es del dueño o de otra persona, y en un *launcher* pide un PIN u oculta las apps críticas. **El modelo es el núcleo; la APK es el instrumento de recolección.** El problema, los objetivos y las hipótesis están en [PLAN §2 y §3](PLAN.md#2-problema-objetivos-y-beneficios).

## 2. Arquitectura

![Arquitectura de ContextApp](arquitectura/diagrama.png)

```
Celular (Flutter + Kotlin) ──RPC──▶ Supabase (fuente de verdad, outbox)
                                        │ LISTEN/NOTIFY + barrido del outbox
                                        ▼
    PC del equipo: relay ──▶ RabbitMQ ──▶ ingesta · calidad · paradas · registro
                                        │             └──▶ Postgres ──▶ Grafana
                                        ▼
                      ml/ (entrenamiento por lotes) ──▶ registro de modelos
                                        │
                                        ▼
Celular ◀── ONNX + umbrales ── Supabase Storage (bucket privado `modelos`)
```

| Componente | Qué hace | Dónde |
|---|---|---|
| App de recolección | Captura uso de apps, desbloqueos, ubicación, movimiento y estado del celular; guarda en un *buffer* local y envía por RPC | [mobile/](../mobile/README.md) |
| Supabase | Identidad, consentimientos, ubicaciones, simulacros, modelos y un *outbox* de 3 días. RLS en todas las tablas | [supabase/](../supabase/README.md) |
| Relay | Lleva el outbox a RabbitMQ (*ida*) y escribe en Supabase lo que vuelve a la app, como `modelo.publicado` (*vuelta*) | `backend/relay/` |
| Ingesta | Valida, normaliza y guarda el histórico (`usos`, `sesiones`, `movimiento` y la copia cruda de cada sobre) en la PC | `backend/ingesta/` |
| Calidad | Cobertura por participante, que decide la validez, y alertas | `backend/calidad/` |
| Paradas | Paradas y lugares habituales diarios, para vigilar la recolección | `backend/paradas/` |
| Registro de modelos | Publica los modelos de `ml/` y borra del bucket los de quien se retira | `backend/registro_modelos/` |
| Adaptación | Motor de política (niveles, sombra, cambio de hábitos, recalibración). Su consumidor guarda cada `riesgo.evaluado` y las respuestas «fui yo», y un juicio diario busca cambios de hábitos | `backend/adaptacion/` |
| `ml/` | Limpieza, paradas, variables, 7 algoritmos, evaluación, exportación ONNX y paridad | [ml/](../ml/README.md) |
| Launcher (v2) | Baja el modelo y el perfil del dueño, comprueba sus huellas, corre la inferencia ONNX en el celular y aplica la política de protección. Si el modelo no se puede usar, pide el PIN | `mobile/.../launcher/`, `inferencia/` |
| Infraestructura | RabbitMQ, Postgres, Prometheus y Grafana en Docker Compose en la PC del equipo | [infra/](../infra/README.md) |

### 2.1 El pipeline del curso

| Etapa | Cómo se cubre |
|---|---|
| **Contexto** | Captura nativa en Kotlin (`UsoAppsCollector`, `UbicacionCollector`, `MovimientoCollector`) |
| **Procesamiento** | Paradas y lugares habituales; variables de la sesión con el mismo cálculo en `features.py` y `Features.kt` |
| **Decisión** | Puntaje del modelo ONNX en el celular y nivel según los percentiles del dueño |
| **Adaptación** | Launcher: uso normal, PIN u ocultar; sombra del día 1; «fui yo»; cambio de hábitos y recalibración |

### 2.2 Arquitectura orientada a eventos

- **Contrato único:** 13 eventos CloudEvents 1.0 y un contrato de archivo, el manifiesto del modelo, todos en [contracts/](../contracts/README.md). Ningún productor ni consumidor se implementa sin su esquema, y el CI valida cada ejemplo.
- **Bus:** RabbitMQ, *exchange* `contextapp.eventos` de tipo *topic*, colas *quorum* con su DLQ.
- **Consumidores idempotentes** por `id` del evento.
- **Coreografía del retiro:** `participante.retirado` hace que cada servicio borre lo suyo; el registro, además, los modelos del bucket.
- **Un servicio no importa a otro.** Lo que dos piezas tienen que hacer igual va a `contextapp_comun`, como la escritura de `modelos`.

## 3. Datos

| Dónde | Qué | Por qué allí |
|---|---|---|
| Supabase | Identidad, consentimientos, ubicaciones, simulacros, modelos, outbox (3 días) | Es la fuente de verdad, y la app solo habla con Supabase |
| PC del equipo | Histórico de `usos`, `sesiones`, `movimiento` y la copia cruda de cada sobre | Capacidad para 80 participantes en el plan gratuito (PLAN §8.5); respaldo diario |
| `ml/datos/` | Extracciones y cortes congelados | Nunca en git; se borran después del 31/12 (decisión D) |

**Reglas que explican casi todas las decisiones:**
- **El celular nunca es autoridad** sobre nada que afecte el modelo, la privacidad o la identidad.
- **Ninguna variable usa la identidad de la app.**
- **Toda fecha se convierte a `America/Lima`** antes de contar días o ventanas.

## 4. Seguridad y privacidad

- **RLS en todas las tablas**, con pruebas SQL que se comprueban por mutación. Cada migración da sus propios permisos.
- **El servidor controla** los simulacros (`0017`, `0021`), el retiro (`0020`), el corte a los 30 días (`0019`) y la ruta de los modelos (`0022`).
- **Seudonimización:** el identificador es un UUID más un código `Pxx`, sin IMEI (ADR 0005). La hoja que vincula código y persona está fuera del sistema.
- **Coordenadas a 4 decimales**, reducidas a 3 el 31/12 en Supabase y en la PC (`ingesta_svc.reduccion`, ADR 0004).
- **Derechos del participante:** copia de sus datos, retiro con borrado en todas las bases y quitar un tipo de dato.
- **Permisos de la APK congelados** desde el 13/10 (`permisos.yml`).
- **Auditoría del 04/11.** Se revisaron el aislamiento entre cuentas, los permisos en la PC, el retiro, la copia del historial y los simulacros. Se restringió el acceso a archivos de configuración y respaldos. Las correcciones de retiro y copia se comprobaron de punta a punta, y las de simulacros se verificaron en dev y con mutaciones. [Hallazgos S1, S2, S3a y S6](HALLAZGOS.md#resueltos).
- **Auditoría del 06/11.** Se detectó que un consumidor cancelado podía dejar la ingesta detenida con el contenedor sano. El servicio termina ante esa cancelación para que Docker lo reinicie. Se verificó la recuperación con dos pruebas de integración y se conciliaron los conteos entre el outbox y la PC. También se probaron con mutaciones el corte de captura y la exclusión de datos fuera del período en el entrenamiento. [O1 y registro](HALLAZGOS.md#registro).
- **Riesgos aceptados.** Revocar un permiso detiene la captura de ese tipo y conserva lo anterior. El retiro activa el borrado. La publicación sigue el flujo por PR y depende de la disciplina del equipo. Tras un reinicio de la PC, la ingesta y el respaldo requieren iniciar la sesión de operación. El outbox retiene los eventos hasta que se confirme la copia local. [Riesgos S5, S7 y S8](HALLAZGOS.md#riesgos-aceptados).

## 5. Calidad de datos

- **Validez (desde el 25/11, #169):** ≥ 20 días con datos y ≥ 70 % de las ventanas de 15 min entre el día 1 y el último día autorizado de cada uno. Se informa también cuántos cumplen la regla original, 28 días y 70 % de 30: con el tope del 02/12 solo la podía cumplir quien empezó hasta el 05/11. Desde el 08/11, la ventana se cuenta **por la hora del evento**, acotada por la de llegada (S14). Contar por llegada medía cada cuánto hablaba el celular, no si faltaban datos.
- **M15, captura espaciada:** Android espacia el trabajo periódico, y la ubicación falta en el 10 % a 92 % de las aperturas críticas. Se declara como limitación.
- **Panel de cobertura en Grafana** y alertas por participante.
- **Reporte de calidad y avance** en PDF, con formato APA (`bash infra/reporte/generar.sh`, desde el 10/11). Incluye la cobertura por participante en días completos, el muestreo de GPS y el avance frente al plan.
- **Calidad final (corte oficial del 06/12, tras los 3 días de gracia):** de las 14 personas con día 1, **4 son válidas** (P02, P04, P16 y P21, con coberturas de 70,7 % a 83,7 %) y 2 de ellas cumplen también la regla original. De las otras 10, cinco no llegaron a 20 días con datos, y cinco sí, pero con coberturas de 37,3 % a 69,5 %. Siguen en los datos como impostores. La gracia sumó 5 usos, 2 sesiones, 2 filas de movimiento y 1 ubicación. [Registro del 06/12](HALLAZGOS.md#registro).
- **La ficha de cada participante** sale del reporte (`bash infra/reporte/generar.sh`), que se regenera el 07/12 con las cifras definitivas; el PDF queda fuera de git.

## 6. Operación

- **Prender y apagar la PC:** `infra/proyecto.ps1 prender|apagar|estado`, con vaciado del outbox, comparación de conteos y respaldo.
- **Respaldo diario** del histórico (`infra/respaldos/respaldar.sh`).
- **Fallas conocidas:** síntoma, detección y contingencia en [infra/README.md](../infra/README.md#fallas-conocidas-y-qué-hacer).
- **Ramas:** `main` con CI; `recoleccion` es producción y se protege con `vigilar-recoleccion.yml`.

## 7. Pruebas y validación

| Nivel | Qué | Dónde |
|---|---|---|
| Contratos | 13 eventos y el manifiesto, con ejemplos válidos e inválidos | `contratos.yml` |
| SQL | Migraciones sobre una base desechable con la imagen de Supabase | `supabase-sql.yml` |
| Backend | Unitarias e integración real (RabbitMQ y dos Postgres) | `backend.yml` |
| `ml/` | Pruebas y paridad Python–ONNX; paridad en Android con emulador | `ml.yml`, `paridad-android.yml` |
| App | `flutter test` y pruebas JVM, incluida la paridad de variables | `apk.yml`, `kotlin.yml` |

**Cómo se valida cada cambio:**
- **Mutaciones:** se rompe la regla y alguna prueba tiene que fallar, siempre con una línea base sin romper que pase. Las del 08/11 están registradas en HALLAZGOS.
- **Comparar alternativas antes de decidir.**
- **Seguir un evento real** hasta la PC después de cada despliegue.

## 8. Decisiones

- **ADR 0001–0005:** Supabase y RabbitMQ, CloudEvents, ubicación como hipótesis, coordenadas en el servidor, identificador sin IMEI.
- **Decisiones A–L** de [PENDIENTES](PENDIENTES.md#decisiones). Las más recientes:
  - H, entrega de modelos;
  - J, prueba de campo en dev;
  - K, degradación sin ubicación con el mismo modelo;
  - L, qué cuenta de la pausa.
- **Umbrales del dueño (01/12, M19):** el P92 de sus aperturas críticas en validación pide el PIN y el P95 las oculta; con menos de 50 críticas, el P95 y el P99 de todas sus aperturas. Se comparó con P90/P95 sobre los mismos modelos: el nivel alto deja pasar a los mismos impostores, y el PIN del dueño no sube hasta el límite de la sombra (10 %). [Registro](HALLAZGOS.md#registro).
- **Elección del modelo de cada dueño:** el de mayor AUC en validación; ante un empate, menor EER, FAR y FRR, en ese orden. La prueba no interviene en la elección.
- **Sin simulacros:** la ventana cerró el 02/12 sin simulacros A o B válidos, así que la evaluación usa solo impostores cruzados, y el uso ajeno en el mismo teléfono queda como limitación.
- **Falla segura del launcher (25/11):** con un modelo publicado que no se puede usar, una app crítica pide el PIN. Abrirla dejaría pasar a cualquiera justo cuando algo falla; ocultarla castigaría al dueño por un error técnico. Un puntaje que no es número sigue siendo riesgo alto (M4).

## 9. Cierre de la operación

- **Capacidad usada** (medida el 05/12; la captura cerró el 02/12):
  - **Supabase real:** 41 MB de los 500 MB del plan gratuito (8 %). Tiene 24 participantes, 16 808 ubicaciones (4,1 MB) y 4086 eventos en el outbox (22 MB).
  - **PC del equipo:** 238 MB. `ingesta.eventos` tiene 128 454 sobres (143 MB); además, 54 700 usos, 22 604 sesiones y 9730 registros de movimiento. El respaldo comprimido pesa 31 MB.
  - **Lectura:** pasar el histórico a la PC (PLAN §8.5) dejó a Supabase con margen de sobra. Con todo en Supabase, ese plan se habría llenado en unos 9 días con 80 personas.
- **Incidentes de operación:** 12 en el [registro](../infra/README.md#registro-de-incidentes), del 25/10 al 14/11; después no se registró otro. Ninguno perdió datos de forma definitiva, porque el outbox y el celular guardaron lo pendiente hasta que la PC lo recibió.
  - **Causas:** Docker Desktop colgado, suspensiones y apagados de la PC, cortes de internet, sesiones revocadas por Supabase y dos errores de código. Uno era la ingesta concurrente sobre una sola conexión (#57). El otro, un consumidor cancelado que no se reiniciaba (#89).
  - **Lección:** un contenedor *healthy* no garantiza que lleguen los datos. Por eso `proyecto.ps1` compara los conteos del outbox con los de la PC y avisa de las sesiones caídas.
- **Prueba de campo** (29/11 al 05/12, con los tres del equipo en dev). Sale de `python -m adaptacion_svc.resultados` sobre el outbox de dev (06/12, [#241](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/issues/241)), que cuenta como FRR todo nivel medio o alto del dueño, también en sombra y en pausa. Las fallas del modelo piden el PIN sin enviar evaluación, así que no aparecen ahí.
  - **FRR por persona:** Elvis 13,2 % (5 de 38; IC 95 % 5,8–27,3 %), Steven 17,6 % (34 de 193; 12,9–23,6 %) y Juan 0 % (0 de 10; 0–27,8 %). Los tres juntos, 16,2 % (12,1–21,4 %), con Steven en 193 de las 241 evaluaciones. Los intervalos suponen aperturas independientes, así que son el mínimo de la incertidumbre.
  - **Activación:** Elvis desde el 29/11 y Juan desde el 04/12. Steven no salió de la sombra: sus días tuvieron 27 %, 18 % y 15 % de PIN, y hacía falta uno con 10 % o menos. Con la protección activa se pidieron 5 PIN: 3 respondieron «Fui yo», 2 quedaron sin responder y ninguno «No fui yo».
  - **Latencia** de la decisión en el celular: mediana de 13 ms, P95 de 58 ms y máximo de 89 ms en 241 evaluaciones.
  - **Batería** (Steven, una ventana de 8 h el 04/12, con `dumpsys batterystats`): unos 1,2 mAh por hora de CPU y wakelocks, alrededor del 0,6 % de la batería al día ([mediciones](entrega/MEDICIONES_CELULAR.md)).
  - **Juicio de hábitos.** Con los días hasta el 04/12 nadie muestra un cambio de hábitos. Con el último día de la prueba (05/12, juicio del 07/12 corrido el 06/12), Steven sí aparece: 26,9 %, 18,0 % y 15,1 % de PIN en sus 3 días con datos. No cambió de hábitos; es la falsa alarma prevista en M16 cuando el modelo le pide el PIN al dueño en más del 10 %. Nadie llega a los 100 puntajes que pide la recalibración (Elvis 57, Juan 10).
  - **Modelos finales en dev** (06/12): los del corte oficial para Elvis (bosque LT) y Steven (bosque LTM), con el `sha256` comprobado en el bucket. Juan sigue con el de su ensayo, porque P11 no es dueño válido.
  - **Estabilidad:** el launcher de Elvis se congeló la mañana del 05/12 (no abría apps ni el cajón) y Android lo cerró a las 18:34 por falta de memoria, como el 03/12. Cada sincronización de 15 min crea un motor de Flutter nuevo que no devuelve toda su memoria virtual, y con el launcher como inicio el proceso no muere: falla a las ~33 h ([M21](HALLAZGOS.md#abiertos)). Por eso Elvis tiene una sola evaluación el 05/12. La captura no perdió datos. Para la demo se reinicia el celular esa mañana.
  - **Lectura:** el FRR quedó por encima del 8 % de diseño, sobre todo por Steven; con 3 personas no se generaliza. En el celular de Steven, las 2 de 13 aperturas medidas por cable sin un punto de GPS reciente fueron las 2 de riesgo alto (M15).
- **Lo que quedó para la Fase 2:**
  - Desplegar cada consumidor en su propio contenedor ([docker-compose.fase2.yml](../infra/docker-compose.fase2.yml)). No cambia el código. Si una réplica tuviera que recargar el modelo vigente, cada una necesitaría su propia cola exclusiva ([infra/README](../infra/README.md#pendiente-para-la-fase-2)).
  - Repetir los simulacros A y B con el mismo teléfono.
  - Comparar el bosque con XGBoost usando el mismo reparto temporal.
  - Decidir si la actualización dentro de la app llega a recolección.
  - Reutilizar un solo motor de Flutter para la sincronización de fondo (M21), y comprobarlo con 36 h de medición.
- **Después del 31/12:** reducir las coordenadas a 3 decimales en Supabase y en la PC, rehacer el respaldo y borrar los parquet de cada máquina (decisión D).
