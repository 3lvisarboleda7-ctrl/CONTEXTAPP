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
- **Umbrales por participante**, de los puntajes del dueño en validación: el percentil 92 (pedir PIN) y el 95 (ocultar) de sus aperturas críticas, que son las que evalúa el *launcher*. Si tiene menos de 50 críticas en validación, el 95 y el 99 de todas sus aperturas. Así el FRR queda controlado por diseño (8 % y 5 %, respectivamente).
- **Elección del modelo de cada dueño:** entre los 21 candidatos (7 algoritmos por 3 grupos), el de mayor AUC en validación; los empates se resuelven por EER, FAR y FRR. La prueba no interviene.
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

> **Para el equipo: cifras del ensayo.** Todo lo de esta sección sale del ensayo del corte (03/12, corrida `ensayo_2026-12-03_tiempos`). El 06/12 se reemplaza con el corte oficial, con la misma estructura: cambian los números, no las tablas. Si el corte oficial suma un dueño válido, cambian también los conteos de las frases («4 dueños», «4 de 4»).

### 4.1 Participantes y datos

De las 14 personas que enviaron datos desde su día 1, **4 cumplieron la regla de validez** (§3.2), y 2 de ellas también la original. De las otras 10, cinco no llegaron a 20 días con datos y cinco sí, pero con una cobertura menor al 70 % (una, con 69,5 %). Las 10 siguen en los datos como impostores: los de cada dueño son las aperturas de otros 10 participantes en los mismos días.

**No hubo simulacros.** La ventana del 24/11 al 02/12 cerró sin rondas A ni B; solo quedó un simulacro técnico de 73 s, que se excluyó. Por eso todos los resultados son con impostores cruzados, y los escenarios A y B pasan a las limitaciones (§6).

**Tabla 1.** Dueños válidos y tamaño de cada periodo (aperturas del dueño; entre paréntesis, días con datos)

| Dueño | Días con datos | Cobertura | Entrenamiento | Validación | Prueba | Aperturas de impostores en prueba |
|---|---|---|---|---|---|---|
| P02 | 30 | 80,2 % | 4438 (14) | 2400 (7) | 2722 (9) | 19 575 |
| P04 | 30 | 82,6 % | 5084 (14) | 2370 (7) | 3027 (9) | 19 204 |
| P16 | 23 | 70,7 % | 731 (7) | 899 (7) | 992 (9) | 21 432 |
| P21 | 27 | 83,7 % | 3089 (11) | 2295 (7) | 3351 (9) | 18 942 |

La división por fechas se comprobó dueño por dueño (M11):
- ninguna apertura entra antes del día 1 del dueño;
- el entrenamiento termina el 16/11;
- la validación cubre del 17 al 23/11;
- la prueba va del 24/11 al 02/12.

P16 empezó el 10/11, así que entrenó con solo 7 días.

### 4.2 Comparación de algoritmos

**Tabla 2.** Impostores cruzados, en la prueba: AUC-ROC por grupo de variables y errores del grupo LT, con los umbrales fijados en validación (media ± DE entre 4 dueños; FAR y FRR en el umbral de PIN, sobre todas las aperturas)

| Familia | Algoritmo | AUC T | AUC LT | AUC LTM | EER LT | FAR LT | FRR LT |
|---|---|---|---|---|---|---|---|
| Supervisado | Random forest | 0,689 ± 0,073 | **0,898 ± 0,083** | **0,898 ± 0,085** | 0,190 | 0,373 | 0,104 |
| Supervisado | Regresión logística | 0,665 ± 0,016 | 0,881 ± 0,075 | 0,887 ± 0,071 | 0,212 | 0,319 | 0,160 |
| Supervisado | MLP | 0,688 ± 0,047 | 0,883 ± 0,070 | 0,871 ± 0,082 | 0,203 | 0,579 | 0,082 |
| Supervisado | Árbol de decisión | 0,637 ± 0,081 | 0,825 ± 0,096 | 0,820 ± 0,096 | 0,242 | 0,844 | 0,016 |
| Una clase | Isolation forest | 0,591 ± 0,022 | 0,777 ± 0,080 | 0,742 ± 0,086 | 0,293 | 0,927 | 0,010 |
| Una clase | *k* vecinos | 0,636 ± 0,025 | 0,731 ± 0,064 | 0,725 ± 0,063 | 0,328 | 0,867 | 0,019 |
| Una clase | Autoencoder | 0,617 ± 0,028 | 0,636 ± 0,034 | 0,635 ± 0,038 | 0,400 | 0,908 | 0,035 |

