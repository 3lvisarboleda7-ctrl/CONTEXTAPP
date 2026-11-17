# Revisión de Juan del #125, desde ML

17/11/2026. Revisión sobre el código de `main` en `2461dc3` y sus contratos
actuales. #125 ya estaba fusionado; no se aprobó ni se aplicó una migración
durante esta revisión. Esta nota no sustituye la prueba SQL de Elvis.

## Conformidad del modelo

La opción 2 del #96 es compatible con los siete algoritmos de ML: puntaje
crudo no negativo, sin tope en 1, umbrales P95/P99 en la misma escala y una
sola pareja por modelo. Un puntaje no finito se representa como `null` en el
evento; no se serializa NaN como número JSON. El modo sombra/pausado permite
registrar lo que habría sucedido sin aplicar PIN u ocultamiento.

`modelo.publicado.v1` y el manifiesto permiten umbrales superiores a 1;
`random_forest` es el nombre del bosque en el contrato. `exportar_carpeta`
verifica escala no negativa/finita, orden de umbrales, hash, tamaño y paridad.
El campo `sha256` se conserva al escribir el modelo con la función compartida
de backend. La migración propone bucket privado y lectura por carpeta propia,
consistente con el uso de [políticas de Storage de Supabase](https://supabase.com/docs/guides/storage/security/access-control).

## Evidencia y límite de esta revisión

- `contracts/validar.py`: 14 schemas de evento válidos; 23 ejemplos válidos,
  24 inválidos y 8 ejemplos de manifiesto pasan sus comprobaciones.
- Se leyó `0022_puntaje_y_modelos.sql`, su suite `22_puntaje_y_modelos.sql`,
  los contratos, el exportador, el lector de manifiestos y la escritura
  compartida del modelo. No se alteró ninguno de esos contratos o servicios.
- No hay Docker/Postgres de pruebas disponibles en esta máquina: **la suite
  SQL y la integración con Supabase/Storage no se ejecutaron aquí**. Tampoco
  se consultaron las bases reales ni se aplicó `0022`.

## Texto preparado para el equipo

> Elvis, revisé #125 desde la parte de ML. Conforme con conservar el puntaje
> crudo sin máximo en 1 y los umbrales P95/P99 en la escala de cada modelo;
> es compatible con kNN, autoencoder y los demás. Los contratos y ejemplos
> pasan. No he aplicado `0022` ni repetido la suite SQL aquí: falta confirmar
> esa validación contigo y hacer el ensayo de modelo → registro → launcher
> en dev con Steven. La entrega ONNX/manifiesto queda conectada en el nuevo
> pipeline de Juan, con controles de paridad y tamaño.

El texto está preparado, **no fue publicado como comentario ni como aprobación
de producción**. Si la base tiene filas nuevas desde que se escribió la
migración, Elvis debe revisar la precondición de añadir `sha256 not null` antes
de aplicarla; no se infiere su estado actual de lo que decía el PR del 08/11.
