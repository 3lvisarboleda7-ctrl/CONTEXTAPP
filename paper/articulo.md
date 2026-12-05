# Detección de uso ajeno del celular a partir de la correlación entre ubicación, tiempo y aplicación: un estudio de campo en Lima

**BORRADOR EDITABLE** · Elvis Arboleda, Steven Cadillo, Juan Medina · FIIS–UNI · noviembre de 2026

> **Para el equipo.** El cronograma de PLAN §13.4 fija dos cortes preliminares (25/11 y 27/11), un corte definitivo (06/12, con un ensayo el 03/12) y el borrador completo para el 06/12. Lo marcado **[PENDIENTE]** se completa con la evidencia correspondiente. Reportar H1 sea positiva o no (ADR 0003). Las cifras de los métodos están en PLAN §9 y en HALLAZGOS, y se actualizan aquí cuando esas fuentes cambian.

## Resumen

[PENDIENTE: 200–250 palabras, al final. Problema, método (n participantes, 30 días, 7 algoritmos, tres conjuntos de prueba), resultado principal con su intervalo, y la limitación más importante.]

**Palabras clave:** autenticación continua, detección de impostores, biometría de comportamiento, contexto móvil, ubicación.

## 1. Introducción

En los robos al paso y los secuestros express, el delincuente obliga a la víctima a desbloquear el celular y abrir sus aplicaciones bancarias. El bloqueo de pantalla de Android es binario: una vez desbloqueado, todo queda accesible (Mayrhofer et al., 2021). No hay una segunda capa que considere *dónde*, *cuándo* y *cómo* se está usando el teléfono.

La autenticación continua basada en comportamiento propone esa segunda capa (Podapati et al., 2025; Gali et al., 2026). Fridman et al. (2017), con 200 personas durante al menos 30 días, encontraron que la ubicación era la señal que más ayudaba a identificar al dueño. Sin embargo, la competencia MobileB2C (Stragapede et al., 2022) mostró que, en condiciones reales y sin supervisión, los mejores sistemas logran un AUC de solo 0,58 a 0,66, y que evaluar con impostores «cruzados» (otros usuarios con otros celulares) infla los resultados.

Este trabajo pregunta si un modelo que correlaciona **ubicación, tiempo y aplicación** puede distinguir el uso del dueño del uso de otra persona con tasas de error aceptables para proteger las aplicaciones críticas. Se recogieron datos de [PENDIENTE: n] participantes en Lima durante un máximo de 30 días por persona, con cierre el 02/12. La evaluación usó impostores cruzados y se probó la ejecución del modelo en el propio celular. También se prepararon simulacros para dos contextos de uso ajeno. La recolección cerró sin rondas válidas de esos simulacros.

**Contribuciones**

1. Un protocolo de recolección y evaluación con división temporal por participante, umbrales fijados en validación y registro de los escenarios con datos de prueba.
2. Una comparación del aporte de la ubicación (H1) con intervalos por *bootstrap* cuando hay suficientes participantes emparejados.
3. La comparación entre modelos supervisados y de una clase, que son los realistas para un producto.
4. La demostración de una política de protección gradual (PIN u ocultar) en un *launcher* prototipo, con inferencia local en ONNX.

**Hipótesis:**

- **H1.** La ubicación mejora la detección del uso ajeno del celular: un modelo con tiempo, aplicación y ubicación (LT) distingue al dueño de otra persona con un AUC mayor que un modelo con solo tiempo y aplicación (T). **H0:** no hay diferencia de AUC entre LT y T.
- **H2** (exploratoria). El error del modelo varía según la edad, el estado civil y el nivel de ingresos. Con n ≈ 20 no se harán afirmaciones causales.

## 2. Trabajos relacionados

[PENDIENTE: 1–1,5 páginas. Esquema propuesto, con las referencias verificadas de PLAN §20:]

