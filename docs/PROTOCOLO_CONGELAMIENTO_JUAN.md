# Preparación de las evaluaciones de Juan

Preparado el 07/11/2026. **Procedimiento pendiente de ejecutar con el dataset
real congelado**. No contiene resultados ni afirma que las hipótesis se cumplan.

## Cortes del plan 2.3

| Corte | Grupo | Uso |
|---|---|---|
| 03/12/2026 | Tanda 1: participantes cuyos treinta días terminaron al cierre del 02/12 (P02, P04 y P11) | Estrenar la cadena del modelo con datos reales y publicar sus modelos |
| 07/12/2026 | Tanda 2: los que terminaron al cierre del 06/12 (P01, P15, P20, P21 y P22) | **Evaluación preliminar** con las tandas 1 y 2, y modelos para los voluntarios de la prueba de campo |
| 16/12/2026 | Resto de la recolección, con tope del 15/12 | Evaluación definitiva del 16 al 18/12 |

La tanda 2 se agregó el 08/11 (PLAN §13.2). Congelando solo el 03/12, la evaluación preliminar tendría 3 personas y la prueba de campo un solo voluntario posible: P04, que con P01 son los únicos que abren 5 o más apps críticas al día. Cada tanda va en su propia carpeta de `ml/datos/` y no se mezcla con las otras.

### Quién termina y en qué tanda entra

La lista sale de la base, no de una planilla: el día 1 lo fija el servidor con el primer envío (`0019`). Proyecto real, solo lectura:

```bash
supabase db query --linked --project-ref yjzbktkovfjwdsxdmhst "select codigo, (inicio_recoleccion at time zone 'America/Lima')::date as dia_1, (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 as ultimo_dia, case when (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 <= date '2026-12-02' then 'tanda 1 (03/12)' when (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 <= date '2026-12-06' then 'tanda 2 (07/12)' else 'final (16/12)' end as congelamiento, (fn_inicio_simulacros(inicio_recoleccion) at time zone 'America/Lima')::date as simulacros_desde from participantes where retirado_en is null and inicio_recoleccion is not null order by ultimo_dia, codigo"
```

Al 08/11 daba 8 personas: P02, P04 y P11 en la tanda 1; P01, P20, P21 y P22 (último día 05/12) y P15 (06/12) en la tanda 2. **Repetirla el 17/11**, con la instalación cerrada, para la lista definitiva, y otra vez el día de cada corte por si alguien se retiró. Quien no tiene día 1 todavía no envió datos y no aparece.

Antes de cada corte, confirmar con Elvis la lista de personas, su día oficial,
su último día y los retiros. Una persona todavía en recolección no entra en el
grupo congelado aunque ya alcance el mínimo de 28 días y 70 %.

## Precondiciones

- Integrar M3 y el arreglo del #97, revisado por Elvis, antes de la evaluación.
- Extracción, calidad e ingesta al día; revisar conteos y colas con Elvis.
- Conservar consentimiento y retiro conforme al plan. Si una persona se retira,
  volver a extraer y atender también las copias congeladas: no basta con borrar
  solo la carpeta de trabajo habitual.
- Fijar por escrito las configuraciones y el criterio de selección antes de
  mirar resultados de prueba. Fijar también los grupos de comparación y las
  alternativas que se investigarán; no elegirlas después de ver cuál gana.
- Resolver el #96 con Elvis antes de publicar modelos. Si se cambia la escala,
  documentar versión, transformación y umbrales en esa misma escala.

## Extracción y trazabilidad

Usar una carpeta nueva dentro de `ml/datos/` para cada corte, que permanezca
fuera de Git. No mezclar el grupo preliminar con el definitivo ni reemplazar
una extracción anterior sin dejar registro. Ejemplo para el primer corte,
desde `ml/` (PowerShell):

```powershell
uv run --locked --env-file ../infra/.env python -m contextapp_ml.extraccion --destino datos/corte_2026-12-03
Get-ChildItem -LiteralPath datos/corte_2026-12-03 -Filter *.parquet -Recurse |
    Sort-Object FullName | Get-FileHash -Algorithm SHA256 |
    Export-Csv -LiteralPath datos/corte_2026-12-03/huellas_sha256.csv -NoTypeInformation
```

Registrar en la misma carpeta: commit del código, versiones de dependencias,
fecha de extracción, fecha de corte, lista autorizada del grupo y exclusiones.
Las huellas, rutas y listas individuales se quedan privadas con el dataset.
Si hay cambios por un retiro, dejar constancia de qué versión se invalidó y
regenerar los derivados afectados según el plan.

