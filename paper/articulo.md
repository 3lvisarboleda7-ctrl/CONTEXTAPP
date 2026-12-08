# Detección de uso ajeno del celular a partir de la correlación entre ubicación, tiempo y aplicación: un estudio de campo en Lima

**BORRADOR EDITABLE** · Elvis Arboleda, Steven Cadillo, Juan Medina · FIIS–UNI · diciembre de 2026

> **Para el equipo.** El cronograma de PLAN §13.4 fija dos cortes preliminares (25/11 y 27/11), un corte definitivo (06/12, con un ensayo el 03/12) y el borrador completo para el 06/12. Lo marcado **[PENDIENTE]** se completa con la evidencia correspondiente. Reportar H1 sea positiva o no (ADR 0003). Las cifras de los métodos están en PLAN §9 y en HALLAZGOS, y se actualizan aquí cuando esas fuentes cambian.

## Resumen

El bloqueo de pantalla de Android protege el celular hasta que se desbloquea; después, quien lo tenga puede abrir las aplicaciones bancarias. Este trabajo evalúa si un modelo que correlaciona ubicación, tiempo y tipo de aplicación distingue el uso del dueño del uso de otra persona. Una aplicación Android registró en segundo plano, durante un máximo de 30 días por persona, las aperturas de aplicaciones, los desbloqueos, la ubicación y el movimiento de 14 participantes en Lima; 4 cumplieron la regla de validez. Para cada dueño se entrenaron siete algoritmos, cuatro supervisados y tres de una clase, con tres grupos de variables, una división temporal fija y umbrales fijados en validación. La prueba usó aperturas de otros participantes en los mismos días (impostores cruzados). El bosque aleatorio fue el elegido para los cuatro dueños, con un AUC-ROC medio de 0,900. Al sumar la ubicación, el AUC medio del bosque pasó de 0,689 a 0,898, y el AUC subió en los cuatro dueños con los siete algoritmos; con cuatro pares no se calculó el intervalo de confianza, así que el resultado a favor de H1 es descriptivo. Con el mismo costo para el dueño, una regla de solo ubicación dejó pasar al 66,1 % de los impostores, y el modelo, al 39,6 %. El modelo corrió en el celular con ONNX Runtime, con una mediana de 13 ms por decisión en la prueba de campo. La principal limitación es que no hubo simulacros con otra persona usando el mismo teléfono.

**Palabras clave:** autenticación continua, detección de impostores, biometría de comportamiento, contexto móvil, ubicación.

## 1. Introducción

En los robos al paso y los secuestros express, el delincuente obliga a la víctima a desbloquear el celular y abrir sus aplicaciones bancarias. El bloqueo de pantalla de Android es binario: una vez desbloqueado, todo queda accesible (Mayrhofer et al., 2024). No hay una segunda capa que considere *dónde*, *cuándo* y *cómo* se está usando el teléfono.

La autenticación continua basada en comportamiento propone esa segunda capa (Podapati et al., 2025; Gali et al., 2026). Fridman et al. (2017), con 200 personas durante al menos 30 días, encontraron que la ubicación era la señal que más ayudaba a identificar al dueño. Sin embargo, la competencia MobileB2C (Stragapede et al., 2022) mostró que, en condiciones reales y sin supervisión, los mejores sistemas logran un AUC de solo 0,58 a 0,66, y que evaluar con impostores «cruzados» (otros usuarios con otros celulares) infla los resultados.

Este trabajo pregunta si un modelo que correlaciona **ubicación, tiempo y aplicación** puede distinguir el uso del dueño del uso de otra persona con tasas de error aceptables para proteger las aplicaciones críticas. Se recogieron datos de 14 participantes en Lima durante un máximo de 30 días por persona, con cierre el 02/12; 4 cumplieron la regla de validez y son los dueños de la evaluación. La evaluación usó impostores cruzados y se probó la ejecución del modelo en el propio celular. También se prepararon simulacros para dos contextos de uso ajeno. La recolección cerró sin rondas válidas de esos simulacros.

**Contribuciones**

