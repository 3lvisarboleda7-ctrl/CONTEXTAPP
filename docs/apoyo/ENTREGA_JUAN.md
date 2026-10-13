# Primera entrega de Juan: estado y comprobaciones

**Actualización: 13/10/2026. Entrega: martes 13/10/2026.** Base de `main` del fork `jc2709/CONTEXTAPP`: `def12d6653810c587138f9e8fa2e2db912177346`. Criterios: [PLAN §14.1](../PLAN.md#141-orden-de-ejecución-domingo-11-y-lunes-12).

| Tarea | Disponible | Falta para cerrar el criterio del plan |
|---|---|---|
| J1: alcance | [Texto completo](../ALCANCE.md) y [PDF A4 de una página](../entrega/ALCANCE.pdf): objetivos, beneficios, límites y metas | Lectura del equipo e impresión |
| J2: guía | [Pasos de instalación y uso inicial](../GUIA_INSTALACION.md), [guía visual con las capturas](../entrega/GUIA_INSTALACION_PILOTO.pdf) y [15 capturas de Juan](EVIDENCIA_PILOTO_JUAN.md) en TECNO KJ5 / Android 13: envío manual y pausa documentados | Otros dos celulares; reinicio, ausencia de red y envío en segundo plano; comprobación de recolección antes de repartir |
| J3: catálogo | [Nueve paquetes](../CATALOGO_APPS_CRITICAS.md) y prueba SQL en `main`; las nueve filas críticas ya están cargadas manualmente en dev por Juan | Confirmación ADB; revisión y registro de la migración por Elvis; coordinar recolección |
| J4: Python | `uv sync --locked` completado; pytest inicia y recoge 0 pruebas mediante `uv run python -m pytest tests` | Comprobar imports de ML en un entorno autorizado: Windows bloquea algunas DLL locales |
| J5: bibliografía | [24 referencias académicas verificadas](../BIBLIOGRAFIA.md), ordenadas y con DOI/arXiv; fuentes oficiales | Preparada para esta entrega; lectura de métodos durante el estudio |

**El piloto está documentado parcialmente en un celular.** Se recibieron 15 capturas de Juan, desde ingreso hasta pausa, y se completó la [ficha](VERIFICACION_PILOTO.md) con evidencia visual y recepción en dev. [Informe de la prueba](EVIDENCIA_PILOTO_JUAN.md). No se da por validado el segundo plano ni los otros dos celulares.

## Qué proyecto de Supabase utilizar

| Proyecto del dashboard | Referencia | Uso |
|---|---|---|
| [contextapp dev](https://supabase.com/dashboard/project/lkuetwpkobgjukeekkyq) | `lkuetwpkobgjukeekkyq` | Desarrollo y pruebas del equipo; APK **ContextApp Dev** |
| [contextapp](https://supabase.com/dashboard/project/yjzbktkovfjwdsxdmhst) | `yjzbktkovfjwdsxdmhst` | Recolección del estudio; APK **ContextApp** |

Juan prepara y verifica el catálogo. Elvis revisa y aplica primero en dev y después en recolección, según [supabase/README.md](../../supabase/README.md#proyectos). Los eventos de desarrollo deben llevar `origen: prueba` y quedar excluidos del dataset del estudio.

## Actualización del piloto: 13/10

- **Capturas de Juan:** 15 imágenes revisadas. Acceso de uso activado, «Sin restricciones» y «No optimizado» para batería, pausa por desuso desactivada, último envío mostrado y captura en pausa. Perfil desactivado, sin atribuirle un formulario completado.
- **Celular:** TECNO KJ5, API 33 (Android 13), flavor dev, confirmado mediante los metadatos del participante correspondiente a las imágenes. Versión visible: 1.0.0-dev. No se publica correo ni código de participante.
- **Recepción de esta cuenta:** cuatro eventos de consentimiento, uno de inicio de sesión, uno de ubicación y uno de fin de sesión. Inicio/ubicación recibidos a las 10:35:03 y fin a las 10:35:33 del 13/10, hora de Lima. Sin coordenadas en la documentación.
- **Yape, comprobación aparte:** el evento `seq = 871` contiene `com.bcp.innovacxion.yapeapp` y `esCritica = true`, pero corresponde a otra cuenta de prueba. No se mezcla con la cuenta de las 15 capturas.
- **Catálogo de dev:** nueve filas, todas críticas, tras la carga manual realizada por Juan en SQL Editor. El historial mantiene `0001` a `0013` sin la migración del catálogo: registrar su aplicación con la CLI queda pendiente.
- **Límites:** estas pruebas no acreditan envío sin abrir la app, recuperación tras reinicio o falta de red, eventos de movimiento, validación ADB ni instalación en otros celulares. La publicación de recolección y el consentimiento completo conservan su estado pendiente de comprobación.

Las consultas remotas fueron de lectura; la carga manual del catálogo la realizó Juan. La [guía visual](../entrega/GUIA_INSTALACION_PILOTO.pdf) reúne pasos y capturas, con credenciales y códigos ocultados. Las observaciones del 12/10 se conservan debajo como antecedentes.

## Antecedentes comprobados el 12/10

- **Dev:** nombres y referencias de ambos proyectos confirmados mediante la conexión de Supabase. Dev tiene las migraciones `0001` a `0013`, pero no `20261012043605_catalogo_inicial_apps_criticas`. Una consulta de lectura de los nueve paquetes devolvió **0 filas**: el catálogo aún no está aplicado allí.
- **Repositorio original, consultado sin modificar:** existe [la release main-latest](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/releases/tag/main-latest), con APK arm64 (22 103 668 bytes) y armeabi-v7a (19 512 766 bytes). La [compilación APK sobre def12d6](https://github.com/3lvisarboleda7-ctrl/CONTEXTAPP/actions/runs/38306587280) terminó correctamente. El workflow de `main` compila el flavor **dev**. La release tiene una fecha de creación antigua porque se reutiliza; la ejecución citada identifica la compilación revisada.
- **Descarga pública de dev:** HTTP 200, tipo APK, tamaño de 22 103 668 bytes. Confirma disponibilidad del archivo, sin acreditar instalación ni captura.
- **Recolección:** en el original se observaron las ramas `main` y `arbol1/arrancar-parar`, sin `recoleccion`, y una sola release `main-latest`. El enlace fijo de recolección respondió HTTP 400; el cuerpo indicó `404 / NoSuchKey / Object not found`. Falta publicar y comprobar esa variante.
- **Consentimiento:** aún contiene responsable y correo pendientes de completar por Elvis.
- **Celulares:** sin confirmación de instalación, pruebas de permisos, paquetes con ADB ni recepción nocturna de los tres integrantes.

Descargas definidas por el plan:

- [Dev, arm64: disponible en la comprobación](https://lkuetwpkobgjukeekkyq.supabase.co/storage/v1/object/public/apk/main/ultima/ContextApp-main-arm64-v8a.apk). Para otras arquitecturas, revisar los archivos de la release del original.
- [Recolección, arm64: pendiente en la ruta comprobada](https://yjzbktkovfjwdsxdmhst.supabase.co/storage/v1/object/public/apk/recoleccion/ultima/ContextApp-recoleccion-arm64-v8a.apk).

**Puede empezarse el piloto con dev y cuentas de dev.** Seleccionar ContextApp Dev en los ajustes y reanudar la captura de prueba si está en pausa. Para distribuir a participantes, Elvis publica y verifica ContextApp de recolección y su QR. Las observaciones corresponden al 12/10; repetir después de publicar o aplicar cambios.

## Evidencia de SQL en GitHub

El workflow [Pruebas SQL, ejecución 38252995844](https://github.com/jc2709/CONTEXTAPP/actions/runs/38252995844), asociado al commit `9a92901f8be50243e5b3c2ce4cf72fbe8938c6d5`, terminó correctamente. Se confirmó el éxito del trabajo «Migraciones y pruebas SQL» y del paso «Aplicar migraciones y correr las pruebas». Es evidencia de la integración anterior de la primera entrega; no se presenta como una ejecución nueva sobre `def12d6`.

La comprobación local anterior en PGlite 0.5.8 pasó once suites sobre las migraciones disponibles entonces; también verificó que repetir la carga deja nueve filas y que cambiar la criticidad de Yape hace fallar la prueba. Esa evidencia histórica no sustituye el CI con Postgres de Supabase ni la validación en dev. En esta actualización documental no se modificaron ni se aplicaron migraciones remotas.

## Entorno de Python (J4)

El 12/10 se repitió `uv sync --locked --offline` desde `ml/`: resolución y auditoría completadas con el lockfile vigente. Entorno local: Python 3.12.14 y pytest 9.1.1.

`uv run python -m pytest tests` inició pytest y recogió **0 pruebas**, con código de salida **5**: la carpeta solo contiene `.gitkeep`. El comando con módulo usa el mismo pytest del entorno y evita el error «Failed to canonicalize script path» observado con `uv run pytest` en esta instalación de uv para Windows. No se añadieron pruebas vacías para producir un resultado verde.

Las dependencias están instaladas, pero Windows bloquea DLL usadas por pandas, psycopg, scikit-learn y skl2onnx. Mensaje observado: «Una directiva de Control de aplicaciones bloqueó este archivo». Se importaron, entre otras, numpy, pyarrow, matplotlib, ONNX, ONNX Runtime y torch. No se cambió `uv.lock` ni se desactivaron políticas de Windows.

Para comprobar J4 en una computadora con esas DLL autorizadas:

```powershell
cd ml
uv sync --locked
uv run python -c "import sklearn, pandas, scipy, psycopg, skl2onnx, onnxruntime, torch; print('Imports de ML OK')"
uv run python -m pytest tests
```

El código 5 es esperable mientras no haya pruebas; los errores de importación sí requieren resolver el entorno. Modelos, limpieza y paradas corresponden a las semanas siguientes.

## Orden para completar la entrega

1. **Elvis:** completar contacto del consentimiento y facilitar cuentas de dev para empezar el piloto. Publicar y comprobar recolección antes de generar el QR para participantes.
2. **Juan + Steven:** completar las pruebas en los otros dos celulares y los ensayos de segundo plano, reinicio y falta de red. La prueba manual de Juan ya está documentada.
3. **Juan:** confirmar los nueve paquetes con ADB. **Elvis:** revisar y registrar la migración del catálogo que Juan cargó manualmente en dev, y coordinar recolección.
4. **Equipo:** realizar la captura nocturna y comprobar la recepción. Juan completa la ficha y actualiza J2/J3 con evidencia.
5. **Juan:** llevar alcance y guía impresos y coordinar el consentimiento de Elvis. Repetir imports de ML en un entorno autorizado si continúa el bloqueo local.
