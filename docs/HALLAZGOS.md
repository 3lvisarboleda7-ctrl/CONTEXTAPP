# Pruebas, hallazgos y soluciones

Qué se probó, qué se encontró y cómo se resolvió. Solo entra un hallazgo que siguió en pie después de intentar demostrarlo; lo que se descartó también queda anotado, para no volver a investigarlo. Las tareas que salen de aquí se marcan en [PENDIENTES.md](PENDIENTES.md).

Los números de este documento son conteos y métricas: nunca datos de participantes.

## Cómo se prueba

| Método | Qué responde |
|---|---|
| **Romper el código (mutaciones)** | ¿La prueba falla si la regla se rompe? Primero un control sin romper, y solo cuenta si la prueba informa `failed` |
| **Base desechable** | Corre el código real con la imagen de Supabase, sin tocar ningún proyecto |
| **Control nulo** | Si dueño e impostor se comportan igual, el AUC tiene que rondar 0,5. Otra cosa es una fuga de información, no un buen modelo |
| **Ensayo en dev** | Prueba una migración con el `auth.uid()` real, en una transacción que termina en error: no queda nada aplicado |
| **Contra datos reales** | Solo lectura. Los archivos temporales van en una carpeta con permisos restringidos y se borran al terminar. Solo se imprimen conteos |
| **Caja negra** | Lo que puede hacer un extraño con la clave pública de la APK |

## Abiertos

