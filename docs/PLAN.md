# ContextApp — Plan y hoja de ruta (v2)

**Modelo predictivo de seguridad móvil basado en el patrón de uso del dueño: ubicación, tiempo y aplicación**

| | |
|---|---|
| **Curso** | Desarrollo Adaptativo e Integración con Software |
| **Universidad** | Universidad Nacional de Ingeniería — FIIS |
| **Equipo** | Elvis Arboleda · Steven Cadillo · Juan Medina |
| **Plataforma** | Android 10+ (Flutter + Kotlin nativo), desarrollado en VS Code |
| **Arquitectura** | Orientada a eventos en la captura e ingesta → microservicios mínimos (por confirmar) |
| **Versión** | 2.4 — 22/11/2026. El profesor adelantó la presentación final al **08/12**: se mueven las fechas y se cumplen todos los entregables (§13.4). La recolección termina el 02/12 para todos, y los simulacros se abren para todos desde el 24/11 (migración 0024). La 2.3 (06/11/2026): cada participante recolecta 30 días desde su primer envío, con corte automático y tope el 15/12; la instalación se extiende al 16/11; la división temporal pasa a 16/7/7 (§6.2, §9.5). La 2.2 (01/11/2026): el histórico pasa a la PC del equipo y Supabase queda como puerta de entrada, para soportar hasta 80 participantes en el plan gratuito (§8.5); se agrega cómo generar confianza al reclutar (§6.6) y se reparten las tareas desde S4 (§13.2). Incluye lo medido en dev con P05 hasta el 01/11: volumen del outbox (§8.5), batería (§11.1) y una cuenta usada en dos celulares (§16). La 2.1 (26/10/2026) corrió el cronograma una semana: la instalación del 13/10 no se realizó y pasó al 27/10. La 2.0 (11/10/2026) reemplazó a la v1.1 (recomendador de apps), tras la revisión del profesor del 06/10/2026 |

> Los diagramas usan Mermaid, que GitHub muestra de forma nativa.

---

## Índice

