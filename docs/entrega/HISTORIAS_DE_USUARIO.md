# Historias de usuario, desglose y sprints

**Para:** la presentación final del 08/12. **Expone:** Steven.
**Fuentes:** el plan (`docs/PLAN.md`: §11, §13.2, §13.4 y §14.1), el historial del repositorio y su `CLAUDE.md`. Marco: Sesión 6 del curso («Estrategias para desglosar historias de usuario») y *Historias de Usuario* de Scrum Manager (v3.01, 2022).

> **Cómo se hizo este backlog.** Durante el proyecto, el equipo planificó con el **cronograma semanal del plan** y con un **camino crítico**, sin estimar story points en el momento. Este documento reconstruye el trabajo como un backlog ágil. Los story points, el valor de negocio y el riesgo son **estimaciones retrospectivas**, con un método explícito. Los desgloses, en cambio, **sí ocurrieron así**: muchas historias se fueron partiendo durante el proyecto, y aquí se nombra la estrategia que correspondía a cada corte.

---

## 1. Roles

| Rol | Quién es | Qué necesita |
|---|---|---|
| **Participante** | Una persona del estudio con la app de recolección | Instalar fácil, confiar en la protección de sus datos, no gastar batería |
| **Dueño del celular** | Quien usa el launcher (equipo y voluntarios) | Proteger sus apps críticas sin que el sistema le estorbe |
| **Equipo investigador** | Elvis, Steven y Juan | Datos de calidad, saber quién dejó de enviar, entrenar y evaluar modelos |
| **Profesor** | Evaluador del curso | Ver el modelo funcionando, la evidencia y el rigor |

---

## 2. Épicas

Una épica es una historia demasiado grande para un sprint, que se descompone en historias más pequeñas.

| Épica | Enunciado | Historias |
|---|---|---|
| **E1. Recolectar** | Como **equipo investigador**, quiero que 15 a 20+ personas recolecten sus datos durante un mes con su consentimiento, para entrenar y evaluar el modelo | HU-01 a HU-05, HU-07 a HU-13, TH-03 |
| **E2. Procesar y vigilar** | Como **equipo investigador**, quiero que los datos lleguen, se guarden y se vigilen sin perder nada, para que la recolección no falle sin que nos demos cuenta | HU-06, TH-01, TH-02 |
| **E3. Modelo** | Como **equipo investigador**, quiero un modelo por persona evaluado con rigor, para responder si lugar, tiempo y app distinguen al dueño | HU-14, HU-16, HU-25, HU-26, SP-01 |
| **E4. Protección (launcher)** | Como **dueño del celular**, quiero que mi celular me proteja cuando lo usa otra persona, para que nadie entre a mi banco con el celular desbloqueado | HU-15, HU-17 a HU-24, HU-27 |
| — | Infraestructura del equipo | TH-04 |

---

## 3. Cómo se desglosaron las historias (las 10 estrategias del curso)

Las épicas se dividieron **en vertical**: cada historia resultante entrega algo que funciona de punta a punta (de la captura al servidor, o del toque a la decisión), no una capa técnica suelta.

