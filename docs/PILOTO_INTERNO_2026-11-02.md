# Piloto interno — Juan Medina — 02/11/2026

## Alcance y fuente

Se analizó una copia puntual de **7696 eventos capturados por los celulares del equipo** en ContextApp dev. Son observaciones de uso del piloto; conservan su clasificación `origen=prueba`. No son datos inventados, ni resultados del estudio de participantes.

Base del código: `jc2709/CONTEXTAPP`, commit `6a27eb8b73872082962d5897c0effe5f60d92308`.
La captura sigue activa; las cantidades pueden aumentar después de esta copia.
Los resultados se identifican por alias del piloto; los UUID y las coordenadas no se incluyen aquí.

La identificación del equipo se contrastó con `participantes.modelo_celular` y las indicaciones de Juan. Dos cuentas TECNO se agruparon provisionalmente como un mismo dueño. Los otros modelos observados fueron Xiaomi y Motorola. Cuenta y persona no se consideran equivalentes.

## Limpieza, paradas y variables

| Comprobación | Resultado |
|---|---:|
| Usos | 3805 |
| GPS recibidos | 919 |
| GPS limpios | 888 |
| GPS con precisión peor que 100 m | 30 |
| Duplicados de GPS por cuenta e instante | 1 |
| Usos con GPS anterior o simultáneo dentro de 15 min | 2794 |
| Paradas candidatas detectadas | 48 |

T, LT y LTM generaron respectivamente 39, 44 y 49 variables con valores finitos.
Con un perfil fijo, añadir usos posteriores no alteró el prefijo comprobado.
Esto no demuestra que las etiquetas de casa/trabajo sean correctas: requieren confirmación del dueño.

## Ensayo temporal reducido de S4

Para explorar una primera semana se definieron **3 días para entrenar, 2 para calibrar y 2 para probar**, desde el primer día de cada dueño, en America/Lima. No se realizó división aleatoria.
Este protocolo corto pertenece únicamente al piloto interno. El evaluador oficial mantiene 21 días de entrenamiento, 7 de validación y prueba posterior.

- Perfil de lugares y escalado: solo con entrenamiento.
- Impostores: personas distintas, en los mismos días y categorías conocidas por el dueño.
- Las dos cuentas del mismo dueño no se usaron como impostores entre sí.
- La calibración usa los percentiles 95 y 99 de los puntajes del dueño en validación.
- Se calcularon matrices con historial causal y el perfil de entrenamiento fijo.
- Un intervalo de siete días no equivale a siete días completos ni a cobertura del 70 %.

Las celdas siguientes son **dueño/otros**:

| Alias | Cuentas | Días con usos en la ventana | Entrenamiento | Validación | Prueba |
|---|---:|---:|---:|---:|---:|
| Equipo-A | 1 | 7 | 1090/0 | 585/0 | 290/0 |
| Equipo-B | 1 | 6 | 796/14 | 612/0 | 226/192 |
| Equipo-C | 2 | 4 | 14/1081 | 51/487 | 141/0 |

Se ajustaron **7 modelos** entre regresión logística, árbol y kNN.
Los supervisados del Equipo-A no se ajustaron porque no hay ejemplos ajenos coincidentes en sus días de entrenamiento.

| Alias | Modelo | AUC-ROC | FAR medio | FRR medio |
|---|---|---:|---:|---:|
| Equipo-A | knn | — | — | 10.0 % |
| Equipo-B | regresion_logistica | 0.949 | 62.5 % | 2.7 % |
| Equipo-B | arbol | 0.524 | 94.8 % | 0.4 % |
| Equipo-B | knn | 0.243 | 71.4 % | 52.2 % |
| Equipo-C | regresion_logistica | — | — | 1.4 % |
| Equipo-C | arbol | — | — | 0.0 % |
| Equipo-C | knn | — | — | 84.4 % |

**Interpretación:** son resultados exploratorios con pocos desarrolladores, datos desiguales y pocos días. Solo Equipo-B tiene ambas clases en la prueba y su entrenamiento tiene apenas 14 ejemplos ajenos.
La AUC de regresión logística no debe ocultar su FAR de 62,5 %.
En Equipo-C, el árbol alcanza umbral medio 1: no rechaza ningún puntaje de probabilidad y no ofrece protección bajo esa configuración.
Una métrica ausente significa que no se puede calcular, no que sea cero.
No se seleccionó ni desplegó un modelo ganador.

## Exportación y paridad numérica

Se implementó el exportador para las siete variantes existentes en `modelos.py`.
Incluye el escalado, normaliza el sentido del puntaje y valida el grafo y los resultados antes de escribir.
Rechaza archivos de 5 MiB o más.

Los 7 modelos ajustados del ensayo se exportaron y compararon con Python sobre 200 entradas de control por modelo.
El máximo error absoluto fue **1.094e-7**, inferior a 1e-4.

El piloto detectó un problema que no apareció en los primeros casos sintéticos: kNN con pocas filas del dueño producía distancias grandes y perdía precisión al exportarse.
Se estabilizó el puntaje de kNN en doble precisión. El contrato de inferencia es:

- Entrada `entrada`: float32 [N, d].
- Salida `puntaje`: float64 [N].
- Más puntaje significa mayor anomalía.
- Para LTM, d = 49; T y LT tienen 39 y 44.

