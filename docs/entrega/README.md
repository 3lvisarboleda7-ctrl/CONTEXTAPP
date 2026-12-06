# PDF de primera entrega de Juan

Aquí están los dos documentos para abrir o imprimir:

| Documento | Contenido |
|---|---|
| [Alcance](ALCANCE.pdf) | Una página: objetivos, beneficios, alcance, límites y metas |
| [Guía de instalación y uso inicial](GUIA_INSTALACION_PILOTO.pdf) | Ocho páginas: las 15 capturas de Juan y los pasos, desde ingreso hasta pausa |
| [Guía para participantes](GUIA_INSTALACION.pdf) | Una hoja con el QR de descarga y los pasos de la versión de participantes. Generada desde [GUIA_INSTALACION.md](../GUIA_INSTALACION.md), sin las notas del equipo |
| [QR de descarga](QR_DESCARGA.png) | Enlace fijo `recoleccion/ultima`: sigue sirviendo aunque se publique otra APK |
| [Carta de presentación](CARTA_PRESENTACION.pdf) | Una página, para que la firme el profesor del curso (PLAN §6.6). APA 7, blanco y negro, con el escudo de la UNI. Se genera desde [CARTA_PRESENTACION.html](CARTA_PRESENTACION.html) |
| [Hoja informativa](HOJA_INFORMATIVA.pdf) | Una página para quien duda en participar: qué se recoge y qué no, un dato de ejemplo, permisos y retiro (PLAN §6.6). Se genera desde [HOJA_INFORMATIVA.html](HOJA_INFORMATIVA.html) |
| [Sustento de las decisiones](SUSTENTO_DECISIONES.pdf) | 14 páginas en APA 7 para el equipo: qué dice la literatura de cada decisión (H1, escenarios, variables, los 8 algoritmos con XGBoost, evaluación, importancia de variables, notebooks, APK), con una tabla de respuestas breves para la sustentación. El protocolo de evaluación recoge la división por fechas y las dos reglas de validez del plan 2.4 (#169). Se genera con `bash paper/sustento/generar.sh` |
| [Consentimiento informado](CONSENTIMIENTO.pdf) | Dos páginas, para imprimir una por participante (una hoja por ambas caras). Generado desde [CONSENTIMIENTO.md](../CONSENTIMIENTO.md), sin la nota del equipo; si el texto cambia, se vuelve a generar y cambia la versión |
| [Historias de usuario y sprints](HISTORIAS_DE_USUARIO.md) | Para la presentación final (Steven): roles, épicas, desglose con las 10 estrategias del curso, estimación con Planning Poker, MoSCoW, product backlog (27 historias y 5 técnicas, 153 puntos), tarjetas en Gherkin, Definición de Hecho, INVEST, 9 sprints con review, retrospectiva y tareas. Los puntos y el valor son retrospectivos |
| [Mapa de stakeholders](MAPA_STAKEHOLDERS.md) | Para la presentación final (Steven): matriz de poder e interés ([imagen](MAPA_STAKEHOLDERS.png)) con 13 personas, grupos y organizaciones, qué espera cada uno, cuánto poder tiene y cómo se le gestionó en el proyecto, con un guion de 1 minuto |
| [Mediciones en el celular](MEDICIONES_CELULAR.md) | Latencia de la decisión del launcher (mediana de 16 ms en 13 aperturas) y consumo de batería de ContextApp Dev (≈ 0,6 % al día), medidos por Steven en un motorola edge 50 el 04 y 05/12 |
| [Guion de la demo](GUION_DEMO.md) | Para la presentación final (Steven): los dos casos (un tercero abre el correo y el dueño en un lugar nuevo), el plan B con niveles forzados, el cierre y las preguntas probables. Ensayado en el celular el 05/12 |
| [Presentación final del 08/12 (borrador)](PRESENTACION_FINAL_08-12_borrador.pptx) | Base de la presentación para completar entre los tres (#241). Trae la parte de Steven: producto, demo con los dos casos, stakeholders, historias y sprints (13 diapositivas, con notas del orador). La diapositiva 8 trae la prueba de campo del 06/12 (#241) |

Ambos usan Times New Roman y el formato académico solicitado. La guía documenta la prueba manual en TECNO KJ5 / Android 13; falta completar el piloto en los otros dos celulares y verificar segundo plano, ausencia de red y reinicio.

La [bibliografía](../BIBLIOGRAFIA.md) y el [catálogo de apps críticas](../CATALOGO_APPS_CRITICAS.md) completan la documentación de las tareas de Juan. El estado de J1-J5 y las fichas están en [apoyo/](../apoyo/).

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
