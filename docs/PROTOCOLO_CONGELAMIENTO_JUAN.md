# Preparación de las evaluaciones de Juan

Preparado el 07/11/2026. **Procedimiento pendiente de ejecutar con el dataset
real congelado**. No contiene resultados ni afirma que las hipótesis se cumplan.

Desde el 17/11, [el pipeline de Juan](PIPELINE_JUAN.md) conecta esos pasos,
selecciona solo con validación y prepara los análisis. Exige un corte verificado
para la corrida oficial; el modo exploratorio queda separado y explícito.
La gracia de tres días de eventos atrasados se resolvió el 02/12: el corte
oficial espera a que termine (06/12), con un ensayo el 03/12.

## Cortes desde el 22/11 (presentación final el 08/12)

| Corte | Grupo | Uso |
|---|---|---|
| 25/11/2026, preliminar | Tanda 1: con lo que tienen hasta el 24/11 | Estrenar la cadena del modelo con datos reales y publicar sus modelos |
| 27/11/2026, preliminar | Tanda 2: con lo que tienen hasta el 26/11 | Modelos del equipo para la prueba de campo (29/11 – 05/12) |
| 03/12/2026, ensayo | Todos, con lo que llegó hasta ese día | Ensayar el pipeline y tener cifras provisionales para la presentación |
| 06/12/2026 | Todos: la recolección termina el 02/12 (`0024`) y la gracia de la `0019`, el 05/12 | Evaluación definitiva (H1 y H2 el 06/12) |

