# Inicio oficial de la recolección en ML

Juan Medina — 07/11/2026. Revisión del reparto temporal del PR #97.

## Problema

La extracción conserva `participantes.inicio_recoleccion`, pero los conjuntos y
el perfil del dueño contaban desde el primer uso real de una app. Si no había
usos al principio, desplazaban las ventanas de entrenamiento, validación y
prueba respecto de los treinta días oficiales.

Ejemplo sintético: inicio oficial el 03/11 y primer uso el 05/11. La prueba debe
abarcar del 26/11 al 02/12; antes empezaba el 28/11 y solo quedaban cinco días
dentro del periodo oficial.

## Corrección

- El evaluador transmite los metadatos de participantes a los conjuntos y al
  perfil. Ambos comparten el mismo cálculo del día inicial en `America/Lima`.
- Una fecha oficial válida prevalece aunque no haya usos ese día. Se mantienen
  los intervalos de 16 días de entrenamiento, 7 de validación y 7 de prueba.
- Los registros anteriores al día inicial quedan fuera de los conjuntos,
  incluidos los de otras personas y los simulacros.
- Para datasets antiguos o sintéticos sin tabla, columna, fila o fecha de inicio,
  se conserva explícitamente el primer uso real como respaldo. Los identificadores
  duplicados en los metadatos se rechazan en vez de elegir una fecha arbitraria.

## Verificación

`tests/test_inicio_oficial.py` incorpora nueve casos. La prueba de integración
pasa por normalización, escritura y lectura de parquet, limpieza y evaluación;
comprueba las ventanas que recibe el cálculo de variables y los puntos GPS que
recibe el perfil, sin entrenar modelos ni medir rendimiento de autenticación.

Con un uso diario y dos días iniciales sin usos, el reparto correcto contiene
14/7/7 filas. El entrenamiento sigue abarcando dieciséis días de calendario:
dos de ellos no contienen usos. También se comprueban el cambio de fecha UTC/Lima,
los inicios distintos por persona y los casos de compatibilidad anteriores.

Las pruebas utilizan datos sintéticos. Esta corrección no sustituye la
comprobación con el dataset real al congelarlo, ni implementa el filtro M3 de
participantes válidos o los vectores de eventos a variables de #95.

La misma integración ejecutada sobre el código anterior (main `7971f1a`)
pasa cuando no faltan días iniciales y falla cuando faltan dos: obtiene
16/7/5 filas en lugar de 14/7/7. Con la corrección, las 35 pruebas de
conjuntos, extracción, limpieza e inicio oficial pasan, y Ruff no encuentra errores.

Validación completa local: 159 pruebas aprobadas y cuatro errores al preparar
el bosque por concurrencia de joblib en Windows (`concurrent send_bytes()`).
Las cuatro pruebas afectadas se repitieron con `LOKY_MAX_CPU_COUNT=1` y pasaron.
Se verificaron así las 163 pruebas, sin modificar el paralelismo del código
publicado. Una repetición independiente de la primera prueba afectada también
pasó con la configuración original.