Los supervisados separan mejor al dueño que los de una clase:
- **Supervisados:** AUC de 0,83 a 0,90 con LT.
- **De una clase:** de 0,64 a 0,78. Con sus umbrales dejan pasar sin PIN a casi todos los impostores (FAR de 0,87 a 0,93). Su FRR bajo no es un mérito: es el mismo umbral, que casi nunca se supera.

El árbol de decisión tiene el mismo problema, con FAR 0,84. El *random forest* es el mejor en AUC con LT y con LTM.

### 4.3 H1: lo que aporta la ubicación

**Tabla 3.** Diferencia de AUC-ROC por dueño en la prueba (impostores cruzados): media, mínimo y máximo entre los 4 dueños, y cuántos mejoran

| Algoritmo | LT − T: media [mín., máx.] | Dueños con LT > T | LTM − LT: [mín., máx.] |
|---|---|---|---|
| Random forest | +0,209 [0,178; 0,250] | 4 de 4 | [−0,004; 0,003] |
| Regresión logística | +0,216 [0,128; 0,265] | 4 de 4 | [0,000; 0,012] |
| MLP | +0,196 [0,137; 0,243] | 4 de 4 | [−0,029; 0,003] |
| Árbol de decisión | +0,188 [0,141; 0,214] | 4 de 4 | [−0,014; 0,001] |
| Isolation forest | +0,185 [0,122; 0,304] | 4 de 4 | [−0,048; −0,023] |
| *k* vecinos | +0,096 [0,064; 0,154] | 4 de 4 | [−0,013; 0,004] |
| Autoencoder | +0,019 [0,005; 0,034] | 4 de 4 | [−0,008; 0,006] |

Con la ubicación, el AUC sube en los 4 dueños y con los 7 algoritmos: en los supervisados, de 0,19 a 0,22 de media. Sin embargo, con 4 dueños no hay pares suficientes para el intervalo de confianza por *bootstrap* previsto (§3.5). **H1 se informa como descriptiva: la dirección es la esperada, sin un intervalo que la respalde.** El movimiento (M) no agrega nada sobre LT: la diferencia LTM − LT va de −0,048 a +0,012.

### 4.4 El modelo elegido para cada dueño y sus umbrales

El modelo de cada dueño se eligió solo con su validación (§3.5), y en los 4 fue un *random forest*.

**Tabla 4.** Modelo elegido de cada dueño, en la prueba (impostores cruzados)

| Dueño | Grupo | AUC-ROC | AUC-PR | EER | Calibración | FRR en críticas | FAR en críticas |
|---|---|---|---|---|---|---|---|
| P02 | LT | 0,935 | 0,989 | 0,148 | críticas (P92/P95) | 2,2 % | 50,3 % |
| P04 | LTM | 0,953 | 0,991 | 0,121 | críticas (P92/P95) | 3,9 % | 24,2 % |
| P16 | LT | 0,774 | 0,984 | 0,340 | todas (P95/P99) | 16,2 % | 66,5 % |
| P21 | LTM | 0,936 | 0,986 | 0,139 | críticas (P92/P95) | 4,3 % | 23,8 % |

En promedio: AUC-ROC 0,900 ± 0,084, AUC-PR 0,988 ± 0,003 y EER 0,187 ± 0,103. La meta del plan era un AUC-ROC de al menos 0,75 con impostores cruzados.

**Umbrales (M2).** En las aperturas críticas, el FRR de prueba quedó por debajo del 8 % de diseño en 3 dueños. La excepción es P16, con 16,2 % contra el 5 % esperado:
- tuvo 46 aperturas críticas en validación, menos de las 50 que pide la calibración por críticas, así que se calibró con todas sus aperturas;
- es el dueño con menos entrenamiento: 7 días y 731 aperturas.