1. Un protocolo de recolección y evaluación con división temporal por participante, umbrales fijados en validación y registro de los escenarios con datos de prueba.
2. Una comparación del aporte de la ubicación (H1) con intervalos por *bootstrap* cuando hay suficientes participantes emparejados.
3. La comparación entre modelos supervisados y de una clase, que son los realistas para un producto.
4. La demostración de una política de protección gradual (PIN u ocultar) en un *launcher* prototipo, con inferencia local en ONNX.

**Hipótesis:**

- **H1.** La ubicación mejora la detección del uso ajeno del celular: un modelo con tiempo, aplicación y ubicación (LT) distingue al dueño de otra persona con un AUC mayor que un modelo con solo tiempo y aplicación (T). **H0:** no hay diferencia de AUC entre LT y T.
- **H2** (exploratoria). El error del modelo varía según la edad, el estado civil y el nivel de ingresos. Con n ≈ 20 no se harán afirmaciones causales.

## 2. Trabajos relacionados

**Autenticación continua y adaptativa.** Las revisiones recientes describen una segunda capa de autenticación que decide a partir del comportamiento y del contexto, en lugar de una sola contraseña al desbloquear (Ayeswarya y Singh, 2024; Podapati et al., 2025; Gali et al., 2026). La idea de decidir *cuándo* pedir una credencial viene de la autenticación progresiva (Riva et al., 2012). CASA usó la ubicación como factor pasivo y evitó hasta el 68 % de las autenticaciones (Hayashi et al., 2013). ContextApp aplica esa lógica al momento en que se abre una app crítica: abrir, pedir un PIN u ocultar.

**Uso de apps y ubicación para reconocer al dueño.** Fridman et al. (2017), con 200 personas durante al menos 30 días, encontraron que la ubicación era la señal que más aportaba. Solo con la ubicación, PATH obtuvo un EER de 20,73 % en 45 usuarios (Mahbub y Chellappa, 2016). Con el uso de apps de 76 personas, Alotaibi et al. (2019) compararon algoritmos: *gradient boosting* tuvo un EER de 26,98 %, el bosque aleatorio de 28,70 % y *k* vecinos de 30,53 %. No todos los resultados van en la misma dirección: en la comparación de Khan et al. (2014), el esquema basado en ubicación fue el peor de seis, lo que motiva el escenario de una persona cercana que comparte lugares y horarios con el dueño. Kayacık et al. (2014) observaron que el perfil del usuario se estabiliza entre 1 y 14 días, en la mayoría en unos 9, lo que respalda entrenar con al menos una semana de datos, como el dueño que menos tuvo (§4.1). Lee y Lee (2017) combinaron sensores con contexto.

**Evaluación realista.** La competencia MobileB2C (Stragapede et al., 2022) mostró que, en condiciones no supervisadas, los mejores sistemas alcanzan un AUC de 0,58 a 0,66, y que comparar al dueño con otros usuarios en otros celulares mezcla la diferencia entre personas con la diferencia entre dispositivos. Eberz et al. (2017) advierten que los promedios ocultan errores sistemáticos de algunos usuarios; por eso aquí se informa cada dueño por separado. Hu, He y Lee (2021) estudian la detección de impostores con privacidad de los datos de comportamiento.

**Modelos de una clase.** En un producto solo se tienen datos del dueño, así que los modelos de una clase son los realistas. Hu et al. (2025) proponen un *autoencoder* de una clase con sensores, comparado con Isolation Forest (Liu et al., 2008) y OC-SVM; Hu, Zhang, You y Tu (2022) y Oza y Patel (2019) usan variantes del mismo enfoque. Para datos tabulares como los de este trabajo, los modelos de árboles siguen superando al aprendizaje profundo (Grinsztajn et al., 2022), y, en predicción clínica, la regresión logística resultó una línea base difícil de superar (Christodoulou et al., 2019).

