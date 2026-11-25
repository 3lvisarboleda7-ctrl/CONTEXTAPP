# ContextApp: alcance del proyecto

**Primera entrega: 13 de octubre de 2026.** Desarrollo Adaptativo e Integración con Software, UNI - FIIS. Equipo: Elvis Arboleda, Steven Cadillo y Juan Medina. Revisión: 12/10/2026.

## Problema y objetivo

Después de un desbloqueo forzado, las aplicaciones financieras del celular pueden quedar accesibles. ContextApp estudiará si el patrón de **ubicación, tiempo y uso de aplicaciones** permite reconocer un uso distinto al habitual del dueño y activar protecciones graduales. El núcleo es el modelo predictivo; la APK es el instrumento para obtener los datos y demostrar la adaptación.

## Objetivos y beneficios

- Recolectar uso de apps, ubicación y movimiento con consentimiento, y construir un conjunto de datos para un estudio académico local.
- Comparar regresión logística, árboles/Random Forest, redes neuronales y modelos de una clase, mediante errores de aceptación y rechazo, AUC y accuracy.
- Medir el aporte de la ubicación: tiempo + app frente a tiempo + app + ubicación, y después añadir movimiento. Explorar diferencias por perfil de participante.
- Ejecutar el modelo en Android y demostrar un launcher que permita el uso normal, solicite un PIN propio u oculte íconos según el riesgo.

Para el usuario, se busca añadir fricción ante usos inusuales. Para el curso, se demostrará el ciclo contexto, procesamiento, decisión y adaptación. Para investigación, se producirán resultados reproducibles y un borrador de artículo.

## Dentro del alcance

APK para Android 10 o superior; captura en segundo plano y sincronización con Supabase; tratamiento de datos seudonimizados con acceso restringido; limpieza de GPS y detección de lugares habituales; entrenamiento y evaluación por participante; exportación a ONNX e inferencia local; launcher prototipo; informe y borrador de artículo. Se buscarán 25 instalaciones para terminar con al menos 18 participantes válidos, mayores de edad y con celular personal. Recolección: 30 días por participante desde su primer envío de datos, a más tardar hasta el 15/12/2026 (instalación hasta el 16/11).

## Límites

No incluye iOS, publicación en Google Play ni modificación del funcionamiento interno de apps bancarias. La protección se limita al launcher y a su PIN propio. Los simulacros no incluyen operaciones financieras ni ingreso a cuentas. La detección bajo coacción en un lugar y horario habituales puede ser baja. El muestreo por conveniencia y el tamaño de la muestra limitan las conclusiones; el análisis por edad, estado civil e ingresos será descriptivo, y esos atributos no serán entradas del modelo.

## Criterios medibles (metas, todavía no resultados)

| Dimensión | Meta del plan |
|---|---|
| Muestra | Al menos 18 participantes válidos: 20 días con datos y cobertura individual de al menos 70 % (28 días hasta el 25/11, #169); 3 rangos de edad con al menos 2 personas cada uno. |
| Captura | Cobertura media de al menos 70 %; batería atribuible a la APK de como máximo 3 % diario. |
| Modelo | AUC-ROC media de al menos 0,75 en impostores cruzados; rechazo del dueño (FRR) cercano a 5 % en el nivel medio. Reportar también aceptación del impostor (FAR), EER y accuracy. |
| Evaluación | Separar impostores cruzados y simulacros A/B; división temporal. Reportar el aporte de ubicación con intervalo de confianza de 95 %, cualquiera sea el resultado. |
| Celular y cierre | Inferencia menor de 100 ms en gama media; diferencia Python/Kotlin menor de 0,0001 en 200 vectores; borrador de artículo completo al 22/12. |

**Para el 13/10:** APK v0 recolectora, servidor, consentimiento y documentos de instalación y alcance. El entrenamiento y la evaluación del modelo se realizarán en las semanas siguientes.

Fuente: [PLAN v2, secciones 2, 4, 6, 13, 14 y 15](PLAN.md).
