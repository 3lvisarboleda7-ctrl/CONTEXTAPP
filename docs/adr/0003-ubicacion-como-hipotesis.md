# 0003. Tratar la ubicación como hipótesis y medirla por ablación

- **Estado:** Aceptada
- **Fecha:** 2026-10-03
- **Autor:** Elvis Arboleda

## Contexto

La literatura muestra que la hora y el historial explican la mayor parte del uso de apps; la ubicación suele aportar poco en promedio y su efecto varía mucho entre personas. Capturarla tiene costo en batería, permisos sensibles y obligaciones legales.

## Decisión

Se entrenan dos modelos con el mismo algoritmo: A (hora + historial + usuario) y B (A + zona + movimiento). La diferencia de F1 macro se reporta **por persona**, relacionada con su movilidad, sea positiva o no.

## Alternativas consideradas

- Asumir que la ubicación mejora la predicción: no está respaldado y sesgaría el informe.
- No capturar ubicación: impide responder la pregunta central del proyecto.

## Consecuencias

- Un resultado negativo también es un hallazgo válido.
- Al servidor solo viaja `zonaId`; las coordenadas no salen del celular.
- Con n = 3 no se generaliza a la población.

## Fuentes

- Parate et al. (2013); Liao et al. (2013); Huang et al. (2012).
- PLAN §9.7.