**Movilidad y fraude bancario.** La detección de anomalías en la movilidad (Pereira y Sofia, 2022; Wen et al., 2024) y la calibración de los datos de GPS de celulares (Girardini et al., 2026) tratan problemas parecidos al de este trabajo, pero sin la pregunta de quién usa el teléfono. En banca móvil, los trabajos se centran en la dinámica táctil (Estrela et al., 2021) y en el fraude en las transacciones (AbouGrad y Sankuru, 2025; Mollik y Majeed, 2025; Thivaios et al., 2026).

**Lo que agrega este trabajo.** Evalúa la ubicación, el tiempo y el tipo de app con una división temporal fija, sin usar la identidad de la app, y ejecuta el modelo en el propio celular para aplicar la protección en el momento de la apertura.

## 3. Métodos

### 3.1 Participantes y ética

De las 24 personas que crearon una cuenta, 14 llegaron a enviar datos (tienen día 1) y ninguna se retiró. Con la regla de validez (§3.2), 4 son válidas y son los dueños de la evaluación; las aperturas de las otras 10 sirven como impostores (§4.1).

De las 14, 12 completaron el perfil: 8 tenían entre 18 y 24 años y 11 eran solteras; 6 declararon ingresos mensuales de S/ 1026 a 2500; 6 estudiaban y 5 estudiaban y trabajaban. Las demás categorías tienen menos de 5 personas y no se detallan, como tampoco el perfil de los 4 dueños válidos.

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

La prueba de campo duró 7 días (29/11 al 05/12) con los tres integrantes del equipo, cada uno con su propio modelo en su celular: el *launcher* empezaba observando (sombra), y la protección de cada uno se activaba al día siguiente del primer día con 5 evaluaciones o más en que la tasa de PIN no pasó del 10 %. Como los participantes son los autores, el FRR se reporta por persona y no se generaliza (§4.9).

## 4. Resultados

