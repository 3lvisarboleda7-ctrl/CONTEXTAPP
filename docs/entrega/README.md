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

Ambos usan Times New Roman y el formato académico solicitado. La guía documenta la prueba manual en TECNO KJ5 / Android 13; falta completar el piloto en los otros dos celulares y verificar segundo plano, ausencia de red y reinicio.

La [bibliografía](../BIBLIOGRAFIA.md) y el [catálogo de apps críticas](../CATALOGO_APPS_CRITICAS.md) completan la documentación de las tareas de Juan. El estado de J1-J5 y las fichas están en [apoyo/](../apoyo/).

**Carta y hoja informativa.** Si se cambia el `.html`, se regenera el PDF con Edge sin ventana, desde PowerShell:

```powershell
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --no-pdf-header-footer --user-data-dir="$env:TEMP\edge-pdf" --print-to-pdf="$PWD\docs\entrega\HOJA_INFORMATIVA.pdf" "file:///$($PWD -replace '\\','/')/docs/entrega/HOJA_INFORMATIVA.html"
```

`--user-data-dir` evita que choque con un Edge abierto. El PDF aparece unos segundos después de que vuelve el control, y las líneas `ERROR` que imprime Edge son normales. Cada uno debe quedar en **una página**. El escudo (`logo_uni_bn.png`) es el de Wikimedia Commons, «Uni-logo transparente granate» (CC0, Universidad Nacional de Ingeniería), pasado a negro.