También se prepararon **200 vectores sintéticos y siete modelos ONNX de demostración**, sin datos personales. Los bosques de la demostración tienen siete árboles y el autoencoder diez épocas; su función es comprobar la inferencia, no comparar calidad de autenticación.

Verificación local: **107 pruebas aprobadas** (100 de la suite completa y siete comprobaciones de los artefactos congelados), más Ruff.
Incluye lotes dinámicos y una regresión con distancias grandes de kNN.

**Pendiente:** ejecutar estos vectores en Kotlin/Android y comparar los puntajes; comprobar por separado el cálculo de variables en Kotlin; medir tamaño, latencia y batería en el celular. La coincidencia Python–ONNX Runtime CPU no certifica todavía el dispositivo Android.

## Estado del backend y trabajo restante

Las consultas iniciales de dev mostraron 7.769 eventos pendientes y cero filas en `ubicaciones`, `usos`, `movimiento` y `sesiones`.
Por ello se trabajó sobre una copia local de eventos. No se modificaron filas de Supabase.

- Confirmar la agrupación de las cuentas y las paradas candidatas.
- Mejorar cobertura y ejemplos ajenos coincidentes; revisar especialmente el escaso entrenamiento del Equipo-C.
- Repetir S4 y S5 con los periodos y datos del estudio cuando estén disponibles.
- Revisar relay/ingesta para que el extractor habitual pueda utilizar las tablas normalizadas.
- Completar la verificación Android con Steven.
- H1, H2, simulacros oficiales y resultados del artículo siguen pendientes.

Los registros crudos, los perfiles y modelos derivados de personas permanecen fuera del repositorio. El paquete público de paridad contiene únicamente material sintético.

## Ampliación posterior del 02/11

Se incorporó el main actualizado del fork, basado en el plan 2.2 (commit 6595ac4ea6879326b89f8c6404c5c46dc91a7c33), conservando la extracción Supabase + Postgres de la PC, el bloqueo de backups y los cambios del equipo. Los conteos del backend de arriba corresponden a la consulta inicial; no describen por sí solos el estado actual del nuevo histórico en la PC.

### Ensayo de todas las variantes

Con la misma copia de datos y la división 3/2/2 se ejecutaron las siete variantes existentes, con sus configuraciones normales de entrenamiento (no las reducidas de las demostraciones). Se ajustaron 17 modelos: tres del Equipo-A y siete de B y C. Cuatro supervisados de A no tienen las dos clases necesarias. No es S5 con dos semanas ni habilita conclusiones del estudio. Los modelos personales siguen privados y la ampliación no intenta exportarlos todos.

| Alias | Algoritmo | AUC-ROC | FAR medio | FRR medio |
|---|---|---:|---:|---:|
| Equipo-A | knn | — | — | 10.0 % |
| Equipo-A | isolation_forest | — | — | 5.2 % |
| Equipo-A | autoencoder | — | — | 9.0 % |
| Equipo-B | regresion_logistica | 0.949 | 62.5 % | 2.7 % |
| Equipo-B | arbol | 0.524 | 94.8 % | 0.4 % |
| Equipo-B | bosque | 0.895 | 55.2 % | 7.1 % |
| Equipo-B | mlp | 0.950 | 86.5 % | 0.0 % |
| Equipo-B | knn | 0.243 | 71.4 % | 52.2 % |
| Equipo-B | isolation_forest | 0.839 | 48.4 % | 7.5 % |
| Equipo-B | autoencoder | 0.322 | 74.0 % | 36.7 % |
| Equipo-C | regresion_logistica | — | — | 1.4 % |
| Equipo-C | arbol | — | — | 0.0 % |
| Equipo-C | bosque | — | — | 0.0 % |
| Equipo-C | mlp | — | — | 58.2 % |
| Equipo-C | knn | — | — | 84.4 % |
| Equipo-C | isolation_forest | — | — | 38.3 % |
| Equipo-C | autoencoder | — | — | 84.4 % |

El menor FAR medio del Equipo-B sigue siendo 48,4 %: no se declara ningún modelo listo para producción. A y C no tienen impostores en la prueba; sus FAR y AUC ausentes no significan cero.

### Paridad Android y análisis preparados

La prueba Kotlin/Android independiente ejecutó los siete modelos sintéticos sobre 200 filas y lotes 1 y 7, con cero fallos en emulador x86_64 API 37 y ONNX Runtime 1.24.3. Error máximo: 1,789e-7. Ver [evidencia](../ml/paridad/resultado_android_emulador.json). Esto resuelve la comprobación numérica en ese entorno, no la de ARM64 físico, variables desde eventos, latencia o batería.

H1 y H2 ya tienen implementación y pruebas sintéticas. H1 remuestrea pares de participantes y mantiene escenarios separados; H2 omite celdas con menos de cinco personas y guarda la salida en privado. No se ejecutaron como resultados del estudio ni se recopilaron perfiles personales. Ver [procedimiento](HIPOTESIS_JUAN.md).

También se añadió el [protocolo de simulacros](PROTOCOLO_SIMULACROS.md) y se regeneró la guía PDF con los pasos 10 y 11 del Markdown actualizado. Falta revisar el procedimiento con el equipo y ejecutar las rondas reales.
