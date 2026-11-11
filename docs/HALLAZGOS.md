# Pruebas, hallazgos y soluciones

Qué se probó, qué se encontró y cómo se resolvió. Solo entra un hallazgo que siguió en pie después de intentar demostrarlo; lo que se descartó también queda anotado, para no volver a investigarlo. Las tareas que salen de aquí se marcan en [PENDIENTES.md](PENDIENTES.md).

Los números de este documento son conteos y métricas: nunca datos de participantes.

## Cómo se prueba

| Método | Qué responde |
|---|---|
| **Romper el código (mutaciones)** | ¿La prueba falla si la regla se rompe? Primero un control sin romper, y solo cuenta si la prueba informa `failed` |
| **Base desechable** | Corre el código real con la imagen de Supabase, sin tocar ningún proyecto |
| **Control nulo** | Si dueño e impostor se comportan igual, el AUC tiene que rondar 0,5. Otra cosa es una fuga de información, no un buen modelo |
| **Ensayo en dev o en real** | Prueba una migración en una transacción que termina en error: no queda nada aplicado. Antes de hacerlo en real, se comprueba en dev que la reversión funciona |
| **Contra datos reales** | Solo lectura. Los archivos temporales van en una carpeta con permisos restringidos y se borran al terminar. Solo se imprimen conteos |
| **Caja negra** | Lo que puede hacer un extraño con la clave pública de la APK |
| **Seguir un evento real** | Recibidos en Supabase = guardados en la PC, con las colas en 0. *Healthy* no prueba que los datos lleguen |

## Abiertos

