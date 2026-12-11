# PDF de primera entrega de Juan

Aquí están los dos documentos para abrir o imprimir:

| Documento | Contenido |
|---|---|
| [Alcance](ALCANCE.pdf) | Una página: objetivos, beneficios, alcance, límites y metas |
| [Guía de instalación y uso inicial](GUIA_INSTALACION_PILOTO.pdf) | Ocho páginas: las 15 capturas de Juan y los pasos, desde ingreso hasta pausa |
| [Guía para participantes](GUIA_INSTALACION.pdf) | Una hoja con el QR de descarga y los pasos de la versión de participantes. Generada desde [GUIA_INSTALACION.md](../GUIA_INSTALACION.md), sin las notas del equipo |
| [Video de instalación de Dev](VIDEO_INSTALACION_DEV.mp4) | 2 min 34 s, sin audio (11/12): los 16 pasos para instalar ContextApp Dev, desde el QR de descarga hasta el launcher con PIN y apps críticas, con las capturas de [manuales/](manuales/). El QR apunta a la APK Dev del 01/12 (ARM64): si se publica otra, hay que regenerarlo |
| [QR de descarga](QR_DESCARGA.png) | Enlace fijo `recoleccion/ultima`: sigue sirviendo aunque se publique otra APK |
| [Carta de presentación](CARTA_PRESENTACION.pdf) | Una página, para que la firme el profesor del curso (PLAN §6.6). APA 7, blanco y negro, con el escudo de la UNI. Se genera desde [CARTA_PRESENTACION.html](CARTA_PRESENTACION.html) |
| [Hoja informativa](HOJA_INFORMATIVA.pdf) | Una página para quien duda en participar: qué se recoge y qué no, un dato de ejemplo, permisos y retiro (PLAN §6.6). Se genera desde [HOJA_INFORMATIVA.html](HOJA_INFORMATIVA.html) |
| [Sustento de las decisiones](SUSTENTO_DECISIONES.pdf) | 14 páginas en APA 7 para el equipo: qué dice la literatura de cada decisión (H1, escenarios, variables, los 8 algoritmos con XGBoost, evaluación, importancia de variables, notebooks, APK), con una tabla de respuestas breves para la sustentación. El protocolo de evaluación recoge la división por fechas y las dos reglas de validez del plan 2.4 (#169). Se genera con `bash paper/sustento/generar.sh` |
| [Consentimiento informado](CONSENTIMIENTO.pdf) | Dos páginas, para imprimir una por participante (una hoja por ambas caras). Generado desde [CONSENTIMIENTO.md](../CONSENTIMIENTO.md), sin la nota del equipo; si el texto cambia, se vuelve a generar y cambia la versión |
| [Historias de usuario y sprints](HISTORIAS_DE_USUARIO.md) | Para la presentación final (Steven): roles, épicas, desglose con las 10 estrategias del curso, estimación con Planning Poker, MoSCoW, product backlog (27 historias y 5 técnicas, 153 puntos), tarjetas en Gherkin, Definición de Hecho, INVEST, 9 sprints con review, retrospectiva y tareas. Los puntos y el valor son retrospectivos |
| [Mapa de stakeholders](MAPA_STAKEHOLDERS.md) | Para la presentación final (Steven): matriz de poder e interés ([imagen](MAPA_STAKEHOLDERS.png)) con 13 personas, grupos y organizaciones, qué espera cada uno, cuánto poder tiene y cómo se le gestionó en el proyecto, con un guion de 1 minuto |
| [Arquitectura orientada a eventos](ARQUITECTURA_EVENTOS.png) | Para el informe y la presentación final (Steven): diagrama del recorrido de cada evento, desde los productores (app, launcher y Supabase) por el outbox y el relay hasta el exchange `contextapp.eventos`, con los 32 bindings, las 6 colas, sus consumidores y qué hace cada uno; los eventos que vuelven al exchange (`calidad.alerta`, `modelo.publicado`), la coreografía de `participante.retirado` y las colas de mensajes muertos. Topología tomada de [infra/rabbitmq/definitions.json](../../infra/rabbitmq/definitions.json) |
| [Mediciones en el celular](MEDICIONES_CELULAR.md) | Latencia de la decisión del launcher (mediana de 16 ms en 13 aperturas) y consumo de batería de ContextApp Dev (≈ 0,6 % al día), medidos por Steven en un motorola edge 50 el 04 y 05/12 |
| [Guion de la demo](GUION_DEMO.md) | Para la presentación final (Steven): los dos casos (un tercero abre el correo y el dueño en un lugar nuevo), el plan B con niveles forzados, el cierre y las preguntas probables. Ensayado en el celular el 05/12 |
| [Informe de construcción y requerimientos atendidos](INFORME_FINAL.pdf) | Para UNIVIRTUAL (08/12). APA 7, los tres integrantes: acciones realizadas, requerimientos funcionales y no funcionales atendidos con su evidencia, arquitectura, módulos y funciones, resultados, lecciones aprendidas y referencias. Se genera desde [INFORME_FINAL.html](INFORME_FINAL.html); las figuras están en `informe/` |
| [Informe final con el índice del profesor](INFORME_FINAL_STARTUP.pdf) | Para UNIVIRTUAL (08/12), propuesta de Steven: sigue el índice «Trabajo final – Startup» del curso (resumen ejecutivo, startup, estudio de mercado y Lean Canvas, producto y backlog, arquitectura, Scrum, implementación y validación, conclusiones, referencias APA y anexos). Reúne lo del informe de construcción, las historias, los stakeholders y los manuales. El estudio de mercado declara que no hubo encuestas ni entrevistas; el Lean Canvas y los ingresos son hipótesis. **En APA 7 desde el 08/12** (Times 12, doble espacio, título de tablas y figuras con nota, índice con páginas, referencias con sangría francesa), con H2 y la correlación entre variables. Se genera desde [INFORME_FINAL_STARTUP.html](INFORME_FINAL_STARTUP.html) imprimiendo con Edge, como la hoja informativa; las figuras están en `informe_startup/`. Si cambia el texto, revisar los números de página del índice |
| [Manual de instalación del sistema](MANUAL_INSTALACION.html) | Para UNIVIRTUAL (08/12). Requisitos, Supabase, PC del equipo, modelo, compilación de la APK e instalación en el celular, con capturas y una comprobación al final de cada parte. Capturas en `manuales/` |
| [Manual de uso](MANUAL_USO.html) | Para UNIVIRTUAL (08/12). Participante (Estado, privacidad, retiro), dueño del celular (launcher, PIN, «Fui yo», ajustes) y equipo (rutina, Grafana, reporte, actualizar modelos, pedidos) |
| [Presentación para la exposición del 08/12](PRESENTACION_EXPOSICION_08-12.pptx) | La del borrador, reordenada según la estructura que pidió el profesor el 08/12: **1. Acciones realizadas** (5 min: objetivo, línea de tiempo de las siete acciones, historias, sprints, el estudio y la prueba de campo) y **2. El software** (15 min: arquitectura, módulos y sus funciones, el recorrido de un dato, el launcher, la demo, el modelo con H1, la regla de ubicación y H2, la actualización, la operación y la escala). Tres diapositivas nuevas y dos separadores; las cinco que no entran quedan ocultas al final, para las preguntas. El borrador se conserva sin cambios |
| [Presentación final del 08/12 (borrador)](PRESENTACION_FINAL_08-12_borrador.pptx) | Presentación de los tres con 30 diapositivas y notas del orador. Elvis presenta la portada, el objetivo y el estudio (1–3), y la actualización, implementación, mantenimiento, escala y cierre (23–30). Steven presenta el producto, la demo, la prueba de campo del 06/12 (#241), los stakeholders, las historias y los sprints (4–16). Juan presenta las variables, la evaluación, las hipótesis y la comparación de modelos con cifras del corte oficial del 06/12 (17–22). |

Ambos usan Times New Roman y el formato académico solicitado. La guía documenta la prueba manual en TECNO KJ5 / Android 13; falta completar el piloto en los otros dos celulares y verificar segundo plano, ausencia de red y reinicio.

La [bibliografía](../BIBLIOGRAFIA.md) y el [catálogo de apps críticas](../CATALOGO_APPS_CRITICAS.md) completan la documentación de las tareas de Juan. El estado de J1-J5 y las fichas están en [apoyo/](../apoyo/).

## Diapositivas de Elvis (bosquejo)

**Hechas el 07/12** en PowerPoint, dentro de la [presentación](PRESENTACION_FINAL_08-12_borrador.pptx). Son las diapositivas 1–3 y 23–30, con el tema, la grilla y los íconos de las de Steven, y notas del orador. Sobre el bosquejo se agregaron la portada de la presentación, un separador antes de la parte final y el cierre con preguntas. La implementación quedó en dos diapositivas (arquitectura y puesta en marcha con la rutina), más una sobre lo que enseñó la operación.

Para la presentación del 08/12, en el orden que pidió el profesor: objetivo → demo (Steven) → variables e hipótesis (Juan) → comparación de modelos y errores (Juan) → **actualización por usuario → implementación y mantenimiento → escala** (Elvis). Las cifras salen del reporte del **06/12/2026, 20:53**, el que trae los resultados del modelo (corte oficial `corte_2026-12-06`, corrida `oficial_2026-12-06`): cada diapositiva con cifras lleva «al 06/12/2026», porque el profesor notó una fecha que no coincidía. Los grupos se rotulan como en el reporte (T, LT y LTM).

1. **Objetivo** (abre la presentación)
   - El problema: alguien ya desbloqueó el celular (un préstamo, un descuido) y abre el correo o el banco.
   - Qué hace ContextApp: mira **dónde, cuándo y qué tipo de app** se abre, y en el mismo celular decide si dejar pasar, pedir el PIN u ocultar las apps críticas. Sin red y en 13 ms de mediana.
   - Pipeline del curso: CONTEXTO → PROCESAMIENTO → DECISIÓN → ADAPTACIÓN.
   - El estudio: 24 cuentas, 14 personas enviaron datos y 4 cumplieron la regla de validez (20 días y 70 % de cobertura); 160 421 eventos y 67 676 aperturas.
2. **Actualización por usuario** (1 o 2 diapositivas)
   - Un modelo por persona. Actualizarlo es preparar sus variables, entrenar y calibrar 21 candidatos, elegir con su validación, exportar a ONNX y publicarlo: el registro comprueba la huella (`sha256`) del modelo y de su perfil. El celular lo baja y lo usa desde la siguiente apertura, sin reiniciar ni volver a la sombra.
   - Umbrales: percentil 92 y 95 de las aperturas críticas del dueño en validación.
   - Adaptación: el dueño responde «Fui yo» después del PIN. Un juicio diario busca más del 10 % de PIN en 3 días con datos (cambio de hábitos) y, con 100 puntajes o más de los últimos 30 días, propone umbrales nuevos. Los revisa una persona y se publican con el mismo comando.
   - Lo que mostró la prueba de campo: el juicio al 05/12 marcó a Steven (26,9 %, 18,0 % y 15,1 % de PIN) sin que cambiara de hábitos. El límite del 10 % supone un modelo que le pide el PIN al dueño cerca del 5 %, y el suyo pedía más (M16). Es la lección honesta de esta parte.
   - El 06/12 se publicaron los modelos finales en las cuentas del equipo (bosque LT y LTM).
3. **Implementación y mantenimiento** (1 o 2)
   - Arquitectura ([diagrama](../arquitectura/diagrama.png)): celular → Supabase (fuente de verdad, outbox) → relay → RabbitMQ → ingesta, calidad y paradas → Postgres → Grafana; entrenamiento por lotes en `ml/`; el modelo vuelve al celular.
   - Puesta en marcha en 5 pasos (tabla del reporte): servidor, PC del equipo, aplicación, participante y modelo.
   - Mantenimiento: «prender proyecto» compara Supabase con la PC y revisa colas, sesiones y respaldo en unos 2 minutos; respaldo diario; Docker cada semana.
   - Operación real: 12 incidentes del 25/10 al 14/11, ninguno perdió datos, porque el outbox y el celular guardaron lo pendiente. Lección: un contenedor *healthy* no garantiza que lleguen los datos.
   - Una falla del final: el launcher se congeló tras ~33 h con el proceso vivo, por memoria virtual que no se libera en cada sincronización (M21). Se diagnosticó con el historial de cierres de Android y se mitiga reiniciando; el arreglo queda para después.
4. **Escala a 1000 usuarios** (1)
   - Actualizar un modelo: 3,6 min por dueño de media (5,2 min el que más tardó).
   - Con una muestra fija de impostores: 2,5 días para 1000 usuarios en un proceso, y en paralelo se divide por los núcleos. Con todas las aperturas de los demás: 5,0 h por dueño y 210 días, porque crece con el cuadrado de los usuarios. Por eso, muestra fija.
   - Cada celular baja 1,8 MB (1,8 GB en total para 1000) y evalúa en el celular: al servidor no le cuesta nada por apertura.
   - Almacenamiento: Supabase usa 43 MB de 500 (9 %), porque el histórico vive en la PC (250 MB). Son las cifras del reporte del 06/12; las del informe técnico (41 y 238 MB) son del 05/12.

## Control del martes 01/12

1. **Explicar la pregunta del estudio.** ContextApp estima si el uso se parece al del dueño con un modelo individual que corre en el celular. El launcher usa esa evaluación para permitir la apertura, pedir un PIN u ocultar un ícono crítico. [Alcance](ALCANCE.pdf)
2. **Hacer la demo.** Mostrar una app común y abrir una crítica con «Lo que diga el modelo». Explicar el estado que aparece en Ajustes, sea «En observación» o «Protección activa». Para repetir el PIN y el ocultamiento ante el profesor, indicar que se está usando un nivel forzado de prueba. Al terminar, volver a «Lo que diga el modelo». [Guion del launcher](../../AGENTS.md#8-la-demo-del-martes-0112)
3. **Explicar cómo se evalúa.** Los cortes del 25/11 y 27/11 son preliminares. Las fechas se cuentan en Lima. Se entrena hasta el 16/11, se valida y fija el umbral del 17 al 23/11 y se prueba desde el 24/11. La regla vigente exige al menos 20 días con datos y 70 % de las ventanas de 15 min. Cuenta desde el día 1 hasta el último día autorizado o el día anterior al corte preliminar, lo que ocurra primero. La original exige al menos 28 días con datos y 70 % de las ventanas de 15 min de 30 días. [Protocolo de congelamiento](../PROTOCOLO_CONGELAMIENTO_JUAN.md)
4. **Presentar las cifras revisadas de la corrida de control.** Indicar el corte, cuántos dueños entraron, qué escenarios tienen prueba y las métricas agregadas autorizadas. Si la revisión todavía está pendiente, presentar el avance técnico y dejar las cifras y las conclusiones sobre H1 para después de la validación. [Sustento de las decisiones](SUSTENTO_DECISIONES.pdf)

La [guía de estudio de la demo](GUIA_DEMO_2026-12-01.pdf) resume en una página qué mostrar y qué responder. Es del 01/12: anterior a la calibración P92/P95 y a la publicación de los modelos de Juan y Steven en dev.

La demo y la entrega de preliminares son hitos del 01/12. El cierre de recolección es el 02/12, el corte oficial el 06/12 y la presentación final el 08/12. [Cronograma vigente](../PLAN.md#134-cronograma-desde-el-2211-presentación-final-el-0812)

**Carta y hoja informativa.** Si se cambia el `.html`, se regenera el PDF con Edge sin ventana, desde PowerShell:

```powershell
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --no-pdf-header-footer --user-data-dir="$env:TEMP\edge-pdf" --print-to-pdf="$PWD\docs\entrega\HOJA_INFORMATIVA.pdf" "file:///$($PWD -replace '\\','/')/docs/entrega/HOJA_INFORMATIVA.html"
```

`--user-data-dir` evita que choque con un Edge abierto. El PDF aparece unos segundos después de que vuelve el control, y las líneas `ERROR` que imprime Edge son normales. Cada uno debe quedar en **una página**. El escudo (`logo_uni_bn.png`) es el de Wikimedia Commons, «Uni-logo transparente granate» (CC0, Universidad Nacional de Ingeniería), pasado a negro.