La extracción recoge las tablas disponibles. **Confirmar la pertenencia al
grupo antes de evaluar** y pasar su lista con `--codigos`: M3 por sí solo no
elige quién ya terminó su recolección ni congela el contenido de las bases.
Se conservan los demás participantes en los datos como impostores cruzados.

## M11: división 16/7/7 y ausencia de fuga

Por dueño del grupo: contar desde el día oficial en Lima y comprobar estos
intervalos de calendario, aunque existan días sin eventos:

| Periodo | Días relativos, empezando en cero |
|---|---|
| Entrenamiento | 0 a 15 |
| Validación | 16 a 22 |
| Prueba | 23 a 29 |

Registrar cantidad de días y filas por periodo, por dueño y por escenario.
Comprobar que no entren registros anteriores al inicio; que perfil, escala y
categorías del dueño se aprendan solo del entrenamiento; y que los simulacros
A/B no se usen para ajustar modelos ni umbrales. No rellenar días sin datos
ni desplazar el inicio al primer uso de apps.

## Ejecutar la evaluación y H1

Con la carpeta del grupo ya revisada y el código integrado, guardar resultados
privados. Ejemplo (PowerShell):

```powershell
$codigosGrupo = @('P02', 'P04', 'P11') # Ejemplo del plan: confirmar la lista completa con Elvis.
foreach ($grupo in @('T', 'LT', 'LTM')) {
    uv run --locked python -m contextapp_ml.evaluar --grupo $grupo --codigos $codigosGrupo --datos datos/corte_2026-12-03 --salida datos/corte_2026-12-03/resultados
}
uv run --locked python -m contextapp_ml.ablacion_h1 --metricas datos/corte_2026-12-03/resultados/metricas_T.csv datos/corte_2026-12-03/resultados/metricas_LT.csv datos/corte_2026-12-03/resultados/metricas_LTM.csv --salida datos/corte_2026-12-03/resultados/ablacion_h1.csv
```

Antes de aceptar los CSV: revisar `validez_*`, sus motivos y los errores de
modelos; comprobar que el número de dueños coincide con la lista del grupo.
Reportar A, B e impostores cruzados por separado. H1 se reporta también si
sale negativa; con pocos pares válidos se conserva la advertencia de
`pares_insuficientes`, sin inventar intervalos de confianza.

## M2: calibración y umbrales

Por algoritmo, grupo de variables y dueño: revisar P95/P99 calculados con
validación, número de aperturas propias disponibles y puntajes no finitos.
Medir FRR del dueño en prueba y FAR en cada escenario; no ajustar el umbral
con esa prueba para obtener el resultado deseado. Reportar dispersión entre
personas y tamaños de muestra. Una desviación del 5 % previsto se investiga
y se declara; no se corrige ocultando resultados ni recalculando sobre prueba.

## M6: categoría anterior

Con las categorías aprendidas del entrenamiento de cada dueño, contar qué
fracción de los eventos de impostores admitidos por el filtro de categoría
actual conserva una `categoria_anterior` ajena a ese conjunto (no nula).
Informar denominador, proporción por dueño y escenarios.

Repetir el control nulo y comparar las alternativas predefinidas con la misma
muestra. Los ensayos anteriores no midieron inflación por debajo del 5 %;
eso no demuestra que el problema sea imposible. Si aparece señal relevante,
informar el efecto antes de cambiar el pipeline. Excluir sesiones completas
también puede introducir sesgo, como recoge HALLAZGOS; no adoptarlo automáticamente.

## M8: bosque

Registrar la configuración actual: 100 árboles, profundidad máxima 12 y hoja
mínima 5, semilla 0. Comparar con las alternativas fijadas previamente sobre
los mismos participantes y particiones; conservar todos los resultados.

La configuración anterior de 200 árboles sin tope se puede estudiar como
comparación, pero no se publica si supera el tamaño permitido. Además de
AUC/FAR/FRR por persona, comprobar tamaño ONNX **menor que 5 MiB**, paridad
Python–ONNX y la prueba Android antes de entregar un modelo al launcher.
El resultado anterior de un solo dueño en dev no decide la configuración final.

## Cierre de cada corte

Guardar una tabla con número de dueños válidos, exclusiones, particiones,
calibración, señal de categoría anterior, comparación del bosque y limitaciones.
Separar el informe preliminar del definitivo. Solo entonces actualizar los
pendientes de resultados y redactar las conclusiones correspondientes.
