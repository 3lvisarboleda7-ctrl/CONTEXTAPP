# Pendientes

La lista viva del proyecto, por integrante. Se marca `[x]` al terminar, y lo terminado se queda para ver el avance. El detalle de cada hallazgo (`S1`, `M2`…) está en [HALLAZGOS.md](HALLAZGOS.md).

Marcar una casilla cambia este archivo, así que entra con el siguiente PR o directo en la rama de trabajo. Última revisión: 06/12/2026.

## Fechas que no se mueven

Desde el 22/11 (presentación final el **08/12**, [PLAN §13.4](PLAN.md#134-cronograma-desde-el-2211-presentación-final-el-0812), issue #169): se mueven las fechas y se cumplen todos los entregables.

| Fecha | Qué pasa |
|---|---|
| **24/11** | Se abren los simulacros para todos, hasta el 02/12 (0024) |
| **25/11** | Se congela la tanda 1 (preliminar) y se publican sus modelos |
| **26/11** | Evaluación preliminar y H1: preliminares al profesor |
| **27/11** | Se congela la tanda 2 (preliminar) |
| **28/11** | Launcher v2 para el equipo |
| **29/11 – 05/12** | Prueba de campo, 7 días, con el equipo |
| **01/12** | Preliminares al profesor |
| **02/12** | Fin de la recolección para todos (0024). P02, P04 y P11 cumplen sus 30 días |
| **03/12** | Ensayo del corte con todos: cifras provisionales |
| **06/12** | **Corte oficial**, tras la gracia de 3 días de la `0019`; H1 y H2 definitivas y borrador del artículo |
| **07/12** | Modelos finales en dev; cifras definitivas en el reporte y la presentación; ensayo general |
| **08/12** | **Presentación final** |
| **31/12** | Reducción de coordenadas |

## Reparto hasta el 08/12 (03/12)

Repartido el 03/12, con el corte oficial el 06/12, los modelos finales el 07/12 y los pedidos del profesor de la demo del 01/12. Las casillas de abajo siguen siendo la fuente: aquí está quién hace qué y cuándo.

**Lo que necesita la PC o los datos lo hace Elvis** (03/12): los cortes, las corridas del pipeline, la comparación con la regla (código incluido), el experimento M13, la interpretación de los agregados (importancias, SHAP, H1 y H2), los resultados del artículo, el juicio y la publicación de modelos. Los datos de los participantes no salen de la PC, así que **a Juan no se le pasan agregados por Pxx**: recibe las cifras ya resumidas para sus diapositivas, y redacta lo que no necesita datos (el criterio de las variables y la discusión).

**Estado al 03/12:**
- **Steven y Juan no usan el launcher.** En dev, del 27/11 al 02/12, solo P05 (Elvis) tiene evaluaciones. P01 (Steven) y P04 (Juan) tienen 0. La protección sale de la sombra al día siguiente de un día con 5 evaluaciones o más y 10 % o menos de PIN. Si no empiezan **a más tardar el 05/12**, no llegan con la protección activa al 08/12. Lo mejor es empezar hoy.
- **No hubo simulacros.** La ventana cerró el 02/12 y en real solo está el técnico de P04, de 73 s, que ya se excluye. La evaluación usa solo impostores cruzados, y los escenarios A y B quedan como limitación. Ver el [registro](HALLAZGOS.md#registro). En la presentación, el caso A se muestra en la demo en vivo.
- **El ensayo del corte está hecho** (Elvis, 03/12): corte congelado, corrida completa con `--analisis --shap` (4 dueños válidos; ver la casilla del pipeline de Juan) y SHAP corregido (M20, #222).
- **El corte oficial está hecho** (Elvis, 06/12): corte, corrida, controles, regla y correlaciones. Confirma el ensayo, con los mismos 4 dueños y las mismas cifras (ver el [registro](HALLAZGOS.md#registro)). **H2 no se informa:** con 4 dueños, toda celda por perfil tendría menos de 5 personas (artículo, §4.8).

| Fecha | 👤 Elvis | 👤 Steven | 👤 Juan |
|---|---|---|---|
| **03/12** | ✅ Congelar el ensayo, comprobar que el corte detuvo la captura y correr el pipeline sobre el ensayo. ✅ Sección de implementación y mantenimiento en el reporte. Avisar al grupo que no desinstalen la app hasta el 06/12, para que llegue lo atrasado | Instalar la APK Dev (cuenta P01), dejar el launcher como inicio y abrir 5 o más críticas al día. Empezar la medición de la batería (03 al 05/12) | Instalar la APK Dev (cuenta P04), dejar el launcher como inicio y abrir 5 o más críticas al día |
| **04/12** | ✅ Comparación con la regla de solo ubicación: código, pruebas y resultado sobre el ensayo (03/12, adelantado). ✅ Revisar que P01 y P04 tengan evaluaciones (05/12: los dos usan el launcher; P04 activo desde el 04/12, P01 todavía en sombra; al mediodía del 05/12, P01 llevaba 21 evaluaciones y 1 con PIN, en camino de activarse el 06/12) | Guion de la demo con los dos casos. Historias de usuario y sprints. ✅ Revisar la parte del celular del manual de implementación (#239) | ✅ Criterio de selección de las variables (03/12, #224; también escribió una comparación con la regla, que quedó en la de #225). Confirmar las decisiones de XGBoost y M13 (abajo) |
| **05/12** | ✅ Experimento M13 sobre el ensayo, interpretado (03/12, adelantado). ✅ Interpretar la importancia por permutación y SHAP del ensayo (05/12, [registro](HALLAZGOS.md#registro)). ✅ Escala a 1000 usuarios, con los tiempos de entrenamiento de la corrida. ✅ Llevar al reporte el criterio de las variables y la comparación con la regla. ✅ Informe técnico, adelantado: capacidad usada, incidentes, Fase 2 y decisiones recientes | ✅ Medir la latencia en su Motorola. ✅ Mapa de stakeholders. Último día para salir de la sombra | Discusión del artículo: limitaciones (sin simulacros, M13, M15) y trabajo futuro (XGBoost). Último día para salir de la sombra |
| **06/12** | ✅ Corte oficial (`--corte 2026-12-06` y `--verificar`), pipeline oficial con `--analisis --shap` en `ml/datos/corridas/oficial_2026-12-06`, comparación con la regla y M11, M2, M6 y M8; ✅ H1 definitiva y la interpretación (H2 no se informa: celdas de menos de 5 personas); resultados del artículo; pasarle a Juan las cifras resumidas para sus diapositivas. Juicio con `--outbox --hoy 2026-12-06` y `adaptacion_svc.resultados`; pasarle la salida a Steven. Informe técnico | Resultados de la prueba de campo: PIN, activación, batería y latencia. Diapositivas de la demo y del producto | Diapositivas de variables, hipótesis y comparación, con las cifras resumidas que le pasa Elvis |
| **07/12** | Revisar el modelo elegido de cada dueño y publicar los modelos finales en dev (P05, P01 y P04), y comprobar su `sha256`. Juicio con `--hoy 2026-12-07`. Generar el reporte con las cifras definitivas y pasar las cifras y su fecha a la presentación | Comprobar que su launcher bajó el modelo final. Ensayar la demo | Terminar sus diapositivas con las cifras definitivas. Ensayar su parte |
| **08/12** | Presentación final | Presentación final | Presentación final |

**Los tres:** leer [SUSTENTO_DECISIONES.pdf](entrega/SUSTENTO_DECISIONES.pdf) antes del 08/12 y hacer el ensayo general el 07/12 (falta acordar la hora). La presentación sigue el orden que pidió el profesor, y cada parte la expone quien la preparó:
- **Elvis:** el objetivo, la actualización por usuario, la implementación y el mantenimiento, y la escala.
- **Steven:** la demo, los stakeholders, y las historias de usuario y los sprints.
- **Juan:** las variables y las hipótesis, y la comparación de modelos y sus errores.

**Decisiones propuestas** (Juan las confirma el 04/12):
- **XGBoost no entra.** Habría que cambiar el contrato, hacer una migración, tocar el registro y probar la paridad, a 5 días de la presentación. Va como trabajo futuro, con su cita.
- **M13 no cambia las variables antes del 08/12.** Cambiarlas obligaría a cambiar `Features.kt` y los vectores de paridad. Va a la discusión como limitación.

**Después del 08/12, sin urgencia:**
- las pruebas S16 del instalador;
- el cajón y el inicio de MIUI;
- el PIN al cancelar;
- la seguridad de Windows;
- la privacidad del reporte;
- la reducción de coordenadas del 31/12.

## Avance frente al plan

Tareas del [cronograma semanal (PLAN §13.2)](PLAN.md#132-detalle-semanal) por integrante. **¿Debía estar?** marca lo que tenía fecha hasta la semana en curso. **Estado**: ✅ hecho, ◐ a medias (cuenta 0,5), ☐ falta, ⏩ adelantado. **Lo hizo** sale de los autores de los commits: no mide revisiones, pruebas en el celular ni soporte. Se actualiza en cada revisión de esta lista.

Última actualización: **06/12/2026**, semana S8 del cronograma original (01–07/12). Desde el 22/11 (PLAN §13.4) las tareas de S7 a S12 se adelantaron al 23/11–08/12: cada una cuenta como «debía estar» si su fecha nueva ya pasó, y lo que vence entre el 04 y el 08/12 (corte oficial, H1 y H2 definitivas, informe, demo y presentación) todavía no. Al 03/12 se cumplió todo lo vencido salvo la firma de la carta (Elvis), la batería de la APK y los pasos de Samsung y Huawei (Steven), que ya no aplican porque la recolección terminó. La prueba de campo (S10) va a medias: solo el celular de Elvis tiene evaluaciones. El 06/12 se hizo el corte oficial con su corrida y sus controles (Elvis); H2 no se informa, porque con 4 dueños toda celda por perfil tendría menos de 5 personas. Las tareas del 06/12 cuentan como «debía estar» desde el 07/12.

| Integrante | Tareas en el plan | Debían estar | Estado real | Hechas por él mismo | Cumplido de lo que debía estar |
|---|---|---|---|---|---|
| **Elvis** | 19 | 16 (84 %) | 16 (**84 %**) | 16 (84 %) | 15,5 de 16 (**97 %**); falta la firma de la carta |
| **Steven** | 14 | 12 (86 %) | 11 (**79 %**) | 5,3 (38 %) | 10,5 de 12 (**88 %**); faltan la batería de S1 y los pasos de Samsung y Huawei, que ya no aplican. Desde el 25/11 el launcher lo lleva Elvis |
| **Juan** | 17 | 15 (88 %) | 15,5 (**91 %**) | 6,5 (38 %) | 15 de 15 (**100 %**); las corridas sobre datos reales las hace Elvis en la PC |
| **Equipo** | ≥ 20 participantes con datos | 20 | **14** con día 1 de 24 cuentas (**70 %** de la meta) | — | La recolección cerró el 02/12. En el ensayo del corte (03/12) hay 4 dueños válidos; la meta del plan era 18 |

**Aporte real de cada uno** (05/12; los «trabajos fuera del plan» siguen contados al 10/11). La tabla de arriba mide si **las tareas de cada uno** van al día, y se las acredita a su dueño aunque las haya hecho otro. Esta mide **quién hizo el trabajo**, incluido lo que está fuera del plan: configuraciones, despliegues, migraciones aplicadas, cuentas, seguridad y soporte.

| Integrante | Tareas del plan que hizo (de cualquiera) | Trabajos fuera del plan | Casillas cumplidas en esta lista | PR fusionados | Commits en `main` |
|---|---|---|---|---|---|
| **Elvis** | 30,8 de 42,5 (**72 %**) | 25 | 154 | 157 de 194 (**81 %**) | 173 de 224 (**77 %**) |
| **Steven** | 5,3 de 42,5 (**12 %**) | 9 | 23 | 25 de 194 (**13 %**) | 23 de 224 (**10 %**) |
| **Juan** | 6,5 de 42,5 (**15 %**) | 6 | 17 | 12 de 194 (**6 %**) | 28 de 224 (**13 %**) |

De dónde sale cada columna: «Lo hizo» de las tablas de abajo (una tarea compartida se reparte en partes iguales); los «Fuera del plan» de cada uno; las casillas `[x]` de su sección (las de «Lo que hace Claude» llevan la autoría de Elvis); y `gh pr list` y `git log` sobre `main`. Las operaciones que no dejan commit (aplicar migraciones, desplegar, crear cuentas, escribir a los participantes) solo aparecen en las casillas. Las casillas de Elvis suman las de su sección (87), las de «Lo que hace Claude» (59) y las 8 de «Pedidos del profesor». Uno de los 224 commits lo firma Codex por encargo de Elvis y se cuenta como suyo.

**Por semana** (hechas / tareas del plan; ◐ cuenta 0,5). Las tablas por integrante, abajo, dicen qué falta y quién lo hizo. Desde el 08/11 se adelanta todo lo que no depende de los datos reales ni de fechas fijas: qué se adelanta y a qué semana está en [PLAN §13.2](PLAN.md#132-detalle-semanal). Las filas conservan la semana y el avance del recuento original. Desde S7, las fechas junto a cada tarea siguen el §13.4.

| Semana | 👤 Elvis | 👤 Steven | 👤 Juan | 🏁 Hito | 📊 Semana |
|---|---|---|---|---|:---:|
| **S0** 11–12/10 | ✅ Migraciones y RLS<br>✅ CI y QR<br>✅ Consentimiento | ✅ APK v0 | ✅ Alcance<br>✅ Guía<br>✅ Entorno de Python | ✅ APK v0 instalable | 🟩 **100 %** |
| **S1** 13–19/10 | ✅ Relay, ingesta y calidad<br>✅ Panel de cobertura | ✅ Errores del piloto<br>⬜ Medir batería<br>🟨 Pasos por marca | ✅ GPS y paradas *(Elvis)* | ❌ Instalación del 13/10 | 🟨 **75 %** |
| **S2** 20–26/10 | — siguen las de S1 | — | — | ✅ Cuentas y `recoleccion` | — |
| **S3** 27/10–02/11 | ✅ Consumidor de paradas<br>✅ Parquet<br>✅ Alertas | ✅ APK v1 *(Elvis)* | ✅ Variables T, L y M<br>✅ Conjuntos *(Elvis)* | ❌ ≥ 20 instalaciones (hay 8) | 🟩 **100 %** |
| **S4** 03–09/11 | ✅ Histórico en la PC<br>🟨 Carta (falta la firma) | ✅ Publicar la v1 *(Elvis)*<br>✅ Permisos y copia | ✅ Extracción *(Elvis)*<br>✅ Hoja informativa *(Elvis)*<br>✅ 3 algoritmos *(Elvis)* | ✅ Pipeline completo<br>⏳ Profesor (martes) | 🟩 **93 %** |
| **S5** 10–16/11 | ✅⏩ Registro de modelos<br>✅⏩ Motor de política | ✅⏩ Esqueleto del launcher | ✅⏩ 7 algoritmos<br>✅⏩ Protocolo de simulacros | ⚠️ 16/11: cierre de la instalación | 🟩 **100 %** |
| **S6** 17–23/11 | ✅ Consumidor de adaptación (desplegado el 20/11) | ✅⏩ ONNX en el celular | ✅⏩ ONNX y paridad | ✅ Preliminares al profesor (en la demo del 01/12) | 🟩 **100 %** |
| **S7** 24–30/11 | ✅⏩ Informe de calidad y lista | ✅ PIN y ocultamiento (26/11) *(Steven y Elvis)* | ✅ Ensayo del pipeline, reparto de días y regla de dueño válido (23–25/11) *(Juan y Elvis)* | ❌ Simulacros desde el 24/11 (no hubo rondas A ni B) | 🟩 **100 %** |
| **S8** 01–07/12 | ✅ Congelar la tanda 1 y publicar sus modelos (25/11); congelar la tanda 2 (27/11, hecho el 01/12) | ✅ Modelos reales en el launcher (27/11) *(Elvis)* | ✅ Evaluación preliminar y H1 (corrida de control, 01/12) *(Elvis)* | ✅ Corte preliminar de la tanda 1 (25/11) | 🟩 **100 %** |
| **S9** 08–14/12 | ✅ Modelos de la tanda 2 y del equipo (publicados el 01/12) | ✅ Launcher v2 para el equipo (28/11) *(Elvis)* | ✅ Selección y figuras (28/11–01/12) *(Juan y Elvis)* | ✅ Preliminares al profesor (01/12) | 🟩 **100 %** |
| **S10** 15–21/12 | 🟨 Vigilar la prueba de campo (29/11–05/12), ✅ ensayo del corte (03/12) y ✅ corte oficial (06/12); faltan los modelos finales en dev (07/12) | 🟨 Prueba de campo con el equipo (29/11–05/12): solo el celular de Elvis evalúa; resultados (06/12) | 🟨 Corrida sobre el ensayo (03/12) y corrida oficial con H1 definitiva (06/12) *(Elvis)*; H2 no se informa (celdas de menos de 5) | ✅ Fin de la recolección (02/12); ⬜ borrador del artículo (06/12) | 🟨 **50 %** |
| **S11** 22–28/12 | ⬜ Informe técnico (06/12) *(borrador listo)* | ⬜ Demo en el aula (07/12) | ⬜ Discusión (06/12) | ⬜ Ensayo general (07/12) | ⬜ **0 %** |
| **S12** 29/12 → | ⬜ Reducir coordenadas (31/12) *(comando listo)* | — | — | ⬜ Presentación final (08/12) | ⬜ **0 %** |
| **📊 Total** | 🟩 **16/19 · 84 %** | 🟩 **11/14 · 79 %** | 🟩 **15,5/17 · 91 %** | | 🟩 **42,5/50 · 85 %** |

**Leyenda:** ✅ hecho · 🟨 a medias · ⬜ falta · ⏩ adelantado · ⏳ en curso · ❌ hito no cumplido. *(Elvis)* = la tarea es de otro integrante, pero la hizo Elvis. Las semanas 🟩 tienen 90 % o más; las 🟨 están por debajo.

<details>
<summary><b>Elvis</b>: plataforma</summary>

| Sem. | Tarea del plan | ¿Debía estar? | Estado | Lo hizo |
|---|---|---|---|---|
| S0 | Migraciones, RLS y pruebas de seguridad | ☑ | ✅ | Elvis |
| S0 | CI con *flavors* y QR | ☑ | ✅ | Elvis |
| S0 | Consentimiento | ☑ | ✅ `2026-10` y `2026-11` | Elvis |
| S1 | Relay, RabbitMQ, ingesta y calidad | ☑ | ✅ | Elvis |
| S1 | Panel de cobertura | ☑ | ✅ | Elvis |
| S3 | Consumidor de paradas | ☑ | ✅ desplegado el 07/11 | Elvis |
| S3 | Exportación a parquet | ☑ | ✅ | Elvis |
| S3 | Alertas de cobertura | ☑ | ✅ en el servidor; llevarlas al celular es #94 | Elvis |
| S4 | Histórico en la PC, barrido y respaldo diario | ☑ | ✅ | Elvis |
| S4 | Carta de presentación del profesor | ☑ | ◐ redactada el 08/11 ([PDF](entrega/CARTA_PRESENTACION.pdf)); falta la firma | Elvis |
| S5 | Registro de modelos | ☑ | ✅ ⏩ `registro_svc.publicar`, contrato del manifiesto, bucket y borrado al retirarse (S15) | Elvis |
| S5 | Motor de política | ☑ | ✅ ⏩ con 42 casos para `PoliticaProteccion.kt` | Elvis |
| S6 | Consumidor de adaptación | ☑ | ✅ escrito y probado (16/11), desplegado el 20/11 y con el juicio desde el 22/11 | Elvis |
| S7 | Informe de calidad y lista de quién termina | ☑ | ✅ ⏩ la lista (consulta en el protocolo de congelamiento) y el informe: el reporte visual con la cobertura por participante, que se regenera con `bash infra/reporte/generar.sh` (10/11) | Elvis |
| S8 | Congelar la tanda 1 y publicar sus modelos (25/11); congelar la tanda 2 (27/11) | ☑ | ✅ tanda 1 el 25/11, con P02 publicado en dev el 27/11; corte del 27/11 congelado el 01/12 | Elvis |
| S9 | Modelos de la tanda 2 y del equipo (28/11) | ☑ | ✅ publicados en dev el 01/12 (P01 y P04) y republicados tras M19 (02/12) | Elvis |
| S10 | Vigilar la prueba de campo (29/11–05/12), ensayo del corte (03/12), corte oficial (06/12) y modelos finales en dev (07/12) | ☐ | ◐ ensayo del corte y su corrida (03/12); corte oficial, corrida y controles (06/12); faltan los modelos finales en dev (07/12) | Elvis |
| S11 | Informe técnico (06/12) y juicio en dev (06 y 07/12) | ☐ | ☐ borrador listo | — |
| S12 | Reducción de coordenadas (31/12) | ☐ | ☐ comando listo | — |

**Fuera del plan:** corte a los 30 días (#97); retirarse borra todo y copia completa (#75); el servidor controla simulacros y retirados (#76); recuperación sola ante cortes y consumidor cancelado (#69, #70, #91); bus de a uno y reposición de lo perdido (#57, #59); límite de 5000 eventos al día (#52); batería y conexión en la captura (#58); capacidad para 80 (#51); apps comunes en el catálogo (#93); seguridad (#46, puntos de #90); interfaz de la app y autoencendido de Xiaomi (#37, #38, #48); guía en PDF con QR (#68); controles de los modelos (#77); pendientes y hallazgos (#78, #100); publicación de las APK; script para prender y apagar la PC (#104); revisión de #103 con su CI y mutaciones; pruebas Kotlin en el CI (#111); carrera entre un envío y el retiro (#112, `0020` aplicada el 07/11); comando de reducción de coordenadas del 31/12 (#122); simulacros solo en los días 24 a 30 (`0021`, #124, aplicada en dev y real); colas v1 borradas tras comparar sus 18 032 mensajes con la PC (S4); mediciones de actividad, apps críticas y movimiento que decidieron #96, #66 y H (M13, M14); sesiones revocadas y actualización dentro de la app en dev (S16, 14/11); operación diaria de la PC, cuentas y soporte a participantes.

</details>

<details>
<summary><b>Steven</b>: celular</summary>

| Sem. | Tarea del plan | ¿Debía estar? | Estado | Lo hizo |
|---|---|---|---|---|
| S0 | APK v0 recolectora | ☑ | ✅ | Steven |
| S1 | Corregir errores del piloto | ☑ | ✅ | Steven |
| S1 | Medir batería | ☑ | ☐ sin evidencia en el repo | — |
| S1 | Pasos por marca en la guía | ☑ | ◐ faltan Samsung y Huawei | Elvis (Xiaomi, Motorola) y Steven |
| S3 | APK v1: modo simulacro y apps críticas | ☑ | ✅ | Elvis (#49, #50) |
| S4 | Publicar la v1 | ☑ | ✅ 07/11 | Elvis |
| S4 | Paso de permisos y botón de copia | ☑ | ✅ | Steven (#62) y Elvis (#75) |
| S5 | Esqueleto del launcher | ☑ | ✅ ⏩ | Steven (#65) |
| S6 | ONNX Runtime con un modelo de prueba | ☑ | ✅ ⏩ solo en dev | Steven (#85) |
| S7 | PIN y ocultamiento (26/11) | ☑ | ✅ política provisional de Steven; desde el 25/11, el launcher confiable y O4 | Steven (#92) y Elvis |
| S8 | Modelos reales en el launcher (27/11) | ☑ | ✅ el de P02 en el celular de Elvis (27/11) | Elvis |
| S9 | Launcher v2 para el equipo (28/11) | ☑ | ✅ APK Dev 152 y siguientes, con O4 desde el 01/12 | Elvis |
| S10 | Prueba de campo con el equipo (29/11–05/12) y resultados (06/12) | ☐ | ◐ solo el celular de Elvis evalúa; Steven y Juan, con 0 evaluaciones al 03/12 | Elvis |
| S11 | Demo en el aula (07/12) | ☐ | ☐ | — |

**Fuera del plan:** `Features.kt` con paridad contra `features.py`, solo en dev (M7, #107); diagrama de arquitectura (#82, #83); ícono de ContextApp (#80); app en vertical y apps críticas al instante (#86); guía completa hasta dejar la app recolectando (#88); versiones del 05 y 06/11 (#84, #87); la pantalla de estado no espera al servidor y abre sin internet (#105, #108); aspecto del launcher en la hoja de ruta (#67); `NaN` del modelo como riesgo alto (M4).

</details>

<details>
<summary><b>Juan</b>: modelo</summary>

| Sem. | Tarea del plan | ¿Debía estar? | Estado | Lo hizo |
|---|---|---|---|---|
| S0 | Documento de alcance | ☑ | ✅ | Juan |
| S0 | Guía de instalación | ☑ | ✅ | Juan; después Elvis y Steven |
| S0 | Entorno de Python | ☑ | ✅ | Juan (#5) |
| S1 | Limpieza de GPS y paradas | ☑ | ✅ | Elvis |
| S3 | Variables T, L y M | ☑ | ✅ | Elvis y Juan (#33) |
| S3 | Armado de conjuntos | ☑ | ✅ corregido por #103 para contar desde el inicio oficial | Elvis; corrección de Juan |
| S4 | `extraccion.py` lee también de la PC | ☑ | ✅ | Elvis (#54) |
| S4 | Hoja informativa con un evento real | ☑ | ✅ 08/11 ([PDF](entrega/HOJA_INFORMATIVA.pdf)), con un evento de ejemplo del contrato | Elvis |
| S4 | Regresión logística, árbol y *k* vecinos | ☑ | ✅ en código | Elvis (#36) |
| S5 | Los 6 algoritmos | ☑ | ✅ ⏩ son 7 | Elvis (#36) y Juan (#45) |
| S5 | Protocolo de simulacros | ☑ | ✅ ⏩ coordina Elvis (08/11), y la `0021` impone la semana de cada uno | Juan y Elvis (#72, #124) |
| S6 | Exportación ONNX y vectores de paridad | ☑ | ✅ ⏩ | Juan (#8, #79, #102) |
| S7 | Ensayo del pipeline, reparto de días y regla de dueño válido (23–24/11) | ☑ | ✅ reparto y regla acordados el 25/11; el ensayo, con la tanda 1 | Juan y Elvis |
| S8 | Evaluación preliminar y H1 (26/11) | ☑ | ✅ corrida de control del 01/12, en el reporte | Elvis |
| S9 | Selección y figuras (28/11) | ☑ | ✅ código de Juan (17/11); elección por críticas y figuras del reporte | Juan y Elvis |
| S10 | Corrida sobre el ensayo del corte (03/12) y evaluación definitiva de H1 y H2 (06/12) | ☐ | ◐ ensayo corrido en la PC (03/12); corrida oficial con H1 definitiva (06/12); H2 no se informa (celdas de menos de 5) | Elvis |
| S11 | Pipeline final, discusión y borrador (06/12) | ☐ | ☐ | — |

**Fuera del plan:** piloto interno con ONNX y prueba en el emulador Android (#8, #64); hipótesis H1 y H2 (`HIPOTESIS_JUAN.md`); paridad del bosque en float32 (#79); vectores para `Features.kt` (#95, #102); inicio oficial en conjuntos y perfil (#103); filtro de dueños válidos y protocolo de congelamiento (M3, #109).

</details>

## Pedidos del profesor (demo del 01/12)

Para la presentación del 08/12 el profesor pidió mostrar qué decide ContextApp después del desbloqueo, qué evidencia respalda esa decisión y cómo sigue funcionando cuando cambian los hábitos del dueño. Su observación final fue «Definan bien sus variables». Lo que ya existía pasó al reporte el 02/12 (ver [infra/README](../infra/README.md#el-reporte-visual-para-el-profesor)): cuándo interviene, los dos casos de la demo, dónde está la aplicación y qué es «tiempo», los estudios previos, cómo leer el AUC, la matriz de confusión al umbral de la app y cómo se personaliza y se actualiza el modelo. Lo de abajo todavía no existe. Dueños y fechas desde el 03/12 (ver el [reparto](#reparto-hasta-el-0812-0312)).

- [x] Llevar al reporte lo que ya existía, con `generar.sh --datos` para escribir sin extraer (02/12, Elvis).
- [x] **Steven, 04/12. Guion de la demo con los dos casos:** un tercero que ya desbloqueó el celular abre el correo (cuándo interviene, qué hace y cuánto tarda: 12 ms de mediana en la prueba de campo), y el dueño en un lugar nuevo (qué pasa y cómo recupera el acceso con su PIN y «Fui yo»). En [entrega/GUION_DEMO.md](entrega/GUION_DEMO.md), ensayado en el celular el 05/12 (con el modelo en observación, la demo va con el plan B). **Antes de la demo, cerrar los juegos y las apps pesadas del celular.** Si una apertura crítica no muestra la decisión, volver al inicio y repetir. Motivo: el 04/12, en el Motorola de Steven, ContextApp Dev se cerró porque la VM de Dart se quedó sin memoria (#235). La guía `entrega/GUIA_DEMO_2026-12-01.pdf` es del 01/12 y no se actualiza.
- [x] **Elvis, sobre el corte oficial el 06/12. Comparar el modelo con una regla de solo ubicación** («fuera de un lugar habitual → PIN», con `en_lugar_habitual`) sobre la misma prueba y los mismos dueños, con FAR y FRR. Es la respuesta a «¿para qué un modelo?».
  - [x] Código y ensayo (03/12, Elvis; adelantado del 04 y 05/12, que eran de Juan): `contextapp_ml.regla_ubicacion` vuelve a entrenar el ganador de cada dueño, exige que reproduzca `metricas.csv` y mide los dos sobre la misma prueba, en todas las aperturas y en las críticas, con la regla en dos variantes (sin ubicación pide PIN o deja pasar) y los dos cruces a igual FRR. Resultado del ensayo en [HALLAZGOS](HALLAZGOS.md#registro): la regla pide PIN al dueño en la mitad de sus aperturas, y a igual FRR que el modelo deja pasar al 66 % de los impostores (el modelo, al 40 %). [Uso](PIPELINE_JUAN.md#comparación-con-la-regla-de-solo-ubicación). Pruebas que faltan, sin urgencia (probador, 03/12; 20 de 25 mutaciones detectadas): `far_a_frr` con FRR infinito; un dueño sin usos propios en una prueba con simulacro (métricas NaN) y otro sin críticas propias; un solo código no Pxx entre varios; `main` con la corrida dentro de `ml/datos/`.
  - [x] Llevarla al reporte (05/12, Elvis): subsección de los resultados del modelo, con la tabla de las dos variantes y la comparación a igual PIN al dueño. Sale sola si sobre la corrida se corrió `regla_ubicacion`.
  - [x] Corte oficial (06/12, Elvis), sobre `oficial_2026-12-06`: las mismas cifras que el ensayo. En las críticas, la regla que pide PIN sin ubicación le pide PIN al dueño en el 50 % de sus aperturas. Rechazándolo tanto como el modelo (6,7 %), deja pasar al 58,5 % de los impostores, y el modelo, al 0,1 % rechazándolo tanto como la regla. P16 sigue siendo la excepción ([registro](HALLAZGOS.md#registro)).
- [x] **Redactado por Juan el 03/12 (#224, llevado a [ml/README](../ml/README.md#decisiones-de-las-variables-featurespy) en #225); llevado al reporte por Elvis el 05/12, como tabla del Método. Criterio de selección de las variables** en el reporte: qué se descartó al preparar los datos y por qué (M6, M13, M14 y la regla de no usar la identidad de la app), a partir de [ml/README → Decisiones de las variables](../ml/README.md).
- [x] **Elvis, 05/12. Escala:** cuánto costaría el procedimiento de actualización con 1000 usuarios, con el tiempo de entrenamiento por dueño medido en las corridas. El pipeline escribe `tiempos.csv` desde el 05/12, y el reporte estima con una muestra fija de impostores y con todos los demás; la corrida oficial del 06/12 da las cifras definitivas.
- [x] **Elvis, 05/12. Correlación entre las variables** («definan bien sus variables»): `contextapp_ml.correlaciones` calcula Spearman entre las 49 variables con las aperturas de entrenamiento de cada dueño de una corrida y la resume entre dueños; el reporte muestra el mapa de calor de las 17 variables con nombre, los pares con \|ρ\| ≥ 0,7 (marcando los que van juntos por su cálculo) y qué significa para la importancia por permutación. Corrida sobre la oficial el 06/12 (Elvis): los mismos 9 pares. [Uso](PIPELINE_JUAN.md#correlación-entre-las-variables). Bordes que una corrida no produce, sin urgencia (probador con Codex, 05/12; 42 de 44 mutaciones detectadas y las 2 restantes cubiertas después): `spearman` con NaN en las variables (hoy da NaN al par en vez de usar las filas completas), `agregar` con matrices de distinto tamaño o con `inf`, y `resumen_correlacion` con un par repetido en los dos órdenes o sin `duenos`. Pruebas que faltan, del probador de Claude (05/12; 24 de 26 mutaciones detectadas, 0 fallos): que `resumen_correlacion()["duenos"]` sea el máximo entre pares y no el mínimo, y que el pie de la tabla de la regla no diga «(4 en las críticas)» cuando las dos medias tienen los mismos dueños. Detalles de forma que hoy no salen: «0 MB» con un modelo de menos de 500 B y «−0,00» como cero negativo en la tabla de correlación.
- [x] **Elvis, 05/12. Modelo de datos:** diagrama relacional de las tablas de datos de Supabase y de la PC ([`docs/arquitectura/modelo_datos.puml`](arquitectura/modelo_datos.puml) y su PNG) y tabla de qué guarda cada una y quién la usa, en el Método del reporte, junto a la arquitectura. Una prueba comprueba que cada tabla existe en las migraciones o en el backend, y que el PNG es el del `.puml`.
- [x] **Steven, 05/12. Mapa de stakeholders.** En [entrega/MAPA_STAKEHOLDERS.md](entrega/MAPA_STAKEHOLDERS.md): matriz de poder e interés con 13 stakeholders, qué espera cada uno y cómo se le gestionó.
- [x] **Hecho el 03/12 (Elvis), como sección del reporte** (pasos de la puesta en marcha, mantenimiento de rutina, fallas frecuentes y cierre del estudio). Steven revisó la parte del celular el 05/12: dos correcciones y cuatro agregados en #239. **Manual de implementación y mantenimiento**: qué pasa después de la instalación (se arma desde los README de `infra/` y `mobile/` y la guía de instalación).
- [x] **Steven, 04/12. Historias de usuario y sprints**, que el equipo mencionó como pendientes. En [entrega/HISTORIAS_DE_USUARIO.md](entrega/HISTORIAS_DE_USUARIO.md): épicas, desglose, Planning Poker, MoSCoW, backlog, Gherkin, Definición de Hecho, sprints con review, retrospectiva y tareas.
- [ ] **Los tres; borrador el 06/12 y cifras el 07/12. Elvis arma las suyas en PowerPoint el lunes 07/12, con el corte y los modelos finales ya listos. Presentación final** en este orden: objetivo → demo con los dos casos → variables e hipótesis → comparación de modelos y errores → actualización por usuario → implementación y mantenimiento. Con las cifras del corte oficial y su fecha, tomadas del reporte (el profesor notó una fecha que no coincidía con el día de la exposición), y con los grupos rotulados como en el reporte.

## Elvis

### Participantes

- [x] Publicar la APK con el consentimiento `2026-11` y el corte (07/11, `f86d429`). Es la cuarta de noviembre: no debe salir otra este mes, salvo emergencia.
- [x] Comprobar la APK publicada en un celular real: P02 aceptó `2026-11`, envía eventos y Estado muestra su último día.
- [x] Avisar al grupo de la actualización (08/11), y a P01, P21 y P22 por privado.
- [x] **No aplica (03/12): la recolección terminó el 02/12.** Seguir quién actualiza: en `consentimientos`, quien no tenga `version_texto = '2026-11'` vigente. Quien no actualice sigue capturando en su celular después de su último día. **Al 15/11, 02:15, faltan P01 y P22** (los dos envían con `2026-10`); P07 tampoco, pero nunca envió.
- [x] **No aplica (03/12): la instalación cerró el 16/11.** Repartir las cuentas, hasta el 16/11. **Es el mayor riesgo:** 11 de 24 cuentas tienen datos (15/11: P01, P02, P04, P09, P11, P15, P16, P19, P20, P21 y P22), y el plan pide de 15 a 20 o más. Sin estrenar: P03, P06, P08, P10, P12, P13, P14, P17, P23 y P24 (P05 es la de prueba de Elvis en dev). P18 entró el 09/11 pero no aceptó el consentimiento. Comprobar la contraseña de cada una antes de entregarla.
- [x] **No aplica (03/12): la recolección terminó el 02/12.** **Escribirle a P11:** sigue bajo el 15/11 (7 muestras del celular en 24 h, contra 42 a 82 del resto). Con la cobertura ya bien medida, tenía 34 % por día completo (el resto, de 64 % a 86 %). Le faltan datos de verdad: casi seguro es el ahorro de batería de su marca. P01 (64 %) y P22 (65 %) están cerca del 70 %, y además no actualizaron la APK.
- [x] **No aplica (03/12).** **Escribirle a P20** (15/11): no envía desde el 13/11 a las 17:02. No es la sesión (sigue viva) ni la batería (82 %, wifi, sin ahorro): se cortó de golpe. Que abra ContextApp y deje la pantalla de estado en verde; si dice que la desinstaló o apagó el celular, que la vuelva a abrir.
- [x] **No aplica (03/12).** Escribirle a P07: aceptó el consentimiento el 06/11 a las 18:53 y **nunca envió un dato** (0 en Supabase y en la PC; sigue igual el 15/11). Lo más probable es que le falte un permiso o el autoencendido; que abra la app y deje la pantalla de estado en verde.
- [x] Hablar con el profesor: temor por el uso de los datos, carta, recolección extendida y simulacros. Llevar impresas la [carta](entrega/CARTA_PRESENTACION.pdf) para que la firme y la [hoja informativa](entrega/HOJA_INFORMATIVA.pdf). Pedirle también que valide el protocolo de simulacros. Hecho (Elvis, confirmado el 05/12).

### Reajuste del 22/11 (presentación final el 08/12)

- [x] Avisar a Juan y a Steven (22/11, issue #169).
- [x] Migración `0024`: tope de la recolección el 02/12 y simulacros para todos desde el 24/11, con sus pruebas SQL (`24_corte_02_12.sql`). Las mismas fechas en `ml/` (`conjuntos.TOPE_RECOLECCION` y `APERTURA_SIMULACROS`, que usan `simulacros_validos` y `congelar`).
- [x] `congelar --preliminar` para las tandas del 25 y el 27/11: acepta a quien sigue recolectando y deja solo lo de antes de las 00:00 de Lima del día del corte.
- [x] Aplicar la `0024` en dev y en real **antes del martes 24/11** (Elvis, con `supabase db push --include-all`). **Aplicada el 23/11 (00:20)**, con `--dry-run` antes en cada una: `fn_tope_recoleccion()` da `2026-12-02` y `fn_apertura_simulacros()` `2026-11-24` en dev y en real; después, Supabase = PC (12 790 eventos en 48 h), colas y DLQ en 0.
- [x] **Elvis, 03/12 (avisado el 05/12).** Avisar al grupo de participantes que la recolección terminó el 02/12 y que no desinstalen la app hasta el 06/12, para que llegue lo atrasado. La ventana de simulacros ya cerró.
- [x] Que cada integrante pase su código de participante en real: sus modelos salen de la tanda 2 (#169). Confirmado el 01/12: Steven es P04 en real y P01 en dev, y Juan es P11 en real y P04 en dev. P04 no es la misma persona en las dos bases.
- [x] Juan: reparto de días por calendario y regla de dueño válido, antes del 25/11 (#169). Los propuso el 23/11 y se acordaron el 25/11; en el código, desde el 25/11 (`conjuntos.asignar_division` y `validez.participantes`, con el corte preliminar en el denominador). La tanda 1 la corre Elvis.
- [x] **Tanda 1 congelada y entrenada (25/11, Elvis)**, corte `ml/datos/corte_2026-11-25`, commit `1f7cafb`, huella de `registro.json` `ff949a21…5a5`: P02 y P04 válidos (79 % y 82 %; ninguno cumple la regla original a la fecha) y con su paquete (AUC de validación 0,884 y 0,961; sin incidencias). P11 no es válido (47 % de cobertura): se entrenó aparte como ensayo, solo para dev. Sin simulacros en la prueba y con un solo día (24/11): nada de esto es resultado del estudio.
- [x] Elegir con qué modelo se publica en dev cada uno (M18, 25/11): por las críticas de validación, con `pipeline --criterio criticas`.
- [x] Publicar en dev el de P02 (cuenta dev P05): publicado el 27/11 a las 00:13 con `registro_svc.publicar --directo --origen prueba` (`2026-11-25-criticas-lt-92105ee`, regresión logística LT, umbrales 0,8787 / 0,9546, sha256 del modelo y del perfil comprobados en el bucket). La equivalencia P02 → P05 está en `ml/datos/corridas/campo_2026-11-25/dev_P05/equivalencia.json`. El celular de Elvis (Xiaomi, Android 16) ya tiene la APK 133 con el launcher como inicio, el modelo bajado y el día 1 de observación desde el 27/11; Gmail quedó marcada como crítica propia en dev.
- [x] Publicar los de P04 y P11 (ensayo). Se reentrenaron con la calibración nueva sobre el corte del 27/11 (`pipeline --criterio criticas`, commit `73330fe`, árbol limpio, 0 incidencias, paridad ≤ 1,1e-6) y se publicaron en dev el 01/12 a las 14:00 con `registro_svc.publicar --directo --origen prueba`. Se comprobó el sha256 del modelo y del perfil en el bucket. Las equivalencias están en `equivalencia.json` de cada corrida.
  - Steven (P04 real → P01 dev): `2026-11-27-criticas-ltm-73330fe`, MLP LTM. AUC de validación 0,948 y 0,965 en sus 193 críticas, calibrado con ellas. Umbrales 0,2419 / 1,0: el nivel alto no se alcanza (ver M19), así que su launcher solo pide el PIN. En sus críticas de validación, el FAR medio es 0,064 y el PIN del dueño 8,3 %.
  - Juan (P11 real → P04 dev): `ensayo-2026-11-27-criticas-lt-73330fe`, regresión logística LT. AUC de validación 0,853 y 0,964 en sus críticas. Tiene solo 15 críticas, así que se calibró con todas sus aperturas: umbrales 0,9419 / 0,9876. P11 no es válido (47 % de cobertura): es solo para dev y la demostración.
- [x] Que el nivel alto oculte todas las críticas, no solo la que salió alta (O4, 01/12, Elvis; avisado a Steven).
- [x] **Ensayo del corte congelado (03/12, 01:42, Elvis):** `ml/datos/corte_2026-12-03`, con `congelar --corte 2026-12-03` sobre `b95d931` y el árbol limpio, después de `proyecto.ps1 prender` (outbox en 0, Supabase = PC con 13 737 en 48 h, DLQ en 0). El grupo son los 14 con día 1 y sin retiro (P01, P02, P04, P05, P09, P11, P12, P15, P16, P17, P19, P20, P21 y P22), y hay 24 participantes en los datos. `--verificar` da «Corte intacto». La huella de `registro.json` es `f2937fad…c617`. Es un ensayo: el oficial es el 06/12, cuando termina la gracia.
- [ ] **Steven y Juan, 03/12 (a más tardar el 05/12; al 03/12 tienen 0 evaluaciones).** Steven, Juan y Elvis: instalar la APK Dev que sale al fusionar O4, dejar el launcher como inicio y abrir sus apps críticas. Para salir de la sombra necesitan un día con 5 evaluaciones o más y 10 % o menos de PIN. A más tardar el 06/12, para llegar con la protección activa al 08/12.
  - **Al 05/12 (outbox de dev):** P04 (Juan) salió de la sombra: 7 evaluaciones sin PIN el 03/12 y activo desde el 04/12, con 3. P01 (Steven) tiene 96 evaluaciones, todas en sombra, porque ningún día bajó del 10 % de PIN: 27 % el 03/12 (7 de 26), 18 % el 04/12 (11 de 61) y 11 % el 05/12 (1 de 9, a las 08:30). Le basta un día con 10 % o menos.
- [x] Verificar la evaluación de apps críticas con la APK Dev de release en el Xiaomi (27/11, Elvis y Codex). Con la compilación 137 el contador de `riesgo.evaluado` en dev pasó de 2 a 5 durante la prueba. Ver [O3](HALLAZGOS.md#resueltos).
- [x] Reutilizar los íconos del cajón y ocultar la lista anterior durante la recarga (#193, 27/11, Elvis).
- [ ] Medir el cajón al regresar desde otra app. Referencia con el launcher ya activo (Xiaomi, Dev 137, 27/11): en tres aperturas la cuadrícula apareció 203, 125 y 157 ms después de levantar el dedo (mediana 157 ms). Desde el primer contacto fueron 390, 313 y 219 ms (mediana 313 ms). Medición visual aproximada por USB. La observación de cerca de 1 s anterior al #193 correspondía al regreso al inicio.
- [ ] Al abrir ContextApp Dev, el inicio volvió al de Xiaomi (27/11, una vez): si se repite, ver si es MIUI o la app, antes de la prueba de campo. Se restaura con `adb shell cmd package set-home-activity pe.uni.contextapp.dev/pe.uni.contextapp.launcher.LauncherActivity`.
- [x] Cubrir la exclusión del paquete propio, el enrutado de aperturas y el aviso al fallar una acción de Ajustes. Pruebas en `AppsLanzablesTest.kt`, `AbrirDesdeLauncherTest.kt` y `launcher_ajustes_test.dart` (#193, 27/11, Elvis).
- [x] Que el launcher no delate las críticas ni el estado de la protección (26/11): sin secciones, sin avisos a la vista y Ajustes detrás del PIN (`mobile/README.md`, «Estado al 26/11»).
- [ ] Lo que dejó el probador en el launcher confiable (5.ª pasada, 26/11: 52 de 56 mutaciones, 0 fallos), sin urgencia para la demostración:
  - [x] Pruebas del PIN: se conserva al quedar inactivo, se limpia al volver (también el primero) y se verifica una sola vez mientras «Continuar» está desactivado (28/11, Elvis).
  - [x] Si falla la lectura del PIN al iniciar o al volver, mostrar «Reintentar». Solo se ofrece crear el primer PIN cuando se confirma que falta (28/11, Elvis).
  - [x] Un doble toque en una crítica registra una evaluación y pide el PIN una sola vez (28/11, Elvis).
  - Cancelar o volver mientras se guarda un PIN nuevo deja el PIN cambiado (se tocó Guardar), aunque el cuadro devuelva falso.
  - [x] En `pin_dialogos.dart`, separar el comentario de `_alFrente` del de `pedirPin` (28/11, Elvis).
- [ ] **Demostración del launcher, martes 01/12.** El día de sombra lo cuenta el celular desde la primera crítica evaluada con el modelo del dueño, y se activa tras un día con 5 evaluaciones o más y 10 % o menos de PIN: el launcher tiene que estar en uso con el modelo publicado **a más tardar el lunes 30/11**, mejor desde el sábado. Plan B: «Pruebas: forzar nivel» en Ajustes, que actúa también en sombra.
  - [x] Preparar el ensayo sin un build nuevo: APK Dev 152 para ARM64 descargada y firma Android verificada. Pasaron 293 pruebas locales de Flutter y 101 pruebas JVM de Dev (28/11, Elvis). Pasos del ensayo y de la presentación en [AGENTS.md](../AGENTS.md#8-la-demo-del-martes-0112).
  - [x] Ensayar «Medio: pedir PIN» y «Alto: ocultar las críticas» en el Xiaomi como plan B (28/11, Elvis).
  - [x] Salir de la sombra antes del martes. En dev (P05), el 28/11 hubo 13 evaluaciones en sombra con 1 de nivel alto, lo que da 7,7 % de PIN. La protección quedó activa el 29/11. Ese día hubo 6 evaluaciones activas, 1 PIN pedido y 1 «fui yo». El 30/11 hubo 4 activas, todas de nivel bajo. Consultado en `eventos_entrada` de dev el 01/12. Ver el [registro](HALLAZGOS.md#registro).
  - [x] Confirmar en el Xiaomi, antes de la clase, que la pantalla de inicio predeterminada sigue siendo «ContextApp Dev · Inicio» al volver desde otra app, y que Ajustes muestra «Protección activa» (01/12, Elvis). Las aperturas con el modelo en modo activo del 29 y el 30/11 ya mostraban que la evaluación funciona.
- [x] Prueba que falta en `test_pipeline` (probador, 25/11): dos AUC de críticas que se separan en un solo medio par, con `n_otros` mucho mayor que `n_dueno` (sin el `* 2` de `_doble_u`, o con `n_dueno * n_dueno`, hoy todo pasa). No cambia ninguna elección real. (27/11, Codex)
- [x] Actualizar el sustento de decisiones al plan 2.4 (#169), con división por fechas de Lima, validez vigente y original, y cortes del 25/11, 27/11 y 03/12. PDF regenerado y texto comprobado (27/11, Codex).
- [x] Pruebas del reporte que señaló el probador (27/11: 0 fallos, 11 de 25 mutaciones, ruta no crítica), con el caso de cada una en su informe: los simulacros de quien empieza después del 24/11 (`barra_gantt`), el denominador fijo de 30 días de la regla original, un día con 0 ventanas, los días vacíos en el denominador, el rayado del Gantt, la ficha y la división temporal, un escenario donde la regla vigente y la original difieran (en el PDF), la meta de 18 válidos en el borde y lo que reciben las figuras de validez. Además, `vistas_validez` no topa las ventanas en 96 como la cobertura de días completos (hoy no pasa: `calidad.ventanas_vistas` no las repite). (27/11, Codex)
- [x] Probar la meta de 18 en la tabla de criterios con 18 válidos por la regla vigente y ninguno por la original. Cambiar `estado_validos(validos)` por `estado_validos(originales)` hace fallar la prueba (27/11, Codex). Si se modifica el avance de S0 a S2 en «Por semana», actualizar `test_el_avance_se_lee_del_pendientes_real`.
- [x] El reporte (`infra/reporte/participantes.py`, `TOPE`) sigue con el tope del 15/12, y sus escenarios de prueba y `revisar_pdf.py` también: pasarlos al 02/12 antes de generar el reporte de los preliminares (26/11). No está en el camino crítico. Hecho el 27/11: tope 02/12 y regla de validez del #169 en el reporte.
- [x] Fechas del plan 2.3 que siguen en `ml/README.md` (líneas de la hoja de ruta de Juan) y en las tablas de avance de esta lista (S7 a S10): pasarlas al cronograma de PLAN §13.4. Tampoco está en el camino crítico. (27/11, Codex)
- [x] Pruebas opcionales de `congelar --preliminar` que señaló el probador (22/11), para casos que hoy no se pueden dar porque la instalación cerró: un día 1 a las 22:00 de Lima (en UTC ya es el día siguiente), correrlo un día después del corte, y un simulacro que empieza justo a las 00:00 del corte. Y aclarar en su docstring que lo capturado antes del corte que llega tarde (3 días de gracia, `0019`) sí depende de la hora a la que se corre. (27/11, Codex)

### Antes del 24/11, cuando empiezan los simulacros

- [x] Definir quién coordina (#42): Elvis (08/11). Está en el [protocolo](PROTOCOLO_SIMULACROS.md), con la consulta para ver la semana de cada participante.
- [x] Aplicar la `0021` en dev y en real (08/11, ensayo y efectos comprobados): solo deja abrir simulacros en los días 24 a 30 (S13). Después, fijar el día 1 de la cuenta de prueba de Steven en dev (P01, Motorola Edge 50).
- [x] Aplicar la `0022` en real, cuando Juan responda en #125 sin objeciones. **Aplicada el 21/11 (16:24)**, junto con la `0023`: Juan no tuvo objeciones; ensayo en real sin dejar nada, `--dry-run` y aplicación; después, 64 eventos de 6 participantes en 16 min y Supabase = PC (15 551). **En dev ya está** (08/11): bucket privado `modelos` y su política creados. El archivo de ensayo y el definitivo los regenera Claude si hace falta.
- [x] Corregir en el contrato `riesgo.evaluado.v1` la descripción de `actividad`, que todavía dice que los umbrales son distintos quieto y en movimiento: hay un solo par por modelo (lo señaló Juan en #125). También en `PLAN.md` (tabla de decisiones) y en `mobile/README.md`. Solo texto, sin cambiar el schema. **Hecho (21/11):** contrato, PLAN §10 y §19 y `mobile/README.md`; ahora dicen que el movimiento es una variable del modelo LTM. También se quitó del launcher `UmbralesPorMovimiento`, que solo usaba su prueba y llevaba a conectar dos pares. El comentario de la `0009` sigue diciéndolo: una migración aplicada no se edita.
- [x] **No aplica (03/12): la ventana de simulacros cerró el 02/12.** Probar en un celular, con Steven, en **dev** (#42): iniciar y terminar un simulacro, abrir la copia de datos, y los casos nuevos de la `0021` (día 23 rechazado, día 24 aceptado). Propuesto el jueves 12/11 o el viernes 13/11 a las 19:00.
- [x] **No aplica (03/12).** Avisar al grupo que no usen el botón de simulacro hasta su semana (08/11, texto en #42).

### Del 10 al 16/11

- [x] Dar el visto bueno a `registro_modelos` (08/11). **Un solo par de umbrales**, no dos: medido en la PC, las aperturas en movimiento de 7 días van de 8 a 361 por participante, y un P99 pide unas 1000. Ver la decisión H.
- [x] Decidir el rango del puntaje (#96, 08/11): la opción 2 que propuso Juan. Puntaje crudo, `null` si no es finito, y el campo `modo` de #66 en el mismo cambio. Se cambia la v1 porque nadie la emite (0 en dev y en real).
- [x] Responder a Steven en #94 y cerrarla (08/11): no en esta recolección. Necesita una APK, y la de noviembre ya se usó.
- [x] Responder el modo sombra de #66 (08/11): día 1 en sombra, días 2 a 5 activo si la tasa de PIN no pasa del 10 %, y un botón para pausar. Voluntarios: modelo válido y 5 o más apps críticas al día.
- [x] **No aplica (03/12): la prueba de campo quedó solo con el equipo.** Responder los puntos 2 a 4 de #66: texto del consentimiento aparte (decisión C), dev o real para instalarlo, y fechas.

### S6 (17–23/11), adelantado el 08/11 ([PLAN §13.2](PLAN.md#132-detalle-semanal))

- [x] **Hecho con P05 del 27/11 al 02/12 (Elvis).** Ensayo de la cadena del modelo en dev, con Steven y Juan: un modelo de `ml/` → `registro_svc.publicar` → bucket → launcher → `riesgo.evaluado` → `eventos_riesgo`.
- [x] **No aplica (03/12): no hubo simulacros; ver el [registro](HALLAZGOS.md#registro).** Calendario de simulacros: 8 participantes, 2 visitas cada uno con una ronda A y una B, de día, entre el 26/11 y el 06/12. Primero P02, P04 y P11, cuya semana cierra el 02/12.
- [x] Decidir dónde corre la prueba de campo (decisión J: en dev) y la degradación sin ubicación (decisión K: el mismo modelo con el indicador), 08/11, con mediciones en la PC.
- [x] Borrador del consentimiento de los voluntarios (decisión C, 08/11): [CONSENTIMIENTO_LAUNCHER.md](CONSENTIMIENTO_LAUNCHER.md), aparte del que firman los participantes.
- [x] **No aplica (03/12): la prueba de campo quedó solo con el equipo.** Completar lo que dice **[POR CONFIRMAR]** en ese borrador (fechas, plazo de borrado y recuperación del PIN, este último con Steven) y validarlo con el profesor antes de imprimirlo.
- [x] Resultados preliminares al profesor (hito de S6), presentados en la demo del 01/12, con la corrida de control de Juan.
  - [x] Preparar el guion del control del 01/12, con la demo, los cortes preliminares y el criterio para presentar las cifras autorizadas (28/11, Elvis). Ver [material para el profesor](entrega/README.md#control-del-martes-0112).
  - [x] Confirmar la corrida de control de Juan y revisar las métricas agregadas antes de presentar cifras. Si aún falta, usar el [procedimiento para el 01/12](PIPELINE_JUAN.md#corrida-de-control-para-el-0112). **La corrió Elvis el 01/12 y la aprueba Juan.** Hasta el 28/11 no había commits ni ramas de Juan, y en la PC solo existía el corte del 25/11.
    - [x] Generar el corte `ml/datos/corte_2026-11-27`. Se hizo con `congelar --preliminar` el 01/12 a las 06:46, sobre el commit `1290513` con el árbol limpio. La huella de `registro.json` es `856b6e97…03b7` y el resultado de `--verificar` es «Corte intacto». El grupo son los 8 participantes que podían llegar a 20 días al 26/11: P01, P02, P04, P11, P15, P20, P21 y P22. Hay 24 participantes en los datos.
    - [x] Ejecutar el pipeline con `--criterio todas` y salida en `ml/datos/corridas/control_2026-12-01_corte_2026-11-27`. Sin incidencias y sin publicar. Entraron 3 dueños válidos por la regla vigente: P02, P04 y P21. Ninguno cumple la regla original. Solo hay prueba con impostores cruzados, del 24 al 26/11. No hay escenarios A/B, porque el único simulacro de esos días es de P04 y duró 73 s.
    - [x] Juan aprobó en líneas generales y pidió calibrar los umbrales eligiendo lo óptimo (01/12).
    - [x] Comparar 6 políticas de umbrales sobre los modelos seleccionados (01/12, Elvis). La elección se hizo solo con validación. La regla: que el dueño no supere 10 % de PIN en sus aperturas críticas, porque es lo único que evalúa el launcher y es la condición para salir de la sombra; entre las que cumplen, la que menos impostores deja pasar. La actual (P95/P99 de todas las aperturas) da 11,9 % de PIN en las críticas de validación y no cumple. Gana la que usa los percentiles 92 y 98 de las aperturas críticas del dueño en validación. En prueba da FAR de 0,359 frente a 0,484 en el umbral medio, FAR de 0,309 frente a 0,375 en las críticas, y 7,4 % de PIN del dueño en las críticas. A P02 lo empeora (FAR de 0,685 frente a 0,559). Ver el [registro](HALLAZGOS.md#registro).
    - [x] Llevar la calibración por críticas al pipeline antes del corte del 03/12 (01/12, Elvis, con el visto bueno de Juan). `evaluar.calibrar` usa P92/P98 de las críticas del dueño en validación. Con menos de 50 críticas (`MINIMO_CRITICAS`; P02 tiene 50) vuelve a P95/P99 de todas sus aperturas. La política usada queda en `metricas.csv`, `seleccion.csv` y el manifiesto (`metricas.calibracion`), y se explica en [PLAN §9.7](PLAN.md#97-umbrales). El contrato no cambia.
    - [x] Pruebas que dejó el probador en la calibración (01/12: 0 fallos, 10 de 17 mutaciones, ruta no crítica). Los datos sintéticos tienen 7 críticas del dueño y siempre dan `todas`, así que nadie notaba un `calibracion` fijo. Ahora hay una `corrida` con `MINIMO_CRITICAS` bajado a 5 que exige `criticas` en `metricas.csv` (validación y prueba), en `seleccion.csv` y en el manifiesto. También `evaluar_dueno`, con sus umbrales iguales a P92/P98 de las críticas, y el 50 escrito a mano (01/12, Elvis).
    - [x] Alinear la recalibración del juicio (`backend/adaptacion/adaptacion_svc/recalibracion.py`) a P92/P98 (01/12, Elvis). Los puntajes que envía el celular ya son solo de críticas, así que no hace falta filtrarlas. El mínimo de 100 puntajes (M17) no cambia. El informe del juicio imprime los percentiles desde las constantes, y la simulación de la decisión L (`simulacion_pausa`) mide al impostor en el mismo percentil que `recalibrar`. Si se vuelve a correr, sus cifras del 22/11 cambian un poco, pero no cambia la comparación entre reglas. Nunca llegó a proponer un umbral con P95/P99: al 01/12, la PC tiene 0 filas en `adaptacion.evaluaciones` y 0 en `adaptacion.juicios`.
    - [x] Bajar el umbral alto al P95 de las críticas, en `evaluar.calibrar` y en la recalibración del juicio (01/12, Elvis, M19). Con un MLP saturado, el P98 quedaba en 1,0 y el launcher nunca ocultaba. El medio sigue en P92, porque P90 dejaba al dueño en el 10 % de PIN. Con menos de 50 críticas sigue P95/P99 de todas. Comparación en [HALLAZGOS, 01/12](HALLAZGOS.md#registro).
    - [x] **Hecho (02/12): vigentes en dev con `24bdf80`; el umbral alto de P01 es 0,9935.** Después de fusionar: desplegar el backend, reentrenar a P04 y a P11 desde `main` sobre el corte del 27/11 y volver a publicarlos en dev (P01 y P04), comprobando que el umbral alto quede bajo 1,0.
    - [x] Corregir la descripción de `umbralMedio` y `umbralAlto` en `manifiesto_modelo.v1` y `modelo.publicado.v1`, que todavía decían «Percentil 95» y «Percentil 99» (01/12, Elvis). Es solo texto, sin efecto en la validación, y lleva su línea en `contracts/CHANGELOG.md`. Al fusionar se publica una APK Dev para el equipo, no la de los participantes.

### Fusionar, desplegar y aplicar

- [x] **Desplegar el backend y recalcular la cobertura (S14)** (08/11, 21:08). Supabase y la PC coinciden (7621); el consumidor de `registro.q` arrancó y procesó los 74 mensajes que esperaban. Cobertura por día completo después del recálculo: P04 84 %, P02 84 %, P20 86 %, P21 86 %, P22 65 %, P01 64 % y P11 34 %.

- [x] Restaurar `recoleccion` en `f86d429` (07/11 por la noche), con el workflow APK apagado mientras tanto: no se publicó nada. Se había borrado el 07/11 a las 03:32 (O2).
- [x] Aplicar la `0020` en dev y en real (07/11, 23:25). Trigger `bloquear_participante` antes de `controlar_recoleccion` en los dos, y eventos reales llegaron a la PC un segundo después.
- [x] Fusionar #74, #91, #73, #75, #76, #77, #78, #93 y #97.
- [x] Revisar y fusionar #103 (07/11). Como los PRs de fork no disparan el CI, se corrió con `workflow_dispatch` sobre una rama temporal con el PR fusionado en `main`, y dio verde. Además, las 8 mutaciones de la corrección hicieron fallar alguna prueba.
- [x] Hacer que el CI corra en los PRs de Juan (08/11). Abrió #121 desde una rama de este repo, y `ml.yml` corrió solo y pasó: los PRs de fork ya no hacen falta.
- [x] Desplegar `backend` y `relay` (07/11). La imagen anterior quedó como `contextapp-backend:previo`: borrarla cuando ya no haga falta.
- [x] Comprobar que `paradas.q` y `paradas.dlq` queden en 0.
- [x] Aplicar `0016`, `0017`, `0018` y `0019` en dev y en real (07/11), con el día 1 de las 7 cuentas que ya tenían datos.

### Sesiones revocadas (S16, desde el 14/11)

- [x] Volver a entrar como P02 en la APK de recolección (14/11, 14:43): salieron los 922 eventos que esperaban desde el 12/11.
- [x] Poner el intervalo de reutilización de tokens en el proyecto dev (14/11): panel de Supabase → **Authentication → Sessions → Refresh token reuse interval** = `300`, el máximo que acepta (se había planeado 86400), con la detección de tokens robados activada. Habría evitado 2 de las 8 caídas medidas.
- [x] Actualizar la app dev desde el aviso (15/11: la de #143 por el navegador, la de #144 y las siguientes desde la app). Queda: dejar la depuración USB activada; si la sesión dev de P05 muere, conectar el celular y leer `adb logcat -v time -s flutter | grep ContextApp.Sesion`.
- [x] Poner el mismo valor (300 s) en **real** (15/11, sin esperar a dev: allí una caída puede tardar semanas, y el costo son 5 min más para un token viejo copiado). Cambio de configuración, sin APK.
- [ ] Correr `proyecto.ps1 estado` a diario: avisa quién quedó sin sesión. A esa persona, pedirle que abra ContextApp y vuelva a entrar con su misma cuenta.
- [ ] Decidir si la actualización dentro de la app llega a recolección. Pide REQUEST_INSTALL_PACKAGES, así que va con una versión nueva del consentimiento (la app la vuelve a pedir sola al abrirse) y gasta la APK del mes.

### Seguridad

- [x] Restringir `infra/.env` y `C:\respaldos\contextapp` a tu cuenta (S3a).
- [x] Desmarcar la condición de corriente alterna de la tarea `ContextApp respaldo`.
- [x] Confirmar que el registro público está apagado en dev y en real (07/11). Punto 2 de #90.
- [ ] Poner contraseña o deshabilitar las otras cuentas de Windows (S3).
- [x] Borrar las colas v1 (S4, 08/11): las 8. Antes se aplicó en la PC el único cierre de sesión que solo estaba en `historial.q`.
- [ ] Cambiar las horas activas de Windows, que siguen en 8–17.
- [ ] Revisar qué hace la PC al cerrar la tapa.
- [x] Cerrar #90 y borrar la rama `seguridad/auditoria-2026-11-06` (08/11).
- [x] Marcar lo hecho en #40, #42 y #43, y corregir la fecha en el título de #42 (07/11). #42 queda con una casilla: falta quién coordina.

## Steven

- [x] Mostrar en Estado el canal, la versión y la compilación instalada para comprobar
  manualmente la actualización en cada celular, incluso sin conexión (27/11, Elvis).

- [x] Revisar `mobile/` de #97. Sin nada urgente. Se corrigió en `main` que la pantalla de estado y el inicio esperaban la respuesta del servidor sin límite: sale con la próxima APK, no antes.
- [x] Probar los simulacros en dev con un celular (#42): Elvis, 25/11, P05. Inicio y fin llegaron, y lo usado dentro salió con `origen: simulacro`. Falta ver el rechazo fuera de fecha con el aviso nuevo.
- [x] **No aplica (03/12): la instalación cerró el 16/11.** Pasos de Samsung y Huawei en la guía, y los 8 paquetes del catálogo por ADB (#40). **Antes del 16/11**: después ya no sirven para esta recolección.
- [x] **No aplica (03/12): la reemplaza la batería de la prueba de campo.** Medir la batería de la APK de recolección (pendiente de S1): 24 h con `dumpsys batterystats`.
- [x] `Features.kt` y su paridad desde los eventos (M7, #95): los 128 vectores de Juan coinciden (< 1e-4). Falta conectarlo al launcher en S8.
- [x] Que el CI corra `FeaturesTest.kt` (07/11, `kotlin.yml`): corre las 25 pruebas JVM de la app, incluidas las de captura de la APK de producción. Antes **ningún workflow lo corría**: `apk.yml` solo hace `flutter test`, y `paridad-android.yml` prueba los modelos ONNX, no las variables. Un cambio en `features.py` o en `Features.kt` podría romper la paridad sin que nada avise.
- [x] **Steven, 05/12.** Medir la latencia en un celular de gama media (su Motorola): 13 aperturas, mediana de 16 ms y máximo de 36 ms. En [entrega/MEDICIONES_CELULAR.md](entrega/MEDICIONES_CELULAR.md).
- [x] Probar `PoliticaProteccion.kt` contra los 42 casos de `backend/adaptacion/politica_vectores.json` (el puntaje `null` es NaN), igual que la paridad de variables (15/11, Claude: `PoliticaVectoresTest.kt`, en el CI de Kotlin, que ahora corre también si cambia ese JSON). Los 42 coinciden en el modo activo; la sombra y la pausa llegan con #66.
- [x] `riesgo.evaluado` con `modo` y `puntaje: null` cuando no es finito, y «fui yo» después del PIN (`riesgo.confirmado`) (23/11, Paso 2). Solo se envía con el modelo del dueño (con versión): hoy, con el de demostración, no sale nada. Tampoco con el nivel forzado ni al decidir qué ocultar. El modo es siempre `activo` hasta que lleguen la sombra y la pausa.
- [ ] **Desde el 25/11 el launcher pasa a Elvis** (Steven sigue como participante de la prueba de campo). Escrito el 25/11, sin probar en un celular: bajar el modelo y el perfil, comprobar sus `sha256`, usar su versión y sus umbrales con T, LT y LTM, y pedir el PIN si el modelo falla; la sombra del día 1, la activación, los dos botones de pausa y el aspecto (fondo del usuario, favoritos, reloj, inicio limpio y cajón de apps) (ver [mobile/README.md](../mobile/README.md)). La pausa es con **dos botones** (decisión L): «Voy a prestar el celular», que no evalúa ni envía nada, y «Pausar protección», que envía `modo: pausado`, los dos hasta la medianoche de Lima (el recorrido eventos → `Features.kt` → puntaje ya está, 22/11, y el envío de `riesgo.evaluado` con «fui yo», 23/11). En S7: sombra del día 1 y activación automática. **La ubicación de cada apertura, con la misma regla que el entrenamiento** (último punto de los 15 min previos), no con un GPS nuevo (decisión K). En la prueba de campo, que es en dev (decisión J), la sombra del día 1 y el límite del 10 % se calculan en el celular.
- [x] Recorrido eventos → `Features.kt` → puntaje en el launcher, con la ubicación de la decisión K (22/11, `MotorLauncher` y `ContextoMomento`, solo dev). Corre con el modelo de demostración y un perfil vacío, así que el nivel sigue en normal hasta que lleguen el modelo, los umbrales y el perfil del dueño (#172).
- [x] **El perfil del dueño viaja con su modelo (#172), antes de publicar la tanda 1 (25/11).**
  - [x] Elvis (23/11): contrato `perfil_dueno.v1`, campo `perfil` en el manifiesto y `rutaPerfil`/`sha256Perfil` en `modelo.publicado` (obligatorios en LT y LTM); migración `0025` (`modelos.ruta_perfil`, `sha256_perfil`); `registro_svc.publicar` valida el perfil (contrato, `sha256`, tamaño, 4 decimales) y lo sube junto al ONNX; el borrado al retirarse ya se lleva la carpeta entera.
  - [x] Elvis: `0025` aplicada en dev y en real (23/11, después de fusionar el #177); comprobadas las columnas y las restricciones.
  - [x] `ml/` (23/11, en el mismo PR, porque el CI de ML validaba manifiestos LTM sin perfil): `exportar_carpeta(..., perfil=)` escribe `perfil.json` y lo declara en el manifiesto, y lo exige en LT y LTM; el pipeline le pasa el perfil del entrenamiento (`evaluar.perfil_de`); `construir_perfil` deja las coordenadas con 4 decimales, así el modelo se entrena con el mismo perfil que viaja al celular. Antes de escribir nada, `exportar_carpeta` comprueba las reglas de `perfil_dueno.v1` (hasta 200 lugares y 500 puntos, franjas entre 0 y 1, coordenadas en rango): un perfil que el registro rechazaría ya no se marca como exportado. La referencia de paridad solo cambió la huella de `features.py`: los 128 vectores son los mismos. **Juan:** revisarlo.
  - [x] Juan (23/11): al reexportar un modelo T en la misma carpeta, se elimina el `perfil.json` anterior después de escribir el nuevo manifiesto. La prueba comprueba también que un fallo en la comprobación del ONNX conserve los archivos del modelo anterior.
  - [x] El launcher baja `ruta_perfil` de la fila vigente de `modelos`, comprueba `sha256_perfil` y se lo pasa a `Features.kt` (25/11, Elvis).
  - [x] Probarlo en dev con un paquete LT o LTM publicado y un celular (lo pidió Juan en #172): el de P02 (LT, con perfil) bajó al celular de Elvis el 27/11 y el launcher quedó en observación. La equivalencia está anotada (ver arriba).
- [x] **Antes de publicar los modelos de la prueba de campo, medir la tasa de PIN en las aperturas críticas de validación** (medida el 25/11: M18). M2 vio un FRR de 14 % a 33 %: con más de 10 % de PIN, nadie sale de la sombra.
- [x] Excluir del modelo el uso inducido de P02 (25/11, 08:43:28 a 08:49:34, el simulacro de prueba en dev, y un toque de 1 s a las 08:41:53) y el simulacro técnico de P04 (00:32): `ml/contextapp_ml/exclusiones.py`, dentro de `limpiar` (25/11). No se borra nada de las bases. Juan lo toma al actualizar `main`.
- [x] Resumen de resultados de la prueba de campo: `python -m adaptacion_svc.resultados` (25/11), con el outbox de dev y solo lectura. Falta correrlo con datos: todavía no hay modelo publicado en dev.
- [x] **Steven.** Batería de la prueba de campo: medirla **del 03 al 05/12**. Medida el 04/12 en una ventana de 8 h: ContextApp Dev gasta unos 1,2 mAh por hora en CPU y wakelocks (≈ 0,6 % de la batería al día); detalle en [entrega/MEDICIONES_CELULAR.md](entrega/MEDICIONES_CELULAR.md). La decisión J suponía la app de recolección ya apagada, pero con la `0024` las dos conviven hasta el 02/12.
- [x] Día 1 de la cuenta de dev para probar un simulacro, puesto y quitado el 25/11 (P05). Si se repite, **quitarlo al terminar**: con día 1, dev se da por terminada el 02/12 y la app deja de ofrecer la captura en plena prueba de campo.
- [x] El aviso al no poder iniciar un simulacro decía «hace falta internet» con cualquier error, también cuando el servidor contestaba que no (25/11: cuenta de dev sin día 1). Ahora dice el motivo. Sale en dev; en recolección, con la próxima APK.
- [x] Tratar un `NaN` del modelo como riesgo alto en el launcher (M4).
- [ ] Revisar en `mobile/` lo del 14/11 (S16): `registro_sesion.dart`, las anotaciones en `sesion_compartida.dart` y la actualización dentro de la app, que en Android vive en `src/dev/` (instala) y `src/recoleccion/` (no hace nada).

## Juan

- [x] Revisar `ml/` de #97: reparto 16/7/7, recorte al inicio y `extraccion.py`. Lo corrigió en #103: los conjuntos y el perfil cuentan desde `inicio_recoleccion`.
- [x] Preparar los vectores sintéticos de datos crudos a variables (#95): [100 casos y 128 vectores](../ml/paridad/FEATURES.md). Steven implementó `Features.kt` y su paridad en #107.
- [x] Decidir con Elvis el rango del puntaje (#96): la opción 2, que él propuso.
- [x] En `asignar_escenario`, contar un simulacro solo si empezó en los días 24 a 30 de su dueño y duró hasta 60 min, el tope de la app (#42, S13). Saca de la evaluación los 4 abiertos antes de tiempo. (15/11, Claude: `simulacros_validos` en `conjuntos.py`, con el día contado en hora de Lima desde el inicio oficial; 13 pruebas nuevas en `test_conjuntos.py`).
- [ ] **Pipeline final, adelantado a S6**: extracción → variables → 7 algoritmos × T, LT y LTM → mejor modelo por participante → ONNX → manifiesto. Primera corrida con los datos reales a la fecha, para el hito de S6 (resultados preliminares, como control).
  - [x] Código conectado y ensayado con datos sintéticos (Juan, 17/11): `contextapp_ml.pipeline`, selección solo en validación, M3/retiros, paridad sintética y en validación, entrega privada al registro y trazabilidad. [Uso y criterio](PIPELINE_JUAN.md).
  - [x] **Ensayo del 03/12, corrido por Elvis** (`ml/datos/corridas/ensayo_2026-12-03_shap`, `pipeline --analisis --shap` desde `32d93ca`, 22 min, 0 incidencias): 4 dueños válidos (P02, P04, P16 y P21; P16 con 70,7 %), bosque en los 4. AUC medio de prueba con impostores cruzados: T 0,646, LT 0,804 y LTM 0,797; bosque 0,689, 0,898 y 0,898 (+0,209 al sumar el lugar; con 4 dueños, H1 sin IC). Caída de AUC por bloque: lugar 0,214, tiempo y app 0,087, movimiento 0,010; SHAP da el mismo orden. Sin simulacros: solo impostores cruzados. La primera corrida se cortó en SHAP (M20).
  - [x] **Elvis corre la oficial el 06/12 en la PC y revisa los resultados.** Hecho el 06/12: `oficial_2026-12-06` desde `a73c44b`, 29 min, 0 incidencias, 4 modelos exportados y nada publicado. Los mismos 4 dueños y el mismo elegido que el ensayo ([registro](HALLAZGOS.md#registro)). Falta publicar los modelos finales en dev (07/12).
- [ ] **Elvis, 05/12 (ensayo) y 06/12 (oficial); Juan recibe las cifras resumidas para sus diapositivas.** **Adelantado a S7**: interpretabilidad, figuras, ablación H1 y H2, probadas sobre esa corrida, para que el 03 y el 06/12 solo haya que ejecutarlas.
  - [x] SHAP ya no se corta por un borde de float32 (M20, 03/12, Elvis). La prueba con una escala distinta de la identidad ya está (05/12, `test_shap_busca_los_bordes_del_fondo_despues_de_escalar`): buscar los bordes del fondo sin escalar la hace fallar. Sin cubrir (probador, 05/12): contar con `.any()` en vez de `.sum()` los bordes del fondo; caso: `shap_arboles(m, m.validacion(2, 8), m.validacion(0, 10), "T", maximo=10, fondo=10)` debe dar `fondo_borde_float32 == 2` y `fondo == 8`.
  - [x] Corrida oficial con `--analisis --shap` (Elvis, 06/12): H1 definitiva, +0,209 en el bosque al sumar el lugar, sin intervalo con 4 dueños. Importancia y SHAP iguales al ensayo. **H2 no se informa:** con 4 dueños, toda celda por perfil tendría menos de 5 personas, y la corrida no tiene archivo de perfiles (`--perfiles`). Falta pasarle a Juan las cifras resumidas.
  - [x] Preparación de código (Juan, 17/11): H1, H2 opcional con perfiles autorizados, figuras, segmentos M14/M15 y [experimento M13 separado](PIPELINE_JUAN.md#m13-comparar-antes-de-cambiar-la-actividad), sin cambiar las variables de producción. Falta la evidencia real y la interpretación de sus resultados.
- [ ] **Consultas del docente (10/11)**, con su sustento en [SUSTENTO_DECISIONES.pdf](entrega/SUSTENTO_DECISIONES.pdf):
  - decidir si XGBoost entra como 8.º algoritmo (recomendado, Alotaibi et al., 2019). **Propuesta del 03/12: no entra, va como trabajo futuro; Juan lo confirma el 04/12.** Si entra: `modelos.py`, su exportación a ONNX y su paridad; Elvis agrega `xgboost` al contrato del manifiesto, a la restricción de `modelos` (`0008`) y al registro. No exige otra APK;
  - [x] Código de importancia **por permutación** sobre AUC para los siete algoritmos y SHAP en los de árboles; agregado por variable, bloque T/L/M y persona (Juan, 17/11). Falta ejecutarlo sobre la corrida real e interpretar; no usa la importancia por defecto del bosque;
  - [x] **Un notebook por algoritmo** en `ml/notebooks/` (Juan, 17/11): importan `contextapp_ml.cuadernos`, ejecutados desde kernels nuevos con datos sintéticos, solo agregados por `Pxx`. Se suben **sin resultados** y el CI comprueba tanto su ejecución como la ausencia de salidas. Falta la ejecución con el dataset del estudio.
- [x] Que `exportar_onnx.py` deje `manifiesto.json` según el [contrato](../contracts/archivos/manifiesto_modelo.v1.json) (decisión H): `sha256`, tamaño, un solo par de umbrales en la escala del modelo, la paridad (error máximo ≤ 1e-4) y la trazabilidad (corte y commit). `registro_svc.publicar` rechaza la carpeta si falta algo. (15/11, Claude: `exportar_carpeta`, que valida todo antes de escribir y deja las métricas sin calcular como `null`; `test_manifiesto.py` valida cada uno de los 7 algoritmos contra el contrato, y una carpeta de ensayo pasó por `leer_carpeta` del registro. Falta que el pipeline final la llame con el modelo elegido y sus umbrales).
  - [x] Pruebas de los bordes pendientes en `exportar_carpeta` (Juan, 17/11): umbrales en 0, `np.float32` convertido a `float`, métrica `None`, tuplas convertidas a listas y corte de tipo inválido (incluido `None`) rechazado con `TypeError` explícito antes de escribir. 51 pruebas del manifiesto y 5 de 5 mutaciones detectadas en una comprobación propia sobre copias sintéticas; falta la revisión independiente del equipo.
- [x] **Hecho sobre el ensayo el 03/12 (Elvis), adelantado del 05/12: M13 no cambia las variables antes del 08/12.** En el bosque, el elegido de los 4 dueños, el AUC cambia +0,001; la mejora (+0,026 de media) es de kNN, autoencoder e Isolation Forest ([HALLAZGOS](HALLAZGOS.md#registro)). Pedido original: **En S7 (antes del 30/11)**, comparar la regla de actividad actual con «el último estado en el que entró y del que no salió» (M13, #43), y revisar M14. Si M13 cambia, `Features.kt` y los vectores de paridad cambian antes de congelar.
- [x] Marcar en #43 lo que ya está hecho (08/11, en un comentario). Su comentario aún da `Features.kt` como pendiente, pero ya está desde #107.
- [x] #121, prueba de CI: cerrado sin fusionar (estado verificado en GitHub por Juan el 17/11). Las ramas del repo del equipo ya ejecutan el CI.
- [x] Implementar el filtro de dueños válidos en `evaluar_todos` (M3): [28 días y 70 %](VALIDEZ_PARTICIPANTES_JUAN.md), con cobertura exportada y motivos. Volver a extraer antes de usarlo con el dataset real.
- [x] **Elvis corre en la PC e interpreta (ensayo hecho el 03/12; oficial el 06/12).** Al congelar (ensayo el 03/12 y corte oficial el 06/12), repetir con datos reales el reparto por fechas (M11, #169), la calibración (M2), la categoría anterior (M6) y la comparación del bosque (M8). [Procedimiento preparado](PROTOCOLO_CONGELAMIENTO_JUAN.md).
  - [x] Ensayo (05/12, Elvis): los cuatro sobre el corte del 03/12, con `ml/datos/experimentos/controles_corte.py` (fuera de git), unos 5 min. Pasan M11, M6 y M8; M2 pasa salvo P16. Resultados en el [registro](HALLAZGOS.md#registro).
  - [x] Oficial (06/12, Elvis): el mismo script con `--datos datos/corte_2026-12-06 --corrida datos/corridas/oficial_2026-12-06 --corte 2026-12-06`, unos 4 min. Pasan M11, M6 y M8, y M2 pasa salvo P16, igual que en el ensayo. La salida está en `ml/datos/experimentos/controles_oficial_2026-12-06/`.
- [x] Revisar #77 y decidir la configuración del bosque (M8).

## Todos

- [ ] Correr `extraccion` en cada máquina con el dataset si alguien se retira, y no dejar `ml/datos/` al alcance de otras cuentas.
- [x] Lista de quién termina y cuándo (S7 del plan): en el [protocolo de congelamiento](PROTOCOLO_CONGELAMIENTO_JUAN.md).
- [ ] Leer [SUSTENTO_DECISIONES.pdf](entrega/SUSTENTO_DECISIONES.pdf) antes del 08/12; la Tabla 5 tiene las respuestas breves a las preguntas probables.
- [x] Ver en real, el 02/12, que el corte detenga la captura en la versión de los participantes (03/12, Elvis). De las 18:00 del 02/12 a las 01:40 del 03/12 entraron 2042 eventos, todos capturados antes de las 00:00 del 03/12; el último llegó a las 00:31.

## Lo que hace Claude cuando se le pida

- [x] Consentimiento `2026-11`, corte de captura y aviso en la app (A y B), en una sola APK.
- [x] Texto del botón de copia en la app, en esa misma APK.
- [x] Migración del catálogo de apps comunes (F).
- [x] Script para prender, apagar y revisar la PC: `infra/proyecto.ps1` (07/11). Probado: vació 2374 eventos acumulados y Supabase y la PC quedaron con 5546 cada una.
- [x] Separar los filtros de pruebas y publicación de APK. Un merge que solo cambia documentación, pruebas, ejemplos de contratos o el workflow de APK conserva la versión publicada (29/11, Elvis).
- [ ] Mantener al día la sección «Avance frente al plan» en cada revisión de esta lista.
- [x] Probar `vigilar-recoleccion.yml` en `main` con la rama de prueba (08/11, #117 y #118). Recrea `recoleccion` si se borra, sin publicar, y abre una issue (O2).
- [x] Comando de reducción de coordenadas (08/11, `ingesta_svc/reduccion.py`). Cubre la PC y Supabase, incluidos los sobres del outbox, que no cubría nada (S12). Elegido entre tres alternativas por pruebas: ver HALLAZGOS.
- [x] Contrato y migración de #96 y la decisión H (08/11, `0022`): 14 de 14 mutaciones SQL y 2 de 2 del relay detectadas.
- [x] El comando `registro_svc.publicar` (08/11, adelantado de S5): valida la carpeta de `ml/` contra [`manifiesto_modelo.v1`](../contracts/archivos/manifiesto_modelo.v1.json), sube el ONNX, comprueba el `sha256` en el bucket, emite `modelo.publicado` y espera la fila vigente. Además, el consumidor de `registro.q` borra del bucket los modelos de quien se retira (S15). 14 de 15 mutaciones detectadas, y la que faltaba quedó cubierta con una prueba nueva.
- [x] Motor de política en Python (08/11, adelantado de S5): niveles, acción según el modo, sombra del día 1 con el límite del 10 % y al menos 5 evaluaciones, pausa, cambio de hábitos y recalibración (solo con ≥ 100 puntajes). 34 pruebas; 16 mutaciones detectadas o equivalentes. Deja 42 casos en `backend/adaptacion/politica_vectores.json` para probar `PoliticaProteccion.kt`.
- [x] **Relay por lotes al vaciar lo acumulado** (28/11, Elvis): publica en paralelo y marca `publicado_en` por lote después de las confirmaciones de RabbitMQ. Desplegado el 20/11 y medido durante el arranque del 28/11. Pasaron 8 min 4 s entre observar 1 063 pendientes en Supabase y la primera lectura con ambas colas en cero.
  - [x] Escrito (20/11, Claude): medido, el cuello no era Supabase (~100 ms por viaje) sino **cada confirmación de RabbitMQ, ~350 ms** con colas quorum en Docker Desktop. Ahora cada lote de 200 va entero al bus con sus confirmaciones en vuelo (200 en ~2 s, contra 74 s de a una) y se marca con un solo `update` lo confirmado. El orden por `seq` se mantiene y lo vigila una prueba de integración con 250 eventos; un lote entero de sobres inválidos ya no deja el barrido dando vueltas. Ver HALLAZGOS (20/11).
  - [x] Desplegado (20/11, 23:55, imagen de `main` en `9bc9aac`): el contenedor corre `_publicar_lote`, la PC siguió guardando después del reinicio y Supabase = PC (13 056 en 48 h).
  - [x] Medir el vaciado (28/11, Elvis): `proyecto.ps1 prender` observó 1 063 pendientes en Supabase y, 44 s después, cero pendientes y 1 028 eventos en `ingesta.q`. La primera lectura de ambas colas en cero llegó 7 min 20 s después. Supabase y la PC coincidieron en 10 923 eventos en la ventana comparada y las DLQ quedaron en cero.
  - [x] **La ingesta era el siguiente freno** (20/11, Claude): ~0,4 s por evento, de a uno, o sea ~150 por minuto, lo mismo que el relay viejo. Con solo el relay nuevo, lo acumulado pasaba del outbox a `ingesta.q` y la PC tardaba casi lo mismo. La mitad era una transacción **vacía** en Supabase (~200 ms, medido desde la PC y desde el contenedor) que se abría para cada evento, aunque solo ubicaciones, simulacros y retiros escriben allá. Ahora se abre solo para esos tipos (`A_SUPABASE`, 9 % de los eventos del 20/11); una prueba recorre todos los tipos y falla si la lista no coincide con lo que `a_supabase` escribe. Se agregó `contextapp_ingesta_paso_segundos` (por paso: `supabase`, `pc`).
  - [x] Con el despliegue (21/11, 00:42), Prometheus: los usos y las sesiones bajaron de ~0,40 s a ~0,27 s por evento (~200 por minuto); el paso de la PC tarda ~0,29 s. **Causa: el disco de datos de Docker Desktop (`D:\Docker\wsl\disk\docker_data.vhdx`, 26,7 GB) está en el HDD**, y cada confirmación espera la escritura a disco: `fdatasync` ~100–140 ms (`pg_test_fsync`). **Decisión de Elvis (21/11): se queda en D: por espacio**; con el tráfico normal (~5 por minuto) sobra, y lo acumulado tras días apagada solo tarda más en llegar a la PC, sin perderse. Riesgo aceptado S17 en HALLAZGOS.
- [x] **Un número de más de 4300 cifras podría trabar el relay para todos** (lo vio el probador el 18/11, sin comprobar de punta a punta). `fn_publicar_evento` acepta un `1e5000` en cualquier campo numérico y jsonb lo guarda como un entero de 5001 cifras; al leerlo, Python lanza `ValueError: Exceeds the limit (4300 digits)` y `sb.leer` solo atrapa `JSONDecodeError`. En el relay, `outbox.pendientes` fallaría con esa fila antes de publicar, en cada barrido y para todos los participantes; en un consumidor, el error se escapa fuera del `try` de `bus._atender`. Hacer: (a) prueba de `sb.leer` que con ese texto dé `SobreInvalido`, no `ValueError`; (b) prueba de integración del relay: esa fila no impide publicar las siguientes. PR aparte, de `backend/comun` y `relay`.
  - [x] Comprobado y corregido (21/11, Claude): pasaba de verdad. Por el mismo camino que la app, `fn_publicar_evento` aceptó el `1e5000` y jsonb lo guardó con 5001 cifras; `publicar_pendientes` falló con `ValueError` y no salió ni el evento sano de atrás. Lo mismo, solo en Windows (donde corre `rellenar`), con un JSON anidado 3000 niveles (`RecursionError`), que también cabe en 16 KB. Ahora el relay lee el sobre como texto y `sb.leer` convierte esos dos errores en `SobreInvalido`: la fila queda pendiente, como todo sobre inválido, y el resto sale. De paso, un `duracionS` de 3 000 000 000 (el schema no tiene máximo y la columna es `integer`) se reintentaba para siempre en la ingesta, con 5 s de pausa en cada vuelta: los errores de Postgres que dependen solo del valor (`DataError`, `check`; por ejemplo, un simulacro que termina antes de empezar) van ahora a la DLQ. `rellenar.py` salta y cuenta esas filas en vez de cortarse, y el log de un error de Postgres lleva solo su mensaje principal, no la fila rechazada (podía traer coordenadas). Ver S18 en HALLAZGOS.
  - [x] Desplegado (21/11, 07:53, imagen de `main` en `706098f`): el relay y la ingesta corren `sobre::text` y `DATO_QUE_NO_CABE`, las colas y las DLQ en 0 y Supabase = PC (14 447 en 48 h). `up -d --build` ya no sirve con Docker Compose v5: se construyó con `docker build` (ver infra/README).
  - [x] **Rechazarlo en el origen**: que `fn_publicar_evento` no acepte números fuera de rango ni JSON tan anidado (Supabase es la autoridad; hoy el freno está en la PC). Migración aparte, de `supabase/`, probada en dev antes de real.
    - [x] Escrita (21/11, Claude): `0023_acotar_data.sql`, un trigger que rechaza con `sobre_invalido` un `data` con objetos o listas, un campo acotado por encima de lo que cabe en su columna (los enteros, hasta 2 147 483 647; `velocidadMs`, `precisionM`, `bateriaPct`, `latitud`, `longitud`) o cualquier otro número de más de 10^15. El probador vio que un tope único para todo número rechazaba un `puntaje` alto, que no tiene tope y es justo la señal de un impostor: por eso los topes van por campo. Tres pasadas del probador; la última, 43 de 46 mutaciones detectadas y 0 fallos. Evaluado antes con el histórico de la PC (84 624 eventos): ninguno se habría rechazado (máximo real, 24 015). La app ya descarta los `sobre_invalido`: no hace falta APK nueva.
    - [x] Aplicada en dev (21/11, 11:48; `db push --include-all`, ver supabase/README). El trigger quedó activo y primero entre los del outbox; en los 7 minutos siguientes entraron 24 eventos de la APK dev (usos, sesiones, ubicación y estado del celular).
    - [x] Aplicada en real junto con la `0022` (21/11, 16:24). El trigger quedó activo y los envíos de los participantes siguen entrando.
- [x] **Revisar si el log de un sobre inválido puede llevar coordenadas** (lo vio el probador el 21/11, sin comprobar): `bus.py` y `rellenar.py` escriben el mensaje de jsonschema, que incluye el valor rechazado; una latitud fuera de rango quedaría en el log de Docker. Si pasa, dejar solo la ruta del campo y la regla, como en `motivo`.
  - [x] Pasaba, y peor (21/11, Claude): con `oneOf` el mensaje copia el `data` entero, así que un `uso.registrado` sin `paquete` ni `paqueteHash` dejaba en el log la latitud y la longitud reales. Ahora `sobre._errores` dice solo el campo, la regla y lo que pide el schema (`latitud: no cumple minimum -90`), nunca el valor del celular. Una prueba rompe cada campo de cada ejemplo válido con una coordenada y falla si aparece en el mensaje. Ver S19 en HALLAZGOS.
  - [x] Desplegado en la PC (21/11, 19:17), con respaldo antes. Se recrearon solo el relay y el backend (Postgres y RabbitMQ siguieron encendidos), y con ellos se borraron sus logs viejos. En los logs que quedan no hay ninguna fila copiada ni coordenadas.
- [x] Consumidor de adaptación desplegado (S6): `riesgo.evaluado` y «fui yo» → `eventos_riesgo`, con la tasa de PIN por día. Hoy `adaptacion.q` acumula mensajes sin consumidor.
  - [x] Escrito (16/11, Claude): `adaptacion_svc.consumidor`, con 28 pruebas de integración (`test_adaptacion.py`; el probador del 18/11 halló que un puntaje imposible o una hora sin día en Lima se reintentaban para siempre en vez de ir a la DLQ: corregido). Ver `backend/README.md`.
  - [x] Desplegarlo (20/11, 18:44, imagen de `main` en `a5ce9f4`): los 119 mensajes acumulados en `adaptacion.q` eran todos `consentimiento.cambiado` (16 participantes, del 28/10 al 18/11), sin retiros ni evaluaciones; se leyeron sin confirmarlos antes de desplegar. Quedaron 119 en `adaptacion.eventos_procesados`, 0 en `evaluaciones`, la cola y su DLQ en 0, y Supabase = PC (13 385 en 48 h).
  - [x] **El juicio del cambio de hábitos** (más del 10 % de PIN en 3 días con datos) y después la recalibración. **Escrito (22/11, Claude):** `adaptacion_svc/juicio.py`, dentro del consumidor, cada hora, hasta anteayer (como la alerta de `calidad`: ayer todavía recibe datos tardíos, y con el día a medias habría avisos falsos); si la PC estuvo apagada, al volver juzga cada día que faltó, en orden y hasta 30 días atrás, y avisa lo mismo que si hubiera estado prendida; los cinco casos del 16/11 son pruebas (93 unitarias del juicio y la simulación, 38 de integración). Deja en `adaptacion.juicios` el juicio y los umbrales propuestos (con 100 puntajes de la última semana), y avisa solo al pasar de «no» a «sí». No publica umbrales al celular: los revisa Juan y salen con `registro_svc.publicar`. Para la prueba de campo, `python -m adaptacion_svc.juicio --outbox` con el entorno de dev. Antes: Se sacó del consumidor el 16/11: juzgarlo con cada evento y con el reloj del celular dio un caso borde nuevo en cada una de 4 pasadas del probador (día en curso a medias, aviso repetido, un atrasado que completa un día viejo, días con pocas aperturas que llenan la ventana, un reloj adelantado un año que apaga los juicios). Diseño propuesto: un juicio **diario** con la hora del servidor, sobre los días de Lima ya cerrados (`tasas_por_dia`, sin ventana fija), que guarde el resultado por participante y avise al pasar de no a sí. Los casos del probador están en el informe de la 4.ª pasada; convertirlos en pruebas antes de escribirlo.
    - [x] Desplegarlo en la PC después de fusionar (22/11, 14:52, imagen de `main` en `8255440`): conteos Supabase = PC (14 055 en 48 h) antes y después, colas y DLQ en 0, `adaptacion.juicios` creada y `evaluaciones` con `modo` y `puntaje`. En real hay 0 evaluaciones: empieza a juzgar cuando el launcher llegue a los celulares. `up -d` recreó todos los contenedores, no solo `backend` y `relay`; los volúmenes se conservaron.
    - [x] Decidir con Juan la ventana de la recalibración (M17): los últimos 30 días y 100 puntajes (#169, 25/11). En el código desde el 25/11 (#187) y desplegado en la PC el 25/11.
    - [x] Decidir con Juan si entran a la recalibración los puntajes con PIN pedido y sin «fui yo»: pueden ser de alguien que no supo el PIN. PLAN §10 dice que el evento pasa al historial del dueño «tras un PIN correcto»; hoy el juicio los usa (lo señaló el probador el 22/11). **Decidido el 25/11 (#169):** solo con «Fui yo», y el juicio informa cuántos quedaron fuera.
  - [x] Decidir si las evaluaciones en modo `pausado` cuentan en la tasa de PIN del dueño (lo señaló el probador el 16/11). **Decidido el 22/11: decisión L.**
- [x] Lista de quién termina y cuándo (adelantada de S7 a S5): la consulta está en el [protocolo de congelamiento](PROTOCOLO_CONGELAMIENTO_JUAN.md). Repetirla el 17/11 con la instalación cerrada.
- [x] **Cobertura por hora del evento (S14)**, en el código (08/11): cuenta por la hora del evento, las alertas revisan anteayer y `calidad_svc.recalcular` reconstruye el historial. 7 de 7 mutaciones detectadas.
- [x] Informe de calidad v1, semanal (adelantado de S7 a S5, 10/11): el reporte visual para el profesor, en PDF con formato APA, con la cobertura por participante en días completos, el muestreo de GPS (M15), el uso, el perfil y el avance. Se regenera con `bash infra/reporte/generar.sh`; ver [infra/README](../infra/README.md#el-reporte-visual-para-el-profesor). Primera entrega: 10/11, para la clase.
- [x] El reporte suma los resultados preliminares del modelo (01/12, Elvis): la última corrida de control de `ml/` (validez, AUC por algoritmo y grupo, H1, modelo elegido por dueño) y la prueba de campo del launcher en dev, en el PDF, en la ficha de cada participante y en la sección 9 del cuaderno. Ver [infra/README](../infra/README.md#el-reporte-visual-para-el-profesor).
- [x] El reporte suma un índice y, en el Método, los grupos de variables, la especificación de las 49 variables, los algoritmos y las métricas (01/12, Elvis).
- [x] Los gráficos del reporte llevan dentro qué muestran y cómo se leen, y el reporte suma el aporte de cada variable (importancia por permutación del modelo elegido, corte del 01/12 con `pipeline --analisis`): el lugar aporta 0,373 de AUC, el tiempo y uso 0,046 y el movimiento 0,008, con 0 para los dueños cuyo modelo no usa el bloque (01/12, Elvis, pedido del profesor).
- [x] Sustento de las decisiones del modelo (10/11), para las consultas del docente: [SUSTENTO_DECISIONES.pdf](entrega/SUSTENTO_DECISIONES.pdf), 13 páginas en APA 7 con 25 referencias leídas en su texto completo. Cambió H1 a una afirmación con su H0 y sumó el escenario C (PLAN §3). Se regenera con `bash paper/sustento/generar.sh`.
- [ ] Lo que dejó el probador en el reporte (03/12, 4.ª pasada: 14 de 15 mutaciones, 0 fallos), sin urgencia: ~~`test_una_corrida_sin_corte_no_se_elige` no prueba el filtro de corte~~ (05/12: `test_una_corrida_del_plan_mas_reciente_sin_corte_no_se_elige` lo prueba con el corte nulo y sin la clave; borrar el filtro la hace fallar); falta el corte vacío (`""`), con la corrida buena exploratoria, que distingue `not corrida.get("corte")` de `is None` (probador, 05/12), y un `corrida.json` que sea una lista detiene la extracción con `AttributeError` (ya pasaba antes; ahora se leen más carpetas).
- [ ] **Decidir dos puntos de privacidad del reporte** que señaló el probador el 12/11 (no pasan con la APK oficial): (1) k-anonimato del perfil: `participantes.tiene_perfil` va con el código, y si una sola persona tiene perfil, o todas responden lo mismo, sus respuestas quedan ligadas a su Pxx; suprimir los conteos con n < k. (2) `sesiones` sale fila por fila con enteros que fija el celular (duración, apps abiertas): agregarla por día.
- [x] **Correcciones del reporte que encontró el probador** (12/11): quien termina sus 30 días pasa a «terminó» y deja de contar días vacíos; el reporte ya no se cae sin nadie con día 1 ni con todos en su día 1; `extraer.py` se detiene si se cuela un UUID, una coordenada o el hash de una app; las consultas del histórico deben filtrar `origen = 'real'` y contar en hora de Lima; el CI arma el PDF en cinco escenarios (normal, todos en su día 1, alguien que terminó, nadie con día 1 y después del 15/12) y revisa su texto. La privacidad de `datos.json` pasó de una lista negra a una lista blanca de tablas y columnas. Un paquete fuera del catálogo nunca sale con su nombre, aunque el celular lo mande en claro. Del modelo del celular solo sale la marca, y cada columna de texto tiene una forma cerrada. De 11 a 213 pruebas, tras ocho pasadas del probador.
- [x] Reporte visual con **gráficas por participante** y el nombre de las apps del catálogo (11/11), como pidió el docente el 10/11: la sección «Resultados por participante» (3 tablas con captura, uso y contexto de cada uno; uso por app, por hora, app × hora y por categoría) y el Anexo A con una ficha por participante. Lo acompaña el cuaderno `infra/reporte/participantes.ipynb`, que se ejecuta con los mismos datos y queda con resultados en `salida/`. Los archivos llevan la fecha y hora del reporte en el nombre, y los umbrales del estado del envío y la fecha del catálogo se configuran en `infra/.env` (`REPORTE_*`). El perfil sigue agregado.
- [x] **Movilidad en el reporte, sin coordenadas** (12/11, pedido de Elvis): tabla por participante (km por día, radio de giro, lugares por día, entropía, % en casa y en tránsito), dónde está cada uno a cada hora y dónde abre las apps (dentro o fuera de sus lugares habituales, la base de H1). Postgres calcula con las coordenadas y solo salen números y categorías; el SQL se prueba contra un Postgres desechable en el CI. Ver [infra/README](../infra/README.md#el-reporte-visual-para-el-profesor).
- [x] **Descartado (03/12): no hubo simulacros del escenario B.** Movilidad, punto 4: regularidad entre días (cuánto se parece el recorrido de un día al de los otros), para el escenario B. Pendiente de decidir si se hace.
- [x] Script de congelamiento, ensayado sobre una copia (adelantado de S8 a S7). (15/11, Claude: `contextapp_ml.congelar`, ensayado con tablas sintéticas en `test_congelar.py`: rechaza a quien sigue en recolección, nunca pisa un corte, deja huellas y registro, y `--verificar` detecta cualquier cambio. Cómo usarlo: [protocolo](PROTOCOLO_CONGELAMIENTO_JUAN.md#extracción-y-trazabilidad)).
  - [x] **Hecho con los cortes del 25 y el 27/11 sobre las bases reales.** Ensayo con las bases reales cuando la PC esté prendida, con un `--destino` dentro de `ml/datos/` que se borre después: confirma la conexión y los conteos. Antes del 02/12 el grupo de la tanda 1 se rechaza a propósito (P02 sigue en recolección hasta el 01/12).
  - [x] **Decidir (Elvis y Juan) si un corte espera la gracia de 3 días de la `0019`.** El servidor acepta eventos atrasados hasta 3 días después del fin; congelar la tanda 1 el 03/12 puede dejar fuera los días 29 y 30 de un celular que subió tarde. Opciones: exigir en `congelar` que el corte sea al menos 4 días después del último día (la tanda 1 pasaría al 06/12 y la 2 al 10/12), o mantener las fechas y declararlo como limitación. Lo señaló el probador el 15/11. **Decidido el 02/12 (Elvis): se espera la gracia.** Todos terminan el 02/12, la gracia acaba el 05/12 y el corte oficial es el 06/12; el 03/12 se congela un ensayo con el mismo comando. `congelar` no cambia: con el último día de todos en el 02/12, ya acepta las dos fechas.
  - [x] Prueba de `trazabilidad()` con un repositorio git temporal: limpio da `arbol_limpio` verdadero y con un archivo sin commitear, falso (2.ª pasada del probador, 15/11: 15 de 16 mutaciones, 0 fallos). (27/11, Codex)
- [x] **Sesiones revocadas (S16)**, 14/11: diagnóstico con una base desechable de GoTrue y el celular de P02; en dev, el intervalo de 300 s en `supabase/config.toml`, el aviso de sesiones caídas en `proyecto.ps1`, que mira la sesión más reciente de cada uno (probado en real con el estado del 13/11: «P02 desde 12/11 19:44», y con `infra/test_sesiones_caidas.sh`), el registro de cada renovación en la APK dev y la búsqueda de actualizaciones por REST sin el cliente de Supabase.
- [x] **Comprobada en un celular** (15/11, Xiaomi de P05 en dev, versión `3464bf7`): oferta, descarga con barra, permiso «Instalar apps desconocidas» la primera vez e instalador de Android, con la sesión conservada. Después, rediseño: hojas que suben desde abajo con el panel azul de la pantalla de estado, fecha de publicación, MB descargados, estado «Lista» y la franja oculta mientras hay una hoja abierta.
- [x] **Actualización dentro de la app, solo en dev** (14/11), al estilo de la de Luxxito: diálogo «Hay una versión nueva», descarga con barra de progreso y el instalador de Android, que conserva la sesión porque la firma es la misma. Sin el plugin `ota_update`, que habría metido 5 permisos en la APK de recolección.
- [ ] Pruebas de lo que el probador dejó sin cubrir en S16 (5.ª pasada, 14/11: 93 de 99 mutaciones con las pruebas que se sumaron después, 0 fallos).
  - [x] Comprobar `arrancar` con el flavor de pantalla, la respuesta HTTP original con el registro desactivado y la ausencia de una oferta tardía cuando la descarga ya está en curso (28/11, Elvis).
  - [x] Inspeccionar Dev 154 de release: el manifiesto fusionado declara `pe.uni.contextapp.dev.instalador`, la ruta se limita a `cache/actualizacion/` y el DEX conecta el canal de instalación desde `MainActivity` (29/11, Elvis). Ver [HALLAZGOS](HALLAZGOS.md#registro).
  - [ ] Añadir la prueba de integración del instalador en Android (autoridad del `FileProvider` y registro del canal en `MainActivity`).
  - [ ] Comprobar el punto de entrada `sincronizarEnSegundoPlano` con el flavor del celular.
- [x] Pruebas del rediseño de la actualización: Atrás y deslizar conservan la descarga, la franja respeta el espacio de la barra de estado y `Avance(0, null)` muestra «Preparando la descarga…». Las hojas se desplazan con letra grande y la descarga permite que la cifra larga ocupe más de una línea (28/11, Elvis).
- [x] Correr `infra/test_sesiones_caidas.sh` en el CI (15/11, Claude): `.github/workflows/infra.yml`, en Ubuntu con Docker y `pwsh`. En el CI el mensaje es obligatorio: sin PowerShell la prueba falla en vez de saltarse esa parte.
- [x] Que `permisos.yml` revise también el **manifiesto fusionado** de la APK de recolección (15/11): `.github/permisos/comparar.py` (lee el XML con un lector de XML, con 16 pruebas en `test_comparar.py`, y 5 más del 15/11 que corren el script como proceso: lo que frena el CI es su código de salida, 1 con un permiso nuevo) contra `recoleccion_fusionado.txt`, que congela los 10 permisos que ya llevaba la APK (los 6 consentidos, 3 de WorkManager y uno interno de AndroidX). También corre si cambia `pubspec.yaml` o `pubspec.lock`, que es por donde entra un plugin.
- [x] Borradores editables del informe técnico ([INFORME_TECNICO.md](INFORME_TECNICO.md), adelantado de S11) y del artículo ([paper/articulo.md](../paper/articulo.md), con introducción, trabajos relacionados y métodos), 08/11.
- [ ] **Elvis (resultados del artículo e informe técnico, 06/12) y Juan (discusión del artículo, 05/12).** Completar las secciones **[PENDIENTE]** del artículo y del informe a medida que haya datos: métodos en S7, resultados en S8–S10.
  - [x] Resultados del artículo (§4) redactados con las cifras del ensayo (05/12, Elvis), con tablas de participantes, algoritmos, H1, modelo elegido, ubicación, importancia, regla y M2, M6, M8 y M11. Se corrigieron en §3.5 los umbrales (P92/P95 de las críticas) y se agregó el criterio de elección.
  - [ ] Cambiar las cifras por las del corte oficial (06/12, Elvis) y la prueba de campo (§4.9, Steven).
  - [x] Informe técnico (05/12, Elvis): §9 con la capacidad usada (Supabase real 41 MB de 500, PC 238 MB), los 12 incidentes, la Fase 2 y lo del 31/12; §8 con los umbrales M19, la elección del modelo y la falta de simulacros.
  - [ ] Informe técnico, 06/12: el informe de calidad final por participante (§5) y la prueba de campo (§9, con las cifras de Steven).
- [x] Agente `probador` (11/11, [.claude/agents/probador.md](../.claude/agents/probador.md)), revisor independiente: rompe a propósito el código del cambio, busca fallos con entradas difíciles, restaura desde sus copias y entrega la tabla con el veredicto. Es **automático**: los hooks de `.claude/settings.json` ([.claude/hooks/probador.py](../.claude/hooks/probador.py), 104 pruebas): si Claude va a commitear, hacer push, abrir o fusionar un PR con código sin un veredicto limpio para esa versión exacta, **le preguntan a la persona** (permiso «ask», con el motivo), así que Claude commitea solo con un veredicto limpio o con la aprobación del equipo. También preguntan si lo que se publica no es lo probado: un `git add` distinto del árbol, un push con código sin commitear o de otra rama. El rigor depende de lo que se toca: en rutas críticas (datos de participantes, captura, privacidad) el veredicto exige ≥ 90 % de mutaciones detectadas; en lo demás basta con 0 fallos. No commitea, no toca `infra/.env` ni datos de participantes.

## Decisiones

### Tomadas el 06/11

| Letra | Tema | Decisión |
|---|---|---|
| A | Consentimiento `2026-11` | Sí. Publicado el 07/11 |
| B | Corte automático de la captura | Sí, a los 30 días desde el primer envío, con tope el 15/12. Publicado el 07/11 |
| C | Consentimiento aparte para los voluntarios de la prueba de campo | Sí. Falta redactarlo (#66) |
| D | Parquet después del 31/12 | Sí: se borran y quedan las variables calculadas y los resultados |
| E | Revocar un permiso | **No borra.** Se deja de capturar desde esa fecha y lo anterior se conserva |
| F | Apps comunes en el catálogo | Sí. Aplicado el 07/11 |
| G | Protección de ramas con GitHub Pro | No: la cuenta institucional usa otro correo. Riesgo aceptado (S7) |
| I | Sesión de Windows del servidor | Basta con entrar tras cada reinicio. Riesgo aceptado (S8) |

### Tomadas el 08/11

| Letra | Tema | Decisión |
|---|---|---|
| H | Cómo entrega `ml/` el modelo a `registro_modelos` | Una carpeta con `modelo.onnx` y `manifiesto.json`, y el comando `registro_svc.publicar` en la PC. Con `sha256` en el manifiesto y en `modelo.publicado`; la ruta, en la carpeta del participante dentro del bucket privado `modelos`; **un solo par de umbrales**, en la escala del modelo (#96). Contrato y migración en la `0022` |
| J | Dónde corre la prueba de campo (#66) | **En dev.** Las dos APK conviven en el celular (la de dev es `pe.uni.contextapp.dev`), y para el 15/12 la app de recolección de cada voluntario ya dejó de capturar, así que la batería se mide limpia. En real, el corte de la `0019` rechazaría todo `riesgo.evaluado` después del día 30, y habría que tocar la migración que protege el dataset de los 24 participantes. El modelo se publica en dev con `registro_svc.publicar --directo`, para la cuenta de dev del voluntario. Sin relay en dev, la sombra del día 1 y el límite del 10 % se calculan en el celular, y la adaptación del servidor se evalúa después con los eventos del outbox de dev. Condición: los voluntarios tienen la APK de recolección actualizada (P01 no la tiene: seguiría capturando) |
| K | Degradación sin ubicación | **El mismo modelo, con el indicador «sin ubicación»**, sin un modelo T aparte: la ubicación falta en el 10 % a 92 % de las aperturas críticas (M15), y el modelo ya aprende ese caso. El launcher usa la misma regla que el entrenamiento (último punto de los 15 min previos), no un punto nuevo. Se reconsidera si Juan ve que T rinde mejor en las aperturas sin ubicación |
| L | Qué cuenta de la pausa (22/11) | **Dos botones en el launcher.** «Voy a prestar el celular»: no evalúa ni envía nada, así que no queda ningún dato de quien no firmó y el modelo no la aprende como si fuera el dueño. «Pausar protección»: sigue evaluando en `modo: pausado`. Lo de la pausa **cuenta en la tasa de PIN** (el dueño puede pausar porque el PIN le molesta) **y nunca en la recalibración** (si lo usaba otra persona, el modelo aprendería sus puntajes). Los dos terminan a la medianoche de Lima. Elegida por simulación con las aperturas reales de los días completos (HALLAZGOS, 22/11): con la pausa en la recalibración semanal del juicio, 1 y 2 días prestados en la semana bajan la detección del impostor de 53 % a 44 % y 37 %; sin la pausa en la tasa, de los dueños con 5 % de PIN que cambian a 30 % y pausan la mitad de los días se ve el 8,5 % en vez del 40 %. Si el voluntario presta el celular con «Pausar», queda como esta regla: en el peor caso, igual |

## 31/12

- [ ] Contar lo que queda (no cambia nada): `cd backend; uv run --env-file ../infra/.env python -m ingesta_svc.reduccion`.
- [ ] Aplicar en la PC y en Supabase a la vez: `cd backend; uv run --env-file ../infra/.env python -m ingesta_svc.reduccion --aplicar`. Antes del 31/12 se niega. Debe terminar con «no quedó ninguna coordenada con más de 3 decimales». Reemplaza a `fn_reducir_precision_ubicaciones()`, que solo cubría `ubicaciones`.
- [ ] Hacer un respaldo nuevo y borrar los anteriores en `C:\respaldos\contextapp`: tienen 4 decimales.
- [x] Colas v1 de RabbitMQ (S4): borradas el 08/11.
- [ ] Limpiar los parquet de cada máquina, según la decisión D.

## Opcional

- [ ] Copia de respaldo en OneDrive, por si falla el disco. **Solo cifrada antes de subirla**, porque lleva coordenadas: 7-Zip con AES-256 y la clave fuera de OneDrive. Esas copias también hay que borrarlas el 31/12, incluida la papelera.
- [ ] Cifrar el disco. La PC no sale de casa, así que no es urgente.
- [ ] Revisar las dependencias de Gradle.
- [x] **Hecho el 05/12 (Elvis):** `miles()` usa el espacio duro (U+00A0), que reportlab no corta, y `tamano()` da kB, MB o GB, así que el reporte dice «1,8 MB» y «1,8 GB». Lo vigila `test_miles_no_se_parte_entre_lineas`. Reporte: `miles()` separa los miles con un espacio fino (U+202F), y reportlab puede cortar la línea ahí. En la nota de «Escala a 1000 usuarios» quedó «1» al final de una línea y «000» al principio de la siguiente (05/12). Usar un espacio que no corte y revisar las 15 llamadas; de paso, «1836 kB» sin separador de miles. No cambia ninguna cifra.
