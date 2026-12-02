# Detección de uso ajeno del celular a partir de la correlación entre ubicación, tiempo y aplicación: un estudio de campo en Lima

**BORRADOR EDITABLE** · Elvis Arboleda, Steven Cadillo, Juan Medina · FIIS–UNI · noviembre de 2026

> **Para el equipo.** El cronograma de PLAN §13.4 fija dos cortes preliminares (25/11 y 27/11), un corte definitivo (06/12, con un ensayo el 03/12) y el borrador completo para el 06/12. Lo marcado **[PENDIENTE]** se completa con la evidencia correspondiente. Reportar H1 sea positiva o no (ADR 0003). Las cifras de los métodos están en PLAN §9 y en HALLAZGOS, y se actualizan aquí cuando esas fuentes cambian.

## Resumen

[PENDIENTE: 200–250 palabras, al final. Problema, método (n participantes, 30 días, 7 algoritmos, tres conjuntos de prueba), resultado principal con su intervalo, y la limitación más importante.]

**Palabras clave:** autenticación continua, detección de impostores, biometría de comportamiento, contexto móvil, ubicación.

## 1. Introducción

En los robos al paso y los secuestros express, el delincuente obliga a la víctima a desbloquear el celular y abrir sus aplicaciones bancarias. El bloqueo de pantalla de Android es binario: una vez desbloqueado, todo queda accesible (Mayrhofer et al., 2021). No hay una segunda capa que considere *dónde*, *cuándo* y *cómo* se está usando el teléfono.

La autenticación continua basada en comportamiento propone esa segunda capa (Podapati et al., 2025; Gali et al., 2026). Fridman et al. (2017), con 200 personas durante al menos 30 días, encontraron que la ubicación era la señal que más ayudaba a identificar al dueño. Sin embargo, la competencia MobileB2C (Stragapede et al., 2022) mostró que, en condiciones reales y sin supervisión, los mejores sistemas logran un AUC de solo 0,58 a 0,66, y que evaluar con impostores «cruzados» (otros usuarios con otros celulares) infla los resultados.

Este trabajo pregunta si un modelo que correlaciona **ubicación, tiempo y aplicación** puede distinguir el uso del dueño del uso de otra persona con tasas de error aceptables para proteger las aplicaciones críticas, y lo evalúa:

- con datos de campo de [PENDIENTE: n] participantes en Lima, durante un máximo de 30 días por persona, con cierre el 02/12;
- con simulacros de uso ajeno controlados, además de impostores cruzados;
- con el modelo ejecutándose en el propio celular.

**Contribuciones:**

1. Un protocolo de recolección y evaluación honesto con la literatura: división temporal por participante, umbrales fijados en validación y tres conjuntos de prueba reportados por separado.
2. Una ablación de la ubicación (H1) con intervalos de confianza por *bootstrap*.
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
- **Tres conjuntos de prueba, reportados por separado:**
  - *impostores cruzados*: otros participantes en los mismos días, sin las categorías que el dueño nunca usa;
  - *simulacros A*: otra persona, en un lugar u horario inusual;
  - *simulacros B*: otra persona, en la ruta y el horario habituales.
- **Simulacros:** en los días 24 a 30 de cada participante, con el dueño presente, de día y sin iniciar sesión en ninguna app.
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

[PENDIENTE. Puntos a cubrir:]

- La brecha entre impostores cruzados y simulacros.
- La brecha entre los modelos supervisados y los de una clase (Hu, He y Lee, 2021).
- Lo que aporta la ubicación, sea positivo o no.
- El escenario B, donde se espera una detección baja.

## 6. Limitaciones

Conocidas desde la recolección, a confirmar con los datos finales:

- **Exclusiones declaradas.** Se quitaron 6 aperturas de un participante del equipo, hechas solo para probar la app (25/11: una suelta y un tramo de 6 minutos), y un simulacro de 73 segundos abierto para comprobar un fallo, sin otra persona. Ningún otro uso se excluyó por parecer raro.

- **Captura espaciada por Android.** La captura periódica de cada 15 min se ejecutó, en la práctica, de 4 a 76 veces al día por participante (M15). Entre el 10 % y el 92 % de las aperturas críticas no tuvieron una ubicación de los 15 min previos, lo que reduce la potencia de H1. Corregirlo habría exigido un servicio en primer plano y un permiso nuevo, y los permisos se congelaron antes de reclutar.
- **Muestra:** n ≈ 20 de una sola facultad y una sola ciudad, sin aleatorizar. H2 es solo descriptiva.
- **Escenario B:** se declara de antemano como de detección baja (PLAN §3.1).
- **Impostores cruzados:** inflan el resultado, porque son otro celular además de otra persona.
- **Simulacros:** son pocos (2 del escenario A y 2 del B por participante), cortos y con el dueño presente.
- **Prueba de campo:** pocos voluntarios y 5 días, en un proyecto de pruebas separado del estudio.

## 7. Conclusiones

[PENDIENTE.]

## Declaraciones

- **Ética:** consentimiento informado por escrito y por tipo de dato; datos seudonimizados; reducción de coordenadas al terminar.
- **Disponibilidad de datos:** los datos personales no se publican. [PENDIENTE: si se publica algo agregado o sintético.]
- **Código:** [PENDIENTE: decidir si el repositorio se hace público al terminar.]

## Referencias

Las referencias verificadas están en [PLAN §20](../docs/PLAN.md#20-bibliografía-verificada) y en [docs/BIBLIOGRAFIA.md](../docs/BIBLIOGRAFIA.md). [PENDIENTE: darles el formato de la revista o congreso elegidos.]