Se informa como está; no se recalculó con la prueba. El FAR en las críticas va del 24 al 67 %: el modelo le pide PIN a unos tres de cada cuatro impostores en P04 y P21, a la mitad en P02 y a un tercio en P16.

**Categoría anterior (M6).** Con las categorías que cada dueño usó en su entrenamiento, a lo sumo el 0,6 % de las aperturas de impostores llega con una categoría anterior ajena al dueño. Es menos de lo que permitía medir alguna inflación en las simulaciones (5 %).

**Configuración del bosque (M8).** Para que el modelo quepa en el límite de 5 MiB del celular, el bosque usa 100 árboles con profundidad máxima 12. Se comparó con tres alternativas sobre los mismos dueños y particiones:
- 200 árboles sin tope de profundidad, la configuración anterior;
- 200 árboles con profundidad 12;
- 100 árboles con profundidad 16.

El AUC medio en la prueba cambia como mucho 0,002 (de 0,898 a 0,900). La configuración anterior pesa hasta 7,6 MiB y supera el límite en 3 de 4 dueños; la actual pesa de 0,8 a 2,0 MiB. Se mantiene la actual.

### 4.5 Aperturas con y sin ubicación (M15)

Entre el 12 y el 24 % de las aperturas de prueba de cada dueño no tuvieron ubicación en los 15 min previos. Promedios entre los 4 dueños, con su modelo elegido:

| Aperturas | AUC-ROC | FAR | FRR |
|---|---|---|---|
| Con ubicación | 0,945 ± 0,050 | 0,230 | 0,077 |
| Sin ubicación | 0,679 ± 0,097 | 0,576 | 0,213 |

Sin ubicación, el modelo pierde casi toda la ventaja de LT y queda cerca del grupo T (Tabla 2). En las críticas sin ubicación, cada dueño tiene entre 4 y 34 aperturas, demasiado pocas para comparar.

### 4.6 Qué aprende el modelo

La importancia por permutación (caída del AUC de validación al desordenar) y SHAP coinciden en lo principal:
- **Ubicación (L).** Desordenar el bloque baja el AUC entre 0,28 y 0,41. La variable más importante en los 4 dueños es la distancia al historial de ubicaciones.
- **Tiempo y aplicación (T).** Baja entre 0,03 y 0,06.
- **Movimiento (M).** Baja como mucho 0,02.

Las cinco variables de L, desordenadas de a una, suman bastante menos que el bloque entero, porque se cubren entre sí: la distancia al lugar habitual y la distancia al historial tienen una correlación de Spearman de 0,98. En total, 9 pares de variables llegan a |ρ| ≥ 0,7, y 5 de ellos solo por cómo se definen; por ejemplo, sin ubicación las distancias toman un valor fijo.

### 4.7 Comparación con una regla de solo ubicación

Se probó la regla más simple posible, «fuera de un lugar habitual, pedir PIN», sobre la misma prueba y los mismos dueños. Esta regla deja pasar pocos impostores (FAR 3,7 %), pero a cambio le pide PIN al dueño en el 45,5 % de sus aperturas; con el modelo, FRR 9,2 % y FAR 39,6 %. Para comparar con el mismo costo para el dueño:
- con el FRR del modelo, la regla deja pasar al 66,0 % de los impostores;
- con el FRR de la regla, el modelo deja pasar al 0,9 %.

El AUC medio es 0,900 para el modelo y 0,805 para la regla, y el modelo gana en 3 de 4 dueños. La ubicación es lo principal, pero no alcanza con saber si el celular está en un lugar habitual: aportan las distancias continuas y, en menor medida, el tiempo y la aplicación.

### 4.8 H2

Con 4 dueños válidos, toda celda por edad, estado civil o ingresos tendría menos de 5 personas, así que **H2 no se informa** (§3.1).

### 4.9 Prueba de campo del *launcher*

[PENDIENTE, 06/12 (Steven): activación, tasa de PIN, latencia y batería por persona.]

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