| ID | Gravedad | Hallazgo | Evidencia | Qué falta |
|---|---|---|---|---|
| M13 | Por vigilar | Entre el 37 % y el 97 % de las aperturas de cada participante quedan con actividad `desconocida`. El uso nunca trae su `actividad` (5639 de 5639 vacíos), y `variables_movimiento` toma la última entrada a un estado en los 30 min previos: quien lleva más de 30 min quieto pasa a `desconocida` | La PC, desde el 04/11, con la misma regla de `features.py` | Comparar con «el último estado en el que entró y del que no salió» por AUC y EER del LTM antes del 03/12 (Juan, #43). Si cambia, cambian `features.py`, `Features.kt` y los vectores de paridad a la vez |
| M15 | Media | Android espacia el trabajo periódico: en vez de una muestra cada 15 min (≥ 96 al día), llegan de 9 a 61 de `celular.muestreado` y de 4 a 76 puntos de GPS al día por participante. Por eso entre el 10 % y el 92 % de las aperturas críticas no tienen un GPS de los 15 min previos (P01 61 %, P11 92 %). H1 pierde potencia, y la ubicación del launcher tiene que usar la misma regla. **Medido otra vez el 10/11, en días completos (sin el día 1 ni hoy): depende del celular, no le pasa a todos.** Mediana de puntos de GPS al día: P02 97, P21 86, P04 83,5 y P20 76, cerca de lo esperado; P15 58,5 (2 días); P22 36, P01 22 y P11 5,5. Los tres de abajo son también los de menor cobertura (P11 37 %, P01 43 %, P22 47 %) y los de más aperturas críticas sin GPS (P11 80 %, P01 56 %, P22 40 %; el resto, de 11 % a 15 %) | Dos fuentes independientes coinciden por participante (P01: 12,7 y 14 al día; P04: 54 y 59), así que no es el permiso de ubicación. La PC y Supabase, 08/11, con la regla de `asociar_ubicaciones`; solo se sacaron horas, sin coordenadas | No se corrige en esta recolección: haría falta un servicio en primer plano y un permiso nuevo, y los permisos están congelados. Reportar la cobertura por participante y separar las métricas con y sin ubicación (Juan, S7). Declararlo como limitación en el artículo |
| M14 | Por vigilar | `evaluar.py` calcula P95 y P99 con todas las aperturas del dueño, pero el launcher solo evalúa las críticas: el 5 % de PIN no está garantizado en ellas. Con 1 a 21 críticas al día, 7 días de validación no alcanzan para un P99 solo de críticas | La PC, 08/11 | Medir la tasa real en el día 1 en sombra de la prueba de campo (#66) y revisarlo con Juan |
| S3 | Media | La PC tiene otras cuentas de Windows activas: una sin contraseña y otra a la que no se le exige | `Get-LocalUser`, el 07/11. No se intentó entrar. Los permisos de archivos ya se corrigieron (ver Resueltos) | Poner contraseña o deshabilitarlas (Elvis) |
| M2 | Por vigilar | El FRR de prueba sale de 14 % a 33 % en la mayoría de los modelos, contra el 5 % de diseño (el árbol da 0 % porque no discrimina) | Dev, un solo dueño (P05), 2 días de prueba: no es concluyente | Volver a medir al congelar |
| M5 | Baja | El bosque difiere de Python hasta ≈1e-2 en casos aislados, porque ONNX usa `float32`; la meta es < 1e-4. Los otros seis dan como máximo 4e-6 | 1 o 2 de 20 000 vectores inventados; 3e-3 en datos reales | Tenerlo en cuenta si gana el bosque |
| M6 | Por vigilar | `categoria_anterior` deja pasar una señal de categorías que el dueño no usa | Con 5 % de uso ajeno no se mide inflación, con 20 % es leve y con 50 % sube a ≈0,65. En los datos reales es como máximo 1,6 % | Volver a medir al congelar: ya se cargó el catálogo (M1). Excluir sesiones completas mejora solo el caso extremo y mete otro sesgo |
| M7 | Por vigilar | `Features.kt` ya existe y coincide con los 128 vectores de Juan (< 1e-4, #107, en el CI desde el 08/11), pero falta el recorrido completo | Juan preparó [100 casos sintéticos y 128 vectores](../ml/paridad/FEATURES.md) desde eventos | Probar eventos → variables en Kotlin → puntaje (#43) |
| M11 | Por vigilar | El reparto 16/7/7 estabiliza el FRR, pero Isolation Forest paga el recorte: su FAR sube de 0,39 a 0,48 frente al reparto 21/7/2 | 6 semillas y un dueño, solo con datos sintéticos muy separables | Repetir con datos reales al congelar (Juan) |


## Riesgos aceptados

| ID | Riesgo | Por qué se acepta | Cómo se mitiga |
|---|---|---|---|
| S5 | `ml/` no mira los consentimientos: lo capturado antes de revocar sigue en el dataset | Decisión E (06/11): revocar corta desde esa fecha y lo anterior se conserva. El consentimiento `2026-11` y el contrato lo dicen | Lo nuevo no llega, porque `fn_publicar_evento` lo rechaza. `paradas` ya no borra al revocar (#73). Solo el retiro borra |
| S7 | `main` y `recoleccion` no tienen protección: un push a `recoleccion` publica la APK a todos | Decisión G (06/11): GitHub responde 403 en este plan, y la cuenta institucional usa otro correo | Regla del equipo: solo por PR y avisando antes al grupo |
| S8 | El servidor depende de la sesión de Elvis: Docker arranca al iniciarla y el respaldo solo corre con ella abierta | Decisión I (06/11): basta con entrar tras cada reinicio | Los eventos esperan en el outbox; `Fallas conocidas` en [infra/README](../infra/README.md) |

## Resueltos

| ID | Hallazgo | Solución | Cómo se validó |
|---|---|---|---|
| S14 | La cobertura que decide quién es válido se contaba por la hora de llegada al servidor, no por la del evento. Android manda en tandas (M15), así que medía cada cuánto habla el celular: con el 70 % habrían quedado fuera P04, P01 y P22 sin que les faltaran datos | Cuenta por la hora del evento, acotada a [llegada − 7 días, llegada + 5 min]; las alertas revisan anteayer, porque el 1 % llega más de 23,6 h tarde; y `calidad_svc.recalcular` reconstruyó el historial ([#131](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/131)). Desplegado y aplicado el 08/11 | 7 de 7 mutaciones detectadas. Antes de aplicarlo, el recálculo sin `--aplicar` dio las mismas cifras que el cálculo hecho a mano. Después, por día completo: P04 de 40 % a 84 %, P01 de 9 % a 64 %, P11 de 4 % a 34 %. P11 sí tiene un problema real de captura |
| S15 | Al retirarse un participante, la ingesta borraba su fila de `modelos`, pero nadie borraba su ONNX del bucket: un derivado de sus datos se habría quedado ahí. Latente: todavía no hay modelos publicados | El consumidor de `registro.q` borra la carpeta `modelos/<participante>/` con `participante.retirado` y comprueba que quedó vacía; si no, el evento vuelve a la cola (08/11) | `test_registro.py`: borra solo la carpeta de esa persona, y un borrado fallido se reintenta. Sin el borrado o sin la comprobación, las pruebas fallan |
| S4 | `historial.q`, `contexto.q` y las otras colas v1 acumulaban eventos sin consumidor, con coordenadas, y el retiro no los alcanzaba | Borradas las 8 el 08/11. Antes se aplicó en la PC, con las funciones de la ingesta, el único evento que solo estaba en `historial.q`: un `sesion.terminada` de P11 (28/10) que la ingesta había marcado procesado sin aplicarlo el 01/11, antes de que existiera la copia cruda | Cada tipo de evento tiene una cola v2, y el relay no falla con un mensaje sin ruta (`on_return_raises=False`). Se leyeron los 18 032 mensajes sin confirmarlos: todos tenían copia en la PC, salvo 27 `calidad.alerta` (no se guardan, por diseño) y esa sesión. La reparación se probó antes en una base desechable, dos veces seguidas: la segunda no cambia nada. Después: la sesión cerrada con 98 s, 0 eventos procesados sin copia en toda la PC, y Supabase = PC (7403) |
| S13 | Un participante podía abrir simulacros en cualquier día: P15, P21 y P22 abrieron 4 en su día 1 o 2 probando la app, y el de P21 (60 min) habría entrado a `prueba_B` como si fuera de un impostor | `0021`: con sesión de participante, solo se abre entre el día 24 y el día 30 ([#124](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/124)). Aplicada en dev y real el 08/11. Los 4 que ya existen los saca `ml/` (Juan, #42, pendiente) | 9 de 9 mutaciones. En real: ensayo con `ENSAYO`, función y trigger nuevos, y eventos de las 14:22:36 en la PC un segundo después |
| S11 | Un evento enviado durante el retiro sobrevivía, y la ingesta volvía a crear datos de un retirado (punto 6 de #90). Afectaba a todo envío que no fuera el primero | `0020`: trigger con `for no key update` (no `for share`: se trabaría con la `0019`). [#112](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/112). Aplicada en dev y real el 07/11 | Dos sesiones en `test_carrera_retiro.py`: sin el bloqueo o sin el trigger, las dos carreras fallan; sin la migración, falla `supabase/tests/20`. En real: ensayo con `ENSAYO OK`, trigger antes de `controlar_recoleccion`, y eventos de las 23:25:44 guardados en la PC a las 23:25:45 |
| O2 | El 07/11 a las 03:32 se borró `recoleccion`, la rama de producción, al pulsar *Delete branch* en un PR de `recoleccion` → `main`. Los participantes no lo notaron, pero no había desde dónde publicar la próxima APK | Restaurada en `f86d429` (el commit de la APK publicada) con el workflow APK apagado durante el push, para no publicar. Regla en el README y `vigilar-recoleccion.yml`: si se vuelve a borrar, encuentra el commit, intenta recrearla y siempre abre una issue, con los comandos para hacerlo a mano si GitHub no lo deja (403) | Ninguna ejecución de APK durante la restauración; la rama quedó en `f86d429`. Vigilante probado el 08/11 con borrados reales de `prueba/vigilante-recoleccion`. Con los workflows de `main`, la recreó sola en el mismo commit (#117). Con workflows distintos, que es el caso de `recoleccion`, GitHub respondió 403, el job salió en rojo y se abrió la issue urgente con el commit y los comandos (#118). Un borrado de otra rama se salta |
| S12 | La reducción del 31/12 no habría cumplido el consentimiento. `fn_reducir_precision_ubicaciones()` no tocaba los sobres del outbox (870 con 4 decimales en real el 08/11) ni `public.usos` (hoy sin coordenadas, pero la tabla las admite), y la función de la PC borraba entera la copia cruda (`ingesta.eventos`), sin la cual el barrido ya no puede limpiar el outbox. Además, nada llamaba a las funciones de la PC | `ingesta_svc/reduccion.py`: descubre toda columna `latitud`/`longitud` y todo JSON de las dos bases y redondea a cualquier profundidad, en una transacción por base que se deshace si queda algo. Antes del 31/12 se niega | Comparadas el 08/11 en una base desechable con 200 000 eventos: **A** (lo existente) dejó 19 776 sobres y 500 `usos` con 4 decimales y borró los 200 000 eventos; **B** (lista fija) dejó sin tocar 2 tablas nuevas; **C** (descubrimiento) cumplió todo en 22–30 s; **D** (híbrida) igual que C, sin ser más rápida. Un control que trunca en vez de redondear lo detectó la prueba de valores en las 9 tablas. Se eligió C. Pruebas en `test_reduccion.py`, con 7 mutaciones |
| M3 | `evaluar_todos` incluía dueños sin la validez exigida y los promediaba | [Filtro por 28 días y 70 %](VALIDEZ_PARTICIPANTES_JUAN.md), cobertura exportada de calidad, motivos y modo exploratorio separado. Hay que volver a extraer el dataset real | 25 casos nuevos y 17 defectos deliberados detectados; consulta sintética y recorrido parquet–evaluador. Sin consultas a bases desplegadas |
| S3a | `infra/.env` y los respaldos daban permiso de modificación a todas las cuentas locales | El 04/11 quedaron solo para Elvis, `SYSTEM` y administradores. Las otras cuentas no son administradoras. Comandos en [infra/README](../infra/README.md) | Respaldo real y `docker compose config` correctos después del cambio |
| S1 | El retiro dejaba el perfil (edad, estado civil, ingresos y ocupación), las apps críticas y otras tablas, y no llegaba a los parquet | La ingesta borra todo salvo `participantes` y `consentimientos`; cada extracción borra al retirado. Una prueba falla si aparece una tabla sin destino decidido. [#75](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/75), desplegado el 07/11 | De punta a punta: función de la app → outbox → relay → RabbitMQ → ingesta |
| S2 | La copia de la app dejaba fuera el historial: la PC tiene 701 usos, Supabase 10 | Comando que junta la nube y la PC, y un aviso en la copia de la app, sin APK. [#75](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/75) y `0016`, en real desde el 07/11 | 17 de 17 mutaciones; en datos reales, los conteos de P02 coinciden con una consulta independiente |
| S6 | Con su propia sesión, un participante podía abrir simulacros sin aceptarlos, fecharlos 30 días atrás o estirarlos, y un retirado podía seguir escribiendo | Triggers en `0017`, en real desde el 07/11. La reconciliación de ingesta sigue igual. [#76](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/76) | 19 de 19 mutaciones; ensayo en dev sin dejar rastro. **Falta probarlo en un celular** |
| S9 | `lpad` recorta: el participante 100 recibiría `P10`, chocaría y su cuenta no se crearía. Cada intento consume un número | `0017`. [#76](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/76) | Mutación detectada. Apareció por repetir las pruebas |
| S10 | `anon` y `authenticated` tenían `TRUNCATE`. No se podía usar: no inician sesión y la API no lo ofrece | Se quita en `0017`, por si eso cambia. [#76](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/76) | Mutación detectada; en real, `has_table_privilege` da falso desde el 07/11 |
| M1 | El catálogo real tenía solo 9 apps: WhatsApp e Instagram caían en `redes`, el 66 % de los usos. `mensajeria`, `correo` y `navegador` no podían aparecer nunca | `0018` carga 16 apps comunes, sin marcarlas como críticas. Sin APK. [#93](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/93), en real desde el 07/11 | Paquetes verificados en Google Play Perú; en real, 25 apps y siguen 9 críticas |
| M4 | Con `NaN`, varios modelos devuelven `NaN`, y compararlo con un umbral siempre da falso: el launcher dejaría pasar | `PoliticaProteccion.nivel` lo trata como riesgo alto, solo en dev (Steven) | Prueba en `PoliticaProteccionTest` |
| M8 | El bosque real pesaba de 17 a 31 MiB y no se podía publicar. Las pruebas usaban uno de 7 árboles | 100 árboles y profundidad 12: hasta 3,5 MiB. **Costo:** en dev, con un dueño, LTM bajó de 0,913 a 0,864 (T y LT, sin baja); no es concluyente. [#77](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/77) | Prueba con la configuración real |
| M9 | El código dice `bosque` y el contrato solo acepta `random_forest`: publicarlo habría fallado | `exportar` devuelve `familia` con el valor del contrato. [#77](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/77) | Prueba contra el JSON Schema |
| M10 | 11 reglas de la evaluación sin ninguna prueba, entre ellas el corte en hora de Lima y el rechazo de una paridad mala | Pruebas nuevas, más el control nulo en `test_controles.py`. [#77](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/77) | 46 mutaciones; solo sobrevive una, equivalente |
| O1 | La ingesta estuvo trabada de 13:33 a 18:17 del 06/11 con el contenedor *healthy*: el broker había cancelado el consumidor y nadie atendía ese aviso | El servicio muere al recibirlo y Docker lo reinicia. [#91](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/91), desplegado el 07/11. Por qué lo canceló el broker sigue sin demostrarse | 2 pruebas de integración, también tras reconectar. La PC cuadró con el outbox: sin pérdida |
| M12 | Volver a la consulta anterior de `participantes` apagaba en silencio el recorte de P11: no fallaba ninguna prueba | `test_la_consulta_trae_lo_que_el_recorte_y_el_retiro_necesitan`. Apareció al resolver un conflicto de #97 | Las dos columnas, mutadas por separado: la prueba falla |

## Descartados tras probarlos

| Sospecha | Por qué se descartó |
|---|---|
| Fuga de información en el pipeline | Control nulo con datos inventados: AUC de 0,50 a 0,52 en 7 algoritmos y 3 grupos |
| Supervisados con AUC bajo 0,5 en dev (árbol 0,36) | Era ruido. Con 30 repartos y las dos mitades como dueño: árbol 0,507, kNN 0,495, regresión logística 0,497, MLP 0,470 (error estándar ≈0,012) |
| `for share`, como sugería la auditoría, para cerrar la carrera del retiro (S11) | Cierra la carrera: las pruebas pasan con él. Pero desde la `0019` el primer envío hace `update participantes`, y dos primeros envíos simultáneos tomarían el bloqueo compartido y se trabarían entre sí. Se usa `for no key update`, que los pone en fila |
| La identidad de la app influye en el modelo | Cambiar paquete y hash deja la matriz idéntica; ninguna variable los usa |
| El modelo o los umbrales ven el futuro | Alterar los días de prueba no cambia ningún umbral |
| Secretos en git o en la APK | Árbol e historial sin secretos reales; la APK publicada solo lleva la clave pública |
| Registro abierto | `disable_signup` activado en dev y en real (comprobado el 07/11 en `/auth/v1/settings`) |
| Acceso externo con la clave pública | `anon` rechazado en todas las tablas privadas y las funciones; solo lee `app_config`, a propósito, y descarga la APK |
| Un participante lee datos de otro | Aislamiento correcto en lectura y escritura |
| El hash de apps se puede revertir | Lleva una sal aleatoria por instalación que no se envía |
| Coordenadas con más de 4 decimales | 0 de 141 ubicaciones del outbox |
| Puertos expuestos | Todos en `127.0.0.1`, y el servicio de Python no corre como root |
| El respaldo no sirve | El del 04/11 se restauró completo en un contenedor desechable: 646 eventos. El del 07/11 tiene los mismos 6130 eventos que la base a esa hora, leído sin restaurar |
| Dependencias vulnerables | Sin vulnerabilidades conocidas en Python (`pip-audit`) ni en 127 paquetes de Dart (OSV). Sin revisar: Gradle |
| Robo de la PC | Elvis confirmó que no sale de su casa. BitLocker queda como mejora opcional |
| La APK del 07/11 no se publicó bien: pesa exactamente lo mismo que la del 06/11, en las dos arquitecturas | Coincidencia. Huellas distintas, y su `libapp.so` trae `recoleccion_terminada` y `2026-11`, sin `2026-10` y sin ONNX |
| La función de `0019` en dev difiere de la del repositorio | Solo por los saltos de línea: entraron al pegarla en el SQL Editor. El cuerpo es idéntico |

## Sin probar todavía

- **El corte en la versión de los participantes.** Se probó con la APK dev y un cambio temporal; se verá en real el 02/12. El rechazo tampoco se observó directamente: se deduce de los 0 eventos y de que la app se pausó sola.
- **El corte en otras marcas:** se probó en un solo celular.
- Descarga de modelos en el celular: aún no existe. El PIN sí, solo en dev.
- Latencia en un celular de gama media. En la PC va de 0,02 a 9 ms por fila, con una meta de 100 ms en el celular.
- Política de contraseñas de Auth: no se puede leer con las herramientas que hay.
- Resultados de los modelos: con 2 a 10 días por persona, las métricas de esta tanda solo sirven de control.
- **Escenario C, persona cercana en el mismo lugar** (PLAN §3.1, desde el 10/11): ningún simulacro lo cubre. La literatura anticipa detección baja, porque un familiar en casa comparte el lugar y la hora: el esquema por ubicación fue el peor de seis en Khan et al. (2014), y Kayacık et al. (2014) advierten lo mismo. Se declara como limitación; no se mide.
- **H1 puede salir nula.** En Parate et al. (2013), la secuencia de apps ya contenía el lugar, y la ubicación casi no mejoró la predicción (80,85 % → 81,10 %). Aquí `categoria_anterior` y la posición en la sesión pueden cumplir ese papel. Se reporta la diferencia de AUC aunque sea cero o negativa.

## Cómo repetirlo

```bash
cd ml && uv run python -m pytest tests            # incluye el control nulo y los límites de los modelos
cd backend && uv run pytest                       # unitarias
bash backend/tests_integracion/levantar.sh        # retiro y copia de punta a punta
bash supabase/tests/ejecutar.sh                   # permisos, simulacros, retirados y corte
```

Al congelar el dataset hay que repetir M2, M6, M11 y la comparación del bosque de M8.

**Probar el corte en un celular.** La APK dev envía `origen: prueba`, y el corte solo actúa sobre `real`: sin más, ni se fija el día 1 ni llega el rechazo. Solo en dev y para una cuenta:

1. Cambiar `fn_controlar_recoleccion` para que los eventos de `prueba` de esa cuenta cuenten como reales. Ensayarlo antes en una base desechable, y guardar la huella `md5(pg_get_functiondef(...))`.
2. El siguiente envío debe fijar el día 1, y Estado debe mostrar el último día.
3. Mover `inicio_recoleccion` 31 días atrás y **no abrir la app**. Tras una tanda, al abrirla debe decir «La captura está en pausa», sin envíos desde entonces. Android puede retrasar las tandas si el celular está quieto.
4. Actualizar Estado con el inicio todavía atrás: debe decir que la participación terminó, sin «Reanudar».
5. Restaurar la función, comparar la huella y vaciar `inicio_recoleccion`. La captura no vuelve sola: hay que pulsar **Reanudar**.

## Registro

| Fecha | Qué se hizo |
|---|---|
| 04/11/2026 | Escaneo de seguridad, permisos, retiro, copia, simulacros y modelos. PR #75, #76 y #77. Se restringieron los permisos de `.env` y de los respaldos |
| 06/11/2026 | Ingesta trabada por un consumidor cancelado (O1). Comparación de repartos con 6 semillas (M11). Mutaciones del corte: servidor, app y `ml/`. Prueba conjunta de todos los PR |
| 07/11/2026 | Despliegue de `backend` y `relay`. Corte probado en un celular real con dev. `0016`–`0019` ensayadas y aplicadas en real. APK `f86d429` publicada, inspeccionada y comprobada con P02. Respaldo comparado con la base |
| 08/11/2026 | CI de Juan desde el repo del equipo (Juan, #121): la rama `juan/ci-repo-equipo` disparó `ML` sola por `pull_request` y pasó ([ejecución](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/actions/runs/42451934365)), sin `workflow_dispatch`, sin rama temporal y sin cambiar los workflows. El flujo quedó en [ml/README.md](../ml/README.md#ramas-de-juan-y-ci-del-repositorio-del-equipo) |
| 08/11/2026 | Ventana de simulacros (`0021`): 9 mutaciones detectadas, tras descartar una primera corrida en la que la suite fallaba siempre (Python llamaba al `bash` de WSL). Se borraron 7 colas v1 después de leer sus 18 032 mensajes sin confirmarlos y compararlos con la PC. Medidas en la PC: actividad desconocida (M13), apps críticas al día y aperturas en movimiento, que decidieron un solo par de umbrales (H) |
| 08/11/2026 (tarde) | Registro de modelos y motor de política. Mutaciones: 14 de 15 en el registro; la que faltaba, una fila vieja con otro `sha256` que se daba por publicada, quedó cubierta con una prueba nueva. Una prueba de integración fallaba en 2 de 3 corridas por cómo estaba escrita (un iterador en el canal del publicador): se reescribió con `get` en canales propios. En el CI, el paso «El lanzador arranca y se detiene limpio» atrapó que, sin credenciales de Storage, el consumidor del registro moría y el lanzador detenía a todos, la ingesta incluida: ahora las pide con el primer retiro. La primera prueba local de esto pasaba también con el error (solo miraba que el proceso no terminara): se rehízo para exigir que el lanzador anuncie `registro_modelos` y siga vivo, y falla sin el arreglo. Motor: 16 mutaciones detectadas o equivalentes. Mediciones en la PC que llevaron a M15, S14 y las decisiones J y K |
| 10/11/2026 | Reporte visual para el profesor (`infra/reporte`). Con los datos de la PC y de Supabase real, en solo lectura, se volvió a medir M15 en días completos: el muestreo bajo se concentra en P01, P11 y P22. Al armarlo se descartaron dos cuentas que daban mal: la cobertura con el día 1 y los dos últimos días (56 % de media, contra 66 % en días completos, porque esos días están incompletos) y la ubicación de `ingesta.usos.latitud`, vacía en las 9790 aperturas porque, como la actividad en M13, la app no la manda con el uso (el contrato la deja opcional y `ml/` la asocia aparte). La ubicación al abrir una app se cruza con `paradas.puntos` en los 15 min previos, la misma regla de M15 |
| 10/11/2026 (noche) | Revisión de la literatura para las consultas del docente. Los 9 resúmenes recibidos (y su `.bib`) tenían autores mal atribuidos y fuentes que no sostenían lo citado: se descartaron, y cada cifra citada se tomó del texto completo del artículo que la reporta (25 referencias en el informe). Salió el escenario C y el contrapunto a H1 (Sin probar todavía), y [SUSTENTO_DECISIONES.pdf](entrega/SUSTENTO_DECISIONES.pdf) con el sustento de cada decisión. No se pudo comprobar la cifra de Cheng et al. que cita PLAN §9.6 |
