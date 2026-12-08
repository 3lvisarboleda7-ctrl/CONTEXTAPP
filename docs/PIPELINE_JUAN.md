# Pipeline de Juan: entrenamiento y análisis reproducibles

Preparado el 17/11/2026. Implementación comprobada con datos sintéticos.
La primera corrida con el histórico actual y las evaluaciones oficiales siguen
pendientes. No contiene resultados de participantes.

## Qué queda conectado

`extraccion` o `congelar` → limpieza → conjuntos/perfil solo de entrenamiento →
7 algoritmos × T/LT/LTM por dueño → selección con validación → métricas de
prueba por escenario → paridad → `modelo.onnx` + `manifiesto.json`.

El comando nuevo **no extrae ni publica**: trabaja sobre un dataset local.
Para extraer hacen falta Supabase **y** el Postgres con el histórico de la PC.
No transforma eventos `prueba` en `real` ni mezcla cuentas de desarrolladores
con resultados oficiales. Reutiliza `preparar_dueno`, compartido con `evaluar`.

## Criterio de selección, explícito antes de la prueba

Por persona, mayor AUC-ROC en validación; si empatan, menor EER, FAR medio y
FRR medio de validación, en ese orden. Empate restante: orden fijo T, LT, LTM
y orden de `ALGORITMOS`. La accuracy se reporta y no elige. Este criterio
operativo nuevo debe revisarse en el PR antes del primer corte.

**Modelos de la prueba de campo (25/11, M18, acordado por Elvis con Juan):** `--criterio criticas`
elige por el AUC en las aperturas **críticas** de validación, las únicas que evalúa el launcher;
con un empate decide el criterio de arriba. Los umbrales no cambian: salen de todas las aperturas
del dueño. La versión lleva `criticas` y el manifiesto agrega `validacion_criticas`. Sin críticas
en validación no se exporta nada (`eleccion_criticas` en `incidencias.csv`). El criterio del
estudio y del artículo sigue siendo el de por defecto (`todas`), y se informan los dos.

Los percentiles 95/99 se fijan únicamente con los puntajes del **dueño** en
validación. El escalado y el perfil de lugares/historial solo usan entrenamiento.
La prueba no reajusta el modelo, sus umbrales ni la selección.

Se verifican la paridad en las filas de validación, sin guardarlas, y los 200
vectores sintéticos de referencia. Un fallo de tamaño o paridad deja una
incidencia y no exporta al ganador; no elige otro tras mirar la prueba.
Las versiones incluyen fecha, grupo y commit para distinguir cambios de código.

## Ensayo de S6, en la máquina con los datos

Desde `ml/`, con código commiteado y una extracción actualizada:

```powershell
uv sync --locked --extra interpretabilidad
uv run --locked --env-file ../infra/.env python -m contextapp_ml.extraccion --destino datos/control_2026-11-17
uv run --locked --extra interpretabilidad python -m contextapp_ml.pipeline --datos datos/control_2026-11-17 --salida datos/corridas/control_2026-11-17 --corte 2026-11-17 --exploratorio --analisis --shap
```

La fecha excluye desde las 00:00 de ese día en Lima; para un ensayo posterior,
cambiar fecha y carpetas. La salida no debe existir: no se pisa una corrida.
Si nadie llegó a los días de validación, se conservan informes vacíos e
incidencias, sin inventar modelos o métricas. Un ensayo puede tener menos de
20 días/70 %; queda marcado `exploratorio` y su versión comienza por `ensayo-`.
Estos modelos sirven para control en dev, no para presentarlos como resultado
oficial ni publicarlos a participantes reales.

## Corrida de control para el 01/12

Si el equipo aún no tiene una corrida revisada, quien tenga acceso al histórico
elige el corte preliminar acordado y verifica sus huellas antes de usarlo. El
siguiente ejemplo usa el corte del 27/11, si es el que el equipo confirma.
Se ejecuta en `ml/`, con `main` al día y el árbol limpio:

```powershell
uv run --locked python -m contextapp_ml.congelar --verificar datos/corte_2026-11-27
uv run --locked python -m contextapp_ml.pipeline --datos datos/corte_2026-11-27 --salida datos/corridas/control_2026-12-01_corte_2026-11-27 --corte 2026-11-27 --criterio todas
```

Usar una salida nueva. Si falta el corte, acordar el grupo antes de generarlo
con `congelar --preliminar`. Las huellas, los archivos de salida y los modelos
se quedan en la carpeta privada. Antes de presentar, revisar validez e
incidencias y llevar el corte, el tamaño de la muestra y las métricas
agregadas autorizadas por escenario. Identificar el corte como preliminar.

## Corte oficial

El corte oficial es el 06/12 (decidido el 02/12): la `0019` acepta hasta tres
días tarde lo capturado antes del fin, y lo del 02/12 puede llegar hasta el
05/12. El 03/12 se ensaya con los mismos comandos y `--corte 2026-12-03`.

