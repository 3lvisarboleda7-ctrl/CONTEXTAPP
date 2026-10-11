# 0003. Tratar la ubicación como hipótesis y medirla por ablación

- **Estado:** Aceptada. **Vigente en su principio; su alcance lo redefine [ADR 0004](0004-coordenadas-en-el-servidor.md)**
- **Fecha:** 2026-10-03 · revisada el 2026-10-11
- **Autor:** Elvis Arboleda

## Contexto

La literatura muestra que la hora y el historial explican la mayor parte del uso de apps; la ubicación suele aportar poco en promedio y su efecto varía mucho entre personas. Capturarla tiene costo en batería, permisos sensibles y obligaciones legales.

## Decisión

No se asume que la ubicación aporta: se mide. Se entrenan modelos con las mismas condiciones salvo el grupo de variables de ubicación, y la diferencia se reporta **por persona**, sea positiva o no.

## Alternativas consideradas

- Asumir que la ubicación mejora la predicción: no está respaldado y sesgaría el informe.
- No capturar ubicación: impide responder la pregunta central del proyecto.

## Consecuencias

- Un resultado negativo también es un hallazgo válido.
- Con n = 3 (v1) no se generalizaba a la población; con n ≈ 20 (v2) tampoco se harán afirmaciones causales.

## Qué cambió con la v2 (2026-10-11)

El principio se mantiene y es ahora la hipótesis H1 del plan, pero dos detalles de este ADR quedaron atados a la v1:

| En la v1 | En la v2 |
|---|---|
| Modelos A (hora + historial + usuario) y B (A + zona + movimiento) | Modelos T, LT y LTM ([PLAN §9.2](../PLAN.md#92-variables)) |
| Métrica de la ablación: F1 macro | Diferencia de AUC con IC 95 % por *bootstrap* ([PLAN §9.5](../PLAN.md#95-protocolo-de-evaluación)) |
| "Al servidor solo viaja `zonaId`; las coordenadas no salen del celular" | **Invertido** por [ADR 0004](0004-coordenadas-en-el-servidor.md) |

El cambio de problema explica por qué la expectativa se invirtió: la ubicación aporta poco para *predecir qué app se usará* (Parate et al.; Liao et al.), pero fue la señal más útil para *identificar al dueño* (Fridman et al. 2017, con 200 personas y 30 días). Son dos preguntas distintas, y la v2 hace la segunda.

## Fuentes

- Parate et al. (2013); Liao et al. (2013); Huang et al. (2012) — predicción de la próxima app.
- Fridman, L. et al. (2017). Active authentication on mobile devices via stylometry, application usage, web browsing, and GPS location. arXiv:1503.08479 — identificación del dueño.
- [PLAN §3](../PLAN.md#3-preguntas-de-investigación-e-hipótesis) (H1).
