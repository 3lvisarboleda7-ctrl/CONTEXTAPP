"""El lanzador sigue vivo aunque falten las credenciales de Storage.

Es el paso «El lanzador arranca y se detiene limpio» del CI, aquí también: el
08/11, el consumidor de `registro.q` pedía las credenciales al arrancar, moría
sin ellas y el lanzador detenía a todos, la ingesta incluida. Ahora las pide
recién con el primer retiro.

Exige evidencia positiva: que el lanzador anuncie que levantó `registro_modelos`
y que siga vivo después. La primera versión solo miraba que el proceso no
terminara en 15 s, y pasaba también con el error, porque el lanzador todavía no
había llegado a levantar los servicios.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from conftest import SIN_ENTORNO

pytestmark = [SIN_ENTORNO]

BACKEND = Path(__file__).resolve().parents[1]


def test_sin_credenciales_de_storage_el_lanzador_no_se_cae():
    entorno = {k: v for k, v in os.environ.items()
               if k not in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
    entorno["PUERTO_METRICAS"] = "0"  # que no choque con otro proceso
    entorno["PYTHONUNBUFFERED"] = "1"
    proceso = subprocess.Popen(
        [sys.executable, "lanzador_fase1.py"], cwd=BACKEND, env=entorno,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace",
    )
    lineas: list[str] = []
    lector = threading.Thread(target=lambda: lineas.extend(proceso.stdout), daemon=True)
    lector.start()
    try:
        limite = time.monotonic() + 60
        while time.monotonic() < limite and not any("Fase 1 arriba con" in x for x in lineas):
            assert proceso.poll() is None, "el lanzador terminó antes de arrancar:\n" + "".join(
                lineas[-40:])
            time.sleep(0.5)
        arriba = next((x for x in lineas if "Fase 1 arriba con" in x), "")
        assert "registro_modelos" in arriba, "no levantó registro_modelos:\n" + "".join(
            lineas[-40:])
        time.sleep(5)  # lo que tardaba en morir con las credenciales pedidas al arrancar
        assert proceso.poll() is None, "el lanzador se detuvo:\n" + "".join(lineas[-40:])
        assert not any("murió" in x for x in lineas), "".join(lineas[-40:])
    finally:
        proceso.kill()
        proceso.wait()