```powershell
uv run --locked --env-file ../infra/.env python -m contextapp_ml.congelar --corte 2026-12-06 --codigos P01 P02 P04 P09 P11 P15 P16 P19 P20 P21 P22
uv run --locked --extra interpretabilidad python -m contextapp_ml.pipeline --datos datos/corte_2026-12-06 --salida datos/corridas/oficial_2026-12-06 --corte 2026-12-06 --analisis --shap
```

La carpeta de salida tiene que empezar por `control_`, `ensayo_` u `oficial_`: es lo que lee el reporte (`infra/reporte/extraer.CORRIDAS`), y una con otro nombre no llega al PDF.

Sin `--exploratorio`, comprueba las huellas del corte, su fecha y su grupo;
aplica M3 (20 días y 70 % hasta el corte, #169), excluye retirados también como impostores y exige
el árbol Git limpio. El resto de participantes se conserva como impostores.
`--codigos` puede elegir un subconjunto de dueños del grupo congelado.

Las salidas deben ir a `ml/datos/`, `ml/modelos/` o fuera del repositorio.
Se generan `validez.csv`, `metricas.csv`, `resumen.csv` (media y desviación
entre personas), `seleccion.csv`, `incidencias.csv`, `corrida.json`,
`procedencia.json`, `tiempos.csv` y las carpetas privadas `modelos/Pxx/`.
`tiempos.csv` (desde el 05/12) dice lo que costó cada dueño: sus filas de
entrenamiento propias y de otros, los segundos de preparar, entrenar los 21
candidatos (también los que fallan), el análisis, la prueba y la exportación, y
el peso de lo que descarga el celular. El reporte lo usa para la escala a 1000
usuarios; el tiempo depende de la máquina y de lo que corra a la vez, así que se
mide con la PC sin otras cargas.
La procedencia registra la huella de cada parquet leído; si cambian mientras
se cargan, aborta antes de entrenar.
El manifiesto necesita el UUID para el registro; los CSV usan Pxx y agregados.
El comando termina con error si no exportó modelos o dejó incidencias.

## Interpretabilidad, H1/H2, M14 y M15

`--analisis` genera:

- `importancias.csv`: caída de AUC al permutar cada variable y, por separado,
  los bloques T/L/M conjuntamente. Usa validación y no reajusta el modelo.
- `segmentos.csv`: conteos y métricas por escenario, críticas/no segmentadas,
  con/sin GPS. Reporta PIN y ocultamiento **sugeridos**, no observados en campo.
  El umbral exacto sigue siendo aceptado como dueño. Sin dos clases, AUC/EER
  quedan ausentes; no se confunde falta de evidencia con rendimiento cero.
- `analisis/h1.csv`: bootstrap pareado entre personas, separado por algoritmo
  y escenario, sin incluir validación. Con menos de cinco pares no emite IC.
- Figuras PNG/SVG de AUC, EER y FRR, con media y desviación entre personas.

`--shap` añade `shap.csv`: árbol y bosque explican la probabilidad de impostor
con TreeSHAP; Isolation Forest usa SHAP por permutación sobre su **puntaje
real**, porque la salida interna de sus árboles está en otra escala. El fondo
sale solo del entrenamiento. Se comprueba la reconstrucción del puntaje (salvo en
las filas donde el umbral redondeado a float32 cambia una rama, ver M20; si son más
del 2 %, se rechaza) y solo
se guardan importancias medias absolutas, no explicaciones individuales.

Para H2, agregar `--perfiles ruta/privada/perfiles.csv`, con consentimiento y
columnas `codigo`, `rango_edad`, `estado_civil`, `rango_ingresos`. Se omiten
celdas de menos de cinco personas y respuestas omitidas. Sin ese archivo H2
queda explícitamente pendiente; no se inventan perfiles ni conclusiones.

La permutación mide dependencia predictiva del modelo, no causalidad; las
variables correlacionadas y la codificación por categorías limitan su lectura.
Las métricas conservan la unidad actual de `evaluar.py` (apertura); no afirman
una evaluación agregada por sesión. El bootstrap de H1 se hace entre personas.
Referencias de implementación: [permutación de scikit-learn](https://scikit-learn.org/stable/modules/permutation_importance.html)
y [TreeExplainer de SHAP](https://shap.readthedocs.io/en/stable/generated/shap.TreeExplainer.html).

## Comparación con la regla de solo ubicación

Responde a «¿para qué un modelo?» (pedido del profesor, 01/12). Se corre después
del pipeline, sobre su carpeta y el mismo corte:

```powershell
uv run --locked python -m contextapp_ml.regla_ubicacion --datos datos/corte_2026-12-06 --corrida datos/corridas/oficial_2026-12-06
```

La regla es «fuera de un lugar habitual del dueño → PIN», con la misma
`en_lugar_habitual` del modelo (65 m de un lugar de su entrenamiento). Sin
ubicación se mide de dos formas: `pin` (pide PIN) y `acepta` (deja pasar).
Vuelve a entrenar el ganador de cada dueño con su semilla y se detiene si no
reproduce `metricas.csv` (n, AUC, EER, FAR y FRR, a 1e-9) o si los escenarios
no son los de la corrida. Exige que los datos tengan las huellas de
`procedencia.json` y el árbol Git limpio, y no pisa una comparación anterior.

Deja en `<corrida>/regla_ubicacion/` `por_dueno.csv` (por Pxx, escenario,
aperturas `todas` o `criticas` y variante), `resumen.csv` (media y desviación
entre dueños, y en cuántos gana el modelo) y `procedencia.json`. Además del AUC
y de FAR/FRR de cada uno en su punto de operación, compara a igual FRR en los
dos sentidos (`far_modelo_a_frr_regla` y `far_regla_a_frr_modelo`), interpolado
sobre la curva ROC. Con menos de cinco dueños no hay intervalo: es descriptivo.
El reporte lee `resumen.csv` y `por_dueno.csv` de la misma corrida que elige
(`infra/reporte/extraer.leer_modelos`): sin esta comparación, la subsección se omite.

## Correlación entre las variables

Responde a «definan bien sus variables» (profesor, 01/12). Se corre después del
pipeline, sobre su carpeta y el mismo corte:

```powershell
uv run --locked python -m contextapp_ml.correlaciones --datos datos/corte_2026-12-06 --corrida datos/corridas/oficial_2026-12-06
```

Calcula Spearman entre las 49 variables (grupo LTM) con las aperturas de
entrenamiento de cada dueño de `seleccion.csv` (las suyas y las de sus
impostores, que es lo que ve su modelo) y la resume entre dueños con la media,
la desviación, el mínimo y el máximo. Spearman y no Pearson porque muchas
variables son binarias, cíclicas o de colas largas. Un par constante en un dueño
no entra en su media; uno constante en todos no sale. Como `regla_ubicacion`,
exige las huellas de `procedencia.json` y el árbol limpio, y no pisa un cálculo
anterior. Deja `<corrida>/correlaciones/por_par.csv`, solo con nombres de
variables y agregados (sin Pxx), y `procedencia.json`. El reporte lo lee de la
misma corrida que elige: el mapa de calor de las 17 variables con nombre, los
pares con |ρ| ≥ 0,7 y cuáles van juntos por su cálculo (`participantes.POR_CONSTRUCCION`).

## M13: comparar antes de cambiar la actividad

```powershell
uv run --locked python -m contextapp_ml.experimento_movimiento --datos datos/control_2026-11-17 --corte 2026-11-17 --salida datos/experimentos/m13_control.csv --exploratorio
```

Compara las dos reglas con entrenamiento y calibración separados: ventana de
30 min frente a última entrada sin salida. Cambia solo los indicadores de
actividad en las matrices del experimento; conserva velocidad, T, GPS,
separación temporal, generador de cada uso y ausencia de información futura.
No modifica `features.py`, `Features.kt`, los vectores compartidos ni publica
modelos. La decisión se toma después con datos reales y AUC/EER por escenario.
Necesita validación con dueño e impostores; antes de llegar a ese periodo no
se adelanta la división ni se inventan métricas para poder hacer la comparación.

## Notebooks

Hay un cuaderno por cada uno de los siete algoritmos. Importan
`contextapp_ml.cuadernos.evaluar_algoritmo`, corren T/LT/LTM y solo muestran
métricas agregadas por Pxx/escenario. Después de la tabla, `cuadernos.graficar`
dibuja AUC-ROC, EER y FRR medio en barras T/LT/LTM, una fila por escenario de
prueba (media ± desviación entre personas; una métrica sin calcular queda sin
barra, no en cero). Se probaron desde un kernel nuevo con datos inventados.
Están versionados sin salidas ni contadores de ejecución.

Configurar `CONTEXTAPP_DATOS` con el dataset privado. M3 está activo por
defecto; `CONTEXTAPP_EXPLORATORIO=1` declara un ensayo. Después de ejecutarlos,
borrar las salidas antes de hacer commit.

## Lo que todavía requiere al equipo o datos

- Corrida preliminar en la PC y cortes oficiales; análisis de resultados,
  categoría anterior (M6), calibración (M2) y comparación del bosque (M8).
- Revisar el criterio de selección y decidir XGBoost con Elvis: siguen siete
  algoritmos y no se cambia unilateralmente el contrato ni el registro.
- Completar H2 con perfiles autorizados y las secciones de resultados del artículo.
- Revisar de forma independiente los cambios antes de fusionarlos.
- Ensayo conjunto del registro, bucket, launcher y eventos de riesgo en dev.
  Acordar también cómo recibe `Features.kt` el perfil de lugares/historial
  del entrenamiento: el ONNX y el manifiesto actuales no transportan ese perfil.
- Decidir M13 con evidencia y, si cambia, actualizar Python/Kotlin/paridad juntos;
  medir en sombra las tasas reales de PIN de M14. Los segmentos M15 quedan listos.

La publicación al registro es otra operación, primero sin `--aplicar`, y con
Elvis/Steven comprobando que el modelo llegue al celular. Este comando nunca
aplica migraciones, sube archivos a Storage ni modifica `recoleccion`.
