"""Pruebas de participantes.py y del cuaderno, con datos sintéticos.

    uv run --no-project --with numpy --with pytest pytest infra/reporte
    uv run --no-project --with numpy --with pytest python infra/reporte/test_participantes.py escribir <datos.json>
        # para ejecutar el cuaderno en el CI

Nada de esto lee datos reales: datos_sinteticos() arma un datos.json con dos
participantes inventados, con la misma forma que el de extraer.py.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import participantes as pa

AHORA = dt.datetime(2026, 11, 11, 19, 0, tzinfo=pa.LIMA)
HOY = AHORA.date()


def _dia(n: int) -> str:
    return (HOY - dt.timedelta(days=n)).isoformat()


def datos_sinteticos() -> dict:
    """P01 lleva 6 días (uno a media cobertura) y envió hace 2 h; P02 empezó ayer y no envía hace 30 h."""
    cobertura, usos_dia, usos_hora, apps = [], [], [], []
    for n, vent in [(5, 50), (4, 96), (3, 48), (2, 96), (1, 96), (0, 70)]:
        cobertura.append({"codigo": "P01", "dia": _dia(n), "ventanas": vent, "eventos": vent * 3})
        usos_dia.append({"codigo": "P01", "dia": _dia(n), "n": 100, "criticas": 10, "segundos": 6000})
    cobertura.append({"codigo": "P02", "dia": _dia(1), "ventanas": 20, "eventos": 40})
    usos_dia.append({"codigo": "P02", "dia": _dia(1), "n": 30, "criticas": 0, "segundos": 900})
    for h in range(24):
        usos_hora.append({"codigo": "P01", "dow": 1, "hora": h, "n": 5 if h != 20 else 50, "criticas": 1})
    usos_hora.append({"codigo": "P02", "dow": 2, "hora": 9, "n": 30, "criticas": 0})
    apps += [
        {"codigo": "P01", "paquete": "com.whatsapp", "desde_catalogo": True, "n": 60, "criticas": 0, "segundos": 3000},
        {"codigo": "P01", "paquete": "com.bcp.innovacxion.yapeapp", "desde_catalogo": True, "n": 10, "criticas": 10,
         "segundos": 200},
        {"codigo": "P01", "paquete": None, "desde_catalogo": True, "n": 30, "criticas": 0, "segundos": 1000},
        # Antes del catálogo: no debe contar en el uso por app.
        {"codigo": "P01", "paquete": "com.whatsapp", "desde_catalogo": False, "n": 999, "criticas": 0,
         "segundos": 99999},
        {"codigo": "P02", "paquete": "com.whatsapp", "desde_catalogo": True, "n": 20, "criticas": 0, "segundos": 600},
        {"codigo": "P02", "paquete": None, "desde_catalogo": True, "n": 10, "criticas": 0, "segundos": 300},
    ]
    return {
        "extraido_en": AHORA.isoformat(),
        "parametros": {**pa.parametros({}), "catalogo_desde": _dia(3)},
        "participantes": [
            {"codigo": "P01", "flavor": "recoleccion", "modelo_celular": "Xiaomi X", "version_android": 34,
             "creado": _dia(10), "inicio": _dia(5), "retirado": False, "consentimiento": "2026-11",
             "tiene_perfil": True},
            {"codigo": "P02", "flavor": "recoleccion", "modelo_celular": "Samsung Y", "version_android": 35,
             "creado": _dia(10), "inicio": _dia(1), "retirado": False, "consentimiento": "2026-11",
             "tiene_perfil": True},
            {"codigo": "P03", "flavor": "recoleccion", "modelo_celular": None, "version_android": None,
             "creado": _dia(10), "inicio": None, "retirado": False, "consentimiento": "2026-11",
             "tiene_perfil": False},
        ],
        "catalogo": [
            {"paquete": "com.whatsapp", "nombre": "WhatsApp", "categoria": "mensajeria", "es_critica": False},
            {"paquete": "com.bcp.innovacxion.yapeapp", "nombre": "Yape", "categoria": "billetera", "es_critica": True},
        ],
        "cobertura": cobertura,
        "usos_dia_part": usos_dia,
        "usos_hora_part": usos_hora,
        "apps_part": apps,
        "apps_hora_part": [
            {"codigo": "P01", "paquete": "com.whatsapp", "hora": 20, "n": 40, "segundos": 2000},
            {"codigo": "P01", "paquete": "com.whatsapp", "hora": 8, "n": 20, "segundos": 1000},
            {"codigo": "P01", "paquete": "com.bcp.innovacxion.yapeapp", "hora": 13, "n": 10, "segundos": 200},
            {"codigo": "P02", "paquete": "com.whatsapp", "hora": 9, "n": 20, "segundos": 600},
        ],
        "apps_distintas": [{"codigo": "P01", "apps": 7}, {"codigo": "P02", "apps": 3}],
        "categoria_part": [
            {"codigo": "P01", "categoria": "mensajeria", "n": 60, "criticas": 0},
            {"codigo": "P01", "categoria": "billetera", "n": 10, "criticas": 10},
            {"codigo": "P01", "categoria": "otro", "n": 30, "criticas": 0},
            {"codigo": "P02", "categoria": "mensajeria", "n": 30, "criticas": 0},
        ],
        "gps_en_aperturas": [
            {"codigo": "P01", "es_critica": True, "aperturas": 10, "con_gps": 5},
            {"codigo": "P01", "es_critica": False, "aperturas": 90, "con_gps": 45},
            {"codigo": "P02", "es_critica": False, "aperturas": 30, "con_gps": 30},
        ],
        "ubicaciones_dia": [{"codigo": "P01", "dia": _dia(n), "n": 40 + n} for n in range(1, 5)],
        "celular": [{"codigo": "P01", "dia": _dia(n), "muestras": 90, "bateria": 60.0, "cargando": 0.2,
                     "ahorro": 0.0} for n in range(1, 5)],
        "lugares": [{"codigo": "P01", "tipo": "casa", "n": 1}, {"codigo": "P01", "tipo": "trabajo", "n": 1}],
        "paradas_dia": [{"codigo": "P01", "dia": _dia(n), "paradas": 3, "segundos": 3600} for n in range(1, 5)],
        "movimiento_part": [{"codigo": "P01", "actividad": "a_pie", "n": 12},
                            {"codigo": "P01", "actividad": "quieto", "n": 4}],
        "sesiones": [{"codigo": "P01", "duracion_s": 120, "apps_abiertas": 2, "apps_criticas_abiertas": 1,
                      "dia": _dia(2)},
                     {"codigo": "P01", "duracion_s": 60, "apps_abiertas": 1, "apps_criticas_abiertas": 0,
                      "dia": _dia(2)}],
        "simulacros_part": [{"codigo": "P01", "escenario": "A", "n": 1, "minutos": 20.0}],
        "ultimo_envio": [
            {"codigo": "P01", "recibido": (AHORA - dt.timedelta(hours=2)).isoformat(),
             "ocurrido": (AHORA - dt.timedelta(hours=2)).isoformat()},
            {"codigo": "P02", "recibido": (AHORA - dt.timedelta(hours=30)).isoformat(),
             "ocurrido": (AHORA - dt.timedelta(hours=30)).isoformat()},
        ],
    }


def test_cobertura_solo_en_dias_completos():
    M = pa.calcular(datos_sinteticos(), AHORA)
    # Completos para P01: hace 4, 3 y 2 días (sin el día 1, ni ayer, ni hoy): (96 + 48 + 96) / 288.
    assert M["filas"]["P01"]["cobertura"] == (96 + 48 + 96) / 288
    assert M["filas"]["P01"]["dias_con"] == 6
    assert M["filas"]["P02"]["cobertura"] is None  # todavía no tiene un día completo


def test_estado_del_envio():
    F = pa.calcular(datos_sinteticos(), AHORA)["filas"]
    assert F["P01"]["estado"] == "al día"
    assert F["P02"]["estado"] == "sin enviar"


def test_umbrales_del_env_cambian_el_estado():
    """Los umbrales de infra/.env viajan en datos.json y son los que usa el cálculo."""
    D = datos_sinteticos()
    D["parametros"] = pa.parametros({"REPORTE_HORAS_ATENCION": "1", "REPORTE_HORAS_SIN_ENVIO": "48"})
    F = pa.calcular(D, AHORA)["filas"]
    assert F["P01"]["estado"] == "atención"  # 2 h ≥ 1 h
    assert F["P02"]["estado"] == "atención"  # 30 h < 48 h


def test_umbrales_por_defecto_y_validacion():
    assert pa.parametros({}) == {"catalogo_desde": "2026-11-08", "horas_atencion": 6.0, "horas_sin_envio": 24.0}
    assert pa.parametros({"REPORTE_CATALOGO_DESDE": " 2026-11-09 "})["catalogo_desde"] == "2026-11-09"
    for env in ({"REPORTE_HORAS_ATENCION": "seis"}, {"REPORTE_CATALOGO_DESDE": "08/11/2026"},
                {"REPORTE_CATALOGO_DESDE": "2026-11-089"},
                {"REPORTE_HORAS_ATENCION": "30"}, {"REPORTE_HORAS_ATENCION": "0"}):
        with pytest.raises(ValueError):
            pa.parametros(env)


def test_datos_viejos_sin_parametros():
    """Un datos.json de antes del 11/11 trae catalogo_desde suelto y ningún umbral."""
    D = datos_sinteticos()
    del D["parametros"]
    D["catalogo_desde"] = _dia(2)
    P = pa.calcular(D, AHORA)["parametros"]
    assert P["catalogo_desde"] == _dia(2) and P["horas_sin_envio"] == 24.0


def test_sin_dia_1_no_cuenta_pero_se_avisa():
    M = pa.calcular(datos_sinteticos(), AHORA)
    assert M["codigos"] == ["P01", "P02"]
    assert M["sin_inicio"] == ["P03"]


def test_uso_por_app_solo_desde_el_catalogo():
    M = pa.calcular(datos_sinteticos(), AHORA)
    assert M["apps"]["P01"]["WhatsApp"] == 60  # sin los 999 de antes del catálogo
    assert M["apps"]["P01"][pa.FUERA] == 30
    assert M["filas"]["P01"]["apps_top"] == "WhatsApp, Yape"


def test_matrices_suman_100_por_fila():
    M = pa.calcular(datos_sinteticos(), AHORA)
    apps = pa.apps_globales(M)
    assert apps == ["WhatsApp", "Yape"]
    assert np.allclose(np.nansum(pa.matriz_apps(M, apps), axis=1), 1)
    assert np.allclose(np.nansum(pa.matriz_horas(M), axis=1), 1)
    assert np.allclose(np.nansum(pa.apps_por_hora(M, apps), axis=1), 1)
    assert M["filas"]["P01"]["hora_pico"] == 20


def test_promedios_por_dia_completo():
    F = pa.calcular(datos_sinteticos(), AHORA)["filas"]
    # Días completos de P01: hace 4, 3, 2 y 1 días (sin el día 1 ni hoy), 100 aperturas cada uno.
    assert F["P01"]["aperturas_dia"] == 100
    assert F["P01"]["minutos_dia"] == 100
    assert F["P02"]["aperturas_dia"] is None


def test_extraer_no_saca_hash_ni_uuid_de_las_apps():
    """El hash de las apps fuera del catálogo solo puede usarse para contar apps distintas."""
    texto = (AQUI / "extraer.py").read_text(encoding="utf-8")
    usos = [m.start() for m in re.finditer(r"paquete_hash", texto)]
    assert usos, "extraer.py ya no menciona paquete_hash: revisar esta prueba"
    for i in usos:
        assert "count(distinct coalesce(paquete, paquete_hash))" in texto[i - 40:i + 20]
    for clave in ("latitud", "longitud"):
        assert f"select {clave}" not in texto and f", {clave}" not in texto


def test_cuadernos_sin_resultados():
    """Un .ipynb con resultados subiría datos de participantes a git."""
    raiz = AQUI.parent.parent
    for ruta in raiz.rglob("*.ipynb"):
        if "salida" in ruta.parts or ".ipynb_checkpoints" in ruta.parts:
            continue
        nb = json.loads(ruta.read_text(encoding="utf-8"))
        for celda in nb["cells"]:
            if celda["cell_type"] == "code":
                assert not celda.get("outputs"), f"{ruta}: tiene resultados guardados"
                assert celda.get("execution_count") is None, f"{ruta}: tiene execution_count"


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "escribir":
    Path(sys.argv[2]).write_text(json.dumps(datos_sinteticos(), ensure_ascii=False), encoding="utf-8")
    print("ok", sys.argv[2])