1. [Qué cambió respecto a la v1](#1-qué-cambió-respecto-a-la-v1)
2. [Problema, objetivos y beneficios](#2-problema-objetivos-y-beneficios)
3. [Preguntas de investigación e hipótesis](#3-preguntas-de-investigación-e-hipótesis)
4. [Alcance, supuestos y límites](#4-alcance-supuestos-y-límites)
5. [Requisitos del profesor y alineación con el curso](#5-requisitos-del-profesor-y-alineación-con-el-curso)
6. [Diseño del estudio](#6-diseño-del-estudio)
7. [Datos: qué se captura y cómo se protege](#7-datos-qué-se-captura-y-cómo-se-protege)
8. [Arquitectura](#8-arquitectura)
9. [Modelo predictivo y evaluación](#9-modelo-predictivo-y-evaluación)
10. [Capa adaptativa: política de protección](#10-capa-adaptativa-política-de-protección)
11. [La APK: versiones y requisitos](#11-la-apk-versiones-y-requisitos)
12. [Equipo y responsabilidades](#12-equipo-y-responsabilidades)
13. [Hoja de ruta](#13-hoja-de-ruta)
14. [Entregables para el martes 13 de octubre](#14-entregables-para-el-martes-13-de-octubre)
15. [Criterios de éxito medibles](#15-criterios-de-éxito-medibles)
16. [Riesgos y mitigaciones](#16-riesgos-y-mitigaciones)
17. [Estructura del repositorio](#17-estructura-del-repositorio)
18. [Buenas prácticas](#18-buenas-prácticas)
19. [Trazabilidad: decisión → fuente](#19-trazabilidad-decisión--fuente)
20. [Bibliografía verificada](#20-bibliografía-verificada)
21. [Pendientes por confirmar con el profesor](#21-pendientes-por-confirmar-con-el-profesor)
22. [Próximos pasos: seguir en dev después de la entrega](#22-próximos-pasos-seguir-en-dev-después-de-la-entrega)

---

## 1. Qué cambió respecto a la v1

| Aspecto | v1 (recomendador) | v2 (seguridad) |
|---|---|---|
| Núcleo del proyecto | App que recomienda accesos | **Modelo predictivo** que detecta si el uso corresponde al dueño. La APK es solo el instrumento de recolección |
| Pregunta | ¿Qué categoría usará en 15 min? | ¿Este uso (lugar, hora, app) es del dueño o de otra persona? |
| Muestra | Los 3 integrantes | **15 a 20+ participantes** de distintas edades durante **al menos 1 mes** |
| Clasificación de apps | 4 categorías | **Crítica / no crítica** como eje principal; la categoría queda como atributo |
| Variables de control | — | Edad, estado civil y rango de ingresos (en tabla separada y protegida) |
| Algoritmos | Gradient boosting | **Regresión logística, árboles de decisión, redes neuronales** (exigidos) + modelos de una clase |
| Etiquetas | Categoría usada después | No hay robos reales: **impostores cruzados + simulacros controlados** |
| Inferencia | En el servidor | **En el celular** (ONNX), al tocar una app crítica |
| Acción adaptativa | Reordenar sugerencias | **Pedir PIN u ocultar apps críticas** en un launcher opcional |
| Arquitectura | EDA completa + microservicios | EDA en la captura e ingesta; microservicios en versión mínima |
| Entregable académico | Informe del curso | Informe + **borrador de artículo científico** |

**Lo que se conserva sin cambios:** Supabase como autoridad, CI/CD con actualización automática en cada push, *flavors* `recoleccion`/`dev`, captura nativa en Kotlin, pruebas SQL con `ROLLBACK`, contratos de eventos y el reparto de roles.

Qué se conserva en el repositorio, carpeta por carpeta, está en [§17](#17-estructura-del-repositorio).

---

## 2. Problema, objetivos y beneficios

### 2.1 Problema

En los robos al paso y secuestros express, el delincuente obliga a la víctima a desbloquear el celular y abrir sus apps bancarias, que están a la vista en la pantalla. El bloqueo de pantalla de Android es **binario**: una vez desbloqueado, todo queda accesible (Mayrhofer et al.). No existe una segunda capa que considere *dónde*, *cuándo* y *cómo* se está usando el teléfono.

### 2.2 Objetivo general

Desarrollar y evaluar un modelo predictivo que, a partir de la correlación entre **ubicación, tiempo y aplicación**, estime si el uso actual del celular corresponde al patrón habitual de su dueño, y que active protecciones graduales sobre las apps críticas cuando el riesgo es alto.

### 2.3 Objetivos específicos

1. Construir una APK ligera que capture en segundo plano el uso de apps, la ubicación y el estado de movimiento, y los envíe a un servidor centralizado y confidencial.
2. Recolectar datos reales de **al menos 15 a 20 participantes** durante **al menos 30 días**, con su perfil de control (edad, estado civil, rango de ingresos).
3. Comparar **regresión logística, árboles de decisión, redes neuronales** y modelos de una clase, con métricas propias de la autenticación (FAR, FRR, EER, AUC).
4. Medir cuánto aporta la ubicación (H1) y explorar diferencias por perfil (H2).
5. Ejecutar el modelo **en el celular** y demostrar la política de protección en un launcher prototipo.
6. Redactar un **borrador de artículo científico** con los resultados.

### 2.4 Beneficios

| Para | Beneficio |
|---|---|
| Usuario | Una capa de protección para sus apps financieras que no estorba en el uso diario |
| Investigación | Un dataset local (Lima) de uso de apps con ubicación, y una evaluación honesta de un problema poco estudiado |
| Curso | Un sistema adaptativo real: aprende el patrón del dueño y ajusta su respuesta |
| Equipo | Un artículo publicable, si se mantiene el rigor metodológico |

---

## 3. Preguntas de investigación e hipótesis

**Pregunta principal.** ¿Puede un modelo que correlaciona ubicación, tiempo y aplicación distinguir el uso del dueño del uso de otra persona, con tasas de error aceptables para proteger apps críticas?

| Hipótesis | Enunciado | Cómo se prueba |
|---|---|---|
| **H1** | La ubicación mejora la detección del uso ajeno del celular: un modelo con tiempo, aplicación y ubicación (LT) distingue al dueño de otra persona con un AUC mayor que un modelo con solo tiempo y aplicación (T). **H0:** no hay diferencia de AUC entre LT y T | Ablación: modelo T (tiempo + app) vs. LT (+ ubicación) vs. LTM (+ movimiento), por participante, con intervalos de confianza por *bootstrap* |
| **H2** (exploratoria) | El error del modelo varía según la edad, el estado civil y el nivel de ingresos | Análisis descriptivo por grupo. Con n ≈ 20 **no se harán afirmaciones causales ni generalizaciones** |

**Antecedente directo de H1:** Fridman et al. (2017), con 200 personas durante al menos 30 días, encontraron que la ubicación fue la señal que más ayudó a identificar al dueño. Esto no contradice que la ubicación aporte poco para *predecir qué app se usará* (el supuesto de la v1, recogido en [ADR 0003](adr/0003-ubicacion-como-hipotesis.md)): son problemas distintos.

### 3.1 Dos escenarios de amenaza (se reportan por separado)

| Escenario | Situación | Señales disponibles | Expectativa |
|---|---|---|---|
| **A. Uso por otra persona en otro contexto** | Robo con uso posterior del teléfono, en otro lugar u horario | Lugar no habitual, hora atípica, secuencia distinta | Detección alta |
| **B. Coacción en la ruta habitual** | Asalto en el trayecto diario, a la hora de siempre | Solo la secuencia: banca abierta justo tras desbloquear, varias apps críticas seguidas, "en vehículo" | Detección baja; **se declara como limitación** |
| **C. Persona cercana en el mismo lugar** | Un familiar o amigo toma el celular en casa | Hora y secuencia; la ubicación no ayuda | Detección baja; **se declara como limitación**. No lo cubren los simulacros A ni B |

**Por qué H1 es una afirmación (10/11):** el docente pidió enunciarla como algo que el estudio confirma o rechaza, no como una acción («Añadir…»). **Por qué el escenario C (10/11):** el 68 % de quienes acceden a un celular ajeno lo hacen donde lo encuentran, y el 44 % de los usuarios teme más a su familia y amigos que a extraños (Khan et al., 2014; Kayacık et al., 2014). El sustento completo de cada decisión, con sus fuentes, está en [entrega/SUSTENTO_DECISIONES.pdf](entrega/SUSTENTO_DECISIONES.pdf).

---

## 4. Alcance, supuestos y límites

### 4.1 Dentro del alcance

- APK recolectora para Android 10+ (versión mínima por el evento `ACTIVITY_RESUMED`).
- Servidor centralizado en Supabase y procesamiento por eventos.
- Entorno de experimentación en Python con los algoritmos exigidos.
- Inferencia en el celular y launcher prototipo con PIN propio y ocultamiento de íconos.
- Informe del curso y borrador de artículo.

### 4.2 Fuera del alcance

- iOS (no permite leer el uso de otras apps).
- Bloquear o modificar otras apps o imponer 2FA dentro de la app de un banco: una app normal **no puede hacerlo**. Solo el launcher decide qué íconos muestra y puede pedir su propio PIN.
- Publicación en Google Play.
- Transacciones reales durante los simulacros.

### 4.3 Supuestos

| Supuesto | Si no se cumple |
|---|---|
| Quedan ~3 meses de ciclo desde el 06/10/2026 y la presentación final es a fines de diciembre o inicios de enero | Se comprimen las semanas S8–S10 |
| La migración a microservicios sigue siendo requisito, pero en versión mínima | Se elimina S8-b y ese tiempo pasa al modelo |
| Se consiguen 20+ instalaciones en la clase del 13/10 y la semana siguiente | Se recluta entre familiares (cada integrante, hasta 6 personas) |

---

## 5. Requisitos del profesor y alineación con el curso

### 5.1 Requisitos del profesor (06/10/2026)

| Requisito | Cómo se cumple | Dónde |
|---|---|---|
| El núcleo es el modelo predictivo; la APK es un anexo | Todo el plan prioriza la calidad de los datos y la evaluación | §9 |
| Correlacionar ubicación, tiempo y aplicación | Variables de las tres dimensiones + ablación H1 | §9.2, §9.5 |
| Apps críticas y no críticas | Catálogo curado con la marca `es_critica` | §7.4 |
| 15 a 20+ usuarios de distintas edades, al menos 1 mes | Instalación del 27/10 al 16/11; 30 días por participante, a más tardar hasta el 02/12 (0024; antes el 15/12). Desde el reajuste del 22/11, solo P02, P04 y P11 completan el mes: el resto tiene de 15 a 27 días | §6, §13 |
| Identificador anónimo (el profesor sugirió el IMEI) | **UUID aleatorio + código de participante.** Android 10+ no permite leer el IMEI a apps normales, y el IMEI es un dato personal permanente | §7.3 |
| Variables de control: edad, estado civil, ingresos | Tabla separada con RLS estricta; ingresos en rangos con "prefiero no responder" | §6.4 |
| APK ligera, en segundo plano, sin agotar la batería | WorkManager cada 15 min + eventos; meta ≤ 3 % de batería al día | §11 |
| Servidor centralizado confidencial | Supabase con RLS y pruebas de seguridad | §7, §8 |
| Redes neuronales, regresión logística, árboles de decisión | Los tres, más modelos de una clase | §9.3 |
| Parte del modelo se ejecuta en el celular | Exportación a ONNX y ejecución en el launcher | §9.8 |
| No descuidar la *accuracy* | Se reporta, junto con FAR, FRR, EER y AUC, que son las métricas correctas con clases desbalanceadas | §9.6 |
| Posible artículo científico | Borrador desde S9 | §13 |

### 5.2 Pipeline adaptativo del curso

| Etapa | Componente | Archivo principal |
|---|---|---|
| **Contexto** | Captura nativa: uso de apps, desbloqueos, ubicación, movimiento | `UsoAppsCollector.kt`, `UbicacionCollector.kt`, `MovimientoCollector.kt` |
| **Procesamiento** | Limpieza de GPS, paradas, lugares habituales, variables de la sesión | `ml/contextapp_ml/features.py` (entrenamiento) y `inferencia/Features.kt` (celular) |
| **Decisión** | Puntaje de riesgo del modelo y nivel (bajo, medio, alto) | `inferencia/EvaluadorRiesgo.kt` |
| **Adaptación** | Launcher: uso normal, PIN u ocultar; recalibración con "fui yo" | `launcher/PoliticaProteccion.kt`, `backend/adaptacion/` |

**Tipo de software adaptativo (Sesión 1):** contextual (lugar, hora, conducta) y basado en modelos (un modelo aprendido decide la configuración).

### 5.3 Arquitectura orientada a eventos (Sesión 3.1)

| Etapa del curso | Cómo se cubre |
|---|---|
| 1. Eventos y componentes | Catálogo de eventos (§8.3) |
| 2. Bus de eventos | RabbitMQ, exchange *topic* `contextapp.eventos` |
| 3. Productores y consumidores | App, relay y 5 consumidores idempotentes |
| 4. Procesamiento de eventos | Materialización diaria de paradas y cobertura |
| 5. Coreografía | `participante.retirado` → cada servicio borra lo suyo |
| 6. Estado y persistencia | Supabase como fuente de verdad; outbox |
| 7. Errores y resiliencia | Reintentos, DLQ, buffer en el celular |
| 8. Monitorización | Grafana: cobertura por participante y salud del bus |
| 9. Pruebas | Contratos, integración y resiliencia en CI |

---

## 6. Diseño del estudio

### 6.1 Muestra

| Elemento | Definición |
|---|---|
| Tamaño | Meta: **25 instalaciones** para terminar con **≥ 18 participantes válidos** (se espera abandono). La plataforma se dimensiona para **hasta 80** (§8.5), así que reclutar más no exige cambiar nada |
| Perfil | Compañeros de clase, familiares y conocidos, buscando variedad de edades |
| Inclusión | Mayor de 18 años; celular Android 10 o superior propio y de uso personal; que use al menos una app bancaria o de billetera (Yape, Plin, apps de banco) |
| Exclusión | Celular compartido con otra persona; Android sin Google Play Services (por ejemplo, Huawei recientes) **salvo** que se use el modo de ubicación alternativo |
| Participante válido | **Desde el 25/11 (#169): ≥ 20 días con datos y ≥ 70 % de las ventanas de 15 min entre su día 1 y su último día autorizado** (el 30 o el 02/12), informando también cuántos cumplen la regla original: ≥ 28 días con datos y cobertura ≥ 70 % de 30 días. Con el tope del 02/12, la original solo la puede cumplir quien empezó hasta el 05/11. Conviene vigilarlo en el panel de cobertura (§9.5). **Una ventana cuenta si en ella ocurrió algún evento, por la hora del evento** y no por la de llegada al servidor (desde el 08/11, S14): Android manda los eventos en tandas (M15), y contar por llegada medía cada cuánto habla el celular, no si faltan datos. Para un reloj mal puesto, fuera de [llegada − 7 días, llegada + 5 min] se usa la llegada |
| Muestreo | Por conveniencia (no probabilístico). **Se declara como limitación** |

### 6.2 Fechas de recolección

| Fase | Fechas | Qué ocurre |
|---|---|---|
| Pruebas del equipo | 11–26/10 | Los 3 integrantes en ContextApp Dev. La instalación en clase del 13/10 no se realizó |
| Instalación y reclutamiento | 27/10 – 16/11 | Instalación en clase el 27/10, consentimiento y perfil. El 16/11 era el último día que permitía completar 30 días antes del tope del 15/12. Con el tope del 02/12 (0024), solo los completa quien empezó el 03/11 |
| **Recolección** | **30 días por participante, tope 02/12** (antes el 15/12; 0024) | Uso normal del celular, sin intervención. El día 1 es el de su primer envío de datos, y lo fija el servidor (`0019_fin_recoleccion.sql`). Al pasar el día 30 o el tope, lo que llegue primero, el servidor rechaza lo nuevo y la app deja de capturar. P02, P04 y P11 cumplen sus 30 días justo el 02/12; el resto se corta antes. P11 cuenta desde su regreso, el 03/11 |
| Simulacros | **24/11 – 02/12** (antes 26/11 – 15/12) | Para todos desde el 24/11, aunque no hayan llegado a su día 24 (0024): con el tope del 02/12, P09, P16 y P19 llegaban a su día 24 recién el 03/12 |
| Congelamiento del dataset | **25/11 (tanda 1), 27/11 (tanda 2) y 06/12 (todos)**, con un ensayo el 03/12; antes 03/12, 07/12 y 16/12 | Las tandas 1 y 2 son cortes preliminares (`congelar --preliminar`): entran con lo que tienen hasta el día anterior al corte. Antes del 22/11, el plan era: el 03/12, quienes terminaron al 02/12 (P02, P04 y P11); el 07/12, quienes terminaron al 06/12 (P01, P15, P20, P21 y P22); el 16/12, el resto. La tanda 2 se agregó el 08/11: congelando solo el 03/12, la evaluación preliminar tendría 3 personas y la prueba de campo un solo voluntario posible (P04). **El 02/12 el corte de todos pasó del 03 al 06/12:** la `0019` acepta hasta 3 días tarde lo capturado antes del fin, así que lo del 02/12 puede llegar hasta el 05/12. El 03/12 queda como ensayo, con el mismo comando, para tener cifras provisionales y encontrar fallas a tiempo |

**Regla de la extensión.** La división temporal (§9.5) se cuenta desde el primer envío de **cada** participante, así que, con el tope del 15/12, entrar tarde no cambiaba el protocolo: solo retrasaba cuándo se podía evaluar a esa persona. Con el corte del 02/12 para todos (0024), entrar tarde sí quita días. Como impostores cruzados, todos cuentan en los días que se solapan. La evaluación se corre en tres cortes (§13.4, desde el 22/11): el 25/11 con la tanda 1, que estrena la cadena del modelo con datos reales; el 27/11 con la tanda 2, que da los modelos de la prueba de campo; y el 06/12 con todos, la definitiva, cuando termina la gracia de 3 días de la `0019` (el 03/12 se ensaya). Los dos primeros son preliminares (`congelar --preliminar`). Con el corte por calendario, el reparto es por fechas de Lima, iguales para todos (#169, 25/11): entrena hasta el 16/11, valida y fija umbrales del 17 al 23/11, y prueba del 24/11 al último día de cada uno (el 30 o el 02/12). Contando 16/7/7 desde el día 1, quien empezó tarde se quedaba sin prueba: con fechas son 11 dueños con los tres tramos, y 8 con el reparto anterior. P09, P16 y P19 entrenan con 6 o 7 días: se reportan aparte.

### 6.3 Consentimiento informado (una página, firmado)

Contenido mínimo, según la Ley 29733 y su Reglamento (D.S. 016-2024-JUS):

1. Quiénes son los responsables y cómo contactarlos.
2. Qué datos se recogen: uso de apps (categoría y tiempo), ubicación aproximada, estado de movimiento, perfil de control.
3. Para qué: un estudio académico sobre seguridad. **Se informa que habrá elaboración de perfiles de comportamiento.**
4. Qué **no** se recoge: contenido de mensajes, contraseñas, montos, nombres, IMEI ni contactos.
5. Dónde se guardan y por cuánto tiempo: coordenadas detalladas hasta 30 días después del fin de la recolección; datos derivados hasta el fin del curso.
6. Derechos: pausar, revocar, pedir copia y pedir borrado, sin justificar y sin costo.
7. Consentimiento **por separado** para: uso de apps, ubicación, movimiento, perfil (el rango de ingresos se trata como dato sensible) y simulacros.

El texto está en [CONSENTIMIENTO.md](CONSENTIMIENTO.md), versión `2026-10`, y esa versión se registra en la tabla `consentimientos` (§7.5). **Cambiar el texto obliga a subir la versión**, y entonces la app vuelve a pedir el consentimiento a quien ya lo dio: `fn_otorgar_consentimiento` cierra el anterior y abre uno nuevo, así queda constancia de qué texto aceptó cada participante y cuándo.

### 6.4 Variables de control (perfil del participante)

| Variable | Valores | Uso |
|---|---|---|
| Rango de edad | 18–24, 25–34, 35–49, 50–64, 65+ | H2 descriptiva |
| Estado civil | Soltero/a, casado/a o conviviente, divorciado/a o separado/a, viudo/a, prefiero no responder | H2 descriptiva |
| Rango de ingresos mensuales | Rangos en soles + "prefiero no responder" | H2 descriptiva |
| Ocupación principal | Estudiante, trabaja, ambos, otro | Contexto |

**Regla:** estas variables **nunca** son entrada del modelo. Son constantes por persona, así que no ayudan a distinguir un uso normal de uno anómalo del mismo dueño. Solo se usan para analizar si el modelo rinde distinto por grupo.

### 6.5 Protocolo de simulacros

Los simulacros generan anomalías reales y etiquetadas. Diseño adaptado de Hu et al. (2025); el detalle operativo va en `docs/PROTOCOLO_SIMULACROS.md`.

1. **Quiénes:** solo participantes que firmaron el consentimiento de simulacros. El "impostor" es otra persona del estudio o del equipo, en presencia del dueño.
2. **Cómo se marca:** el dueño activa "Modo simulacro" en la APK. Todo lo capturado mientras está activo queda con `origen: simulacro` y el escenario.
3. **Qué hace el impostor:** desbloquea con ayuda del dueño, abre 1 o 2 apps no críticas y **una app crítica hasta la pantalla de inicio de sesión**. **Nunca** inicia sesión ni hace operaciones.
4. **Escenarios por participante:** al menos 2 del escenario A (lugar u hora inusual) y 2 del escenario B (ruta y hora habituales).
5. **Rondas:** como en Hu et al., cada integrante del equipo hace de dueño en una ronda y los demás de impostores.
6. **Seguridad:** nunca en la vía pública de noche ni en zonas de riesgo. No se simula violencia.

### 6.6 Confianza al reclutar

En la clase del 27/10 varios compañeros no quisieron instalar por miedo a un virus o a un robo de datos. Es una reacción razonable ante una APK que no viene de Play Store y pide ubicación "todo el tiempo". La respuesta no es insistir sino **dejar que lo comprueben ellos mismos**:

| Duda | Qué se muestra | Quién lo prepara |
|---|---|---|
| "¿Es un proyecto real?" | **Carta de presentación** del profesor del curso (FIIS-UNI), con los nombres del equipo, el objetivo y el periodo | Elvis la redacta; la firma el profesor |
| "¿Qué me sacan?" | **Hoja informativa** de una página, distinta del consentimiento: qué se captura, qué **no** (mensajes, contraseñas, montos, contactos, fotos, nombres, IMEI), para qué, cuánto tiempo y cómo retirarse. Con un **ejemplo real** de un evento `uso.registrado` del celular de un integrante | Elvis |
| "¿Y si es un virus?" | En **Ajustes → Apps → ContextApp → Permisos** el participante ve que la app no tiene acceso a SMS, contactos, cámara, micrófono, archivos ni accesibilidad, que son los que usa el malware bancario. Los permisos están congelados (§11.2) | Steven agrega el paso a la guía (§11.3) |
| "¿Me pueden ver?" | El equipo ve un código (P07), no un nombre; la hoja código ↔ contacto está fuera de Supabase. Se muestra en vivo el panel con los datos **de un integrante**, tal como los ve el equipo | Elvis |
| "¿Y si me arrepiento?" | Pausar, revocar por tipo de dato y retirarse **dentro de la app**, sin justificar. Desinstalar detiene la captura al instante | Ya existe; se demuestra al instalar |
| "¿Qué ve exactamente?" | En la app, **Privacidad → "Ver una copia de lo que el servidor tiene de mí"** (`fn_exportar_datos`, derecho de acceso de la Ley 29733). Se le muestra al participante en la propia instalación, con el celular de un integrante. Desde el plan 2.2 el grueso del histórico está en la PC: la copia lo avisa, y la completa la genera el equipo si la pide ([infra/README](../infra/README.md#si-un-participante-pide-sus-datos-o-se-retira)) | Ya existe; Steven lo incluye en la guía |

Hay además un **video demostrativo** en dos cortes, hecho con Remotion: ~1 min para participantes (qué es, qué recoge, qué no, para qué sirve y por qué es seguro) y ~2 min para el profesor (suma hipótesis, pipeline, arquitectura, modelo y capacidad). Los MP4 y su proyecto los tiene Elvis, fuera del repositorio.

Reglas para quien recluta: nunca instalar con el celular fuera de la vista del dueño, nunca pedir contraseñas ni datos bancarios, y avisar que **cualquiera que pida una clave en nombre del proyecto comete un fraude**.

---

## 7. Datos: qué se captura y cómo se protege

### 7.1 Qué se captura

| Dato | Fuente en Android | Frecuencia | Notas |
|---|---|---|---|
| Apertura y cierre de apps | `UsageStatsManager.queryEvents` (`ACTIVITY_RESUMED`/`PAUSED`) | Cada 15 min (lotes) | Permiso especial concedido en Ajustes |
| Desbloqueo y bloqueo | Eventos `KEYGUARD_HIDDEN` y `SCREEN_NON_INTERACTIVE` | Igual | Define la **sesión**: desde el desbloqueo hasta el bloqueo |
| Ubicación | Fused Location, precisión equilibrada | Cada 15 min y al cambiar de actividad (en la práctica, cuando Android deja correr el trabajo periódico: ver M15) | En el launcher (v2) se usa **la misma regla que en el entrenamiento**, el último punto de los 15 min previos, y no un punto nuevo: el modelo aprendió con esa regla (decisión del 08/11) |
| Movimiento | Activity Transition API (quieto, a pie, en vehículo) | Al cambiar | Permiso `ACTIVITY_RECOGNITION` |
| Batería y tipo de red | `BatteryManager`, `PowerManager` y `ConnectivityManager` (sin permisos nuevos: `ACCESS_NETWORK_STATE` llega por WorkManager) | Cada 15 min | Calidad de datos y consumo. Evento `celular.muestreado.v1`, desde el PR #56 (v1 del 10/11); hasta entonces el consentimiento lo prometía sin que la app lo capturara. No es variable del modelo |

**Limitación conocida:** la ubicación de cada apertura se aproxima con la muestra más reciente de los 15 min previos. Android espacia el trabajo periódico, así que al 08/11 llegan de 4 a 76 puntos al día en vez de ≥ 96, y entre el 10 % y el 92 % de las aperturas críticas quedan sin ubicación (M15). El modelo lo aprende con el indicador «sin ubicación», y el launcher usa la misma regla para no mostrarle datos distintos de los que aprendió. Corregirlo exigiría un servicio en primer plano, que necesita un permiso nuevo, y los permisos están congelados desde el 13/10 (§11.2).

### 7.2 Qué se envía al servidor (minimización)

| Dato | Se envía como | Por qué |
|---|---|---|
| Identidad | UUID aleatorio de Supabase Auth (anónimo) + código P01, P02… | Seudónimo; no se puede vincular al aparato ni a la persona |
| Nombre de la app | **Solo si está en el catálogo público** (bancos, billeteras, apps comunes). Si no, un *hash* con sal por participante | Evita revelar apps sensibles (salud, religión, citas) |
| Categoría y `es_critica` | Siempre | Son las variables del modelo |
| Coordenadas | 4 decimales (~11 m), en una tabla restringida; se reducen a 3 decimales al terminar el estudio | Las paradas necesitan ~65 m de resolución; luego se minimiza |
| Lugares sensibles | No se etiquetan tipos de lugar; casa y trabajo se infieren por reglas horarias y se guardan como etiqueta | Girardini et al. |
| Perfil de control | Tabla separada, solo lectura para el servicio de análisis | Dato sensible (ingresos) |

Que las coordenadas ahora sí lleguen al servidor **invierte** la decisión de la v1, en la que solo viajaba el `zonaId`. El motivo y sus consecuencias están en [ADR 0004](adr/0004-coordenadas-en-el-servidor.md).

### 7.3 Por qué no se usa el IMEI

1. Desde **Android 10**, las apps normales no pueden leerlo; solo las apps del sistema (documentación oficial *Privacy changes in Android 10*).
2. El IMEI es un identificador **permanente** del aparato. Permite cruzar datos con otras fuentes, incluida la ubicación (Mayrhofer et al., amenaza T.D1). Legalmente no es anónimo.
3. El UUID aleatorio + código de participante cumple lo que busca el profesor: **identificar sin nombres**.

Ver [ADR 0005](adr/0005-identificador-sin-imei.md), que es también la respuesta preparada para la clase del 27/10 (§14.2).

### 7.4 Catálogo de apps críticas (inicial)

| Tipo | Ejemplos |
|---|---|
| Bancos | BCP, Interbank, BBVA, Scotiabank, BanBif, Banco de la Nación, cajas municipales |
| Billeteras | Yape, Plin, Tunki, Bim |
| Pagos y finanzas | Apps de tarjetas, PayPal, Mercado Pago |
| Correo y autenticadores | Gmail, Outlook, Google Authenticator (permiten recuperar cuentas) |

Lo mantiene el equipo en Supabase; cada participante puede marcar apps adicionales como críticas.

### 7.5 Modelo de datos en Supabase

| Tabla | Contenido | Quién lee / escribe |
|---|---|---|
| `participantes` | UUID, código, versión de consentimiento, modelo de celular, versión de Android, *flavor* | El propio participante; el servicio de análisis |
| `perfil_participante` | Variables de control (§6.4) | El participante escribe una vez; **solo** el servicio de análisis lee |
| `consentimientos` | Un registro por tipo de dato, con versión, fecha y `revocado_en` | El participante |
| `eventos_entrada` | Outbox con los eventos CloudEvents (PK = `id` del evento). **Ventana de 3 días**: se borra lo ya publicado al bus y procesado en la PC (§8.5) | Solo `fn_publicar_evento` escribe |
| `ubicaciones` | Coordenadas a 4 decimales, precisión, fuente. **Se queda en Supabase**: la usan `fn_exportar_datos` y la reducción a 3 decimales, y pesa poco | Restringida; se reduce al terminar |
| `catalogo_apps` | Paquete → categoría, `es_critica` | Lectura pública |
| `simulacros` | Participante, escenario, inicio, fin | El participante; el equipo |
| `modelos` | Versión, participante, archivo ONNX (Storage), umbrales, métricas | El participante lee el suyo |
| `eventos_riesgo` | Decisiones del launcher y confirmaciones "fui yo" | El participante escribe; el servicio lee |
| `app_config` | **Heredada**: versión publicada por rama; apunta a la APK en el bucket público `apk` | CI escribe |
| `apk_publicadas` | Historial de APK publicadas (sha256, tamaño). Permite volver a una versión anterior moviendo el puntero | CI escribe |

`fn_publicar_evento` toma la identidad de `auth.uid()`, valida el tipo contra una lista blanca y **rechaza el evento si el consentimiento de ese tipo de dato está revocado**. Es la pieza que se conserva íntegra de la v1: solo cambian las filas de la lista blanca.

**Desde la versión 2.2, `usos`, `sesiones` y `movimiento` viven en el Postgres de la PC** (`postgres-servicios`, puerto 5433, datos en el disco D:), en el esquema de `ingesta`. Son el grueso del histórico y solo los lee `ml/`. Las tablas homónimas de Supabase dejan de recibir filas. El motivo y las cifras están en §8.5.

---

## 8. Arquitectura

### 8.1 Diagrama

![Arquitectura de ContextApp](arquitectura/diagrama.png)

```mermaid
flowchart LR
  subgraph CEL[Celular del participante]
    CAP[Captura nativa Kotlin<br/>uso, desbloqueos,<br/>ubicación, movimiento]
    BUF[(Buffer local)]
    LAU[Launcher opcional v2<br/>modelo ONNX + política]
  end
  subgraph SB[Supabase - servidor confidencial]
    RPC[fn_publicar_evento<br/>identidad + consentimiento]
    OUT[(eventos_entrada<br/>ventana de 3 días)]
    DAT[(participantes, consentimientos,<br/>ubicaciones, simulacros, modelos)]
    STO[(Storage: modelos ONNX)]
  end
  subgraph PC[Servidor local - Docker Compose]
    RL[Relay]
    BUS{{RabbitMQ<br/>contextapp.eventos}}
    ING[ingesta<br/>valida y normaliza]
    HIS[(Histórico en la PC<br/>usos, sesiones, movimiento,<br/>eventos crudos)]
    CAL[calidad<br/>cobertura y alertas]
    FEA[paradas<br/>lugares habituales]
    REG[registro de modelos]
    ADA[adaptacion<br/>fui yo, recalibración]
    GRA[Grafana]
  end
  subgraph ML[Entorno Python - Juan]
    PIPE[Limpieza, features,<br/>entrenamiento, evaluación,<br/>exportación ONNX]
  end
  CAP --> BUF --> RPC --> OUT
  OUT --> RL --> BUS
  BUS --> ING --> HIS
  ING --> DAT
  BUS --> CAL --> GRA
  BUS --> FEA --> DAT
  HIS --> PIPE
  DAT --> PIPE --> REG
  REG --> STO --> LAU
  LAU -->|riesgo.evaluado / fui yo| RPC
  BUS --> ADA --> DAT
```

### 8.2 Decisiones

| Decisión | Razón |
|---|---|
| Supabase es la puerta de entrada y la fuente de verdad | El celular nunca conoce RabbitMQ ni la `service_role`. Patrón heredado ([ADR 0001](adr/0001-supabase-entrada-rabbitmq-bus.md)) |
| La PC solo hace conexiones de salida | Los participantes capturan en cualquier parte de Lima; la PC procesa cuando está encendida |
| El histórico vive en la PC; Supabase es la puerta de entrada (2.2) | El plan gratuito de Supabase tiene 500 MB y el histórico de 25 personas ya los supera antes del fin de la recolección. Supabase sigue siendo la autoridad sobre identidad, consentimiento y modelos (§8.5) |
| El entrenamiento es por lotes, fuera del bus | El modelo es el núcleo y necesita reproducibilidad, no tiempo real |
| La inferencia ocurre en el celular | Responde sin red y no envía la decisión antes de actuar |
| Consumidores independientes desde el día 1 | La Fase 2 (microservicios) consiste en separar despliegues |

### 8.3 Catálogo de eventos (CloudEvents 1.0, prefijo `pe.uni.contextapp.`)

Sobre común: `id`, `source`, `type`, `time`, `subject` (UUID del participante), `dataschema`, `data`, más `correlationid` y `origen` (`real | simulacro | prueba`). El esquema está en [contracts/sobre.schema.json](../contracts/sobre.schema.json) ([ADR 0002](adr/0002-cloudevents.md)).

| `type` | Productor | Consumidores | Contenido |
|---|---|---|---|
| `sesion.iniciada.v1` / `sesion.terminada.v1` | APK | ingesta, calidad | `sesionId`, hora |
| `uso.registrado.v1` | APK | ingesta, calidad | `sesionId`, app (paquete o *hash*), categoría, `es_critica`, inicio, duración, posición en la sesión |
| `ubicacion.muestreada.v1` | APK | ingesta, paradas | Coordenadas, precisión, fuente |
| `movimiento.cambiado.v1` | APK | ingesta | Actividad y transición |
| `celular.muestreado.v1` | APK | ingesta, calidad | Batería, cargando, ahorro de energía y tipo de red, cada 15 min (§7.1). No es variable del modelo |
| `simulacro.iniciado.v1` / `.terminado.v1` | APK | ingesta | Escenario A o B |
| `consentimiento.cambiado.v1` | Supabase | todos | Tipo de dato y estado |
| `participante.retirado.v1` | Supabase | todos | Coreografía: cada servicio borra lo suyo |
| `calidad.alerta.v1` | calidad | equipo (relay → Supabase) | Participante con cobertura baja (para contactarlo) |
| `modelo.publicado.v1` | registro | APK (vía `modelos`) | Versión, umbrales, métricas |
| `riesgo.evaluado.v1` | Launcher | adaptacion | Puntaje, nivel, acción, versión del modelo |
| `riesgo.confirmado.v1` | Launcher | adaptacion | "Fui yo" o "no fui yo" |

La topología que materializa esta tabla está en [infra/rabbitmq/definitions.json](../infra/rabbitmq/definitions.json): una *quorum queue* por consumidor, con su DLQ y su política de reintentos. `registro` no se suscribe a `modelo.publicado`, porque es quien lo produce.

### 8.4 De eventos a microservicios

| Aspecto | Fase 1 (eventos) | Fase 2 (microservicios mínimos) |
|---|---|---|
| Consumidores | 5 en un proceso (`lanzador_fase1.py`) | 5 contenedores |
| Base de datos de los servicios | Compartida, un esquema por servicio | Un esquema por servicio, en su propia base |
| Contratos | CloudEvents | Los mismos |
| Cuándo | S2–S4 | S8 (si el profesor lo mantiene) |

### 8.5 Capacidad: hasta 80 participantes en el plan gratuito

Cifras medidas en dev con P05 (Redmi, 27/10–01/11, 5 días completos): el outbox crece entre **0,47 y 0,78 MB al día por participante, ≈ 0,55 MB de media** (≈ 700 eventos diarios; `uso.registrado` ronda 0,8 KB en `jsonb`), y las tablas normalizadas suman ≈ 0,13 MB más. Con 80 personas son unos 54 MB al día: **la base gratuita (500 MB) se llenaría en unos 9 días** y pasaría a solo lectura. Con 25 personas también se llenaría antes del 15/12. Por eso, desde la versión 2.2:

| Pieza | Dónde | Volumen con 80 personas | Cómo se mantiene |
|---|---|---|---|
| Outbox `eventos_entrada` | Supabase | ≈ 130 MB (3 días) | Barrido diario: borra lo que tiene `publicado_en`, más de 3 días y ya consta como procesado en la PC. Lo no procesado nunca se borra |
| `ubicaciones` | Supabase | ≈ 50 MB al final | Se reduce a 3 decimales el 31/12 |
| Cuentas, consentimientos, perfil, simulacros, modelos | Supabase | < 5 MB | — |
| **Total en Supabase** | | **≈ 190 MB de 500** | |
| `usos`, `sesiones`, `movimiento` | PC (Postgres, disco D:) | ≈ 0,5 GB | Respaldo diario (§16) |
| Eventos crudos (copia del outbox) | PC | ≈ 2,2 GB | Permiten reprocesar si un normalizador tenía un error |
| Esquema `paradas` (puntos, paradas, lugares) | PC | Menos que `usos` | Vista para vigilar la recolección; `ml/` no la usa. Se reduce a 3 decimales el 31/12 |
| Modelos ONNX | Supabase Storage (1 GB, compartido con las APK) | < 2 MB por persona | Se conservan las 3 últimas APK publicadas |

**Transferencia (5 GB al mes).** El relay baja cada evento una vez (≈ 1,3 GB al mes con 80 personas). Lo caro son las actualizaciones de la APK: 80 descargas de ~30 MB son ≈ 2,4 GB. **Como máximo una actualización para todos al mes**; la v2 del launcher va solo al equipo y voluntarios (§11).

**Si la PC se apaga** no se pierde nada: el outbox sigue creciendo (≈ 44 MB al día) y el barrido no borra lo que no llegó. Hay margen para **unos 7 días** apagada antes de acercarse al límite.

**Si se supera lo previsto**, el plan Pro de Supabase (25 USD al mes, 8 GB) resuelve todo sin cambiar código.

---

## 9. Modelo predictivo y evaluación

### 9.1 Unidad de análisis

- **Evento:** cada apertura de una app, enriquecida con su contexto.
- **Sesión:** desde un desbloqueo hasta el siguiente bloqueo. **La decisión de riesgo se toma por sesión**, con los eventos recientes, no con un evento aislado. Detectar anomalías evento por evento es muy difícil (en USTAD, AUPR de ~0,02–0,03); al agregar por sesión el rendimiento sube (Wen et al.; Hu, He y Lee).

### 9.2 Variables

**Regla de oro: no usar la identidad de la app (paquete o *hash*) como variable.** Si se usara, un impostor cruzado se delataría solo por tener apps distintas, y el modelo aprendería a reconocer *otro celular*, no *otra persona* (MobileB2C). Todas las variables de la app son de **categoría y criticidad**.

| Grupo | Variables | Modelo |
|---|---|---|
| **Tiempo (T)** | Hora (seno y coseno), día de la semana, día hábil o fin de semana | T, LT, LTM |
| **Aplicación (T)** | Categoría, `es_critica`, posición en la sesión, segundos desde el desbloqueo, categoría anterior, apps críticas abiertas en la sesión, duración | T, LT, LTM |
| **Ubicación (L)** | ¿Está en un lugar habitual?, distancia al lugar habitual más cercano, frecuencia de ese lugar en esa franja horaria, distancia a los *k* vecinos más cercanos del historial del dueño | LT, LTM |
| **Movimiento (M)** | Estado (quieto, a pie, en vehículo), velocidad aproximada | LTM |

**Lugares habituales:** se filtran los puntos atípicos del GPS (Pereira y Sofia), se detectan paradas con radio de 65 m y permanencia mínima de 5 min, se descartan paradas de menos de 120 s, y se agrupan con DBSCAN (Girardini et al.; Wang et al.). Casa = lugar con más tiempo entre 20:00 y 04:00 en días hábiles; trabajo o estudio = más tiempo entre 09:00 y 17:00.

### 9.3 Algoritmos

| Familia | Algoritmo | Entrena con | Papel |
|---|---|---|---|
| **Supervisado** (exigido) | Regresión logística | Dueño vs. impostores cruzados | Línea base interpretable |
| **Supervisado** (exigido) | Árbol de decisión y Random Forest | Igual | Interpretabilidad (importancia de variables) |
| **Supervisado** (exigido) | Red neuronal MLP | Igual | Comparación no lineal |
| **Una clase** | Distancia a *k* vecinos | Solo el dueño | Línea base simple de novedad |
| **Una clase** | Isolation Forest | Solo el dueño | Detección de anomalías clásica |
| **Una clase** (red neuronal) | Autoencoder | Solo el dueño | Escenario realista: en producción no hay datos del impostor |

Los modelos de una clase son los realistas para un producto, y los supervisados son los que pidió el profesor. Se reportan ambos: la brecha entre ellos es en sí un hallazgo (Hu, He y Lee).

### 9.4 Etiquetas y conjuntos de prueba

| Conjunto | Clase "dueño" | Clase "otra persona" |
|---|---|---|
| **Impostores cruzados** | Eventos del participante en sus días de prueba | Eventos de **otros** participantes en los mismos días, **descartando** los de categorías que el dueño nunca usa |
| **Simulacros A** | Igual | Eventos marcados como simulacro, escenario A |
| **Simulacros B** | Igual | Eventos marcados como simulacro, escenario B |

Los tres se reportan **por separado**. Los impostores cruzados tienden a inflar el resultado; los simulacros son la prueba que realmente valida el sistema (MobileB2C; Hu et al., 2025).

### 9.5 Protocolo de evaluación

| Elemento | Definición |
|---|---|
| División | **Temporal, por fechas de Lima iguales para todos** (desde el 25/11, #169): hasta el 16/11 para entrenar, del 17 al 23/11 para validar y fijar umbrales, y del 24/11 al último día de cada uno (el 30 o el 02/12) para probar. Nunca aleatoria. Antes del corte del 02/12 eran 16/7/7 días desde el día 1 de cada uno; con los 21/7 anteriores, la prueba se quedaba en 2 días. En datos sintéticos (6 semillas), el FRR se estabiliza sin bajar el AUC de los modelos claros, pero Isolation Forest sube su FAR con menos entrenamiento (0,39 con 21 días, 0,48 con 16). Se repite con datos reales al congelar |
| Escala de variables | Ajustada **solo** con los datos de entrenamiento |
| Remuestreo (si se usa) | Solo dentro de los datos de entrenamiento |
| H1 (ablación) | T vs. LT vs. LTM, por participante; diferencia de AUC con intervalo de confianza del 95 % por *bootstrap* |
| H2 (exploratoria) | Métricas por grupo de edad, estado civil e ingresos; solo descriptiva |
| Variabilidad | Media ± desviación entre participantes, además del promedio |

### 9.6 Métricas

| Métrica | Por qué |
|---|---|
| **FAR** (impostores aceptados) y **FRR** (dueño rechazado) en los umbrales elegidos | Son las que importan para la seguridad y la usabilidad |
| **EER** | Comparable con la literatura |
| **AUC-ROC** y **AUC-PR** | La curva precisión-*recall* es más honesta con clases desbalanceadas (Thivaios et al.) |
| *Accuracy* | La pide el profesor; se reporta, **pero no se usa para elegir el modelo**. Puede ser alta aunque el modelo falle (Cheng et al.: 95,87 % de *accuracy* con 15,48 % de F1; **cifra sin comprobar en el texto** el 10/11, ver [BIBLIOGRAFIA](BIBLIOGRAFIA.md#agregadas-el-10112026-sustento-de-los-algoritmos-y-de-la-evaluación)) |
| Latencia y tamaño del modelo en el celular | Viabilidad de la inferencia local |

**Expectativas realistas:** en condiciones reales, varias sesiones y sin supervisión, los mejores sistemas de MobileB2C lograron un AUC de 0,58–0,66. Un AUC ≥ 0,75 en impostores cruzados sería un buen resultado.

### 9.7 Umbrales

Se fijan **por participante, con sus días de validación**. Desde el 01/12 se calculan **con las aperturas críticas del dueño**, porque el launcher solo evalúa esas (`evaluar.calibrar`):

| Nivel | Umbral | Efecto esperado para el dueño |
|---|---|---|
| Bajo | Debajo del percentil 92 de los puntajes de sus críticas | Uso normal |
| Medio | Entre los percentiles 92 y 95 | PIN en ~8 % de las aperturas de apps críticas (medio y alto piden PIN) |
| Alto | Sobre el percentil 95 | Apps críticas ocultas en ~5 % de los casos |

Si el dueño tiene menos de 50 aperturas críticas en validación, se usan todas sus aperturas en los percentiles 95 y 99, como hasta el 30/11. El manifiesto indica cuál se usó (`metricas.calibracion`: `criticas` o `todas`).

Así el FRR queda controlado **por diseño** (AbouGrad y Sankuru; Hu et al. fijan aceptar al dueño ≥ 97 %). El 8 % deja margen bajo el 10 % de PIN que exige la regla para salir de la sombra. Con los percentiles 95 y 99 de todas las aperturas, el dueño recibía PIN en el 11,9 % de sus críticas de validación: sus críticas puntúan más alto que el resto. De las políticas que cumplen ese 10 %, esta es la que acepta menos impostores (corte del 27/11, [HALLAZGOS, 01/12](HALLAZGOS.md#registro)).

El alto pasó del percentil 98 al 95 el mismo 01/12 (M19). Con un modelo que satura en 1,0, como el MLP, el P98 quedaba en 1,0, ningún puntaje lo superaba y el launcher nunca ocultaba. Con el P95 se oculta a más impostores: en el control quedan sin ocultar el 42 % en vez del 48 %. El PIN del dueño no cambia, porque depende del umbral medio. Se descartó bajar también el medio al P90: deja al dueño justo en el 10 % de PIN que usan la sombra y el cambio de hábitos.

### 9.8 Inferencia en el celular

1. El mejor modelo de cada participante se exporta a ONNX (`skl2onnx` para scikit-learn; `torch.onnx` para el autoencoder).
2. El launcher lo ejecuta con ONNX Runtime para Android.
3. **Paridad Python–Kotlin:** un conjunto fijo de 200 vectores de prueba debe dar el mismo puntaje en ambos lados (diferencia < 1e-4). Es una prueba de CI (`ml.yml`), con los vectores en [ml/paridad/](../ml/paridad/).
4. Meta: < 100 ms por evaluación en un celular de gama media; modelo < 5 MB.

---

## 10. Capa adaptativa: política de protección

| Mecanismo | Comportamiento | Respaldo |
|---|---|---|
| **Niveles de protección** | Bajo: normal. Medio: PIN propio del launcher. Alto: apps críticas ocultas hasta ingresar el PIN | Mayrhofer et al.: añadir fricción, no reemplazar el desbloqueo |
| **Contexto de movimiento** | El estado de movimiento (quieto, a pie, en vehículo) es una variable del modelo LTM (§9), no un juego de umbrales aparte: cada modelo trae un solo par, P95 y P99 (decisión H, 08/11). Dos pares no se pueden estimar: en 7 días cada participante tiene de 8 a 361 aperturas en movimiento, y un P99 pide unas 1000 | Lee y Lee (2017) |
| **Confirmación "fui yo"** | Tras un PIN correcto, ese evento pasa al historial normal del dueño | Adaptación al dueño |
| **Detección de cambio de hábitos** | Si el PIN aparece en más del 10 % de las aperturas críticas durante 3 días, se recalibran los umbrales y se reentrena. Se juzga una vez al día, con la hora del servidor, sobre los días de Lima que ya recibieron sus datos tardíos: hasta anteayer, como la alerta de calidad (`backend/adaptacion/adaptacion_svc/juicio.py`) | Wen et al. (cambios sostenidos vs. anomalías puntuales) |
| **Pausar o prestar** | Dos botones, hasta la medianoche: «Pausar protección» sigue evaluando sin pedir nada, y cuenta en la tasa de PIN pero nunca en la recalibración; «Voy a prestar el celular» no evalúa ni registra nada. Elegido por simulación (decisión L, 22/11) | Protección de datos de terceros (Ley 29733) |
| **Recalibración** | Con los datos de los últimos 30 días, sin lo de la pausa ni lo marcado «no fui yo», y solo con 100 puntajes o más. Lo que pidió el PIN entra solo con «Fui yo», y el juicio dice cuántos puntajes quedaron fuera por eso (M17, acordado con Juan en el #169 el 25/11; hasta entonces era la última semana, y solo un tercio de las semanas juntaba los 100) | Xie et al.; Hu, Zhang, You y Tu |
| **Degradación elegante** | Sin ubicación reciente, el mismo modelo recibe el indicador «sin ubicación» que ya vio en el entrenamiento, donde falta en el 10 % a 92 % de las aperturas críticas (M15). No hay un modelo T aparte: se descartó el 08/11 porque cubriría una parte grande de las aperturas y duplicaría modelos, umbrales y lógica. Si al congelar el modelo T rinde mejor que el elegido en las aperturas sin ubicación, se reconsidera | Diseño adaptativo |
| **Explicación** | "Lugar no habitual a esta hora" al pedir el PIN | Transparencia (Mollik y Majeed; Podapati et al.) |

El motor vive en [backend/adaptacion/](../backend/adaptacion/) en Python, para poder probarlo con pytest, y su especificación se implementa en `launcher/PoliticaProteccion.kt`.

---

## 11. La APK: versiones y requisitos

| Versión | Fecha | Para quién | Contenido |
|---|---|---|---|
| **v0 recolectora** | **27/10** | Todos los participantes | Consentimiento por tipo de dato, perfil, código de participante, captura en segundo plano, sincronización, pausar y retirarse, pantalla de estado ("todo funciona") |
| **v1** | Noviembre | Todos | Modo simulacro, marcar apps críticas propias, aviso de autoencendido en Xiaomi, consentimiento `2026-11` y corte a los 30 días. En noviembre ya salieron otras tres actualizaciones, por encima del máximo de una al mes (§8.5): esta es la que queda pendiente |
| **v2 launcher** | 14/12 | Equipo y voluntarios | Launcher opcional con modelo ONNX, niveles de protección, "fui yo", registro de decisiones |

### 11.1 Requisitos de "APK ligera"

| Requisito | Meta | Cómo se verifica |
|---|---|---|
| Batería | ≤ 3 % diario atribuible a la app | Estadísticas de batería de Android en los 3 celulares del equipo durante el piloto. **Redmi 15T (P05, dev, 01/11):** tras 5 días capturando, ContextApp no figura entre las apps que más consumen; queda dentro de «Otros», por debajo del 0,68 % del consumo total (≈ < 1 % de batería al día) |
| Sin notificación permanente | No usa servicio en primer plano | WorkManager + receptores de eventos |
| Tamaño | ≤ 30 MB (APK arm64) | Artefacto de CI |
| Datos móviles | ≤ 5 MB al día | Lotes comprimidos |
| Estabilidad | 0 cierres inesperados en el piloto | Registro de errores |

### 11.2 Permisos (congelados antes de reclutar)

`PACKAGE_USAGE_STATS` (en Ajustes), `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `ACTIVITY_RECOGNITION`, `RECEIVE_BOOT_COMPLETED`, `INTERNET`. Sin `QUERY_ALL_PACKAGES` (se usa `<queries>` con el intent `LAUNCHER`).

**El manifiesto de la rama `recoleccion` se congela el 13/10.** Un paso de CI (`permisos.yml`) falla si cambian los permisos. Si un cambio es inevitable, la app muestra un nuevo consentimiento ligado a la versión (Akanji et al.: los permisos pueden ampliarse en silencio con una actualización).

### 11.3 Guía de instalación (media página)

Va en `docs/GUIA_INSTALACION.md`:

1. Escanear el QR y permitir la instalación desde esa fuente.
2. Aceptar el consentimiento y completar el perfil.
3. Conceder "Acceso a datos de uso" en Ajustes.
4. Permitir la ubicación **"Todo el tiempo"**.
5. Quitar la optimización de batería para la app (con pasos por marca: Xiaomi, Samsung, Motorola, Huawei).
6. Desactivar **"Pausar actividad si no se usa"**: Android revoca permisos de apps que no se abren en un tiempo.
7. Comprobar en la pantalla de estado que todo esté en verde.

---

## 12. Equipo y responsabilidades

| Integrante | Rol | A cargo de |
|---|---|---|
| **Elvis** | Plataforma, datos y políticas | Supabase (esquema, RLS, pruebas SQL, consentimientos), CI/CD con *flavors* y congelamiento de permisos, relay y consumidores, **histórico en la PC, barrido del outbox y respaldos** (§8.5), registro y distribución de modelos, **motor de la política de protección** (umbrales, niveles, recalibración), privacidad, consentimiento y carta de presentación (§6.6) |
| **Steven** | Celular | APK recolectora (captura nativa en Kotlin, onboarding, perfil, sincronización, modo simulacro, pantalla de estado), guía de instalación, launcher v2 con ONNX Runtime y la interfaz de PIN y ocultamiento |
| **Juan** | Modelo y análisis | Limpieza de GPS, paradas y lugares habituales, variables, construcción de conjuntos de prueba, los 6 algoritmos, evaluación, ablación H1, análisis H2, exportación ONNX y vectores de paridad, sección de resultados del artículo, hoja informativa para el participante (§6.6) |
| **Los tres** | Estudio | Reclutar (~7 personas cada uno), dar soporte a sus participantes, avisar a cada uno cuándo termina su recolección (§6.2), ejecutar simulacros, redactar el artículo |

La hoja de ruta semana a semana de cada uno está en el README de su carpeta: [Steven en mobile/README.md](../mobile/README.md#hoja-de-ruta-steven) y [Juan en ml/README.md](../ml/README.md#hoja-de-ruta-juan).

### 12.1 Interfaces entre integrantes

| De → A | Qué | Contrato |
|---|---|---|
| Steven → Elvis | Eventos de captura | `contracts/eventos/*.json` |
| Elvis → Juan | Datos limpios y cobertura | Postgres de la PC (`usos`, `sesiones`, `movimiento`) + Supabase (`participantes`, `ubicaciones`, `simulacros`) → exportación a parquet |
| Juan → Elvis | Modelo ONNX, umbrales y métricas | `modelo.publicado.v1` + tabla `modelos` |
| Elvis → Steven | Modelo y política por participante | Tabla `modelos` + Storage |
| Juan → Steven | Cálculo de variables idéntico en el celular | Vectores de paridad en `ml/paridad/` |

---

## 13. Hoja de ruta

### 13.1 Vista general

```mermaid
gantt
  title Hoja de ruta ContextApp v2 (vigente al 02/12)
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  section Estudio
  APK v0 y servidor listos          :crit, e0, 2026-10-11, 2d
  Pruebas del equipo (dev)          :e1, 2026-10-11, 16d
  Instalacion y reclutamiento       :e2, 2026-10-27, 21d
  Recoleccion (tope 02/12)          :crit, e3, 2026-10-27, 37d
  Simulacros                        :e4, 2026-11-24, 9d
  Corte preliminar (tanda 1)        :milestone, m1, 2026-11-25, 0d
  Corte preliminar (tanda 2)        :milestone, m8, 2026-11-27, 0d
  Ensayo del corte (todos)          :milestone, m9, 2026-12-03, 0d
  Gracia de la 0019                 :e5, 2026-12-03, 3d
  Corte oficial (todos)             :milestone, m6, 2026-12-06, 0d
  section Plataforma - Elvis
  Supabase, RLS y CI con flavors    :p1, 2026-10-11, 3d
  Relay, bus, ingesta y calidad     :p2, 2026-10-13, 14d
  Historico en la PC y barrido      :crit, p6, 2026-11-02, 8d
  Registro de modelos               :p3, 2026-11-08, 7d
  Motor de politica y adaptacion    :p4, 2026-11-08, 14d
  Ensayo de la cadena del modelo    :crit, p7, 2026-11-17, 7d
  Servicios desplegados             :p5, 2026-11-17, 7d
  section Celular - Steven
  APK v0 recolectora                :crit, c1, 2026-10-11, 3d
  APK v1 con modo simulacro         :c2, 2026-10-27, 14d
  Launcher e inferencia ONNX        :c3, 2026-11-10, 19d
  Prueba de campo del launcher      :c4, 2026-11-29, 7d
  section Modelo - Juan
  Pipeline con datos de prueba      :m2, 2026-10-20, 14d
  Modelos preliminares              :m3, 2026-11-03, 14d
  Exportacion ONNX y paridad        :m4, 2026-11-17, 14d
  Evaluacion preliminar             :m5, 2026-11-25, 7d
  Evaluacion definitiva, H1 y H2    :crit, m7, 2026-12-06, 2d
  section Cierre
  Articulo e informe                :f1, 2026-11-17, 20d
  Ensayo general                    :f2, 2026-12-07, 1d
  Presentacion final                :milestone, f3, 2026-12-08, 0d
```

### 13.2 Detalle semanal

> **Desde el 22/11 rige el cronograma de §13.4.** Esta tabla queda como registro de lo planeado; las tareas son las mismas, con las fechas nuevas de §13.4.

| Semana | Fechas | Elvis | Steven | Juan | Hito |
|---|---|---|---|---|---|
| **S0** | 11–12/10 | Migraciones (participantes, perfil, consentimientos, outbox, catálogo, `app_config`) y pruebas de seguridad; CI con *flavors* y QR de descarga; texto del consentimiento | APK v0: captura, onboarding, perfil, sincronización, pantalla de estado | Documento de alcance; guía de instalación; entorno de Python | **APK v0 instalable** |
| **S1** | 13–19/10 | Relay, RabbitMQ, consumidores de ingesta y calidad; panel de cobertura | Corregir errores del piloto; medir batería; pasos por marca | Limpieza de GPS y paradas con los datos del piloto | La instalación en clase del 13/10 no se realizó |
| **S2** | 20–26/10 | Continúan las tareas de S1 | Continúan las tareas de S1 | Continúan las tareas de S1 | Consentimiento, cuentas y rama `recoleccion` listos |
| **S3** | 27/10–02/11 | Consumidor de paradas; exportación a parquet; alertas de cobertura | APK v1 (modo simulacro, marcar apps críticas) | Variables T, L y M; armado de conjuntos de prueba | **27/10: instalación en clase e inicio de la recolección.** 03/11: ≥ 20 instalaciones |
| **S4** | 03–09/11 | **Histórico en la PC**: `ingesta` escribe `usos`, `sesiones`, `movimiento` y los eventos crudos en el Postgres local; barrido diario del outbox; respaldo diario (§8.5). Carta de presentación del profesor (§6.6) | Publicar v1 (10/11). Guía: paso para revisar los permisos y botón de copia de datos (§6.6). Soporte de instalación | `extraccion.py` lee de la PC además de Supabase. Hoja informativa con un evento real (§6.6). Regresión logística, árbol y *k* vecinos con 1 semana de datos | **03/11: confianza y extensión ante el profesor.** Pipeline de punta a punta |
| **S5** | 10–16/11 | Registro de modelos: `registro_svc.publicar` (carpeta de `ml/` → bucket `modelos` → `modelo.publicado`). Motor de política en Python (niveles, sombra del día 1, pausa), que es la especificación de `PoliticaProteccion.kt`. **Adelantado de S7:** lista de quién termina y cuándo. Cierre de las cuentas y carta firmada | Esqueleto del launcher (hecho). Prueba de simulacros en dev con Elvis. **Pendientes de S1:** pasos de Samsung y Huawei antes del 16/11, y medición de batería | Los 6 algoritmos y el protocolo de simulacros (hechos). `manifiesto.json` con `sha256` y un solo par de umbrales (decisión H). Regla de `asignar_escenario`: días 24 a 30 y hasta 60 min (el tope de la app) | **16/11: cierre de la instalación.** Demo de la arquitectura de eventos |
| **S6** | 17–23/11 | Consumidor de adaptación desplegado ("fui yo", tasa de PIN, recalibración). **Ensayo de la cadena del modelo en dev**, con Steven. Calendario de simulacros: 2 visitas por persona, con una ronda A y una B en cada una. **Adelantado de S7:** informe de calidad v1, semanal. Decidir dónde corre la prueba de campo (#66), la degradación sin ubicación y el consentimiento de los voluntarios | ONNX Runtime con un modelo de prueba (hecho en dev). Launcher: descarga del modelo con `sha256`, `modo`, `puntaje: null`, pausa, "fui yo" y el recorrido eventos → `Features.kt` → puntaje (#43) | Exportación ONNX y paridad (hechas). **Adelantado de S7:** pipeline final, con una primera corrida sobre los datos reales a la fecha | **Resultados preliminares al profesor** (corrida de control, sin conclusiones). Cadena del modelo funcionando en dev |
| **S7** | 24–30/11 | Coordinar los simulacros desde el 26/11, primero P02, P04 y P11. **Adelantado de S8:** script de congelamiento, ensayado sobre una copia. **Adelantado de S11:** borrador del informe técnico y de arquitectura | Sombra del día 1 y activación automática. PIN y ocultamiento completos. Latencia en un celular de gama media | Decidir M13 y M14 con la corrida de S6. **Adelantado de S9 y S10:** interpretabilidad, figuras, ablación H1 y H2, probadas sobre esa corrida | **Simulacros A y B**, desde el 26/11. Todo listo para congelar |
| **S8** | 01–07/12 | **03/12: congelar la tanda 1** (P02, P04, P11) y publicar sus modelos. **07/12: congelar la tanda 2** (P01, P15, P20, P21, P22). Simulacros hasta el 06/12 | Integrar los modelos reales de la tanda 1 | Correr la cadena el 03/12 con la tanda 1. **Evaluación preliminar** con las tandas 1 y 2 el 07/12: 3 conjuntos de prueba y ablación H1 | **02/12: fin de la recolección de la tanda 1** |
| **S9** | 08–14/12 | Publicar los modelos de la tanda 2 (09/12). Consentimiento de los voluntarios firmado. Simulacros de quienes instalaron tarde. Los servicios ya corren desde S6 | Launcher v2 completo y probado. **14/12: versión para el equipo y los voluntarios.** Guion de la demo para el aula | Selección del modelo, interpretabilidad y figuras; simulacros de los tardíos | **Resultados preliminares al profesor** |
| **S10** | 15–21/12 | Congelar a todos (16/12) y publicar los modelos finales; monitoreo de la prueba de campo | Prueba de campo (5 días): día 1 en sombra (15/12); días 2 a 5 activo si la tasa de PIN del día 1 no pasa del 10 %. FRR real, latencia, batería | **Evaluación definitiva** con todos (16–18/12), análisis H2; métodos y resultados en el artículo | **15/12: fin de la recolección extendida.** Borrador del artículo |
| **S11** | 22–28/12 | Cerrar el informe técnico y de arquitectura (borrador desde S7) | Demo y modo simulacro para el aula | Discusión y limitaciones | Ensayo general; preparación del reto en vivo |
| **S12** | 29/12 → | Reducir coordenadas a 3 decimales (31/12) con `ingesta_svc.reduccion` (listo desde #122); respaldo nuevo, y borrar los anteriores y los parquet | — | — | **Presentación final** (fecha por confirmar) |

**Ajuste del 08/11: adelantar todo lo que no dependa de los datos reales ni de fechas fijas.** La cadena del modelo (`ml/` → registro → bucket → launcher → `riesgo.evaluado` → adaptación) se construye y se ensaya en dev en S6, con modelos entrenados con los datos reales a la fecha. Así, el 03/12 solo hay que correrla, no construirla. Lo que no se puede adelantar: congelar, publicar los modelos reales, la evaluación definitiva, los simulacros (días 24 a 30 de cada uno), la prueba de campo y la reducción del 31/12. **Artículo:** esqueleto e introducción en S6, métodos en S7, resultados preliminares en S8 y S9, borrador en S10 (los tres).

### 13.3 Puntos de control con el profesor (martes)

| Fecha | Qué se presenta |
|---|---|
| 27/10 | Instalación en clase: APK, servidor, consentimiento, alcance y criterios medibles |
| 03/11 | Primera semana (batería, cobertura); carta y hoja informativa (§6.6); extensión de la recolección (§6.2) y capacidad para 80 (§8.5) |
| 16/11 | Cierre de la instalación, APK v1 y cobertura de la primera quincena |
| 17/11 | Demo de la arquitectura de eventos y modelos preliminares |
| 02/12 | Fin de la recolección de la tanda 1: participantes válidos y estadísticas (congelada el 03/12; la tanda 2, el 07/12) |
| 08/12 | Resultados preliminares: comparación de algoritmos y H1 con las tandas 1 y 2 |
| 22/12 | Resultados definitivos con todos (H1 y H2), launcher funcionando y borrador del artículo |

Desde el 22/11, los puntos de control son los de §13.4: preliminares el 26/11 y el 01/12, y la presentación final el 08/12.

### 13.4 Cronograma desde el 22/11: presentación final el 08/12

El profesor adelantó la presentación final al martes 08/12. **Se mantienen todos los entregables; solo se mueven las fechas.** El aviso al equipo está en el issue #169.

| Fecha | Elvis | Steven | Juan | Hito |
|---|---|---|---|---|
| Lun 23 – mar 24/11 | Aplicar la 0024; desplegar el juicio diario (#170) | Lo pendiente del launcher de S6; probar un simulacro en dev con Elvis | Pipeline ensayado con la extracción actual; reparto de días y regla de dueño válido | Simulacros desde el 24/11 |
| Mié 25/11 | Congelar la tanda 1 (preliminar) y publicar sus modelos | — | — | Fin de la tanda 1 |
| Jue 26/11 | — | PIN y ocultamiento | Evaluación preliminar y H1 | Preliminares al profesor (el de S6) |
| Vie 27/11 | Congelar la tanda 2 (preliminar) | Modelos reales en el launcher | — | — |
| Sáb 28/11 | Modelos de la tanda 2 y del equipo | **Launcher v2** para el equipo | Selección y figuras | — |
| Dom 29/11 – sáb 05/12 | Vigilar la prueba de campo | **Prueba de campo, 7 días**, con el equipo | — | — |
| Mar 01/12 | — | — | — | Preliminares al profesor (el de S9) |
| Mié 02/12 | — | — | — | Fin de la recolección |
| Jue 03/12 | Ensayo del corte con todos (`congelar --corte 2026-12-03`): cifras provisionales | Medir la batería de la prueba de campo (03–05/12) | Pipeline completo sobre el ensayo, con `--analisis` | Empieza la gracia de 3 días de la `0019` |
| Sáb 05/12 | — | Fin de la prueba de campo | — | Termina la gracia: ya llegó lo capturado hasta el 02/12 |
| Dom 06/12 | **Corte oficial** (`congelar --corte 2026-12-06`), con la PC prendida y el outbox vacío; informe técnico; el juicio sobre el outbox de dev (`--outbox --hoy 2026-12-06`, hasta el 04/12) | Resultados de la prueba de campo | Pipeline final: evaluación definitiva de H1, H2 y discusión | Borrador del artículo |
| Lun 07/12 | Publicar los modelos finales en dev; cifras definitivas en el reporte y en la presentación; el juicio con el 05/12 (`--hoy 2026-12-07`) | Comprobar que el launcher descargó el modelo final; demo | — | Ensayo general |
| **Mar 08/12** | | | | **Presentación final** |
| 31/12 | Reducir coordenadas a 3 decimales | — | — | Compromiso de privacidad, sin cambio |

**Ajuste del 02/12:** el corte oficial pasa del 03 al 06/12 para esperar la gracia de 3 días de la `0019`; el 03/12 queda como ensayo. Los modelos finales se publican en dev el 07/12, para llegar con ellos a la presentación del 08/12. Un modelo nuevo no devuelve a nadie a la sombra: el launcher guarda la activación aparte del modelo (`proteccion.dart`).

El camino crítico es el launcher: lo pendiente de S6, PIN y ocultamiento, modelos reales y el v2 tienen que estar el 28/11 para que la prueba de campo dure 7 días.

---

## 14. Entregables para el martes 13 de octubre

Quedan **2 días de trabajo**: domingo 11 y lunes 12. Esta es la lista que se entrega; el orden de ejecución por persona está en §14.1, y **los pasos que Elvis tiene que hacer a mano, numerados uno por uno, en [§14.1 → Elvis, los pasos a mano](#elvis--los-pasos-a-mano-uno-por-uno)**.

| # | Entregable | Responsable | Listo cuando |
|---|---|---|---|
| 1 | APK v0 recolectora publicada por CI en la rama `recoleccion` | Steven + Elvis | Se instala desde el QR y la pantalla de estado muestra "todo en verde" |
| 2 | Supabase con tablas, RLS y pruebas de seguridad | Elvis | Las pruebas SQL pasan en CI |
| 3 | Consentimiento informado (1 página) | Elvis | Revisado por los tres e impreso o en PDF |
| 4 | Guía de instalación (media página) | Juan | Probada en los 3 celulares del equipo |
| 5 | Documento de alcance: objetivos, beneficios, alcance y criterios medibles (§2, §4, §15) | Juan | Una página para el profesor |
| 6 | QR o enlace corto de descarga | Elvis | Proyectable en clase |
| 7 | Hoja de registro de participantes (código ↔ contacto, **fuera** de Supabase) | Elvis | Solo el equipo tiene acceso |

### 14.1 Orden de ejecución: domingo 11 y lunes 12

El camino crítico es **migraciones → APK v0 → rama `recoleccion` → QR**. Lo demás va en paralelo.

#### Elvis — plataforma

Lo marcado **[hecho]** ya está en la rama `arbol1/reestructura-v2`. Lo que queda son, casi todo, acciones que solo se pueden hacer a mano desde un navegador o una impresora.

| # | Tarea | Estado |
|---|---|---|
| E1 | Migraciones `0001`–`0010` con el esquema v2 | **[hecho]** |
| E2 | Pruebas SQL: 10 suites, verificadas por mutación | **[hecho]** |
| E3 | `supabase db reset` en **dev** | **[hecho]** |
| E4 | Migraciones aplicadas al proyecto **real** | **[hecho]** |
| E5 | Contratos v2: 13 schemas, 19 ejemplos válidos, 18 inválidos, `validar.py` y `contratos.yml` | **[hecho]** |
| E8 | Permisos declarados y congelados en el manifiesto + `permisos.yml` | **[hecho]** |
| **E6** | **Cerrar el PR `arbol1/contratos-v1`** | A mano, en GitHub |
| E7 | Texto del consentimiento informado, versión `2026-10` | **[hecho]** — falta rellenar el contacto e imprimirlo |
| **E9** | **Crear la rama `recoleccion` y generar el QR** | A mano |
| **E10** | **Hoja de registro `código ↔ contacto`, fuera de Supabase** | A mano |
| **E11** | **Cerrar el registro público de Supabase Auth** | A mano, en el dashboard |
| **E12** | **Revisar en el dashboard que la RLS quedó bien** | A mano |

#### Steven — APK v0 (camino crítico)

| # | Tarea | Dónde | Listo cuando |
|---|---|---|---|
| S1 | Permisos de §11.2 y `<queries>` con el intent `LAUNCHER` | `mobile/android/.../AndroidManifest.xml` | La app los pide y no incluye `QUERY_ALL_PACKAGES` |
| S2 | Captura de uso y sesiones: `UsageStatsManager.queryEvents`, `KEYGUARD_HIDDEN`, `SCREEN_NON_INTERACTIVE` | `captura/UsoAppsCollector.kt` | 24 h en el propio celular sin huecos mayores a 30 min |
| S3 | Ubicación (Fused Location) y movimiento (Activity Transition) | `captura/UbicacionCollector.kt`, `MovimientoCollector.kt` | Llegan muestras cada 15 min y al cambiar de actividad |
| S4 | `CapturaPeriodicaWorker` cada 15 min + buffer SQLite nativo | `trabajo/`, `buffer/` | Sobrevive a reiniciar el celular |
| S5 | Onboarding: login, consentimiento por tipo de dato, perfil (§6.4) y código de participante | `lib/ui/onboarding/`, `consentimiento/`, `perfil/` | Las filas aparecen en `consentimientos` y `perfil_participante` |
| S6 | Envío con `fn_publicar_evento`, de a uno y en orden, con reintentos | `lib/datos/remoto/` | Reenviar un evento ya recibido no es error (`id` repetido) |
| S7 | Pantalla de estado: "todo en verde", último envío, eventos de hoy | `lib/ui/estado/` | Detecta permiso faltante, optimización de batería activa y falta de red |
| S8 | Pausar y retirarse | `lib/ui/privacidad/` | Retirarse dispara `participante.retirado` |
| S9 | Aviso de actualización (servicio heredado + `app_config`) | `lib/datos/remoto/` | La APK nueva se instala encima de la anterior |

**Si no alcanza el tiempo:** primero S1, S2, S4, S5, S6, S7 y S9, solo con uso de apps y sesiones. Eso ya captura la señal principal. Ubicación y movimiento (S3) pueden llegar el 15/10 como actualización, antes del inicio oficial del 27/10.

#### Juan — alcance, guía y entorno

| # | Tarea | Dónde | Listo cuando |
|---|---|---|---|
| J1 | Documento de alcance de una página: objetivos, beneficios, alcance, límites y criterios medibles | `docs/ALCANCE.md` | Cabe en una página y lo entiende alguien ajeno al proyecto |
| J2 | Guía de instalación con pasos por marca (Xiaomi, Samsung, Motorola, Huawei) | `docs/GUIA_INSTALACION.md` | Probada en los 3 celulares del equipo |
| J3 | Catálogo inicial de apps críticas: bancos y billeteras peruanas con su paquete real y `es_critica` | migración en `supabase/migrations/` | `adb shell pm list packages -3` confirma cada paquete |
| J4 | Entorno de Python: `uv sync` en `ml/` | `ml/` | `uv run pytest` corre, aunque todavía no haya pruebas |
| J5 | Bibliografía ordenada con las fuentes verificadas de §20 | `docs/BIBLIOGRAFIA.md` | Cada entrada tiene DOI o arXiv comprobable |

#### Elvis — los pasos a mano, uno por uno

En este orden. Cada paso es una sola acción.

**A. Integrar lo que ya está hecho**

1. Abrir https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/new/arbol1/reestructura-v2
2. Poner como título: `Reestructura el repo y el esquema al plan v2`.
3. Pulsar *Create pull request*.
4. Esperar a que los checks terminen en verde (los de `supabase/` y `contracts/`).
5. Pulsar la flechita ▾ del botón de merge y elegir **Squash and merge**. Confirmar.
6. Pulsar *Delete branch*.

**B. Cerrar el PR viejo de contratos (E6)**

7. Abrir la pestaña *Pull requests* del repo y entrar al PR de la rama `arbol1/contratos-v1`.
8. Escribir un comentario: `Cerrado por el giro a la v2. consentimiento.cambiado.v1 se rescató y está en contracts/eventos/; los tres del recomendador (recomendacion.disponible, recomendacion.expirada, politica.ajustada) se descartan.`
9. Pulsar *Close pull request*.
10. Pulsar *Delete branch*.

**C. Comprobar la base de datos (E12)**

11. Entrar a https://supabase.com/dashboard/project/lkuetwpkobgjukeekkyq (dev) → *Table Editor*.
12. Comprobar que están las tablas: `participantes`, `perfil_participante`, `consentimientos`, `catalogo_apps`, `apps_criticas_participante`, `ubicaciones`, `eventos_entrada`, `tipos_evento`, `campos_con_consentimiento`, `simulacros`, `modelos`, `eventos_riesgo`, `app_config`, `sesiones`, `usos`, `movimiento` y `apk_publicadas`.
13. Comprobar que ninguna tiene el aviso rojo *RLS disabled*.
14. Repetir los pasos 11 a 13 en https://supabase.com/dashboard/project/yjzbktkovfjwdsxdmhst (el real).

**D. Cerrar el registro público de Auth (E11)**

15. En el dashboard de **dev**: *Authentication* → *Sign In / Providers*.
16. Apagar **Allow new users to sign up**. Guardar.
17. Repetir los pasos 15 y 16 en el proyecto **real**.
18. En el real, crear a mano las cuentas de los participantes: *Authentication* → *Users* → *Add user*. Una por participante, con correo y contraseña.

**E. Publicar la APK y el QR (E9)** — después de que Steven tenga la v0 en `main`

19. En la terminal, desde la raíz del repo: `git switch main`
20. `git pull`
21. `git push origin main:recoleccion` (es el único push directo a `recoleccion` que se hace nunca)
22. En GitHub: *Actions* → *APK* → *Run workflow* → elegir la rama `recoleccion` → *Run workflow*.
23. Esperar los ~10 minutos de la compilación.
24. En el log de la ejecución, abrir el paso **«Publicar la APK y avisar a la app»** y comprobar que terminó en verde. Ese paso descarga la APK **sin ninguna credencial** y falla si no da 200, así que en verde significa que el enlace funciona para alguien de fuera del repo (es lo que fallaba en el [issue #20](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/issues/20)).
25. Al final de ese log, copiar la línea **«enlace fijo (QR)»**. Es siempre la misma, así que se puede imprimir: `https://yjzbktkovfjwdsxdmhst.supabase.co/storage/v1/object/public/apk/recoleccion/ultima/ContextApp-recoleccion-arm64-v8a.apk`
26. Abrirla desde un celular **con datos móviles**, sin Wi-Fi de la U y sin sesión de GitHub, para verla como la verá un participante.
27. Generar el QR de ese enlace y pegarlo en la diapositiva. Como no cambia, el QR sigue sirviendo aunque se publique otra APK después.

**F. Cerrar el consentimiento (E7)**

28. Abrir [CONSENTIMIENTO.md](CONSENTIMIENTO.md) y reemplazar `[nombre del responsable / FIIS–UNI]` y `[correo de contacto]`. Usar un correo institucional de la UNI, no uno personal.
29. Borrar la nota en bloque del principio, la que dice «Para el equipo, no para el participante».
30. Que Steven y Juan lo lean enteros. Es lo único del martes que tiene consecuencias legales si está mal.
31. Exportarlo a PDF y imprimir unas 25 copias, a doble cara si entra.

**G. Cosas de papel (E10)**

32. Crear una hoja de cálculo privada con dos columnas: `codigo` y `contacto`. **No va en Supabase ni en el repo.**
33. Compartirla solo con Steven y Juan.
34. Llevar impresos: el consentimiento, la guía de instalación y el documento de alcance.

#### Los tres, el lunes 12 por la noche

1. Instalar la APK en los 3 celulares desde el mismo enlace del QR (paso 25) y dejarla capturando toda la noche. Conviene usar el enlace del QR y no la release: es el camino que harán los participantes, y si algo falla ahí se ve el lunes y no el martes.
2. Revisar la mañana del 13 que los tres aparezcan con datos:

```sql
select p.codigo, count(*) as eventos, max(e.recibido_en) as ultimo
from eventos_entrada e
join participantes p on p.id = e.usuario_id
group by 1 order by 3 desc;
```

3. Ensayar la presentación: 5 minutos, en este orden — problema, por qué el modelo es el núcleo, qué se captura y qué no, cómo se protege, y la instalación en vivo.
4. Llevar impreso: el consentimiento, la guía de instalación y el documento de alcance.

### 14.2 Qué responder en los dos puntos sensibles

| Punto | Respuesta de 30 segundos |
|---|---|
| "¿Por qué no el IMEI?" | Desde Android 10 una app normal no puede leerlo; solo las del sistema. Y como es permanente, legalmente no es anónimo: permitiría cruzar la ubicación con otras fuentes. El UUID aleatorio más el código P01, P02… identifica sin nombres, que es lo que se pedía (§7.3, [ADR 0005](adr/0005-identificador-sin-imei.md)) |
| "¿Y el 95 % de *accuracy*?" | Se reporta la *accuracy*, pero no sirve para elegir el modelo: con clases desbalanceadas puede dar 95 % y fallar casi todos los casos de impostor. Por eso se eligen FAR, FRR, EER y AUC, que son las métricas estándar en autenticación (§9.6) |

---

## 15. Criterios de éxito medibles

| Dimensión | Criterio | Meta |
|---|---|---|
| Muestra | Participantes válidos (§6.1) | ≥ 18 |
| Muestra | Diversidad de edades | Al menos 3 rangos de edad con ≥ 2 personas |
| APK | Batería atribuible | ≤ 3 % al día |
| APK | Cobertura media de captura | ≥ 70 % de las ventanas esperadas |
| Modelo | AUC-ROC en impostores cruzados (media entre participantes) | ≥ 0,75 |
| Modelo | FRR en el nivel medio (por diseño) | ≈ 5 %, verificado en prueba |
| Modelo | FAR en simulacros A | Reportado con intervalo de confianza |
| H1 | Diferencia de AUC (LT − T) | Reportada con IC 95 %, sea positiva o no |
| Celular | Latencia de la inferencia | < 100 ms en gama media |
| Celular | Paridad Python–Kotlin | Diferencia < 1e-4 en los 200 vectores |
| Académico | Borrador del artículo | Completo (introducción, métodos, resultados, discusión) al 22/12 |

---

## 16. Riesgos y mitigaciones

| Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|
| Pocos participantes o abandono | Media | Alto | Meta de 25 instalaciones; cada integrante recluta ~7; alertas de cobertura para contactar a tiempo; instalación abierta hasta el 16/11 (§6.2) |
| Desconfianza al instalar ("virus", "robo de datos") | Alta | Alto | Carta del profesor, hoja informativa, revisión de permisos en Ajustes y copia de datos en la app (§6.6) |
| La base gratuita de Supabase se llena (500 MB) y pasa a solo lectura | Alta sin cambios | Alto | Histórico en la PC y barrido del outbox (§8.5); alerta en Grafana al 70 %; plan Pro como salida |
| La PC del equipo falla o pierde el disco | Baja | Alto | Tras el barrido, la PC tiene la **única** copia del histórico: respaldo diario (`pg_dump`) en el disco D: y copia semanal cifrada en la nube; el outbox conserva los últimos 3 días para reponer |
| La PC queda apagada varios días | Media | Medio | El barrido no borra lo que no llegó; hay margen de ~7 días (§8.5) |
| Docker Desktop se cuelga sin dar error (pasó del 25/10 al 01/11) | Media | Alto | Chequeo diario de `infra/README.md` → «Fallas conocidas»; reinicio semanal de Docker Desktop; los eventos esperan en el outbox y en RabbitMQ, sin pérdida |
| Un error latente aparece solo con carga (pasó el 01/11: mensajes en paralelo sobre una conexión) | Media | Alto | Detener el servicio antes de que los mensajes lleguen a la DLQ; corregido en el PR #57 con prueba de regresión; procedimiento para devolver mensajes de una DLQ en `infra/README.md` |
| Un participante deja de enviar sin avisar (P11 desde el 28/10) | Alta | Alto | Panel de cobertura → «A quién llamar» a diario; contacto en 48 h; guía por marca y aviso de autoencendido en la app |
| Una misma cuenta en dos celulares | Media | Alto | Pasó en dev: P05 inició sesión en el Redmi 9 de desarrollo y en el Redmi 15T de Elvis. Se mezclarían dos aparatos (o dos personas) en un solo "dueño". En dev, una cuenta por celular; en `recoleccion`, propuesta: el servidor acepta eventos solo de la primera instalación de cada cuenta (identificador aleatorio, no el IMEI) hasta que el equipo la libere |
| El fabricante mata procesos en segundo plano | Alta | Alto | Guía por marca; pantalla de estado; alertas de cobertura |
| Android revoca permisos por inactividad de la app | Media | Alto | Paso 6 de la guía; la pantalla de estado lo detecta |
| Celulares sin Google Play Services | Baja | Medio | Ubicación con `LocationManager`; sin movimiento → modelo LT |
| Un error de desarrollo rompe la captura | Media | Alto | *Flavors* separados; rama `recoleccion` protegida |
| Cambio de permisos en una actualización | Baja | Alto | Manifiesto congelado; prueba de CI (`permisos.yml`) |
| Rendimiento bajo del modelo | Media | Medio | Expectativas acordadas; reportar con honestidad por escenario |
| La ubicación no aporta en el escenario B | Alta | Medio | Se declara como limitación; se reporta por escenario |
| Brecha de datos | Baja | Alto | RLS, pruebas de seguridad, procedimiento de notificación en 48 h (D.S. 016-2024-JUS, art. 34) |
| Accidente o mal uso en un simulacro | Baja | Alto | Nunca iniciar sesión; nunca de noche en la vía pública; presencia del dueño |
| El profesor espera "95 % de *accuracy*" | Media | Medio | Explicarlo desde el 27/10 con la respuesta de §14.2; reportar también la *accuracy* |
| Reto técnico en vivo | Alta | Medio | Umbrales, niveles, ventanas y catálogo **parametrizados** |

---

## 17. Estructura del repositorio

La columna de comentarios dice qué se conserva de la v1 sin cambios, qué se reencuadra y qué nace con la v2.

```
contextapp/
├── contextapp.code-workspace          # VS Code multi-root
├── .vscode/                           # extensiones, tareas (levantar servidor, pruebas, entrenar)
├── .github/workflows/
│   ├── apk.yml                        # HEREDADO: pruebas → APK por flavor → release (equipo) → Storage público + app_config (participantes)
│   ├── permisos.yml                   # NUEVO: falla si cambian los permisos en `recoleccion`
│   ├── backend.yml                    # ruff + pytest + integración con RabbitMQ y Postgres
│   ├── ml.yml                         # NUEVO: pruebas del pipeline + paridad Python–Kotlin
│   ├── contratos.yml                  # valida ejemplos contra los JSON Schema
│   ├── supabase-sql.yml               # HEREDADO sin cambios: suites SQL con ROLLBACK
│   └── supabase-keepalive.yml         # HEREDADO sin cambios
├── contracts/                         # CONSERVADO: el sobre se mantiene; cambian los eventos de `data`
├── mobile/
│   ├── android/app/src/main/kotlin/pe/uni/contextapp/
│   │   ├── captura/                   # CONTEXTO: UsoAppsCollector, UbicacionCollector, MovimientoCollector
│   │   ├── receptores/                # arranque, transición de actividad
│   │   ├── trabajo/                   # CapturaPeriodicaWorker (15 min)
│   │   ├── buffer/                    # SQLite nativo
│   │   ├── canal/                     # MethodChannel hacia Dart
│   │   ├── inferencia/                # NUEVO · PROCESAMIENTO + DECISIÓN: Features.kt, EvaluadorRiesgo.kt (ONNX)
│   │   └── launcher/                  # NUEVO · ADAPTACIÓN: PoliticaProteccion.kt, LauncherActivity.kt
│   └── lib/ui/                        # onboarding, consentimiento, perfil, estado, simulacro, privacidad, launcher
├── backend/
│   ├── comun/                         # CONSERVADO: sobre CloudEvents, bus, idempotencia, observabilidad
│   ├── relay/                         # CONSERVADO: outbox de Supabase ↔ RabbitMQ
│   ├── ingesta/                       # antes `historial/`: valida, normaliza y persiste
│   ├── calidad/                       # NUEVO: cobertura por participante y alertas
│   ├── paradas/                       # antes `contexto/`: paradas y lugares habituales diarios
│   ├── registro_modelos/              # antes `prediccion/`: publica ONNX + umbrales
│   ├── adaptacion/                    # antes `recomendaciones/`: "fui yo", recalibración, cambio de hábitos
│   └── lanzador_fase1.py
├── ml/
│   ├── contextapp_ml/
│   │   ├── extraccion.py              # Supabase → parquet (fuera de git)
│   │   ├── limpieza.py                # puntos atípicos de GPS
│   │   ├── paradas.py                 # paradas, DBSCAN, casa y trabajo
│   │   ├── features.py                # variables T, L, M (sin identidad de app)
│   │   ├── conjuntos.py               # impostores cruzados filtrados y simulacros
│   │   ├── modelos.py                 # LR, árbol/RF, MLP, kNN, IForest, autoencoder
│   │   ├── evaluar.py                 # FAR, FRR, EER, AUC-ROC, AUC-PR, accuracy, por participante
│   │   ├── ablacion_h1.py             # T vs LT vs LTM con bootstrap
│   │   ├── analisis_h2.py             # descriptivo por perfil
│   │   └── exportar_onnx.py
│   ├── paridad/                       # NUEVO: 200 vectores de prueba compartidos con Kotlin
│   └── reportes/                      # métricas y figuras versionadas
├── supabase/migrations/ y tests/      # el arnés de pruebas se conserva; el esquema se rehace
├── infra/                             # CONSERVADO: docker-compose, RabbitMQ, Prometheus, Grafana
├── paper/                             # NUEVO: borrador del artículo
└── docs/
    ├── PLAN.md                        # este documento
    ├── ALCANCE.md                     # una página para el profesor
    ├── CONSENTIMIENTO.md
    ├── GUIA_INSTALACION.md
    ├── PROTOCOLO_SIMULACROS.md
    ├── PRIVACIDAD.md                  # Ley 29733, retención, ARCO, incidentes
    ├── BIBLIOGRAFIA.md
    └── adr/
```

**Lo que se eliminó con el giro:** `backend/features/` (las variables pasan a `ml/contextapp_ml/features.py` y a Kotlin), el *bandit* de recomendaciones, `ml/lsapp/` (validación con un dataset público de uso de apps), la tabla `recursos_usuario` y las cuatro categorías como eje. Casi todo eran archivos de una línea: el giro no destruyó trabajo hecho.

---

## 18. Buenas prácticas

**Heredadas (sin cambios):** cada push es una actualización; firma fija; Supabase manda; Realtime con agrupado de ráfagas; el celular nunca es autoridad; cada regla SQL con su prueba; *keepalive*. Dónde está documentada cada una: [README → Ramas y flujo de trabajo](../README.md#ramas-y-flujo-de-trabajo), [supabase/README.md](../supabase/README.md) y [contracts/README.md](../contracts/README.md).

**Nuevas:**

| Práctica | Por qué |
|---|---|
| Permisos congelados en `recoleccion` y prueba de CI | Los participantes no deben recibir permisos nuevos sin consentimiento |
| Ninguna variable del modelo usa la identidad de la app | Evita que el modelo reconozca *otro celular* en vez de *otra persona* |
| División temporal siempre; escalas y remuestreo solo con entrenamiento | Evita fugas de información y resultados inflados |
| Cada resultado se reporta por escenario y por participante | Honestidad metodológica; exigencia para publicar |
| Paridad Python–Kotlin en CI | El modelo del celular debe comportarse igual que el evaluado |
| Los datos crudos nunca entran a git | Privacidad; solo parquet local o Supabase |
| Toda decisión relevante tiene su ADR con fuente | Trazabilidad para el informe y el artículo |

---

## 19. Trazabilidad: decisión → fuente

| # | Decisión o regla | Fuente verificada |
|---|---|---|
| 1 | Motivación: el bloqueo es binario y no protege tras un desbloqueo forzado | Mayrhofer et al. |
| 2 | ContextApp añade fricción; no reemplaza el desbloqueo | Mayrhofer et al. (requisitos de FAR y FRR para biometría) |
| 3 | Marco de autenticación continua y adaptativa | Podapati et al. 2025; Gali et al. 2026 |
| 4 | H1: ubicación + uso de apps identifican al dueño | Fridman et al. 2017; Gali et al. 2026 |
| 5 | Modelos de una clase entrenados solo con el dueño | Hu et al. 2025; Hu, He y Lee 2021; Oza y Patel 2019 |
| 6 | Empezar simple y agregar complejidad solo si aporta | Hu, Zhang, You y Tu |
| 7 | Decidir por sesión, no por evento | Hu, He y Lee 2021; Wen et al. 2025 |
| 8 | Paradas y distancia a *k* vecinos como novedad | Wen et al. 2025; Girardini et al. 2026 |
| 9 | Limpieza de GPS y paradas cortas | Pereira y Sofia 2023; Wang et al. 2026; Girardini et al. 2026 |
| 10 | El estado de movimiento como variable del modelo LTM | Lee y Lee 2017 |
| 11 | Impostores cruzados y simulacros por separado; sin identidad de app | Stragapede et al. 2022; Hu et al. 2025; Hu, Zhang, You y Tu |
| 12 | Simulacros por rondas con acuerdo firmado | Hu et al. 2025; Xie et al. 2024 |
| 13 | División temporal | Fridman et al. 2017; Wen et al. 2025; Thivaios et al. 2026 |
| 14 | FAR, FRR, EER, AUC-ROC y AUC-PR; no elegir por *accuracy* | Hu et al. 2025; Thivaios et al. 2026; Cheng et al. 2026 |
| 15 | Umbral por percentil del dueño | AbouGrad y Sankuru 2025; Hu et al. 2025 |
| 16 | Expectativas realistas | Stragapede et al. 2022; Oza y Patel 2019 |
| 17 | Adaptación ante cambios de hábito | Wen et al. 2025; Xie et al. 2024 |
| 18 | Inferencia local viable | Hu et al. 2025; Hu, Zhang, You y Tu |
| 19 | No usar el IMEI | Android: *Privacy changes in Android 10*; Mayrhofer et al. |
| 20 | Congelar permisos y pedir nuevo consentimiento | Akanji et al. 2026 |
| 21 | Excluir lugares sensibles; minimizar coordenadas | Girardini et al. 2026; Ley 29733; D.S. 016-2024-JUS |
| 22 | Consentimiento granular, revocable, con aviso de perfilado | Ley 29733 (arts. 5, 13); D.S. 016-2024-JUS (arts. 2–10, 86–87) |
| 23 | Transparencia y explicación al pedir PIN | Mollik y Majeed 2025; Podapati et al. 2025 |
| 24 | Antecedente en banca móvil | Estrela et al. 2021 |
| 25 | Aprendizaje federado como trabajo futuro | Rahman 2025; Xu et al. 2026 |

---

## 20. Bibliografía verificada

### Núcleo

- Fridman, L., Weber, S., Greenstadt, R. y Kam, M. (2017). Active authentication on mobile devices via stylometry, application usage, web browsing, and GPS location. *IEEE Systems Journal*. arXiv:1503.08479.
- Hu, M., Wang, D., Li, C., Xu, Y. y Tu, B. (2025). Behavioral biometrics-based continuous authentication using a lightweight latent representation masked one-class autoencoder. *IEEE Transactions on Dependable and Secure Computing*, 22(3). doi:10.1109/TDSC.2024.3472631.
- Hu, G., He, Z. y Lee, R. B. (2021). Smartphone impostor detection with behavioral data privacy and minimalist hardware support. arXiv:2103.06453.
- Hu, M., Zhang, K., You, R. y Tu, B. Relative attention-based one-class adversarial autoencoder for continuous authentication of smartphone users. arXiv:2210.16819.
- Wen, H., Cao, S., Rasheed, Z., Shafique, K. H. y Akoglu, L. (2025). Modeling aleatoric and epistemic uncertainty for human mobility and anomaly detection. arXiv:2410.01281.
- Stragapede, G. et al. (2022). IJCB 2022 Mobile Behavioral Biometrics Competition (MobileB2C). *IJCB 2022*. arXiv:2210.03072.
- Mayrhofer, R., Vander Stoep, J., Brubaker, C., Hackborn, D., Bonné, B., Tuncay, G. S., Piqueras Jover, R. y Specter, M. A. The Android platform security model. *ACM Transactions on Privacy and Security* (2021); versión actualizada arXiv:1904.05572v3.
- Podapati, V. H., Nigam, D. y Das, S. (2025). SoK: A systematic review of context- and behavior-aware adaptive authentication in mobile environments. arXiv:2507.21101.
- Gali, M., Kassenkhan, A., Chinibayev, Y., Abshukirova, A. y Serbin, V. (2026). Behavioral biometric continuous authentication for mobile devices with an intelligent personal agent: A systematic review. *Technologies*, 14(7), 451. doi:10.3390/technologies14070451.
- Thivaios, S., Kostopoulos, G., Stefani, A. y Kotsiantis, S. (2026). A survey of machine learning and deep learning for financial fraud detection. *Algorithms*, 19(5), 354. doi:10.3390/a19050354.

### Complementarias

- Girardini, N. A., Kan, U., López, E., Lepri, B., Lucchini, L. y Centellegher, S. (2026). Behavioral calibration of mobile-phone GPS data for population-representative analyses. arXiv:2609.01042.
- Wang, X., Liu, J., Dong, G., Zeng, Z., Law, S., Haworth, J. y Cheng, T. (2026). Modelling daily activity patterns from mobile phone location data via deep representation learning. arXiv:2609.22121.
- Pereira, F. M. y Sofia, R. C. (2023). An analysis of ML-based outlier detection from mobile phone trajectories. *Future Internet*, 15(1), 4. doi:10.3390/fi15010004.
- Lee, W.-H. y Lee, R. B. (2017). Implicit smartphone user authentication with sensors and contextual machine learning. arXiv:1708.09754.
- Estrela, P. M. A. B., Albuquerque, R. d. O., Amaral, D. M., Giozza, W. F. y de Sousa Júnior, R. T. (2021). A framework for continuous authentication based on touch dynamics biometrics for mobile banking applications. *Sensors*, 21(12), 4212. doi:10.3390/s21124212.
- AbouGrad, H. y Sankuru, L. (2025). Online banking fraud detection model: Decentralized machine learning framework. *Mathematics*, 13(13), 2110. doi:10.3390/math13132110.
- Cheng, C.-S., Chang, K.-C., Chen, H.-C. y Chou, C.-L. (2026). Continuous smartphone authentication via multimodal biometrics and optimized ensemble learning. *Mathematics*, 14(2), 311. doi:10.3390/math14020311.
- Akanji, O. A., Egele, M. y Stringhini, G. (2026). Silent consent, persistent risk: Android permission groups and custom permissions. arXiv:2605.27667.
- Xie, Li y Wang (2024). FingerSlid: Continuous authentication. *IEEE Transactions on Mobile Computing*, 23(5).
- Oza, P. y Patel, V. M. (2019). Active authentication using an autoencoder regularized CNN-based one-class classifier. arXiv:1903.01031.
- Mollik, E. y Majeed, F. (2025). AI-driven cybersecurity in mobile financial services. *Journal of Cybersecurity and Privacy*, 5(3), 77. doi:10.3390/jcp5030077.
- Ayeswarya, S. y Singh, K. J. (2024). A comprehensive review on secure biometric-based continuous authentication and user profiling. *IEEE Access*, 12, 82996–83021. doi:10.1109/ACCESS.2024.3411783.

### Trabajo futuro

- Rahman, R. (2025). Federated learning: A survey on privacy-preserving collaborative intelligence. arXiv:2504.17703.
- Xu, D. et al. (2026). Privacy-preserving federated deep learning for robust anomaly detection in distributed security sensing systems. *Sensors*, 26, 3901. doi:10.3390/s26123901.

### Normativa y documentación oficial

- Ley N.° 29733, Ley de Protección de Datos Personales (Perú).
- Decreto Supremo N.° 016-2024-JUS, Reglamento de la Ley N.° 29733 (vigente desde el 30/03/2025; deroga el D.S. 003-2013-JUS).
- Android Developers: `UsageStatsManager`, `UsageEvents.Event`, *Privacy changes in Android 10*, *Access location in the background*, *Activity Recognition Transition API*, *WorkManager*, *Package visibility filtering*.
- ONNX Runtime para Android; `skl2onnx`.

### Descartadas como sustento

Solanki et al. (2026), Alotaibi y Alotaibi (2025), Qiao et al. (2025), Konsta et al. (2026), Chittimalla (2025, no localizada), Blaise et al. (2022, no verificada), Uttekar (2026), y las entradas de la guía con autores "por confirmar".

---

## 21. Pendientes por confirmar con el profesor

1. **Microservicios:** ¿se mantiene la migración como requisito o el foco pasa por completo al modelo? (Este plan la deja en versión mínima en S8.)
2. **Fecha de la presentación final.**
3. **IMEI:** presentar la sustitución por UUID + código de participante (§7.3).
4. **Métricas:** acordar que la *accuracy* se reporta, pero que el modelo se elige por FAR, FRR y AUC (§9.6).
5. **Edad mínima:** el plan exige mayores de 18 para simplificar el consentimiento.
6. **Simulacros:** validar el protocolo (§6.5), en especial que nunca se inicie sesión en las apps bancarias.
7. **Duración de la recolección:** 30 días desde el primer envío de cada participante, con tope el 15/12, y que los resultados definitivos se presenten el 22/12 en vez del 08/12 (§6.2).
8. **Carta de presentación:** pedirle que firme la carta para los participantes (§6.6).
9. **Batería y tipo de red (resuelto):** el consentimiento decía que se capturan y la app no lo hacía (§7.1). Se implementó sin permisos nuevos (`celular.muestreado.v1`, PR #56), así el texto aceptado sigue siendo exacto y no hace falta una versión nueva del consentimiento. Solo informarlo.

---

## 22. Próximos pasos: seguir en dev después de la entrega

*Anotado el 13/12/2026, después de la presentación. No hay nada hecho todavía: se retoma cuando Elvis lo pida.*

Elvis sigue usando ContextApp Dev. A dev le faltan dos cosas que la APK de recolección sí tenía:

1. **No llega a la PC.** El relay lee solo el outbox del proyecto real. Los eventos de dev se quedan en `eventos_entrada` de Supabase dev, sin publicar, y el barrido no los borra nunca, porque solo borra lo publicado que ya tiene copia en la PC. Medido el 13/12: 53 302 eventos sin publicar (12/10 → 13/12), 51 MB de outbox y 65 MB de base, de los 500 MB del plan gratuito. **El espacio no apura; lo que importa es que esos datos no tienen respaldo** (`respaldar.sh` copia solo la PC) y que no sirven para reentrenar.
2. **No fija el día 1.** La APK dev envía `origen: prueba`, y sin día 1 el servidor rechaza los simulacros (`fuera_de_ventana_simulacros`). La contracara es que tampoco la alcanza el corte de 30 días.

Por cuenta, en el outbox de dev al 13/12: P05 (Elvis) 36 771 eventos del 27/10 al 13/12, P01 (Steven) 10 837 del 11/10 al 08/12, P04 (Juan) 5 658 del 13/10 al 12/12, y P02 y P03 de dev, 36 de pruebas. La cuenta real de Elvis (P02) tuvo su día 1 el 03/11 y capturó hasta el 02/12.

### 22.1 Carril dev en la PC (PR de infra)

Se separan los entornos con configuración, **sin cambiar el código de los servicios**:

| Pieza | Real (hoy) | Dev (nuevo) |
|---|---|---|
| RabbitMQ | vhost `contextapp` | vhost `contextapp_dev`, con el mismo `definitions.json` |
| Postgres de la PC | base `contextapp_servicios` | base `contextapp_dev` en el mismo contenedor, con los mismos esquemas |
| Relay | `relay` | `relay-dev`, con el `SUPABASE_DB_URL` de dev |
| Consumidores | `backend` (lanzador) | `backend-dev`: ingesta, calidad, paradas, registro y adaptación contra dev |
| Prometheus / Grafana | — | otro destino de raspado, con la etiqueta `entorno=dev` |

- En `infra/.env` (lo llena Elvis): `SUPABASE_DB_URL_DEV`, `SUPABASE_URL_DEV` y `SUPABASE_SERVICE_ROLE_KEY_DEV`.
- En el mismo PR, `respaldar.sh` respalda `contextapp_dev`, y `proyecto.ps1 prender|apagar|estado` muestra los conteos del carril dev.
- Al prenderlo, los 53 302 pendientes viajan en tandas de 200. El barrido empieza a limpiar el outbox de dev, `ubicaciones` de dev se llena por primera vez y la adaptación del servidor corre en dev por primera vez.
- **Comprobación:** seguir un evento real (`publicado_en` en el outbox de dev → `ingesta.q` del vhost dev en 0 → `contextapp_dev.ingesta.eventos`) y comparar los conteos por cuenta entre Supabase dev y la PC. Que el contenedor esté *healthy* no lo demuestra.
- Por verificar al implementarlo: cómo importa RabbitMQ un `definitions.json` en otro vhost (`/api/definitions/<vhost>`) y cómo crear la base nueva, porque `postgres/init` solo corre la primera vez que se crea el volumen.

### 22.2 Dataset personal de Elvis (PR de ml)

Es un dataset aparte: **el del corte del 06/12 queda congelado y solo se lee**. Va en un módulo nuevo (`contextapp_ml.extraccion_personal`), sin tocar el extractor oficial, y se guarda en `ml/datos/elvis/` (ignorado por git) con un solo código de dueño y una columna `fuente` (`real` o `dev`).

| Período | Fuente | Motivo |
|---|---|---|
| 27/10 – 02/11 | Dev P05 | Antes del día 1 real |
| 03/11 – 02/12 | **Real P02** | Es la fuente validada; lo de dev en ese período es la misma apertura capturada por las dos apps |
| 03/12 en adelante | Dev P05 | El uso que sigue |

- **Antes de aplicar la regla, comprobarla:** comparar por día las aperturas de P02 y P05 entre el 03/11 y el 02/12. Si no coinciden, no era el mismo celular, y la regla cambia.
- `conjuntos.py` filtra `origen == "real"` y divide por fechas fijas: el dataset personal necesita su propio criterio para los eventos `prueba` de dev.

### 22.3 Impostores para el modelo de Elvis

`conjuntos.py` toma como impostores a otros participantes **en los mismos días que el dueño**, y los participantes reales tienen datos solo hasta el 02/12. Para los días posteriores:

- **Usar como impostores los datos de dev de Steven (P01) y Juan (P04).** Cubren hasta el 08/12 y el 12/12; si siguen usando dev, también más adelante. Igual que en el estudio, son impostores cruzados: ninguna variable usa la identidad de la app.
  - **Pedirles permiso explícito antes.** Sus datos de dev se capturaron para probar la app, no para el estudio ni para un modelo de otra persona.
  - Con 1 o 2 impostores por día, las métricas de esos días son mucho menos estables que las del corte oficial. Informarlas aparte.
- Mientras no haya impostores suficientes, los días posteriores al 02/12 sirven para medir cómo se comporta el modelo actual con el tiempo: tasa de PIN pedido al dueño y deriva.
- Otra opción es tomar impostores de días distintos (por ejemplo, el mismo día de la semana). Cambia la metodología del artículo y habría que justificarla.

### 22.4 Choques con lo ya decidido

- **31/12 ([PENDIENTES → 31/12](PENDIENTES.md#3112)):** `ingesta_svc.reduccion` deja las coordenadas de la PC y de Supabase real en 3 decimales, y la decisión D borra los parquet. Eso alcanza a los datos de P02 de Elvis. Hay que decidir antes si el dataset personal se extrae con 4 decimales antes del 31/12 (son sus propios datos) o se acepta 3. También hay que decidir si la reducción se extiende a `contextapp_dev`.
- **Un PR abierto a la vez:** primero el de infra; el de ml, recién cuando el primero esté fusionado y la cadena verificada.
