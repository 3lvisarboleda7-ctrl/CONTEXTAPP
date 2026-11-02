# H1 y H2: ejecución y límites

Los módulos procesan métricas ya evaluadas. No entrenan, no cambian el protocolo temporal y no consultan bases ni reclasifican datos de prueba. El código está preparado; esto no acredita resultados de las hipótesis.

## H1: comparación pareada de variables

Primero ejecutar el evaluador oficial para T, LT y LTM sobre el mismo dataset congelado. Después, desde `ml/`:

```console
uv run --locked python -m contextapp_ml.ablacion_h1 --metricas reportes/metricas_T.csv reportes/metricas_LT.csv reportes/metricas_LTM.csv
```

Columnas necesarias: `codigo`, `algoritmo`, `conjunto`, `grupo`, `auc_roc`. Se rechazan filas duplicadas por esas claves. Los conjuntos A, B y cruzados, y los algoritmos, se mantienen separados.

Para T→LT, T→LTM y LT→LTM se calcula la diferencia de AUC de cada persona con ambas métricas disponibles. Se remuestrean **personas emparejadas**, no eventos, con igual peso por persona. Una AUC ausente no se rellena con cero. Las diferencias negativas se conservan.

Método exploratorio: intervalo percentil del 95 %, 10.000 remuestreos y semilla 20261102. Se usa por simplicidad y reproducibilidad; no corrige comparaciones múltiples ni demuestra causalidad o generalización. Con menos de cinco pares, por defecto, se informa la diferencia descriptiva sin IC. Este mínimo es una decisión operativa de esta implementación, no una regla estadística del plan. El reporte incluye el número de pares: verificar también pérdidas de participantes al comparar grupos.

Los CSV deben corresponder al mismo congelamiento, modelo, configuración y escenario; el programa no puede verificar la procedencia de archivos mezclados. No usar esta comparación sobre el test para ajustar retrospectivamente el modelo ganador.

Referencia del procedimiento percentil y remuestreo pareado: [SciPy bootstrap](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html).

## H2: descripción por perfil, fuera del modelo

Solo para perfiles autorizados y vigentes, exportados a un archivo privado con `codigo`, `rango_edad`, `estado_civil` y `rango_ingresos`. Los UUID, credenciales y nombres completos no son necesarios. Los campos siguen los nombres de la migración `0002_perfil.sql`; no se extraen automáticamente ni se incorporan a entrenamiento.

```console
uv run --locked python -m contextapp_ml.analisis_h2 --metricas reportes/metricas_LTM.csv --perfiles datos/perfiles_autorizados.csv
```

Usa AUC-ROC, FAR medio, FRR medio y EER. Mantiene separados grupo de variables, algoritmo y escenario. Reporta media y desviación entre personas, sin ponderar por número de eventos. Cada perfil debe tener un código único.

Omite respuestas ausentes, `prefiero_no_responder` y cada celda con menos de cinco personas con la métrica válida. No incluye códigos individuales ni imprime perfiles en consola. La salida se guarda por defecto en `ml/datos/analisis_h2/resumen.csv`, ignorado por Git. Revisar antes de compartir: la supresión de celdas pequeñas no convierte por sí sola un archivo en anónimo.

**No ejecutar H2 con los tres desarrolladores como resultado del estudio.** No se recopilaron perfiles personales para este avance. Los resultados seguirán pendientes hasta la evaluación oficial y no permiten afirmaciones causales.