| ID | Gravedad | Hallazgo | Evidencia | Qué falta |
|---|---|---|---|---|
| S4 | Media | `historial.q` y `contexto.q` (v1) acumulan eventos sin consumidor, con coordenadas, y el retiro no los alcanza | `historial.q` pasó de 657 a 1927 mensajes en un día; no están en `definitions.json` | Borrarlas (Elvis) |
| S3 | Media | La PC tiene otras cuentas de Windows; una no exige contraseña ni tiene fecha de contraseña | `Get-LocalUser`. No se intentó entrar. Los permisos de archivos ya se corrigieron (ver Resueltos) | Poner contraseña o deshabilitarlas (Elvis) |
| S8 | Media | El servidor depende de la sesión de Elvis: Docker arranca al iniciarla y el respaldo solo corre con ella abierta | Configuración comprobada; no se reinició la PC. Los eventos esperarían en el outbox | Decidir si basta con avisarlo |
| S5 | Media | `ml/` no mira los consentimientos: lo revocado sigue entrando al dataset, aunque `0010` dice que deja de usarse. `paradas` (#73) sí lo borra | Lectura de `extraccion.py`. Hoy no afecta a nadie: no hay revocaciones vigentes | Decidir si revocar borra lo ya capturado |
| S7 | Media | `main` y `recoleccion` no tienen protección: un push a `recoleccion` publica la APK a todos | GitHub responde 403 en este plan | GitHub Pro, que suele venir con GitHub Education |
| M1 | Media | **El catálogo real tiene solo 9 apps** (7 de banca y 2 billeteras). Las demás usan la categoría que declara Android: WhatsApp e Instagram caen en `redes`, el 66 % de los usos. `mensajeria`, `correo`, `navegador`, `compras` y `autenticador` no pueden aparecer nunca. El consentimiento habla de «apps comunes» | Conteos en la PC y en `catalogo_apps`; `categoriaDesdeAndroid` en `catalogo.dart` | Decidir si se carga. No necesita APK, y sirve más cuanto antes |
| M2 | Por vigilar | El FRR de prueba sale de 14 % a 33 % en la mayoría de los modelos, contra el 5 % de diseño (el árbol da 0 % porque no discrimina) | Dev, un solo dueño (P05), 2 días de prueba: no es concluyente | Volver a medir al congelar |
| M3 | Baja | `evaluar_todos` promedia a todos, también a quien no es válido (28 días y 70 % de cobertura) | Lectura del código y PLAN §6.1 | Filtrar por validez (Juan) |
| M4 | Baja | Con `NaN`, regresión logística, MLP, kNN y autoencoder devuelven `NaN`, y compararlo con un umbral siempre da falso: el launcher dejaría pasar | ONNX Runtime. Python no genera `NaN`: 0 en los datos reales | Tratarlo como riesgo alto en el launcher (Steven) |
| M5 | Baja | El bosque difiere de Python hasta ≈1e-2 en casos aislados, porque ONNX usa `float32`; la meta es < 1e-4. Los otros seis dan como máximo 4e-6 | 1 o 2 de 20 000 vectores inventados; 3e-3 en datos reales | Tenerlo en cuenta si gana el bosque |
| M6 | Por vigilar | `categoria_anterior` deja pasar una señal de categorías que el dueño no usa | Con 5 % de uso ajeno no se mide inflación, con 20 % es leve y con 50 % sube a ≈0,65. En los datos reales es como máximo 1,6 % | Volver a medir al congelar, sobre todo si se carga el catálogo. Excluir sesiones completas mejora solo el caso extremo y mete otro sesgo |
| M7 | Por vigilar | Falta `Features.kt` | Solo hay un `.gitkeep`: la paridad desde los eventos no se puede probar aún | Se prueba cuando exista |

## Con solución en un PR, sin fusionar

| ID | Hallazgo | Solución | Cómo se validó | PR |
|---|---|---|---|---|
| S1 | El retiro dejaba el perfil (edad, estado civil, ingresos y ocupación), las apps críticas y otras tablas, y no llegaba a los parquet | La ingesta borra todo salvo `participantes` y `consentimientos`; cada extracción borra al retirado. Una prueba falla si aparece una tabla sin destino decidido | De punta a punta: función de la app → outbox → relay → RabbitMQ → ingesta | [#75](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/75) |
| S2 | La copia de la app dejaba fuera el historial: la PC tiene 701 usos, Supabase 10 | Comando que junta la nube y la PC, y un aviso en la copia de la app, sin APK | 17 de 17 mutaciones; en datos reales, los conteos de P02 coinciden con una consulta independiente | [#75](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/75) |
| S6 | Con su propia sesión, un participante podía abrir simulacros sin aceptarlos, fecharlos 30 días atrás o estirarlos, y un retirado podía seguir escribiendo | Triggers en `0017`. La reconciliación de ingesta sigue igual | 19 de 19 mutaciones; ensayo en dev sin dejar rastro. **Falta probarlo en un celular** | [#76](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/76) |
| S9 | `lpad` recorta: el participante 100 recibiría `P10`, chocaría y su cuenta no se crearía. Cada intento consume un número; el real va en 19 | `0017` | Mutación detectada. Apareció por repetir las pruebas | [#76](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/76) |
| S10 | `anon` y `authenticated` tenían `TRUNCATE`. No se podía usar: no inician sesión y la API no lo ofrece | Se quita, por si eso cambia | Mutación detectada | [#76](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/76) |
| M8 | El bosque real pesaba de 17 a 31 MiB y no se podía publicar. Las pruebas usaban uno de 7 árboles | 100 árboles y profundidad 12: hasta 3,5 MiB. **Costo:** en dev, con un dueño, LTM bajó de 0,913 a 0,864 (T y LT, sin baja); no es concluyente | Prueba con la configuración real | [#77](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/77) |
| M9 | El código dice `bosque` y el contrato solo acepta `random_forest`: publicarlo habría fallado | `exportar` devuelve `familia` con el valor del contrato | Prueba contra el JSON Schema | [#77](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/77) |
| M10 | 11 reglas de la evaluación sin ninguna prueba, entre ellas el corte en hora de Lima y el rechazo de una paridad mala | Pruebas nuevas, más el control nulo en `test_controles.py` | 46 mutaciones; solo sobrevive una, equivalente | [#77](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/pull/77) |

## Resueltos

| ID | Hallazgo | Solución | Cómo se validó |
|---|---|---|---|
| S3a | `infra/.env` y los respaldos daban permiso de modificación a todas las cuentas locales | El 04/11 quedaron solo para Elvis, `SYSTEM` y administradores. Las otras cuentas no son administradoras. Comandos en [infra/README](../infra/README.md) | Respaldo real y `docker compose config` correctos después del cambio |

## Descartados tras probarlos

| Sospecha | Por qué se descartó |
|---|---|
| Fuga de información en el pipeline | Control nulo con datos inventados: AUC de 0,50 a 0,52 en 7 algoritmos y 3 grupos |
| Supervisados con AUC bajo 0,5 en dev (árbol 0,36) | Era ruido. Con 30 repartos y las dos mitades como dueño: árbol 0,507, kNN 0,495, regresión logística 0,497, MLP 0,470 (error estándar ≈0,012) |
| La identidad de la app influye en el modelo | Cambiar paquete y hash deja la matriz idéntica; ninguna variable los usa |
| El modelo o los umbrales ven el futuro | Alterar los días de prueba no cambia ningún umbral |
| Secretos en git o en la APK | Árbol e historial sin secretos reales; la APK publicada solo lleva la clave pública |
| Registro abierto | `disable_signup` activado en el proyecto real |
| Acceso externo con la clave pública | `anon` rechazado en todas las tablas privadas y las funciones; solo lee `app_config`, a propósito, y descarga la APK |
| Un participante lee datos de otro | Aislamiento correcto en lectura y escritura |
| El hash de apps se puede revertir | Lleva una sal aleatoria por instalación que no se envía |
| Coordenadas con más de 4 decimales | 0 de 141 ubicaciones del outbox |
| Puertos expuestos | Todos en `127.0.0.1`, y el servicio de Python no corre como root |
| El respaldo no sirve | El de hoy se restauró completo en un contenedor desechable: 646 eventos |
| Dependencias vulnerables | Sin vulnerabilidades conocidas en Python (`pip-audit`) ni en 127 paquetes de Dart (OSV). Sin revisar: Gradle |
| Robo de la PC | Elvis confirmó que no sale de su casa. BitLocker queda como mejora opcional |

## Sin probar todavía

- PIN y descarga de modelos en el celular: aún no existen.
- Latencia en un celular de gama media. En la PC va de 0,02 a 9 ms por fila, con una meta de 100 ms en el celular.
- Política de contraseñas de Auth: no se puede leer con las herramientas que hay.
- Resultados de los modelos: con 2 a 10 días por persona, las métricas de esta tanda solo sirven de control.

## Cómo repetirlo

```bash
cd ml && uv run python -m pytest tests            # incluye el control nulo y los límites de los modelos
cd backend && uv run pytest                       # unitarias
bash backend/tests_integracion/levantar.sh        # retiro y copia de punta a punta
bash supabase/tests/ejecutar.sh                   # permisos, simulacros y retirados
```

Al congelar el dataset hay que repetir M2, M6 y la comparación del bosque de M8.

## Registro

| Fecha | Qué se hizo |
|---|---|
| 04/11/2026 | Escaneo de seguridad, permisos, retiro, copia, simulacros y modelos. PR #75, #76 y #77. Se restringieron los permisos de `.env` y de los respaldos |