Los preliminares se congelan con `--preliminar`: acepta a quien sigue recolectando, con el día anterior al corte como último, y deja solo lo de antes de las 00:00 de Lima del día del corte, por la hora del celular. Quien empieza el día del corte o después no tiene días y no entra. El reparto de días y la regla de dueño válido se acordaron el 25/11 (#169): entrenamiento hasta el 16/11, validación del 17 al 23/11 y prueba del 24/11 en adelante; 20 días con datos y 70 % de las ventanas que cada uno tuvo, informando también la regla original.

## Cortes del plan 2.3 (hasta el 22/11)

| Corte | Grupo | Uso |
|---|---|---|
| 03/12/2026 | Tanda 1: participantes cuyos treinta días terminaron al cierre del 02/12 (P02, P04 y P11) | Estrenar la cadena del modelo con datos reales y publicar sus modelos |
| 07/12/2026 | Tanda 2: los que terminaron al cierre del 06/12 (P01, P15, P20, P21 y P22) | **Evaluación preliminar** con las tandas 1 y 2, y modelos para los voluntarios de la prueba de campo |
| 16/12/2026 | Resto de la recolección, con tope del 15/12 | Evaluación definitiva del 16 al 18/12 |

La tanda 2 se agregó el 08/11 (PLAN §13.2). Congelando solo el 03/12, la evaluación preliminar tendría 3 personas y la prueba de campo un solo voluntario posible: P04, que con P01 son los únicos que abren 5 o más apps críticas al día. Cada tanda va en su propia carpeta de `ml/datos/` y no se mezcla con las otras.

### Quién termina y en qué tanda entra

**Desde el 22/11 esta consulta ya no reparte en tandas:** con el tope del 02/12, todos tienen su último día el 02/12 o antes, y la consulta los pondría a todos en la «tanda 1 (03/12)». Sirve para ver el día 1 y el último día de cada uno. El grupo de las tandas preliminares del 25/11 y el 27/11 lo fija Juan con la regla de dueño válido (#169); la tanda 2 incluye al equipo, que hace la prueba de campo.

La lista sale de la base, no de una planilla: el día 1 lo fija el servidor con el primer envío (`0019`). Proyecto real, solo lectura:

```bash
supabase db query --linked --project-ref yjzbktkovfjwdsxdmhst "select codigo, (inicio_recoleccion at time zone 'America/Lima')::date as dia_1, (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 as ultimo_dia, case when (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 <= date '2026-12-02' then 'tanda 1 (03/12)' when (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 <= date '2026-12-06' then 'tanda 2 (07/12)' else 'final (16/12)' end as congelamiento, (fn_inicio_simulacros(inicio_recoleccion) at time zone 'America/Lima')::date as simulacros_desde from participantes where retirado_en is null and inicio_recoleccion is not null order by ultimo_dia, codigo"
```

Al 08/11 daba 8 personas: P02, P04 y P11 en la tanda 1; P01, P20, P21 y P22 (último día 05/12) y P15 (06/12) en la tanda 2. **Repetirla el 17/11**, con la instalación cerrada, para la lista definitiva, y otra vez el día de cada corte por si alguien se retiró. Quien no tiene día 1 todavía no envió datos y no aparece.

Antes de cada corte, confirmar con Elvis la lista de personas, su día oficial,
su último día y los retiros. En un corte normal, una persona todavía en recolección
no entra en el grupo congelado aunque ya alcance el mínimo de días y 70 %; en uno
preliminar (`--preliminar`) entra con lo que tiene hasta el día anterior al corte.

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
una extracción anterior sin dejar registro. Lo hace `contextapp_ml.congelar`
(15/11), desde `ml/` y con el árbol commiteado:

```powershell
uv run --locked --env-file ../infra/.env python -m contextapp_ml.congelar --corte 2026-12-06 --codigos P01 P02 P04 P09 P11 P15 P16 P19 P20 P21 P22
uv run --locked python -m contextapp_ml.congelar --verificar datos/corte_2026-12-06
```

- **Antes de escribir nada** comprueba el grupo: cada código existe, no se
  retiró, tiene día 1 y su último día (día 1 + 29 o el tope del 02/12 de la `0024`,
  en hora de Lima, como `fn_fin_recoleccion`) es anterior al corte. Con
  `--preliminar`, quien sigue en recolección entra hasta el día anterior al corte. Si alguien sigue en
  recolección, no congela nada y dice quién y hasta cuándo. Tampoco congela un
  corte que todavía no llegó en Lima.
- **Nunca pisa** `datos/corte_<fecha>/`. Escribe en `corte_<fecha>.parcial` y
  solo al final le da el nombre definitivo; si falla a medias, no queda nada.
- **Se niega con cambios sin commitear**, porque el commit del registro no
  reproduciría el corte (`--permitir-cambios` solo para ensayos).
- Deja `huellas_sha256.csv` (cada parquet) y `registro.json`: corte, hora de
  extracción, grupo con el último día de cada uno, participantes en los datos,
  retirados excluidos, filas por tabla, commit, si el árbol estaba limpio,
  versiones, huella de `uv.lock` y la del CSV de huellas.
- Excluye y cuenta en el registro las filas **sin participante** (una cuenta
  borrada en Supabase deja sus filas en la PC): no se congelan en `sin_codigo/`.
- `--verificar` recalcula todo y dice qué falta, qué sobra y qué cambió. Correrlo
  antes de cada evaluación sobre ese corte.
- Al terminar imprime la **huella de `registro.json`**. El registro no puede
  guardar la suya: anotarla en el acta del corte, fuera de la carpeta, para
  detectar si alguien edita el grupo o la fecha.
- **La gracia de 3 días de la `0019`:** el servidor acepta eventos con hora
  anterior al fin hasta 3 días después (un celular sin internet puede subir
  tarde sus días 29 y 30). El script deja congelar desde el día siguiente al
  último día; si se congela antes de que pase la gracia, esos eventos tardíos
  no entran. **Decidido el 02/12:** se espera la gracia. Todos terminan el
  02/12, la gracia acaba el 05/12 y el corte oficial es el 06/12; el del
  03/12 es un ensayo.
  Antes de congelar, comprobar al menos que el outbox llegó a la PC.
- El corte **no recorta** los datos por fecha: trae todo lo que había al
  extraer (`extraido_en`). Lo que cuenta de cada dueño lo acota después su
  propio día 1 y día 30.

Las huellas, rutas y listas individuales se quedan privadas con el dataset.
Si hay cambios por un retiro, dejar constancia de qué versión se invalidó y
regenerar los derivados afectados según el plan.

La extracción recoge las tablas disponibles. **Confirmar la pertenencia al
grupo antes de evaluar** y pasar su lista con `--codigos`: M3 por sí solo no
elige quién ya terminó su recolección ni congela el contenido de las bases.
Se conservan los demás participantes en los datos como impostores cruzados.

## M11: división por fechas y ausencia de fuga

Desde el 25/11 (#169) las fechas son las mismas para todos, en hora de Lima. Hasta
entonces eran 16/7/7 días desde el día oficial de cada uno. Comprobar estos
intervalos por dueño del grupo, aunque existan días sin eventos:

| Periodo | Fechas |
|---|---|
| Entrenamiento | Día oficial de cada uno a 16/11 |
| Validación | 17/11 a 23/11 |
| Prueba | 24/11 al último día autorizado (el 30 o el 02/12) |

Registrar cantidad de días y filas por periodo, por dueño y por escenario.
Comprobar que no entren registros anteriores al inicio; que perfil, escala y
categorías del dueño se aprendan solo del entrenamiento; y que los simulacros
A/B no se usen para ajustar modelos ni umbrales. No rellenar días sin datos
ni desplazar el inicio al primer uso de apps.

## Ejecutar la evaluación y H1

Con la carpeta del grupo ya revisada y el código integrado, guardar resultados
privados. Ejemplo (PowerShell):

```powershell
$codigosGrupo = @('P01', 'P02', 'P04', 'P09', 'P11', 'P15', 'P16', 'P19', 'P20', 'P21', 'P22') # Los 11 con día 1: confirmar retiros con Elvis.
foreach ($grupo in @('T', 'LT', 'LTM')) {
    uv run --locked python -m contextapp_ml.evaluar --grupo $grupo --codigos $codigosGrupo --datos datos/corte_2026-12-06 --salida datos/corte_2026-12-06/resultados
}
uv run --locked python -m contextapp_ml.ablacion_h1 --metricas datos/corte_2026-12-06/resultados/metricas_T.csv datos/corte_2026-12-06/resultados/metricas_LT.csv datos/corte_2026-12-06/resultados/metricas_LTM.csv --salida datos/corte_2026-12-06/resultados/ablacion_h1.csv
```

Antes de aceptar los CSV: revisar `validez_*`, sus motivos y los errores de
modelos; comprobar que el número de dueños coincide con la lista del grupo.
Reportar A, B e impostores cruzados por separado. H1 se reporta también si
sale negativa; con pocos pares válidos se conserva la advertencia de
`pares_insuficientes`, sin inventar intervalos de confianza.

## M2: calibración y umbrales

Por algoritmo, grupo de variables y dueño: revisar los umbrales calculados con
validación (P92/P95 de las críticas del dueño, o P95/P99 de todas sus aperturas
si tiene menos de 50 críticas; columna `calibracion`), número de aperturas
propias y críticas disponibles, y puntajes no finitos.
Medir FRR del dueño en prueba y FAR en cada escenario; no ajustar el umbral
con esa prueba para obtener el resultado deseado. Reportar dispersión entre
personas y tamaños de muestra. Una desviación del 8 % previsto (5 % con P95) se investiga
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