| Estrategia | Dónde se aplicó | Historias que salieron |
|---|---|---|
| **0. Spike** | Antes de construir el launcher, había que saber si un modelo de scikit-learn podía correr en Android y dar lo mismo que en Python. Se hizo un piloto con ONNX en el emulador (#8, #64) | **SP-01** → después HU-17 y HU-18 |
| **1. Pasos del flujo de trabajo** | La decisión del launcher es un flujo: capturar → calcular las variables → correr el modelo → decidir → registrar → que el dueño responda. Se construyó paso por paso (los «Pasos» 1, 2 y 3 del launcher) | HU-17 (modelo en el celular) → HU-18 (variables y decisión al tocar) → HU-20 (registrar) → HU-19 (responder «Fui yo») |
| **2. Reglas de negocio** | Primero la protección básica; después, las reglas de una en una | HU-15 (PIN y ocultar) → HU-21 (sombra del día 1 y límite del 10 %) → HU-22 (pausa hasta medianoche) → HU-27 (umbrales calibrados) |
| **3. Flujo de éxito y de fallo** | La captura: el caso feliz es que capture y envíe; los infelices, que Android la detenga o que no haya red. En el launcher, el caso infeliz es que el modelo se equivoque con el dueño | HU-03 (captura) / HU-07 (batería y pasos por marca) / HU-05 (sin internet). HU-15 (PIN) / HU-19 («Fui yo») |
| **4. Plataformas o complejidad de entrada** | Solo Android (iOS no permite leer el uso de otras apps). Y el launcher «por complejidad»: primero una lista simple, después la interfaz completa | HU-15 (lista con PIN) → HU-24 (fondo, favoritos, reloj y cajón). iOS en «No esta vez» |
| **5. Tipos de datos** | El consentimiento se partió por tipo de dato: uso de apps, ubicación, movimiento, perfil y simulacros. Cada uno se puede aceptar o revocar por separado | HU-02 |
| **6. Operaciones** | «Controlar mis datos» se partió en operaciones: pausar, revocar, retirarse y ver la copia | HU-08 / HU-12 |
| **7. Escenarios de prueba** | La evaluación se partió por los conjuntos que la prueban: impostores cruzados, simulacros A y simulacros B. Y la seguridad del launcher, por el escenario «un tercero mira el cajón» | HU-25 (H1, por conjunto) / HU-23 (no delatar las críticas) |
| **8. Roles** | Lo mismo sirve distinto a cada rol: el participante recolecta, el dueño se protege, el equipo vigila y el profesor evalúa | HU-06 (equipo), HU-26 (profesor) |
| **9. Optimizar ahora o más tarde** | Primero «que funcione»: 3 algoritmos para probar el pipeline completo en un piloto interno (3 días de entrenamiento, 2 de validación y 2 de prueba). Después «que sea completo»: los 7, con todas las métricas | HU-14 → HU-16 |
| **10. Navegadores** | **No aplica**: no hay una aplicación web | — |

---

## 4. Estimación: Planning Poker con Fibonacci

- **Método:** *Planning Poker*. Cada integrante elige en secreto una carta y se muestran a la vez. Si hay diferencias grandes, quien votó más alto y quien votó más bajo explican su razón, y se vuelve a votar. Valores muy dispares significan que alguien sabe algo que los demás no.
- **Escala:** Fibonacci, **1, 2, 3, 5, 8, 13**. Los saltos crecen porque la incertidumbre crece con el tamaño.
- **Qué mide un punto:** complejidad, incertidumbre y esfuerzo **comparados con otra historia**, no horas.
- **Historia de referencia (3 puntos):** HU-10, «marcar mis propias apps críticas»: una pantalla con una lista, guardar la selección y usarla al convertir los eventos.
- **Regla de tamaño:** una historia de 13 no cabe en un sprint y se divide. Ninguna quedó en 13.

**Valor de negocio** (también Fibonacci, también retrospectivo): cuánto aporta la historia al objetivo del estudio. Es independiente de la prioridad. Por ejemplo, el bus de eventos (TH-01) no aporta valor por sí solo, pero sin él nada llega a la PC.

---

## 5. Priorización: MoSCoW y luego dependencias

| Categoría | Significa | En ContextApp |
|---|---|---|
| **M**ust | Sin esto el estudio no existe | Recolectar con consentimiento, procesar sin pérdidas, el modelo, correrlo en el celular, PIN y ocultamiento |
| **S**hould | Importante, con alternativa temporal | Simulacros, «Fui yo», sombra, corte a los 30 días, actualizaciones |
| **C**ould | Mejora la experiencia | Pausa con dos botones, aspecto del launcher, no delatar las críticas |
| **W**on't | Fuera a propósito, por ahora | iOS; Google Play; bloquear apps de otros o poner 2FA dentro del banco (Android no lo permite); XGBoost (trabajo futuro) |

Dentro de cada categoría se ordenó por **dependencias** y por **el tiempo que no se puede comprimir**:
- **La recolección va primero porque toma 30 días por persona.** Lo que el participante necesita para empezar (instalar, consentir, capturar, enviar) entró en el primer sprint, aunque el núcleo es el modelo: sin datos no hay modelo.
- **El camino crítico del plan** (§14.1): migraciones → APK v0 → rama `recoleccion` → QR. Lo demás, en paralelo.
- **Hay «Must» al final**, como la hipótesis H1 (HU-25), porque dependen de datos congelados, y eso no se puede adelantar.
- **Ajuste del 08/11:** se adelantó todo lo que no dependía de los datos reales.

---

## 6. Product backlog

Persona asignada según el dueño de cada parte en el plan y quién hizo el trabajo en el repositorio. **E** = Elvis, **S** = Steven, **J** = Juan.

### 6.1 Historias de usuario

| ID | Historia | Épica | Pts | Valor | MoSCoW | Riesgo | Depende de | Módulo | Asignada | Sprint |
|---|---|---|---|---|---|---|---|---|---|---|
| HU-01 | Como **participante**, quiero instalar la app y ver en una pantalla de Estado si todo funciona, para participar sin ayuda técnica | E1 | 3 | 8 | Must | Bajo | TH-03 | mobile | S | S0 |
| HU-02 | Como **participante**, quiero aceptar por separado cada tipo de dato, para decidir qué comparto | E1 | 5 | 13 | Must | Medio | — | mobile, supabase | S, E | S0 |
| HU-03 | Como **equipo investigador**, quiero capturar en segundo plano el uso de apps, las sesiones, la ubicación y el movimiento, para tener los datos del modelo | E1 | 8 | 21 | Must | Alto | HU-02 | mobile | S | S0 |
| HU-04 | Como **participante**, quiero que no se envíe el nombre de las apps fuera del catálogo público, para proteger mi privacidad | E1 | 2 | 8 | Must | Bajo | HU-03 | mobile | S | S0 |
| HU-05 | Como **participante**, quiero que mis datos esperen en el celular si no hay internet, para no tener que estar pendiente de la conexión | E1 | 3 | 8 | Must | Medio | HU-03 | mobile | S | S1 |
| HU-06 | Como **equipo investigador**, quiero ver la cobertura de cada participante y una alerta cuando deja de enviar, para contactarlo a tiempo | E2 | 5 | 8 | Must | Medio | TH-01 | backend, infra | E | S1 |
| HU-07 | Como **participante**, quiero pasos por marca para que Android no detenga la app, con poco consumo de batería, para no tener problemas con mi celular | E1 | 3 | 5 | Should | Medio | HU-03 | mobile, docs | S | S1 |
| HU-08 | Como **participante**, quiero pausar la captura, revocar un tipo de dato o retirarme desde la app, para controlar mi información | E1 | 5 | 8 | Must | Medio | HU-02 | mobile, supabase | S, E | S2 |
| HU-09 | Como **participante**, quiero que la app avise de una versión nueva y se instale encima sin perder datos, para tener siempre la versión correcta | E1 | 5 | 5 | Should | Medio | TH-03 | mobile | S, E | S2 |
| HU-10 | Como **participante**, quiero marcar mis propias apps críticas, para que el estudio sepa qué considero sensible *(referencia)* | E1 | 3 | 5 | Should | Bajo | HU-04 | mobile | S | S3 |
| HU-11 | Como **participante**, quiero activar un «Modo simulacro», para que lo que use otra persona en mi presencia quede marcado | E1 | 5 | 8 | Should | Medio | HU-03 | mobile, supabase | S, E | S3 |
| HU-12 | Como **participante**, quiero ver una copia de lo que el servidor tiene de mí, para ejercer mi derecho de acceso | E1 | 3 | 5 | Should | Bajo | TH-02 | supabase, mobile | E, S | S4 |
| HU-13 | Como **equipo investigador**, quiero que la recolección se corte sola a los 30 días de cada participante, para no capturar de más | E1 | 3 | 5 | Should | Medio | HU-03 | supabase | E | S4 |
| HU-14 | Como **equipo investigador**, quiero los primeros modelos (regresión logística, árbol y kNN) en un piloto interno, para probar el pipeline de punta a punta | E3 | 5 | 8 | Must | Medio | TH-02 | ml | J | S4 |
| HU-15 | Como **dueño del celular**, quiero que se pida un PIN u oculten mis apps críticas si el uso no se parece al mío, para que nadie entre a mi banco con mi celular desbloqueado *(tarjeta completa abajo)* | E4 | 8 | 21 | Must | Alto | — | mobile | S | S4 |
| HU-16 | Como **equipo investigador**, quiero entrenar los 7 algoritmos por participante y medir FAR, FRR, EER y AUC, para elegir el mejor modelo de cada uno | E3 | 8 | 13 | Must | Alto | HU-14 | ml | J | S5 |
| HU-17 | Como **dueño del celular**, quiero que el modelo corra dentro de mi celular, para que la decisión sea inmediata y sin internet | E4 | 5 | 13 | Must | Alto | SP-01 | mobile | S | S5 |
| HU-18 | Como **dueño del celular**, quiero que al tocar una app crítica se calculen las mismas variables que en el entrenamiento, para que el modelo decida igual que como se evaluó | E4 | 8 | 13 | Must | Alto | HU-17 | mobile | S | S6 |
| HU-19 | Como **dueño del celular**, quiero responder «Fui yo» después del PIN, para que el sistema aprenda que se equivocó conmigo *(tarjeta completa abajo)* | E4 | 3 | 8 | Should | Bajo | HU-15, HU-20 | mobile | S | S6 |
| HU-20 | Como **equipo investigador**, quiero que cada decisión del launcher quede registrada y que, si el PIN pasa del 10 % 3 días seguidos, se propongan umbrales nuevos con los «Fui yo» de los últimos 30 días para revisarlos y publicarlos, para medir el error real y adaptarse | E4 | 8 | 13 | Should | Medio | HU-18 | mobile, backend | S, E | S6 |
| HU-21 | Como **dueño del celular**, quiero que el launcher solo observe hasta que un día cumpla 5 evaluaciones o más y 10 % de PIN o menos, para que no me moleste un modelo que aún no se ajustó a mí *(tarjeta completa abajo)* | E4 | 5 | 8 | Should | Medio | HU-20 | mobile | E | S7 |
| HU-22 | Como **dueño del celular**, quiero pausar la protección o avisar que presto el celular, para que no me pida PIN cuando lo presto a propósito | E4 | 5 | 3 | Could | Medio | HU-21 | mobile | E | S7 |
| HU-23 | Como **dueño del celular**, quiero que el launcher no delate cuáles son mis apps críticas, para que quien tenga el celular no sepa qué está protegido | E4 | 3 | 5 | Could | Bajo | HU-15 | mobile | E | S7 |
| HU-24 | Como **dueño del celular**, quiero que el launcher tenga mi fondo, favoritos, reloj y cajón, para usarlo como mi pantalla de inicio de siempre | E4 | 5 | 3 | Could | Bajo | HU-15 | mobile | E | S7 |
| HU-25 | Como **equipo investigador**, quiero comparar los modelos T, LT y LTM con intervalos de confianza, para saber si la ubicación mejora la detección (H1) | E3 | 5 | 21 | Must | Alto | HU-16 | ml | J, E | S8 |
| HU-26 | Como **profesor**, quiero ver el modelo comparado con una regla de solo ubicación, para saber para qué sirve un modelo | E3 | 3 | 8 | Should | Bajo | HU-16 | ml | E | S8 |
| HU-27 | Como **dueño del celular**, quiero umbrales calibrados con mis aperturas críticas, para que el PIN no aparezca de más | E4 | 5 | 8 | Should | Medio | HU-16 | ml, mobile | E | S8 |


### 6.2 Historias técnicas y spike

El curso indica que las historias técnicas se escriben **en texto técnico**, sin el formato «Como… quiero… para…», y que las definen perfiles técnicos.

| ID | Tipo | Historia técnica | Pts | MoSCoW | Asignada | Sprint |
|---|---|---|---|---|---|---|
| **SP-01** | Spike técnico | Comprobar que los modelos de scikit-learn se exportan a ONNX y corren en Android con ONNX Runtime, con el mismo puntaje que en Python (diferencia < 1e-4) y dentro de un tiempo aceptable. **Criterio:** paridad en los vectores de prueba en el emulador | 3 | Should | J | S3 |
| **TH-01** | Infraestructura de producto | Publicar los eventos del outbox de Supabase en un exchange de RabbitMQ (relay), con una cola por consumidor, reintentos y DLQ. **Criterio:** los conteos de Supabase coinciden con los de la PC, y las colas quedan en 0 | 8 | Must | E | S1 |
| **TH-02** | Infraestructura de producto | Guardar el histórico (`usos`, `sesiones`, `movimiento` y la copia cruda) en el Postgres de la PC, dejar en Supabase un outbox de 3 días con barrido cada hora y respaldar a diario. **Criterio:** Supabase bajo 500 MB con 80 personas; lo no procesado nunca se borra | 8 | Must | E | S3 |
| **TH-03** | Infraestructura del equipo | CI con *flavors* (dev y recolección), firma fija de la APK, publicación automática con aviso en la app y permisos congelados (`permisos.yml`). **Criterio:** un cambio de permiso hace fallar el CI | 2 | Must | E | S0 |
| **TH-04** | Infraestructura del equipo | Agente probador de mutaciones, con hooks que piden su veredicto antes de cada commit con código. **Criterio:** en rutas críticas, 0 fallos y al menos 90 % de mutaciones detectadas | 3 | Should | E | S5 |

**Total del backlog:** 153 puntos. Son 27 historias de usuario (13 Must, 11 Should, 3 Could) y 5 historias técnicas.

---

## 7. Tarjetas completas, con criterios de aceptación en Gherkin

### HU-15 · PIN y ocultamiento

| Campo | Valor |
|---|---|
| Descripción | Como **dueño del celular**, quiero que se pida un PIN u oculten mis apps críticas si el uso no se parece al mío, para que nadie entre a mi banco con mi celular desbloqueado |
| Estimación · Valor · Prioridad | 8 pts · 21 · Must |
| Riesgo | Alto: un error deja pasar a un impostor o bloquea al dueño |
| Depende de · Módulo · Asignada · Sprint | — · mobile · Steven · S4 |
| Requisito no funcional | Decidir en menos de 100 ms en un celular de gama media (medido en las 386 evaluaciones registradas al 06/12/2026: mediana de 13 ms, P95 de 36 ms y máximo de 89 ms) |

**Escenario 1: nivel medio.**
**Dado que** la protección está activa
**y** el puntaje del modelo está entre el umbral medio y el alto,
**cuando** se toca una app crítica,
**entonces** el launcher pide el PIN antes de abrirla
**y** no la abre si el PIN es incorrecto.

**Escenario 2: nivel alto.**
**Dado que** una app crítica sale con un puntaje sobre el umbral alto,
**cuando** se vuelve a la pantalla de inicio,
**entonces** se ocultan **todas** las apps críticas, también del buscador, hasta ingresar el PIN.

**Escenario 3: el modelo no da un número.**
**Dado que** el modelo devuelve un valor no finito (NaN),
**cuando** se toca una app crítica,
**entonces** se trata como nivel alto y nunca se deja pasar.

**Escenario 4: el modelo no se puede usar.**
**Dado que** el archivo del modelo está dañado o no carga,
**cuando** se toca una app crítica,
**entonces** se pide el PIN con el aviso «No se pudo comprobar si este uso es del dueño».

### HU-19 · «Fui yo»

| Campo | Valor |
|---|---|
| Descripción | Como **dueño del celular**, quiero responder «Fui yo» después del PIN, para que el sistema aprenda que se equivocó conmigo |
| Estimación · Valor · Prioridad | 3 pts · 8 · Should |
| Riesgo · Depende de · Asignada · Sprint | Bajo · HU-15, HU-20 · Steven · S6 |

**Escenario 1: fue el dueño.**
**Dado que** el launcher evaluó la apertura con el modelo del dueño y pidió el PIN
**y** se ingresó el PIN correcto,
**cuando** el dueño toca «Fui yo»,
**entonces** se registra un `riesgo.confirmado` con `fuiYo: true`
**y** la app se abre.

**Escenario 2: no fue el dueño.**
**Dado** lo mismo,
**cuando** toca «No fui yo»,
**entonces** se registra con `fuiYo: false`
**y** la app se abre igual, porque el PIN fue correcto.

**Escenario 3: no responde.**
**Dado** lo mismo,
**cuando** cierra la pregunta sin responder,
**entonces** no se envía ninguna respuesta
**y** la app se abre.

**Escenario 4: no hubo evaluación.**
**Dado que** no se envió ninguna evaluación (no hay modelo del dueño),
**cuando** se ingresa el PIN,
**entonces** no se pregunta «¿Fuiste tú?».

### HU-21 · Sombra hasta que un día cumpla

| Campo | Valor |
|---|---|
| Descripción | Como **dueño del celular**, quiero que el launcher solo observe hasta que un día cumpla 5 evaluaciones o más y 10 % de PIN o menos, para que no me moleste un modelo que aún no se ajustó a mí |
| Estimación · Valor · Prioridad | 5 pts · 8 · Should |
| Riesgo · Depende de · Asignada · Sprint | Medio · HU-20 · Elvis · S7 |

**Escenario 1: en sombra.**
**Dado que** todavía ningún día de Lima cumplió 5 evaluaciones o más y 10 % de PIN o menos,
**cuando** se toca una app crítica,
**entonces** se evalúa y se registra con `modo: sombra`
**y** la app se abre siempre.

**Escenario 2: activación.**
**Dado que** hubo un día de Lima con 5 evaluaciones o más y 10 % de PIN o menos,
**cuando** empieza el día siguiente,
**entonces** la protección queda activa.

**Escenario 3: lo que no cuenta.**
**Dado que** una evaluación fue con el nivel forzado de pruebas, dentro de un simulacro, o se marcó «No fui yo»,
**cuando** se calcula si el día cumple,
**entonces** esa evaluación no cuenta.

---

## 8. Definición de Hecho

Esta Definición de Hecho **no es retrospectiva**: es la regla que el proyecto aplicó y está escrita en su `CLAUDE.md`.

**Una historia está hecha cuando:**
- Su código entró a `main` por *pull request*, con el CI en verde: análisis, pruebas, contratos y permisos congelados.
- Tiene pruebas automáticas, y cada prueba nueva se comprobó **rompiendo el código**: tiene que fallar.
- El agente probador dio un veredicto limpio. En rutas críticas (`mobile/`, `supabase/`, `contracts/`, `backend/`, `ml/paridad/`, `extraer.py`), eso significa **0 fallos y al menos 90 % de mutaciones detectadas**. Si después se cambia una línea de código, el veredicto se repite.
- Se actualizó la documentación **en el mismo PR**: `PENDIENTES.md`, `HALLAZGOS.md` y el README de lo que se tocó.
- Lo que depende del celular se probó en un celular real.

**Una versión para los participantes (*release*) está hecha cuando, además:**
- Se publicó desde la rama `recoleccion`, con la firma fija, para que se instale encima sin perder datos.
- No cambió ningún permiso (el CI lo comprueba).
- **Se avisó antes al grupo de participantes.**

---

## 9. Revisión INVEST

| Criterio | Cómo se cumple | Dónde no del todo |
|---|---|---|
| **I**ndependiente | Cada historia de E1 se puede entregar sola | E4 tiene dependencias en cadena (HU-17 → HU-18 → HU-20). Están explícitas en la columna «Depende de» |
| **N**egociable | Las historias dicen el qué, no el cómo | — |
| **V**aliosa | Cada historia de usuario entrega algo a un rol | Las técnicas (TH) no aportan valor solas; por eso están aparte |
| **E**stimable | Todas tienen puntos, con una historia de referencia | Los puntos son retrospectivos |
| **S**mall (pequeña) | Ninguna pasa de 8 puntos; las de 13 se dividieron | — |
| **T**esteable | Cada historia tiene criterios de aceptación y pruebas automáticas (ver Definición de Hecho) | — |

---

## 10. Sprints (límite: 21 puntos)

**Capacidad.** Sprints de una semana. Son 3 personas a tiempo parcial, unos 7 puntos por persona por semana: **21 puntos por sprint** como máximo. Lo que no cabe pasa al siguiente sprint o se divide.

| Sprint | Fechas | Objetivo del sprint | Historias | Pts / 21 |
|---|---|---|---|---|
| **S0** | 03–12/10 | **APK v0 instalable**: lo mínimo para empezar a recolectar | HU-01, HU-02, HU-03, HU-04, TH-03 | **20** |
| **S1** | 13–19/10 | Los datos llegan a la PC y se vigilan | HU-05, HU-06, HU-07, TH-01 | **19** |
| **S2** | 20–26/10 | Control del participante y actualizaciones | HU-08, HU-09 | **10** |
| **S3** | 27/10–02/11 | **Instalación en clase**; APK v1; histórico en la PC; spike de ONNX | HU-10, HU-11, TH-02, SP-01 | **19** |
| **S4** | 03–09/11 | Derechos del participante, corte, primeros modelos y PIN | HU-12, HU-13, HU-14, HU-15 | **19** |
| **S5** | 10–16/11 | Los 7 algoritmos y el modelo en el celular | HU-16, HU-17, TH-04 | **16** |
| **S6** | 17–23/11 | La cadena del modelo completa | HU-18, HU-19, HU-20 | **19** |
| **S7** | 24–30/11 | Launcher v2 para la prueba de campo | HU-21, HU-22, HU-23, HU-24 | **18** |
| **S8** | 01–07/12 | Resultados, calibración y prueba de campo | HU-25, HU-26, HU-27 | **13** |
| — | **08/12** | **Presentación final** | | |

### 10.1 Sprint Review y retrospectiva de cada sprint

- **Sprint Review:** se muestra lo construido a los interesados (aquí, el profesor) y su opinión cambia el backlog. Solo se anotan las revisiones que constan; el plan tenía otros puntos de control con el profesor, pero no quedó registro de lo que se dijo en ellos.
- **Retrospectiva:** el equipo no hizo reuniones formales con ese nombre. Lo que sí hubo, y consta en el plan, en `HALLAZGOS.md` y en las reglas del repositorio, es **una mejora adoptada después de cada problema**. Eso es lo que se anota.

| Sprint | Sprint Review | Retrospectiva: qué falló → qué mejora se adoptó |
|---|---|---|
| S0 | — | — |
| S1 | — | — |
| S2 | — | La instalación del 13/10 no se realizó → se corrió el cronograma una semana (**plan 2.1**) |
| S3 | **27/10: instalación en clase**, con el profesor presente | Medido en dev con un solo celular (27/10–01/11) y proyectado a 80 personas, la base gratuita de Supabase se llenaría en unos 9 días → el histórico pasa a la PC (**plan 2.2**) |
| S4 | — | 03/11: la ingesta llevaba horas sin escribir con el contenedor «sano» → **seguir un evento real** para comprobar la cadena. 03/11: una prueba pasaba también sin la funcionalidad → **toda prueba se comprueba rompiendo el código** (origen del probador, TH-04). 07/11: se borró la rama de producción → **vigilante automático** de la rama (probado el 08/11). 07/11: quedaron fechas viejas en los documentos → **los documentos se actualizan en el mismo PR** |
| S5 | — | — |
| S6 | — | — |
| S7 | **01/12: demo con el profesor** (se revisó el launcher v2). Pidió: mostrar los dos casos, comparar con una regla de solo ubicación y definir bien las variables → entraron al backlog como HU-26 y al guion de la demo | — |
| S8 | **08/12: presentación final** | Ver sección 11 |

### 10.2 Sprint backlog: tareas de cada historia

El **sprint backlog** es lo que el equipo se compromete a hacer en un sprint: las historias elegidas **divididas en tareas**. Las historias se estiman en puntos; las tareas no, solo se asignan y se marcan como hechas. Toda historia termina con las tareas de la Definición de Hecho (sección 8): pruebas, CI en verde y documentación actualizada, que no se repiten en cada fila.

**S0**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-01 | Proyecto Flutter con flavors dev y recolección | S | Hecha |
|  | Pantalla de Estado: permisos, último envío y eventos pendientes | S | Hecha |
|  | Inicio de sesión del participante y código P01… | S | Hecha |
| HU-02 | Pantalla de consentimiento por tipo de dato | S, E | Hecha |
|  | Tabla de consentimientos con RLS en Supabase | S, E | Hecha |
|  | Guardar y respetar cada consentimiento en la captura | S, E | Hecha |
| HU-03 | Servicio nativo en Kotlin en segundo plano | S | Hecha |
|  | Captura de uso de apps y sesiones | S | Hecha |
|  | Captura de ubicación y movimiento | S | Hecha |
|  | Buffer local y envío por RPC al outbox | S | Hecha |
| HU-04 | Catálogo público de apps | S | Hecha |
|  | Hash del nombre de las apps fuera del catálogo antes de enviar | S | Hecha |
| TH-03 | Workflows de CI por módulo | E | Hecha |
|  | Firma fija de la APK y publicación automática | E | Hecha |
|  | Congelar los permisos del manifiesto (`permisos.yml`) | E | Hecha |

**S1**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-05 | Cola persistente en el celular | S | Hecha |
|  | Reintento al volver la conexión, sin duplicar eventos | S | Hecha |
| HU-06 | Consumidor de calidad con la cobertura por participante | E | Hecha |
|  | Panel de Grafana con la cobertura (la alerta de participante sin envíos se terminó en el S3) | E | Hecha |
| HU-07 | Pedir la exclusión de optimización de batería | S | Hecha |
|  | Guía de pasos por marca | S | Hecha |
|  | Medir el consumo de batería | S | Hecha |
| TH-01 | Relay del outbox con LISTEN/NOTIFY y barrido (la lógica es del S1; su punto de entrada se terminó el 27/10, #35, y desde entonces corre) | E | Hecha |
|  | Exchange y colas en RabbitMQ con reintentos y DLQ | E | Hecha |
|  | Comparar conteos de Supabase con los de la PC | E | Hecha |

**S2**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-08 | Botones de pausar, revocar y retirarse en la app | S, E | Hecha |
|  | Funciones en Supabase que registran cada acción | S, E | Hecha |
|  | Detener la captura del tipo revocado | S, E | Hecha |
| HU-09 | Comparar la compilación instalada con la publicada | S, E | Hecha |
|  | Aviso de versión nueva dentro de la app | S, E | Hecha |
|  | Probar la instalación encima sin perder datos | S, E | Hecha |

**S3**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-10 | Lista de apps instaladas para marcar las críticas | S | Hecha |
|  | Enviar las críticas como evento | S | Hecha |
| HU-11 | Botón de Modo simulacro con inicio y fin | S, E | Hecha |
|  | Tabla de simulacros y marca de los eventos de ese intervalo | S, E | Hecha |
| TH-02 | Esquema `ingesta` en el Postgres de la PC | E | Hecha |
|  | Outbox de 3 días con barrido cada hora | E | Hecha |
|  | Script de respaldo diario | E | Hecha |
| SP-01 | Exportar un modelo de scikit-learn a ONNX | J | Hecha |
|  | Correrlo en Android con ONNX Runtime | J | Hecha |
|  | Comprobar la paridad (< 1e-4) en los vectores de prueba | J | Hecha |

**S4**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-12 | `fn_exportar_datos` y copia completa; retirarse borra todo (#75) | E | Hecha |
|  | Botón de la copia en Privacidad (#19, hecho en el S0) | S | Hecha |
| HU-13 | Fijar el día 1 de cada participante | E | Hecha |
|  | Rechazar los envíos reales después del día 30 | E | Hecha |
| HU-14 | Extracción del dataset desde Supabase y la PC | J | Hecha |
|  | Limpieza y variables | J | Hecha |
|  | Entrenar regresión logística, árbol y kNN en el piloto interno: 3 días de entrenamiento, 2 de validación y 2 de prueba. La cobertura fue desigual y solo una cuenta tuvo ambas clases en la prueba | J | Hecha |
| HU-15 | Launcher como pantalla de inicio | S | Hecha |
|  | PIN propio del launcher | S | Hecha |
|  | Pedir el PIN u ocultar las críticas según el nivel | S | Hecha |

**S5**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-16 | Ensayar las 7 variantes en el piloto | J | Hecha |
|  | Comparar los candidatos del piloto y calcular las métricas disponibles (FAR, FRR, EER y AUC) | J | Hecha |
| HU-17 | Integrar ONNX Runtime en la app | S | Hecha |
|  | Descargar el modelo y los umbrales desde Supabase Storage | S | Hecha |
|  | Correr la inferencia en el celular | S | Hecha |
| TH-04 | Definir el agente probador | E | Hecha |
|  | Hooks que piden su veredicto antes de commitear | E | Hecha |

**S6**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-18 | Calcular las variables del momento en Kotlin (`Features.kt`) | S | Hecha |
|  | Contexto reciente: últimos usos, ubicación y movimiento | S | Hecha |
|  | Paridad con Python en los 200 vectores de `ml/paridad/` | S | Hecha |
| HU-19 | Diálogo «¿Fuiste tú?» después del PIN correcto | S | Hecha |
|  | Enviar `riesgo.confirmado` | S | Hecha |
|  | Que un error al guardar nunca bloquee la apertura | S | Hecha |
| HU-20 | Enviar `riesgo.evaluado` en cada decisión (#176) | S | Hecha |
|  | Juicio diario del cambio de hábitos: si el PIN pasa del 10 % 3 días seguidos, propone umbrales recalibrados con los últimos 30 días, que se publican tras revisarlos (#170) | E | Hecha |

**S7**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-21 | Modo sombra: evaluar sin pedir PIN | E | Hecha |
|  | Activar la protección con un día de ≥ 5 evaluaciones y ≤ 10 % de PIN | E | Hecha |
| HU-22 | Botón de pausa hasta medianoche | E | Hecha |
|  | Botón «presto el celular» | E | Hecha |
| HU-23 | Mismo aspecto para todas las apps del cajón | E | Hecha |
|  | Ocultar las críticas también del buscador | E | Hecha |
| HU-24 | Fondo de pantalla y reloj | E | Hecha |
|  | Favoritos y cajón de apps | E | Hecha |

**S8**

| Historia | Tarea | Asignada | Estado |
|---|---|---|---|
| HU-16 | Selección preliminar del modelo de cada participante (corridas preliminares) | J | Hecha |
|  | Revisar la selección con el corte oficial del 06/12 | J | Hecha: el mismo elegido, un bosque, para los 4 dueños |
| HU-25 | Comparar los modelos T, LT y LTM | J, E | Hecha: AUC medio del bosque T 0,689, LT 0,898, LTM 0,898 (corte del 06/12) |
|  | Intervalo de confianza de la comparación (pide al menos 5 pares válidos) | J, E | No calculable: el corte oficial del 06/12 dejó 4 pares; el resultado de H1 es descriptivo |
| HU-26 | Regla de solo ubicación | E | Hecha |
|  | Compararla con el modelo elegido en el reporte | E | Hecha |
| HU-27 | Umbrales con el P92 (PIN) y el P95 (ocultar) de las aperturas críticas del dueño en validación; con menos de 50 críticas, el P95 y el P99 de todas sus aperturas (M19) | E | Hecha |
|  | Publicar los umbrales con el modelo | E | Hecha |

**HU-16 empezó en el S5 y su selección por participante se cerró en el S8.** Sus puntos se cuentan en el S5, donde se hizo el grueso del trabajo.

**Velocidad media:** 153 puntos ÷ 9 sprints = **17 puntos por sprint**, por debajo del límite.

**Por qué algunos sprints tienen pocos puntos:**
- **S2 (10):** la instalación del 13/10 no se realizó y todo se corrió una semana (plan 2.1). Parte del sprint fueron pruebas del equipo, que no son historias nuevas.
- **S8 (13):** el resto del tiempo se va en tareas de cierre que no son historias: corte oficial, reporte y presentación.

---

## 11. Retrospectiva

- **El plan se reajustó tres veces** por causas externas: la instalación del 13/10 no se realizó, la base gratuita no alcanzaba y la presentación se adelantó al 08/12. Se mantuvieron todos los entregables.
- **Priorizar por tiempo, no solo por valor:** la recolección dura 30 días, así que fue primero, aunque el núcleo es el modelo.
- **Un spike a tiempo** (SP-01) despejó la incertidumbre más grande del launcher antes de construirlo.
- **Dividir en vertical:** cada historia entregó algo que funciona de punta a punta, y ninguna de 13 puntos entró sin dividirse.
- **La Definición de Hecho atrapó errores reales:** el probador encontró fallos que las pruebas normales no veían, por ejemplo coordenadas que se colaban en los registros de error y un caso del launcher que dejaba la app sin abrir.