- **Autenticación continua por comportamiento:** Podapati et al. (2025), Gali et al. (2026), Ayeswarya y Singh (2024).
- **Uso de apps y ubicación para identificar al dueño:** Fridman et al. (2017); Lee y Lee (2017), sobre el contexto de movimiento.
- **Evaluación realista y sus trampas:** MobileB2C (Stragapede et al., 2022); Hu, He y Lee (2021), sobre el paso de evento a sesión.
- **Modelos de una clase:** Hu et al. (2025), Hu, Zhang, You y Tu, Oza y Patel (2019).
- **Movilidad y anomalías:** Wen et al. (2025), Girardini et al. (2026), Pereira y Sofia (2023).
- **Banca móvil y fraude:** Estrela et al. (2021), AbouGrad y Sankuru (2025), Thivaios et al. (2026), Mollik y Majeed (2025).

## 3. Métodos

### 3.1 Participantes y ética

[PENDIENTE: n final, cuántos válidos y el perfil agregado (sin celdas de menos de 5 personas).]

- **Reclutamiento** en la FIIS–UNI. La instalación estuvo abierta del 27/10 al 16/11/2026.
- **Consentimiento informado** por escrito y por tipo de dato (uso de apps, ubicación, movimiento, perfil, simulacros), conforme a la Ley N.° 29733 y al D.S. N.° 016-2024-JUS. Cada participante podía pausar, retirarse (con borrado de todo lo suyo), pedir una copia de sus datos o quitar un tipo de dato.
- **Identificación** con un código seudónimo; no se usó el IMEI (ADR 0005).
- **Coordenadas:** se guardaron con 4 decimales (~11 m) y se redujeron a 3 (~110 m) el 31/12/2026 (ADR 0004).

### 3.2 Captura

Una aplicación Android (Flutter con captura nativa en Kotlin) registró en segundo plano, desde el primer envío de cada participante **hasta su día 30 o el cierre del 02/12/2026**, lo siguiente:

- **las aperturas de aplicaciones**, con `UsageStatsManager`;
- **los desbloqueos y bloqueos**, que definen la sesión;
- **la ubicación** (Fused Location, precisión equilibrada);
- **el estado de movimiento** (Activity Transition API);
- **el estado del celular** (batería y red).

El nombre de la app solo se guardó si estaba en un catálogo público; el resto, como *hash* con sal por participante. Los eventos viajaron como CloudEvents 1.0 a Supabase y, por un bus RabbitMQ, a la base de la PC del equipo.

**Validez:**
- Un participante fue válido con ≥ 20 días con datos y ≥ 70 % de las ventanas de 15 min entre su día 1 y su último día autorizado (el 30 o el 02/12). La regla original, 28 días y 70 % de 30, se informa aparte: al adelantarse el cierre al 02/12, solo la podía cumplir quien empezó hasta el 05/11. La ventana se cuenta por la hora del evento, no por la de llegada al servidor (§5).
- El protocolo fija tres cortes: el 25/11 y el 27/11, preliminares, y el 06/12, el definitivo, tras los 3 días de gracia que el servidor da a los eventos atrasados; el 03/12 se ensaya.

### 3.3 Variables

La unidad de análisis es cada apertura de app, con la decisión de riesgo tomada por sesión. **Ninguna variable usa la identidad de la app** (ni el paquete ni su *hash*): si la usara, un impostor cruzado se delataría solo por tener apps distintas, y el modelo aprendería a reconocer otro celular, no otra persona (MobileB2C).

| Grupo | Variables |
|---|---|
| Tiempo y aplicación (T) | Hora (seno y coseno), día de la semana, día hábil; categoría, `es_critica`, posición en la sesión, segundos desde el desbloqueo, categoría anterior, apps críticas en la sesión, duración |
| Ubicación (L) | Si está en un lugar habitual, distancia al más cercano, frecuencia de ese lugar en la franja horaria, distancia a los *k* vecinos del historial del dueño |
| Movimiento (M) | Estado (quieto, a pie, en vehículo) y velocidad |

Para los lugares habituales:
- se filtran los puntos atípicos del GPS;
- se detectan paradas con radio de 65 m y permanencia mínima de 5 min;
- se agrupan con DBSCAN.

La ubicación de cada apertura es el último punto de los 15 min previos. Si no hay ninguno, el modelo recibe un indicador de «sin ubicación».

El mismo cálculo existe en Python, para entrenar, y en Kotlin, para el celular. Su equivalencia se comprobó con vectores fijos (diferencia < 1e-4).

