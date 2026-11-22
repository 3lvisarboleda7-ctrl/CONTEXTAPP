"""Las métricas del juicio diario, aparte de `juicio.py`.

`python -m adaptacion_svc.juicio` carga `juicio.py` como `__main__`, y en la PC
importa `consumidor`, que vuelve a importar `adaptacion_svc.juicio` como otro
módulo. Si la métrica viviera en `juicio.py`, se registraría dos veces y el
comando se caería con `DuplicateTimeseries` (probador, 22/11). Aquí se carga una
sola vez.
"""

from prometheus_client import Counter

CAMBIOS = Counter(
    "contextapp_adaptacion_cambios_de_habito",
    "Participantes que pasaron a tener un cambio de hábitos en el juicio diario.",
)