> **Para el equipo: cifras del corte oficial.** Todo lo de esta sección sale del corte oficial (06/12, corrida `oficial_2026-12-06`). El ensayo del 03/12 dio lo mismo salvo en la última cifra de unas pocas celdas y en las 5 aperturas de impostores por dueño que llegaron con la gracia ([registro del 06/12](../docs/HALLAZGOS.md#registro)).

### 4.1 Participantes y datos

De las 14 personas que enviaron datos desde su día 1, **4 cumplieron la regla de validez** (§3.2), y 2 de ellas también la original. De las otras 10, cinco no llegaron a 20 días con datos y cinco sí, pero con una cobertura menor al 70 % (una, con 69,5 %). Las 10 siguen en los datos como impostores: los de cada dueño son las aperturas de otros 10 participantes en los mismos días.

**No hubo simulacros.** La ventana del 24/11 al 02/12 cerró sin rondas A ni B; solo quedó un simulacro técnico de 73 s, que se excluyó. Por eso todos los resultados son con impostores cruzados, y los escenarios A y B pasan a las limitaciones (§6).

**Tabla 1.** Dueños válidos y tamaño de cada periodo (aperturas del dueño; entre paréntesis, días con datos)

| Dueño | Días con datos | Cobertura | Entrenamiento | Validación | Prueba | Aperturas de impostores en prueba |
|---|---|---|---|---|---|---|
| P02 | 30 | 80,2 % | 4438 (14) | 2400 (7) | 2722 (9) | 19 580 |
| P04 | 30 | 82,6 % | 5084 (14) | 2370 (7) | 3027 (9) | 19 209 |
| P16 | 23 | 70,7 % | 731 (7) | 899 (7) | 992 (9) | 21 437 |
| P21 | 27 | 83,7 % | 3089 (11) | 2295 (7) | 3351 (9) | 18 947 |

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
| Supervisado | Árbol de decisión | 0,638 ± 0,081 | 0,825 ± 0,096 | 0,820 ± 0,096 | 0,242 | 0,844 | 0,016 |
| Una clase | Isolation forest | 0,591 ± 0,022 | 0,777 ± 0,080 | 0,742 ± 0,086 | 0,293 | 0,927 | 0,010 |
| Una clase | *k* vecinos | 0,636 ± 0,025 | 0,731 ± 0,064 | 0,725 ± 0,063 | 0,327 | 0,867 | 0,019 |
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
| P16 | LT | 0,774 | 0,984 | 0,340 | todas (P95/P99) | 16,2 % | 66,4 % |
| P21 | LTM | 0,936 | 0,986 | 0,139 | críticas (P92/P95) | 4,3 % | 23,9 % |

En promedio: AUC-ROC 0,900 ± 0,084, AUC-PR 0,988 ± 0,003 y EER 0,187 ± 0,103. La meta del plan era un AUC-ROC de al menos 0,75 con impostores cruzados.

**Umbrales (M2).** En las aperturas críticas, el FRR de prueba quedó por debajo del 8 % de diseño en 3 dueños. La excepción es P16, con 16,2 % contra el 5 % esperado:
- tuvo 46 aperturas críticas en validación, menos de las 50 que pide la calibración por críticas, así que se calibró con todas sus aperturas;
- es el dueño con menos entrenamiento: 7 días y 731 aperturas.

Se informa como está; no se recalculó con la prueba. El FAR en las críticas va del 24 al 66 %: el modelo le pide PIN a unos tres de cada cuatro impostores en P04 y P21, a la mitad en P02 y a un tercio en P16.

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
- con el FRR del modelo, la regla deja pasar al 66,1 % de los impostores;
- con el FRR de la regla, el modelo deja pasar al 0,9 %.

El AUC medio es 0,900 para el modelo y 0,805 para la regla, y el modelo gana en 3 de 4 dueños. La ubicación es lo principal, pero no alcanza con saber si el celular está en un lugar habitual: aportan las distancias continuas y, en menor medida, el tiempo y la aplicación.

### 4.8 H2

Con 4 dueños válidos, toda celda por edad, estado civil o ingresos tendría menos de 5 personas, así que **H2 no se informa** (§3.1).

### 4.9 Prueba de campo del *launcher*

Del 29/11 al 05/12, los tres integrantes del equipo usaron el *launcher* como pantalla de inicio, con la aplicación de desarrollo y el modelo de cada uno entrenado con sus propios datos. Hubo 241 evaluaciones de apps críticas. Se cuenta como rechazo del dueño (FRR) todo nivel medio o alto, también en sombra y en pausa. Cuando el modelo no se puede ejecutar, el *launcher* pide el PIN sin registrar una evaluación, así que esos casos no aparecen aquí. [Resumen de la prueba de campo](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/issues/241)

**Tabla 5.** Prueba de campo del *launcher* por integrante (29/11 al 05/12)

| Integrante | Evaluaciones | PIN u ocultar al dueño (FRR) | IC 95 % | Protección activa |
|---|---|---|---|---|
| 1 | 38 | 13,2 % (5) | 5,8–27,3 % | Desde el 29/11 |
| 2 | 193 | 17,6 % (34) | 12,9–23,6 % | No: sus días tuvieron 27 %, 18 % y 15 % de PIN |
| 3 | 10 | 0 % (0) | 0–27,8 % | Desde el 04/12 |
| **Total** | **241** | **16,2 % (39)** | **12,1–21,4 %** | **2 de 3** |

Los intervalos suponen aperturas independientes, así que son el mínimo de la incertidumbre.

- **Respuesta del dueño.** Con la protección activa se pidieron 5 PIN: en 3 el dueño respondió «Fui yo», 2 quedaron sin responder y ninguno fue «No fui yo».
- **Latencia.** La decisión tardó 13 ms de mediana en el celular (P95 de 58 ms, máximo de 89 ms), por debajo de los 100 ms del requisito y sin conexión a internet.
- **Batería.** En el celular del integrante 2, en una ventana de 8 horas, la aplicación consumió unos 1,2 mAh por hora en CPU y *wakelocks*, alrededor del 0,6 % de la batería al día.
- **Cambio de hábitos.** Con los días hasta el 04/12, el juicio diario no detectó a nadie. Con el 05/12 detectó al integrante 2, con 26,9 %, 18,0 % y 15,1 % de PIN en sus 3 días con datos. No había cambiado de hábitos: es la falsa alarma esperable cuando el modelo pide el PIN al dueño en más del 10 % de sus aperturas. Nadie llegó a los 100 puntajes que pide la recalibración.
- **Estabilidad.** El 05/12, el *launcher* del integrante 1 dejó de abrir apps tras unas 33 horas encendido, y Android lo cerró por falta de memoria: cada sincronización reserva memoria que no se devuelve del todo. La captura no perdió datos.

El FRR quedó por encima del 8 % previsto en el diseño (§3.5), sobre todo por el integrante 2. En su celular, las 2 de 13 aperturas medidas por cable que no tenían un punto de ubicación reciente fueron justo las 2 de riesgo alto: sin ubicación, el modelo pierde una de sus señales principales y se vuelve más estricto con el dueño. Con tres personas, que además son los autores, estas cifras muestran que el modelo puede decidir en el celular en milisegundos, pero no estiman el FRR de otros usuarios.

## 5. Discusión

En el corte oficial del 6 de diciembre, incorporar la ubicación ayudó a distinguir el uso del dueño del uso de otros participantes. En el bosque aleatorio, elegido para los cuatro participantes válidos, el AUC-ROC medio pasó de 0,689 con T a 0,898 con LT. Es un resultado descriptivo a favor de H1 en la prueba con impostores cruzados: con cuatro pares, por debajo de los cinco que el protocolo requiere, no se calculó el intervalo de confianza. El ensayo del 3 de diciembre había dado las mismas cifras. [Registro del corte oficial](../docs/HALLAZGOS.md#registro) · [Procedimiento de H1](../docs/HIPOTESIS_JUAN.md#h1-comparación-pareada-de-variables)

La comparación con una regla de solo ubicación muestra el costo de pedir PIN cada vez que el contexto parece inusual. En el corte oficial, esa regla habría pedido PIN en el 45,5 % de las aperturas del dueño. Al comparar ambos métodos con la misma tasa de error para el dueño (FRR de 9,2 %), la regla aceptó el 66,1 % de los usos ajenos y el modelo el 39,6 %. Esta comparación, hecha con impostores cruzados, permite examinar la detección de uso ajeno con el mismo nivel de fricción para el dueño. [Comparación con la regla de ubicación](../docs/HALLAZGOS.md#registro)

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

1. **La ubicación es la señal que más separa al dueño de otras personas.** Con impostores cruzados, el AUC medio del bosque sube de 0,689 a 0,898 al sumarla, y desordenar ese bloque baja el AUC de validación entre 0,28 y 0,41. Con cuatro dueños, el resultado a favor de H1 es descriptivo: no tiene intervalo de confianza.
2. **La ubicación sola no basta.** Una regla de lugar habitual le pide PIN al dueño en el 45,5 % de sus aperturas, y con el mismo costo para el dueño deja pasar al 66,1 % de los impostores, frente al 39,6 % del modelo. Aportan las distancias continuas y, en menor medida, el tiempo y el tipo de app; el movimiento no agrega nada.
3. **Los supervisados superan a los de una clase**, que con sus umbrales dejan pasar a casi todos los impostores. Como en un producto solo hay datos del dueño, es lo que más falta resolver.
4. **El modelo puede decidir en el celular**, sin conexión y en milisegundos: 13 ms de mediana en la prueba de campo.
5. **La evidencia es acotada:** 4 dueños válidos de una sola facultad, sin simulacros en el mismo teléfono y con aperturas sin ubicación reciente. En la prueba de campo, con los tres autores, al dueño se le pidió el PIN en el 16,2 % de las aperturas, más que el 8 % de diseño.

El siguiente paso es repetir los simulacros con el mismo teléfono, reunir los dueños necesarios para el intervalo de H1 y probar si un modelo de una clase alcanza al supervisado.

## Declaraciones

- **Ética:** consentimiento informado por escrito y por tipo de dato; datos seudonimizados; reducción de coordenadas al terminar.
- **Disponibilidad de datos:** los datos personales no se publican, y tampoco datos sintéticos. Solo se publican los agregados de este artículo, anonimizados: sin coordenadas, sin códigos de participante y sin detallar grupos de menos de 5 personas.
- **Código:** el repositorio no se hace público.

## Referencias

En formato APA 7 mientras no se elija la revista o el congreso. Los datos de cada una se comprobaron en [docs/BIBLIOGRAFIA.md](../docs/BIBLIOGRAFIA.md).

AbouGrad, H., y Sankuru, L. (2025). Online banking fraud detection model: Decentralized machine learning framework to enhance effectiveness and compliance with data privacy regulations. *Mathematics, 13*(13), 2110. https://doi.org/10.3390/math13132110

Alotaibi, S., Alruban, A., Furnell, S., y Clarke, N. (2019). A novel behaviour profiling approach to continuous authentication for mobile applications. En *Proceedings of the 5th International Conference on Information Systems Security and Privacy (ICISSP 2019)* (pp. 246–251). https://doi.org/10.5220/0007313302460251

Ayeswarya, S., y Singh, K. J. (2024). A comprehensive review on secure biometric-based continuous authentication and user profiling. *IEEE Access, 12*, 82996–83021. https://doi.org/10.1109/ACCESS.2024.3411783

Chen, T., y Guestrin, C. (2016). XGBoost: A scalable tree boosting system. En *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 785–794). https://doi.org/10.1145/2939672.2939785

Christodoulou, E., Ma, J., Collins, G. S., Steyerberg, E. W., Verbakel, J. Y., y Van Calster, B. (2019). A systematic review shows no performance benefit of machine learning over logistic regression for clinical prediction models. *Journal of Clinical Epidemiology, 110*, 12–22. https://doi.org/10.1016/j.jclinepi.2019.02.004

Eberz, S., Rasmussen, K. B., Lenders, V., y Martinovic, I. (2017). Evaluating behavioral biometrics for continuous authentication: Challenges and metrics. En *Proceedings of the 2017 ACM Asia Conference on Computer and Communications Security* (pp. 386–399). https://doi.org/10.1145/3052973.3053032

Estrela, P. M. A. B., Albuquerque, R. de O., Amaral, D. M., Giozza, W. F., y de Sousa Júnior, R. T. (2021). A framework for continuous authentication based on touch dynamics biometrics for mobile banking applications. *Sensors, 21*(12), 4212. https://doi.org/10.3390/s21124212

Fridman, L., Weber, S., Greenstadt, R., y Kam, M. (2017). Active authentication on mobile devices via stylometry, application usage, web browsing, and GPS location. *IEEE Systems Journal, 11*(2), 513–521. https://doi.org/10.1109/JSYST.2015.2472579

Gali, M., Kassenkhan, A., Chinibayev, Y., Abshukirova, A., y Serbin, V. (2026). Behavioral biometric continuous authentication for mobile devices with an intelligent personal agent: A systematic review. *Technologies, 14*(7), 451. https://doi.org/10.3390/technologies14070451

Girardini, N. A., Kan, U., López, E., Lepri, B., Lucchini, L., y Centellegher, S. (2026). *Behavioral calibration of mobile-phone GPS data for population-representative analyses* [Preprint]. arXiv. https://arxiv.org/abs/2609.01042

Grinsztajn, L., Oyallon, E., y Varoquaux, G. (2022). Why do tree-based models still outperform deep learning on typical tabular data? En *Advances in Neural Information Processing Systems 35: Datasets and Benchmarks Track*. https://arxiv.org/abs/2207.08815

Hayashi, E., Das, S., Amini, S., Hong, J., y Oakley, I. (2013). CASA: Context-aware scalable authentication. En *Proceedings of the Ninth Symposium on Usable Privacy and Security (SOUPS 2013)*, artículo 3. https://doi.org/10.1145/2501604.2501607

Hu, G., He, Z., y Lee, R. B. (2021). *Smartphone impostor detection with behavioral data privacy and minimalist hardware support* [Preprint]. arXiv. https://arxiv.org/abs/2103.06453

Hu, M., Wang, D., Li, C., Xu, Y., y Tu, B. (2025). Behavioral biometrics-based continuous authentication using a lightweight latent representation masked one-class autoencoder. *IEEE Transactions on Dependable and Secure Computing, 22*(3), 1908–1923. https://doi.org/10.1109/TDSC.2024.3472631

Hu, M., Zhang, K., You, R., y Tu, B. (2022). *Relative attention-based one-class adversarial autoencoder for continuous authentication of smartphone users* [Preprint]. arXiv. https://arxiv.org/abs/2210.16819

Kayacık, H. G., Just, M., Baillie, L., Aspinall, D., y Micallef, N. (2014). *Data driven authentication: On the effectiveness of user behaviour modelling with mobile device sensors* [Preprint, Mobile Security Technologies (MoST) 2014]. arXiv. https://arxiv.org/abs/1410.7743

Khan, H., Atwater, A., y Hengartner, U. (2014). A comparative evaluation of implicit authentication schemes. En *Research in Attacks, Intrusions and Defenses (RAID 2014)*, LNCS 8688 (pp. 255–275). Springer. https://doi.org/10.1007/978-3-319-11379-1_13

Lee, W.-H., y Lee, R. B. (2017). *Implicit smartphone user authentication with sensors and contextual machine learning* [Preprint]. arXiv. https://arxiv.org/abs/1708.09754

Liu, F. T., Ting, K. M., y Zhou, Z.-H. (2008). Isolation forest. En *2008 Eighth IEEE International Conference on Data Mining* (pp. 413–422). https://doi.org/10.1109/ICDM.2008.17

Mahbub, U., y Chellappa, R. (2016). *PATH: Person authentication using trace histories* [Preprint, IEEE UEMCON 2016]. arXiv. https://arxiv.org/abs/1610.07935

Mayrhofer, R., Vander Stoep, J., Brubaker, C., Hackborn, D., Bonné, B., Tuncay, G. S., Piqueras Jover, R., y Specter, M. A. (2024). *The Android platform security model (2023)* [Preprint, v3]. arXiv. https://arxiv.org/abs/1904.05572v3

Mollik, E., y Majeed, F. (2025). AI-driven cybersecurity in mobile financial services: Enhancing fraud detection and privacy in emerging markets. *Journal of Cybersecurity and Privacy, 5*(3), 77. https://doi.org/10.3390/jcp5030077

Oza, P., y Patel, V. M. (2019). *Active authentication using an autoencoder regularized CNN-based one-class classifier* [Preprint]. arXiv. https://arxiv.org/abs/1903.01031

Pereira, F. M., y Sofia, R. C. (2022). An analysis of ML-based outlier detection from mobile phone trajectories. *Future Internet, 15*(1), 4. https://doi.org/10.3390/fi15010004

Podapati, V. H., Nigam, D., y Das, S. (2025). *SoK: A systematic review of context- and behavior-aware adaptive authentication in mobile environments* [Preprint]. arXiv. https://arxiv.org/abs/2507.21101

Riva, O., Qin, C., Strauss, K., y Lymberopoulos, D. (2012). Progressive authentication: Deciding when to authenticate on mobile phones. En *21st USENIX Security Symposium* (pp. 301–316). USENIX Association. https://www.usenix.org/conference/usenixsecurity12/technical-sessions/presentation/riva

Stragapede, G., Vera-Rodriguez, R., Tolosana, R., Morales, A., Fierrez, J., Ortega-Garcia, J., Rasnayaka, S., Seneviratne, S., Dissanayake, V., Liebers, J., Islam, A., Belhaouari, S. B., Ahmad, S., y Jabin, S. (2022). *IJCB 2022 Mobile Behavioral Biometrics Competition (MobileB2C)* [Preprint]. arXiv. https://arxiv.org/abs/2210.03072

Thivaios, S., Kostopoulos, G., Stefani, A., y Kotsiantis, S. (2026). A survey of machine learning and deep learning for financial fraud detection: Architectures, data modalities, and real-world deployment challenges. *Algorithms, 19*(5), 354. https://doi.org/10.3390/a19050354

Wen, H., Cao, S., Rasheed, Z., Shafique, K. H., y Akoglu, L. (2024). *Uncertainty-aware human mobility modeling and anomaly detection* [Preprint]. arXiv. https://arxiv.org/abs/2410.01281
