# Primera entrega de Juan: estado y comprobaciones

Preparado el **11/10/2026** para el martes **13/10/2026**, según PLAN §14.1. Esta hoja distingue trabajo redactado de validación en celulares y aplicación de cambios.

| Tarea | Avance | Pendiente para cerrar |
|---|---|---|
| J1: alcance | [Documento completo](ALCANCE.md), con PDF A4 de una página revisado visualmente | Lectura final del equipo y llevarlo a clase |
| J2: guía | [Borrador](GUIA_INSTALACION.md), siete pasos y batería por cuatro marcas; PDF A5, media hoja A4 | APK v0, enlace/QR, capturas y prueba en los tres celulares |
| J3: catálogo | [Nueve apps](CATALOGO_APPS_CRITICAS.md) con paquetes contrastados en Google Play; archivo SQL y prueba preparados | Confirmación ADB de cada paquete; revisión y aplicación en dev por Elvis |
| J4: Python | Copia local del fork; dependencias instaladas con el lockfile; pytest ejecutado | Windows bloquea DLL en parte de las dependencias: falta completar la comprobación de imports |
| J5: bibliografía | [24 referencias académicas](BIBLIOGRAFIA.md) cotejadas por título, autores e identificador, más normativa y documentación oficial | La revisión de métodos de cada artículo corresponde al desarrollo del estudio |

## Comprobación de SQL

Se aplicaron en una base en memoria las diez migraciones existentes y la nueva carga del catálogo. Pasaron las **once suites** de `supabase/tests/`, incluidas las de seguridad y privacidad y la nueva `11_catalogo_inicial.sql`.

- Se comprobó la repetición del SQL: quedan nueve filas, sin duplicados.
- Se cambió a propósito la criticidad de Yape: la prueba nueva falló como debía.
- La prueba `03_catalogo_apps.sql` limpia sus filas dentro de `BEGIN`/`ROLLBACK`, para que el catálogo inicial no rompa sus conteos de ejemplo.

Esta comprobación usa **PGlite 0.5.8, PostgreSQL embebido**, con roles y un esquema `auth` mínimo que reproducen los requisitos de las pruebas. No comprueba la integración HTTP de Supabase ni sustituye la ejecución del CI con su imagen de Postgres o la revisión en dev. No se aplicó el SQL a ningún proyecto remoto.

## Entorno de Python

`uv sync --locked` instaló las dependencias de `ml/` conservando `uv.lock`. El Python 3.12 descargado encontró bloqueos de DLL; se recreó el entorno con el Python 3.12.14 ya disponible en la computadora. La instalación terminó, pero la comprobación completa sigue pendiente: el Control de aplicaciones de Windows bloqueó DLL de pandas, psycopg y, en una ejecución, scipy/scikit-learn y skl2onnx. El error observado dice «Una directiva de Control de aplicaciones bloqueó este archivo».

Se pudieron importar, entre otras, numpy, pyarrow, matplotlib, ONNX, ONNX Runtime y torch. No se modificaron las políticas de Windows ni se cambió el lockfile para ocultar el problema.

Desde `ml/`, se ejecutó `uv run python -m pytest tests`: pytest inició correctamente y recogió **0 pruebas**, porque la carpeta solo contiene `.gitkeep`. Esto no significa que el pipeline de ML haya pasado pruebas: todavía no está implementado.

En una computadora donde Python y las DLL estén permitidos, las comprobaciones para J4 son:

```powershell
cd ml
uv sync --locked
uv run python -c "import sklearn, pandas, scipy, psycopg, skl2onnx, onnxruntime, torch; print('Imports de ML OK')"
uv run python -m pytest tests
```

Un bloqueo por la política del sistema debe resolverse con el responsable de la computadora o con un entorno autorizado; esta entrega no exige desactivar controles de seguridad.

## Coordinación antes del martes

1. Steven facilita la APK v0 y los pasos reales por marca; Juan ajusta y prueba la guía.
2. Juan confirma los paquetes del catálogo con ADB; Elvis revisa el SQL, comprueba el CI y lo aplica primero en dev.
3. Los tres leen el consentimiento que prepara Elvis y prueban la captura durante la noche del lunes 12.
4. El martes comprueban que llegaron datos y llevan alcance y guía impresos, junto con el consentimiento.
