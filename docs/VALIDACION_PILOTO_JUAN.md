# Validación del piloto — Juan Medina

Fecha: 27/10/2026. Proyecto consultado: `contextapp dev`.
Origen: registros ya capturados por la APK piloto en Supabase.
Se usó una copia puntual de **3.905 eventos de comportamiento de cuatro cuentas de prueba**. Los alias Piloto-1 a Piloto-4 son locales al análisis y no atribuyen una cuenta a una persona.

## Estado de recepción y procesamiento

La consulta de la cola mostró **3.941 eventos pendientes de publicación**. Las tablas normalizadas `ubicaciones`, `usos`, `movimiento` y `sesiones` tenían **0 filas**.

Esto confirma que hay datos guardados, pero todavía no están disponibles por la ruta normal del extractor de ML. Hay que revisar relay, ingesta y sus conexiones al proyecto dev; las consultas realizadas no identifican por sí solas la causa exacta.

Para comprobar S2/S3 se reconstruyó una copia local de las tablas desde los eventos, manteniendo `origen = prueba`. No se insertó ni actualizó ninguna fila en Supabase.

## Datos de la copia analizada

| Tipo | Registros |
|---|---:|
| Uso de aplicaciones | 2.125 |
| Ubicación | 425 |
| Cambio de movimiento | 276 |
| Inicio de sesión | 542 |
| Fin de sesión | 537 |
| **Total** | **3.905** |

La captura continuó durante la revisión, por lo que las cantidades pueden aumentar después de esta copia.

## S2: limpieza y paradas

- Entraron 425 ubicaciones y quedaron **398**.
- Se identificaron **26 muestras con precisión peor que 100 m** y **un duplicado por participante e instante**.
- No se encontraron coordenadas fuera de rango ni relojes de ubicación adelantados más de la tolerancia del código.
- El programa detectó **21 paradas**. Una cuenta aportó **tres lugares repetidos**.
- Los lugares y la etiqueta provisional de casa requieren confirmación de su dueño; esta ejecución no demuestra por sí sola que corresponden a los lugares reales.

| Alias local | GPS recibidos | GPS limpios | Días con GPS | Paradas | Lugares repetidos |
|---|---:|---:|---:|---:|---:|
| Piloto-1 | 29 | 29 | 1 | 2 | 0 |
| Piloto-2 | 372 | 345 | 5 | 15 | 3 |
| Piloto-3 | 19 | 19 | 4 | 3 | 0 |
| Piloto-4 | 5 | 5 | 2 | 1 | 0 |

La cantidad de datos es desigual entre cuentas. Unas pocas muestras no bastan para afirmar que se identificaron lugares habituales.

## S3: variables y conjuntos

### Faltante de ubicación en los usos

Los 2.125 usos no traían coordenadas, aunque había GPS separado. El evaluador no enlazaba esas muestras antes de calcular las variables L.

La corrección añade un enlace por participante y origen con la **última muestra GPS disponible hasta 15 minutos antes o en el momento del uso**. Se conservan las coordenadas ya presentes y no se usa GPS futuro.

En la copia analizada quedaron **1.370 usos con ubicación** (64,5 %). Los otros **755** mantienen ubicación ausente: no se rellena a partir de otro participante, de otro origen o de muestras fuera de esa ventana.

### Comprobaciones de variables

Se calcularon los tres grupos para los 2.125 usos:
- T: 39 variables.
- LT: 44 variables.
- LTM: 49 variables.

Todos los valores resultaron finitos. Con el perfil del piloto fijo, agregar usos posteriores no cambió los vectores del prefijo comprobado. Estas comprobaciones son de compatibilidad y cálculo; no son resultados de autenticación ni evaluación de modelos.

### Fallo con eventos exclusivamente de prueba

La división temporal fallaba con `TypeError: Cannot cast DatetimeArray to dtype float64` cuando no existía ningún evento real. Se reprodujo con datos inventados, incluidos los casos de entrada vacía y solo eventos de prueba.

La corrección conserva esos eventos fuera de entrenamiento y devuelve conjuntos oficiales vacíos sin fallar. Los registros del piloto **siguen siendo de prueba** y no se convierten en datos del estudio.

## Verificación del código

- **70 pruebas automatizadas aprobadas**, con datos inventados.
- `ruff check .`: aprobado.
- Reejecución local de limpieza, paradas, enlace GPS y variables sobre la copia del piloto: completada.
- El nuevo check de GitHub se consulta en el PR de esta entrega.
- La paridad Python–Kotlin y ONNX siguen pendientes de su etapa del plan.

## Qué queda por cerrar

1. **Elvis / plataforma:** revisar por qué todos los eventos consultados seguían pendientes y las tablas de análisis estaban vacías; comprobar el flujo dev completo.
2. **Juan:** confirmar con el dueño de la cuenta más completa si las paradas y lugares detectados son correctos, y registrar la confirmación sin publicar coordenadas.
3. **Equipo:** obtener más muestras solo para las cuentas o condiciones que no tengan cobertura suficiente.
4. **Juan:** repetir los análisis oficiales cuando existan datos reales y periodos suficientes, manteniendo separado este piloto.

El CSV original, las coordenadas y los identificadores de las cuentas se conservaron fuera del repositorio. Este informe contiene únicamente cantidades y resultados agregados.
