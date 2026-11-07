# 0004. Enviar coordenadas al servidor, a 4 decimales y en una tabla restringida

- **Estado:** Aceptada. Reemplaza la regla de minimización de [ADR 0003](0003-ubicacion-como-hipotesis.md)
- **Fecha:** 2026-10-11
- **Autor:** Elvis Arboleda

## Contexto

En la v1 las coordenadas **nunca salían del celular**: la app registraba zonas con nombre y tipo, y al servidor solo viajaba el `zonaId` (migración `0002_zonas.sql`). Era la decisión correcta para ese problema, porque las zonas las declaraba el propio usuario y el servidor no necesitaba saber dónde estaban.

La v2 no puede funcionar así. Los lugares habituales ya **no los declara el usuario**: se infieren de su historial con detección de paradas (radio de 65 m, permanencia mínima de 5 min) y agrupamiento DBSCAN, y ese cálculo lo hace Juan sobre el conjunto completo de cada participante ([PLAN §9.2](../PLAN.md#92-variables)). Además, dos de las variables de ubicación del modelo —la distancia al lugar habitual más cercano y la distancia a los *k* vecinos más cercanos del historial— son continuas: no se pueden derivar de un identificador de zona.

Hacer ese cálculo en el celular tampoco sirve: el entrenamiento necesita reproducibilidad y reprocesar el histórico cuando cambie el método, y el celular no guarda el conjunto completo ni se puede reejecutar a voluntad.

## Decisión

Las coordenadas se envían al servidor con estas restricciones, todas verificables:

| Restricción | Valor |
|---|---|
| Precisión al capturar | 4 decimales (~11 m) |
| Tabla | `ubicaciones`, con RLS: el participante escribe la suya, solo el servicio de análisis lee |
| Reducción al terminar | A 3 decimales (~110 m) el 31/12/2026, tras el fin de la recolección (a más tardar el 15/12) y el congelamiento del dataset. Fecha original: 22/12; se corrió con el cronograma (PLAN v2.1). El consentimiento `2026-11` da la fecha, sin los «30 días después» |
| Tipos de lugar | **No** se etiquetan. Casa y trabajo se infieren por reglas horarias y se guardan como etiqueta, no como dirección |
| Consentimiento | Separado para ubicación, revocable; `fn_publicar_evento` rechaza el evento si está revocado |
| Aviso de perfilado | El consentimiento informa explícitamente que se elaboran perfiles de comportamiento |

Por qué 4 decimales y no más: la detección de paradas trabaja con un radio de 65 m, así que ~11 m de resolución es suficiente y 5 o 6 decimales solo añadirían riesgo sin mejorar el modelo.

## Alternativas consideradas

- **Mantener solo `zonaId`:** impide las variables continuas de distancia y obliga a que el usuario declare sus lugares, lo que introduce sesgo y contradice el diseño de la v2.
- **Calcular las paradas en el celular y enviar solo el resultado:** no es reproducible, no permite reprocesar el histórico y haría imposible auditar el método para el artículo.
- **Geohash en vez de coordenadas:** es solo una codificación; no reduce la precisión por sí mismo y complica el cálculo de distancias.
- **Enviar coordenadas con ruido (privacidad diferencial local):** el ruido necesario para dar garantías reales degradaría la detección de paradas, que es la base de las variables de ubicación.

## Consecuencias

- **Aumenta el riesgo:** el servidor pasa a contener datos de localización de ~20 personas durante 34 días. Es el activo más sensible del proyecto y obliga a la suite de seguridad de `supabase/tests/05_seguridad.sql` y al procedimiento de notificación en 48 h (D.S. 016-2024-JUS, art. 34).
- El consentimiento de la v1 **no sirve**: hay que redactarlo de nuevo para la v2, diciendo que se guardan coordenadas y por cuánto tiempo.
- `0002_zonas.sql` desaparece como tal; su lugar lo toma `ubicaciones`.
- Queda una tarea con fecha en el cronograma (S12, 31/12): reducir a 3 decimales. Si no se ejecuta, esta decisión queda incumplida.
- Hay que poder responder en clase por qué se cambió de criterio; la respuesta corta está en [PLAN §7.2](../PLAN.md#72-qué-se-envía-al-servidor-minimización).

## Fuentes

- Girardini, N. A. et al. (2026). Behavioral calibration of mobile-phone GPS data for population-representative analyses. arXiv:2609.01042 — resolución necesaria y exclusión de lugares sensibles.
- Pereira, F. M. y Sofia, R. C. (2023). An analysis of ML-based outlier detection from mobile phone trajectories. *Future Internet*, 15(1), 4.
- Fridman, L. et al. (2017). arXiv:1503.08479 — la ubicación como señal principal de identificación.
- Ley N.° 29733 (arts. 5, 13) y D.S. 016-2024-JUS (arts. 2–10, 34, 86–87).
- [PLAN §7.2](../PLAN.md#72-qué-se-envía-al-servidor-minimización) y [§9.2](../PLAN.md#92-variables).