### 3.4 Modelos

| Familia | Algoritmos |
|---|---|
| **Supervisados** (dueño frente a impostores cruzados) | Regresión logística, árbol de decisión, random forest, MLP |
| **De una clase** (solo el dueño) | *k* vecinos, isolation forest, autoencoder |

Un modelo por participante, con tres grupos de variables (T, LT, LTM).

### 3.5 Protocolo de evaluación

- **División temporal por fechas, iguales para todos:** hasta el 16/11 para entrenar, del 17 al 23/11 para validar y fijar umbrales, y desde el 24/11 hasta el último día autorizado de cada participante para probar (tope del 02/12). Nunca aleatoria.
- **Umbrales por participante:** el percentil 95 (pedir PIN) y el 99 (ocultar) de los puntajes del dueño en validación. Así el FRR queda controlado por diseño.
- **Conjuntos de prueba.** La evaluación usó aperturas de otros participantes en los mismos días, con categorías de uso conocidas por el dueño (*impostores cruzados*).
- **Simulacros previstos.** El protocolo contempló a otra persona usando el teléfono en un lugar u horario inusual (A) o en la ruta y el horario habituales (B), con el dueño presente. La ventana cerró el 02/12 sin rondas válidas.
- **Métricas:** FAR y FRR en los umbrales, EER, AUC-ROC y AUC-PR. La *accuracy* se reporta, pero no elige el modelo.
- **H1:** diferencia de AUC entre T, LT y LTM por participante, con IC 95 % por *bootstrap*.
- **H2:** solo descriptiva.

### 3.6 Inferencia en el celular y política de protección

El mejor modelo de cada participante se exportó a ONNX y se ejecutó en el celular con ONNX Runtime, comprobando que diera el mismo puntaje que en Python. El *launcher* aplica tres niveles:
- **bajo:** la app se abre;
- **medio:** pide un PIN propio;
- **alto:** oculta las apps críticas.

Si el modelo no se puede ejecutar, la app crítica pide el PIN.

[PENDIENTE: confirmar al terminar.] La prueba de campo dura 7 días (29/11 al 05/12) con los tres integrantes del equipo: el día 1 solo observa, y cada uno se activa al día siguiente del primer día con 5 evaluaciones o más en que la tasa de PIN no pasó del 10 %. Como los participantes son los autores, el FRR se reporta por persona y no se generaliza.

## 4. Resultados

[PENDIENTE, con los datos congelados. Tablas y figuras previstas:]

- **Tabla 1.** Participantes válidos y cobertura (captura y ubicación) por participante.
- **Tabla 2.** FAR, FRR, EER y AUC por algoritmo y conjunto de prueba (media ± DE entre participantes).
- **Figura 1.** Curvas ROC y PR del mejor modelo por escenario.
- **Tabla 3 y Figura 2.** H1: diferencia de AUC LT−T y LTM−T, con IC 95 %.
- **Tabla 4.** H2, descriptiva y sin celdas de menos de 5 personas.
- **Tabla 5.** Prueba de campo: FRR real, latencia y batería.
- Métricas separadas para las aperturas con y sin ubicación (M15).

## 5. Discusión

En el ensayo del 3 de diciembre, incorporar la ubicación ayudó a distinguir el uso del dueño del uso de otros participantes. En el bosque aleatorio, elegido para los cuatro participantes válidos del ensayo, el AUC-ROC medio pasó de 0,689 con T a 0,898 con LT. Es un resultado descriptivo a favor de H1 en la prueba con impostores cruzados. El ensayo tuvo cuatro pares y el protocolo requiere al menos cinco para calcular el intervalo de confianza. La estimación del corte oficial se informará con el número de pares disponibles. [Registro del ensayo](../docs/PENDIENTES.md#juan) · [Procedimiento de H1](../docs/HIPOTESIS_JUAN.md#h1-comparación-pareada-de-variables)

La comparación con una regla de solo ubicación muestra el costo de pedir PIN cada vez que el contexto parece inusual. En el ensayo, esa regla habría pedido PIN en el 45,5 % de las aperturas del dueño. Al comparar ambos métodos con la misma tasa de error para el dueño (FRR de 9,2 %), la regla aceptó el 66,0 % de los usos ajenos y el modelo el 39,6 %. Esta comparación preliminar, hecha con impostores cruzados, permite examinar la detección de uso ajeno con el mismo nivel de fricción para el dueño. [Comparación con la regla de ubicación](../docs/HALLAZGOS.md#registro)

La recolección cerró sin rondas válidas de los simulacros A y B. Por eso, los resultados reflejan una comparación entre personas que usaban sus propios celulares. Parte de la diferencia puede deberse al dispositivo, por ejemplo, a la frecuencia con que Android registra una ubicación. Queda por medir qué ocurre cuando otra persona usa el mismo teléfono. En particular, el escenario B, en la ruta y el horario habituales del dueño, deja menos oportunidades para que la ubicación ayude a distinguir el uso ajeno. [Registro de simulacros](../docs/HALLAZGOS.md#registro)

Cuando faltaba una ubicación reciente, el modelo recibía un indicador de ausencia de GPS (M15). Separar las métricas de las aperturas con y sin ese dato ayuda a entender cuánto se sostiene el rendimiento en las condiciones que encuentra el launcher. También comparamos dos formas de asignar el estado de movimiento (M13). Con la regla alternativa, el AUC medio de LTM subió de 0,797 a 0,823 entre los siete algoritmos del ensayo. En el bosque aleatorio la diferencia fue de apenas 0,001, por lo que mantuvimos la regla de movimiento para esta versión. [Hallazgos de movimiento y GPS](../docs/HALLAZGOS.md#abiertos)

Como trabajo futuro, conviene repetir los simulacros con el mismo teléfono y comparar el bosque con XGBoost (Chen y Guestrin, 2016) usando el mismo reparto temporal. También interesa repetir la comparación con los modelos de una clase, que pueden entrenarse solo con el historial del dueño. En ambos casos, importa comprobar el equilibrio entre FAR y FRR y el costo de ejecutar el modelo en el celular. [Referencia de XGBoost](https://doi.org/10.1145/2939672.2939785)

## 6. Limitaciones

Conocidas desde la recolección, a confirmar con los datos finales:

- **Exclusiones declaradas.** Se quitaron 6 aperturas de un participante del equipo, hechas solo para probar la app (25/11: una suelta y un tramo de 6 minutos), y un simulacro de 73 segundos abierto para comprobar un fallo, sin otra persona. Ningún otro uso se excluyó por parecer raro.

- **Captura espaciada por Android.** La captura periódica de cada 15 min se ejecutó, en la práctica, de 4 a 76 veces al día por participante (M15). Entre el 10 % y el 92 % de las aperturas críticas no tuvieron una ubicación de los 15 min previos, lo que reduce la potencia de H1. Corregirlo habría exigido un servicio en primer plano y un permiso nuevo, y los permisos se congelaron antes de reclutar.
- **Muestra:** se reclutó por conveniencia en una sola facultad de Lima. H2 se limita a describir los grupos que alcancen el mínimo de tamaño previsto.
- **Escenarios de uso ajeno:** se evaluaron impostores cruzados. La ventana cerró sin simulacros A o B válidos, por lo que falta evaluar el uso ajeno en el mismo teléfono.
- **Prueba de campo:** se hizo con integrantes del equipo en el entorno de pruebas, con una ventana del 29/11 al 05/12.

## 7. Conclusiones

[PENDIENTE.]

## Declaraciones

- **Ética:** consentimiento informado por escrito y por tipo de dato; datos seudonimizados; reducción de coordenadas al terminar.
- **Disponibilidad de datos:** los datos personales no se publican. [PENDIENTE: si se publica algo agregado o sintético.]
- **Código:** [PENDIENTE: decidir si el repositorio se hace público al terminar.]

## Referencias

Las referencias verificadas están en [PLAN §20](../docs/PLAN.md#20-bibliografía-verificada) y en [docs/BIBLIOGRAFIA.md](../docs/BIBLIOGRAFIA.md). [PENDIENTE: darles el formato de la revista o congreso elegidos.]
