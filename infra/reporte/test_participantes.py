"""Pruebas de participantes.py y del cuaderno, con datos sintéticos.

    uv run --no-project --with numpy --with pytest pytest infra/reporte
    uv run --no-project --with numpy --with pytest python infra/reporte/test_participantes.py \
        escribir <datos.json> [normal|dia1|termino|nadie|tope|varios|empate|difieren]

Nada de esto lee datos reales: datos_sinteticos() arma un datos.json con
participantes inventados, con la misma forma que el de extraer.py, y
escenario() lo lleva a los casos que hicieron caer al reporte (11/11): todos en
su día 1 y alguien que ya terminó sus 30 días.
"""

from __future__ import annotations

import ast
import datetime as dt
import json
import os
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
        # Movilidad de P01. Cuentan los días completos (hace 4 a 1 días) con GPS en 12 horas o más:
        # hace 4, 3 (justo 12) y 1. Hace 2 tiene 11 horas; hace 5 es su día 1 y hoy está incompleto.
        "movilidad_dia": [
            {"codigo": "P01", "dia": _dia(5), "puntos": 90, "horas_gps": 24, "km": 50.0, "radio_m": 9000.0,
             "lugares": 4, "entropia": 2.0},
            {"codigo": "P01", "dia": _dia(4), "puntos": 80, "horas_gps": 20, "km": 10.0, "radio_m": 2000.0,
             "lugares": 2, "entropia": 0.9},
            {"codigo": "P01", "dia": _dia(3), "puntos": 50, "horas_gps": 12, "km": 4.0, "radio_m": 1000.0,
             "lugares": 1, "entropia": 0.0},
            {"codigo": "P01", "dia": _dia(2), "puntos": 40, "horas_gps": 11, "km": 99.0, "radio_m": 9000.0,
             "lugares": 3, "entropia": 1.5},
            {"codigo": "P01", "dia": _dia(1), "puntos": 70, "horas_gps": 18, "km": 6.0, "radio_m": 3000.0,
             "lugares": 2, "entropia": None},
            {"codigo": "P01", "dia": _dia(0), "puntos": 60, "horas_gps": 15, "km": 70.0, "radio_m": 9000.0,
             "lugares": 5, "entropia": 2.2},
        ],
        "estado_hora": [
            {"codigo": "P01", "dia": _dia(4), "hora": 3, "estado": "casa", "n": 4},
            {"codigo": "P01", "dia": _dia(4), "hora": 8, "estado": "transito", "n": 2},
            {"codigo": "P01", "dia": _dia(4), "hora": 8, "estado": "trabajo", "n": 2},
            {"codigo": "P01", "dia": _dia(2), "hora": 3, "estado": "transito", "n": 100},  # día sin GPS suficiente
            {"codigo": "P01", "dia": _dia(1), "hora": 3, "estado": "casa", "n": 4},
            {"codigo": "P01", "dia": _dia(0), "hora": 9, "estado": "parada", "n": 50},  # hoy, incompleto
        ],
        "aperturas_lugar": [
            {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "casa", "n": 12},
            {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "otro_lugar", "n": 4},
            {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "parada", "n": 2},
            {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "transito", "n": 2},
            {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "sin_ubicacion", "n": 5},
            {"codigo": "P01", "dia": _dia(2), "es_critica": False, "estado": "casa", "n": 20},
            {"codigo": "P01", "dia": _dia(2), "es_critica": False, "estado": "trabajo", "n": 10},
            {"codigo": "P01", "dia": _dia(2), "es_critica": False, "estado": "transito", "n": 10},
            {"codigo": "P01", "dia": _dia(2), "es_critica": False, "estado": "sin_ubicacion", "n": 60},
            {"codigo": "P02", "dia": _dia(1), "es_critica": False, "estado": "sin_ubicacion", "n": 30},
        ],
        "ultimo_envio": [
            {"codigo": "P01", "recibido": (AHORA - dt.timedelta(hours=2)).isoformat(),
             "ocurrido": (AHORA - dt.timedelta(hours=2)).isoformat()},
            {"codigo": "P02", "recibido": (AHORA - dt.timedelta(hours=30)).isoformat(),
             "ocurrido": (AHORA - dt.timedelta(hours=30)).isoformat()},
        ],
    }


def para_reporte(D: dict) -> dict:
    """Agrega lo que reporte.py lee además de lo de participantes.py."""
    D.update({
        "perfil_edad": [{"valor": "18-24", "n": 2}, {"valor": "25-34", "n": 1}],
        "perfil_civil": [{"valor": "soltero", "n": 3}],
        "perfil_ingresos": [{"valor": "sin_ingresos", "n": 3}],
        "perfil_ocupacion": [{"valor": "estudia", "n": 3}],
        "usos_hora": [{"dow": r["dow"], "hora": r["hora"], "n": r["n"], "criticas": r["criticas"]}
                      for r in D["usos_hora_part"]],
        "usos_categoria": [{"categoria": "mensajeria", "es_critica": False, "n": 90, "segundos": 3600},
                           {"categoria": "billetera", "es_critica": True, "n": 10, "segundos": 200}],
        "tamano": [{"base": "10 MB", "bytes": 10_000_000}],
        "supabase_tamano": [{"bytes": 5_000_000}],
        "simulacros": [{"escenario": "A", "n": 1}],
        "movimiento": [{"actividad": "a_pie", "n": 12}, {"actividad": "quieto", "n": 4}],
        "eventos_tipo_dia": [{"codigo": r["codigo"], "tipo": t, "dia": r["dia"], "n": r["eventos"]}
                             for r in D["cobertura"]
                             for t in ("pe.uni.contextapp.uso.registrado", "pe.uni.contextapp.celular.muestreado")],
        "eventos_origen": [{"origen": "real", "n": sum(r["eventos"] for r in D["cobertura"]),
                            "primero": D["extraido_en"], "ultimo_guardado": D["extraido_en"]}],
        "alertas": [{"codigo": "sin_datos", "n": 1}],  # el tipo de alerta, no un participante
    })
    return D


def con_modelo(D: dict) -> dict:
    """Agrega una corrida de control de ml/ y una prueba de campo inventadas (extraer.leer_modelos y DEV).

    P01 es válido y su modelo es un bosque LTM; P02 no llega. Dos algoritmos, para
    que el ganador (bosque) no sea el primero por orden alfabético.
    """
    auc = {("bosque", "T"): 0.70, ("bosque", "LT"): 0.94, ("bosque", "LTM"): 0.95,
           ("knn", "T"): 0.60, ("knn", "LT"): 0.75, ("knn", "LTM"): 0.74}
    D["modelos_corrida"] = [{"corte": "2026-12-01", "estado_muestra": "validez_plan"}]
    D["modelos_validez"] = [
        {"codigo": "P02", "cobertura": 0.48, "dias_con_datos": 17, "motivo": "menos_de_20_dias;cobertura_inferior_70",
         "valido": False},
        {"codigo": "P01", "cobertura": 0.82, "dias_con_datos": 25, "motivo": "cumple", "valido": True},
    ]
    D["modelos_seleccion"] = [{"codigo": "P01", "grupo": "LTM", "algoritmo": "bosque", "auc_validacion": 0.96,
                               "calibracion": "criticas"}]
    D["modelos_metricas"] = [
        {"codigo": "P01", "grupo": g, "algoritmo": a, "conjunto": c, "calibracion": "criticas",
         "umbral_medio": 0.6, "umbral_alto": 0.78, "n_dueno": 2000, "n_otros": 14000,
         "auc_roc": v if c == "prueba_cruzados" else v + 0.01, "auc_pr": 0.99, "eer": 0.12,
         "far_medio": 0.09, "frr_medio": 0.13, "far_alto": 0.5, "frr_alto": 0.01}
        for (a, g), v in auc.items() for c in ("validacion", "prueba_cruzados")]
    D["modelos_importancias"] = [
        {"codigo": "P01", "grupo": "LTM", "algoritmo": "bosque", "nivel": nivel, "variable": v,
         "caida_auc_media": m, "caida_auc_desviacion": 0.01}
        for nivel, v, m in [("bloque", "T", 0.04), ("bloque", "L", 0.35), ("bloque", "M", 0.01),
                            ("variable", "log_distancia_knn", 0.12), ("variable", "hora_sin", 0.005),
                            ("variable", "cat_banca", 0.0), ("variable", "mov_quieto", 0.003)]]
    # P01 midió 90 s en total; P02 no tuvo candidatos (no cuenta para la escala).
    D["modelos_tiempos"] = [
        {"codigo": "P01", "candidatos": 21, "filas_dueno": 2000, "filas_otros": 8000, "impostores": 1,
         "segundos_preparar": 10.0,
         "segundos_entrenar": 70.0, "segundos_analisis": 500.0, "segundos_prueba": 6.0, "segundos_exportar": 4.0,
         "bytes_modelo": 250000},
        {"codigo": "P02", "candidatos": 0, "filas_dueno": 0, "filas_otros": 0, "impostores": 0,
         "segundos_preparar": 1.0,
         "segundos_entrenar": 2.0, "segundos_analisis": 0.0, "segundos_prueba": 0.0, "segundos_exportar": 0.0,
         "bytes_modelo": None}]
    D["modelos_regla"] = [
        {"conjunto": "prueba_cruzados", "aperturas": a, "variante": v, "participantes": 1,
         "auc_modelo_mean": 0.90 if a == "todas" else 0.91, "frr_modelo_mean": 0.092, "far_modelo_mean": 0.396,
         "auc_regla_mean": 0.805 if v == "pin" else 0.561, "frr_regla_mean": 0.455 if v == "pin" else 0.28,
         "far_regla_mean": 0.037 if v == "pin" else 0.53, "far_regla_a_frr_modelo_mean": 0.66 if v == "pin" else 0.75,
         "far_modelo_a_frr_regla_mean": 0.009}
        for a in ("todas", "criticas") for v in ("pin", "acepta")]
    D["modelos_regla_dueno"] = [
        {"codigo": "P01", "conjunto": "prueba_cruzados", "aperturas": a, "variante": v, "auc_modelo": 0.9,
         "auc_regla": 0.8 if a == "todas" else 0.95, "far_modelo": 0.4, "frr_modelo": 0.09, "far_regla": 0.04,
         "frr_regla": 0.45, "sin_ubicacion_dueno": 0.15, "sin_ubicacion_otros": 0.5}
        for a in ("todas", "criticas") for v in ("pin", "acepta")]
    # Correlación entre variables (contextapp_ml.correlaciones): dos pares fuertes por los datos, tres por
    # su cálculo y dos débiles; velocidad_ms no tiene ningún par (constante en todos los dueños).
    D["modelos_correlacion"] = [
        {"variable_a": a, "variable_b": b, "rho_media": r, "rho_desviacion": None, "rho_min": r, "rho_max": r,
         "duenos": 1}
        for a, b, r in [("hora_sin", "hora_cos", 0.25), ("dia_cos", "es_habil", -0.74),
                        ("es_critica", "criticas_en_sesion", 0.71), ("cat_banca", "cat_redes", -0.12),
                        ("tiene_ubicacion", "log_distancia_knn", -0.92),
                        ("en_lugar_habitual", "frecuencia_franja_lugar", 0.81),
                        ("log_distancia_lugar", "log_distancia_knn", 0.78)]]
    D["campo_dia"] = [
        {"codigo": "P05", "dia": "2026-11-27", "modo": "sombra", "nivel": "alto", "n": 5},
        {"codigo": "P05", "dia": "2026-11-27", "modo": "sombra", "nivel": "bajo", "n": 2},
        {"codigo": "P05", "dia": "2026-11-29", "modo": "activo", "nivel": "bajo", "n": 5},
        {"codigo": "P05", "dia": "2026-11-29", "modo": "activo", "nivel": "medio", "n": 1},
    ]
    D["campo_latencia"] = [{"n": 13, "mediana": 12.5, "p95": 22.3, "maximo": 35.0}]
    D["campo_modelos"] = [{"codigo": "P05", "version": "2026-11-25-criticas-lt-92105ee", "umbral_medio": 0.8787,
                           "umbral_alto": 0.9546, "publicado": "2026-11-27"}]
    D["campo_respuestas"] = [{"fui_yo": True, "n": 1}, {"fui_yo": False, "n": 2}]
    return D


def escenario(nombre: str = "normal") -> dict:
    """normal: datos_sinteticos(). dia1: todos empezaron hoy. termino: se suma P04, que ya cumplió sus 30 días.

    varios y empate: P02 también tiene movilidad, con cifras distintas de P01 o iguales.
    """
    D = datos_sinteticos()
    if nombre == "dia1":
        for q in D["participantes"]:
            if q["inicio"]:
                q["inicio"] = _dia(0)
        for k in ("cobertura", "usos_dia_part", "ubicaciones_dia", "celular", "paradas_dia", "movilidad_dia",
                  "estado_hora", "aperturas_lugar"):
            D[k] = [r for r in D[k] if r["dia"] == _dia(0)]
        D["cobertura"] = [{"codigo": c, "dia": _dia(0), "ventanas": 30, "eventos": 90} for c in ("P01", "P02")]
        D["usos_dia_part"] = [{"codigo": c, "dia": _dia(0), "n": 20, "criticas": 1, "segundos": 600}
                              for c in ("P01", "P02")]
        D["usos_hora_part"] = []  # el uso por hora no cuenta el día de hoy
        D["apps_hora_part"] = []
        D["sesiones"] = []
    elif nombre == "termino":
        D["participantes"].append({"codigo": "P04", "flavor": "recoleccion", "modelo_celular": "Motorola Z",
                                   "version_android": 35, "creado": _dia(41), "inicio": _dia(40),
                                   "retirado": False, "consentimiento": "2026-11", "tiene_perfil": True})
        for n in range(40, 10, -1):  # días 1 a 30 completos; después el servidor rechaza lo que llega
            D["cobertura"].append({"codigo": "P04", "dia": _dia(n), "ventanas": 96, "eventos": 300})
            D["usos_dia_part"].append({"codigo": "P04", "dia": _dia(n), "n": 80, "criticas": 4, "segundos": 4800})
        D["ultimo_envio"].append({"codigo": "P04", "recibido": (AHORA - dt.timedelta(days=10)).isoformat(),
                                  "ocurrido": (AHORA - dt.timedelta(days=11)).isoformat()})
        # Pocas aperturas críticas con ubicación: la tabla de movilidad dice «pocas (4)».
        D["aperturas_lugar"].append({"codigo": "P04", "dia": _dia(20), "es_critica": True, "estado": "casa", "n": 4})
    elif nombre in ("varios", "empate"):
        # P02 también con movilidad. varios: cifras distintas (rangos entre participantes).
        # empate: los mismos km y críticas que P01, y sin «% en casa» (no debe armar un rango).
        for q in D["participantes"]:
            if q["codigo"] == "P02":
                q["inicio"] = _dia(5)
        km = 30.0 if nombre == "varios" else 6.04  # 6,04 se muestra como 6,0: empate al redondear
        D["movilidad_dia"] += [{"codigo": "P02", "dia": _dia(n), "puntos": 80, "horas_gps": 20, "km": km,
                                "radio_m": 5000.0, "lugares": 1, "entropia": 0.0} for n in range(1, 5)]
        if nombre == "varios":
            D["estado_hora"] += [{"codigo": "P02", "dia": _dia(n), "hora": 10, "estado": "transito", "n": 4}
                                 for n in range(1, 5)]
            D["aperturas_lugar"].append({"codigo": "P02", "dia": _dia(2), "es_critica": True, "estado": "transito", "n": 20})
        else:
            D["aperturas_lugar"] += [{"codigo": "P02", "dia": _dia(2), "es_critica": True, "estado": "casa", "n": 16},
                                     {"codigo": "P02", "dia": _dia(2), "es_critica": True, "estado": "transito", "n": 4}]
    elif nombre == "nadie":  # cuentas creadas, nadie con día 1
        for q in D["participantes"]:
            q["inicio"] = None
        for k in ("cobertura", "usos_dia_part", "usos_hora_part", "apps_part", "apps_hora_part", "sesiones",
                  "ubicaciones_dia", "celular", "paradas_dia", "ultimo_envio", "gps_en_aperturas",
                  "movilidad_dia", "estado_hora", "aperturas_lugar"):
            D[k] = []
    elif nombre == "tope":  # P01 terminó su día 30 y P02, que empezó el 20/11, se cortó el 02/12
        D["extraido_en"] = dt.datetime(2026, 12, 4, 19, 0, tzinfo=pa.LIMA).isoformat()
        for q in D["participantes"]:
            if q["codigo"] == "P01":
                q["inicio"] = "2026-11-02"
            elif q["codigo"] == "P02":
                q["inicio"] = "2026-11-20"
        dias_p02 = [dt.date(2026, 11, 20) + dt.timedelta(days=i) for i in range(13)]
        D["cobertura"] = [r for r in D["cobertura"] if r["codigo"] != "P02"] + [
            {"codigo": "P02", "dia": x.isoformat(), "ventanas": 96, "eventos": 300} for x in dias_p02]
        D["usos_dia_part"] = [r for r in D["usos_dia_part"] if r["codigo"] != "P02"] + [
            {"codigo": "P02", "dia": x.isoformat(), "n": 50, "criticas": 2, "segundos": 3000} for x in dias_p02]
        for r in D["ultimo_envio"]:
            if r["codigo"] == "P02":
                r["recibido"] = r["ocurrido"] = dt.datetime(2026, 12, 2, 21, 0, tzinfo=pa.LIMA).isoformat()
    elif nombre == "difieren":
        D["extraido_en"] = AHORA.replace(day=27).isoformat()
        D["cobertura"] = []
        for q in D["participantes"]:
            if q["inicio"]:
                inicio = dt.date(2026, 11, 2 if q["codigo"] == "P01" else 26)
                q["inicio"] = inicio.isoformat()
                for i in range(27 - inicio.day):
                    dia = (inicio + dt.timedelta(days=i)).isoformat()
                    D["cobertura"].append({"codigo": q["codigo"], "dia": dia,
                                           "ventanas": 96, "eventos": 300})
                # El corte sigue abierto. Solo dias_con incluye sus ventanas.
                D["cobertura"].append(dict(codigo=q["codigo"], dia="2026-11-27",
                                           ventanas=1, eventos=3))
    elif nombre != "normal":
        raise ValueError(nombre)
    if nombre not in ("dia1", "nadie"):  # en esos dos, sin corrida del modelo: la sección se omite
        con_modelo(D)
    return para_reporte(D)


def ahora_de(D: dict) -> dt.datetime:
    return dt.datetime.fromisoformat(D["extraido_en"])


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
    # Las coordenadas: test_coordenadas_solo_para_contar y test_movilidad_no_saca_coordenadas.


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


# ------------------------------------------------- casos que encontró el probador (11/11)

def test_bordes_del_estado_del_envio():
    P = pa.parametros({})
    assert pa.estado_envio(5.99, P, False) == "al día"
    assert pa.estado_envio(6.0, P, False) == "atención"  # «desde 6 h»
    assert pa.estado_envio(24.0, P, False) == "sin enviar"  # «desde 24 h»
    assert pa.estado_envio(None, P, False) == "sin datos"
    assert pa.estado_envio(100, P, True) == "terminó"


def test_hoy_incompleto_no_entra_en_los_promedios():
    D = datos_sinteticos()
    for r in D["usos_dia_part"]:
        if r["codigo"] == "P01" and r["dia"] == _dia(0):
            r["n"], r["segundos"] = 10, 60
    M = pa.calcular(D, AHORA)
    assert M["filas"]["P01"]["aperturas_dia"] == 100
    assert M["dias_con_uso"]["P01"] == 5  # hace 5 a hace 1 día: sin hoy


def test_dia_fin_y_dias_vacios():
    F = pa.calcular(datos_sinteticos(), AHORA)["filas"]
    assert F["P01"]["dia"] == 6 and F["P02"]["dia"] == 2
    # Empezó el 06/11: su día 30 sería el 05/12, pero el tope del 02/12 llega antes.
    assert F["P01"]["fin"] == dt.date(2026, 12, 2)
    assert F["P02"]["dias_vacios"] == 0  # hoy no cuenta como vacío


def test_uso_por_app_por_dia():
    M = pa.calcular(datos_sinteticos(), AHORA)
    assert M["dias_catalogo"] == {"P01": 4, "P02": 1}  # desde hace 3 días, hoy incluido
    ap, _ = pa.uso_apps_global(M, ["WhatsApp"])
    assert ap == [pytest.approx((60 / 4 + 20 / 1) / 2)]


def test_madrugada_sesiones_y_matriz():
    M = pa.calcular(datos_sinteticos(), AHORA)
    F = M["filas"]
    assert F["P01"]["pct_noche"] == pytest.approx(30 / 165)  # 00:00–05:59: 6 horas de 5
    assert F["P01"]["pct_sesiones_criticas"] == 0.5
    assert F["P02"]["casa"] is False
    C = M["cobertura"]
    assert C["matriz"][0, C["dias"].index(HOY)] == pytest.approx(70 / 76)  # a las 19:00 van 76 ventanas


def test_quien_cuenta_y_quien_se_avisa():
    D = datos_sinteticos()
    D["participantes"] += [
        {"codigo": "P04", "flavor": "recoleccion", "modelo_celular": None, "version_android": None,
         "creado": _dia(9), "inicio": _dia(4), "retirado": True, "consentimiento": "2026-11", "tiene_perfil": True},
        {"codigo": "P05", "flavor": None, "modelo_celular": None, "version_android": None, "creado": _dia(2),
         "inicio": None, "retirado": False, "consentimiento": None, "tiene_perfil": False},
    ]
    D["usos_hora_part"].append({"codigo": "?", "dow": 1, "hora": 3, "n": 9, "criticas": 0})
    D["usos_hora_part"].append({"codigo": "P04", "dow": 1, "hora": 3, "n": 9, "criticas": 0})
    M = pa.calcular(D, AHORA)
    assert M["codigos"] == ["P01", "P02"]  # P04 se retiró
    assert M["sin_inicio"] == ["P03"]  # P05 no aceptó el consentimiento


def test_nadie_con_dia_1_no_se_cae():
    D = datos_sinteticos()
    for q in D["participantes"]:
        q["inicio"] = None
    M = pa.calcular(D, AHORA)
    assert M["codigos"] == [] and M["filas"] == {}
    D["cobertura"] = []  # y sin ninguna fila de cobertura
    assert pa.calcular(D, AHORA)["cobertura"]["dia0"] == HOY
    M = pa.calcular(escenario("nadie"), AHORA)
    assert M["codigos"] == []


def test_todos_en_su_dia_1():
    M = pa.calcular(escenario("dia1"), AHORA)
    assert all(M["filas"][c]["hora_pico"] is None and M["filas"][c]["cobertura"] is None for c in M["codigos"])


def test_quien_termino_sus_30_dias():
    M = pa.calcular(escenario("termino"), AHORA)
    r = M["filas"]["P04"]
    assert (r["dia"], r["cobertura"], r["dias_vacios"], r["dias_con"]) == (30, 1.0, 0, 30)
    assert r["estado"] == "terminó" and r["terminado"]
    assert r["aperturas_dia"] == 80
    assert len(pa.datos_ficha(M, "P04")["dias"]) == 30
    assert M["filas"]["P01"]["estado"] == "al día"


@pytest.mark.parametrize("inicio, corte, dias, ventanas, vigente, original", [
    (dt.date(2026, 11, 8), dt.date(2026, 12, 4), 20, 1680, True, False),  # 70 % de 25 días
    (dt.date(2026, 11, 8), dt.date(2026, 12, 4), 20, 1679, False, False),
    (dt.date(2026, 11, 8), dt.date(2026, 12, 4), 19, 1680, False, False),
    (dt.date(2026, 11, 1), dt.date(2026, 12, 4), 28, 2016, True, True),
    (dt.date(2026, 11, 1), dt.date(2026, 12, 4), 28, 2015, False, False),
    (dt.date(2026, 11, 1), dt.date(2026, 12, 4), 27, 2016, True, False),
    (dt.date(2026, 11, 1), dt.date(2026, 11, 21), 20, 1344, True, False),  # preliminar
    # Mutación: usar dias_plazo (29) como denominador de la regla original.
    (dt.date(2026, 11, 1), dt.date(2026, 11, 30), 28, 1990, True, False),
])
def test_validez_al_corte(inicio, corte, dias, ventanas, vigente, original):
    base, resto = divmod(ventanas, dias)
    filas = [{"codigo": "P01", "dia": (inicio + dt.timedelta(days=i)).isoformat(),
              "ventanas": base + (i < resto)} for i in range(dias)]
    for fuera in (inicio - dt.timedelta(days=1), min(pa.fin_de(inicio) + dt.timedelta(days=1), corte)):
        filas.append({"codigo": "P01", "dia": fuera.isoformat(), "ventanas": 96})
    ahora = dt.datetime.combine(corte, dt.time(12), tzinfo=pa.LIMA)
    r = pa.cobertura({"cobertura": filas}, ["P01"], {"P01": inicio}, ahora)["resumen"]["P01"]
    assert r["dias_validez"] == dias
    assert (r["cumple"], r["cumple_original"]) == (vigente, original)


def resumen_desde_el_08_11(corte, ventanas):
    inicio = dt.date(2026, 11, 8)
    filas = [{"codigo": "P01", "dia": (inicio + dt.timedelta(days=i)).isoformat(), "ventanas": v}
             for i, v in enumerate(ventanas)]
    ahora = dt.datetime.combine(corte, dt.time(12), tzinfo=pa.LIMA)
    return pa.cobertura({"cobertura": filas}, ["P01"], {"P01": inicio}, ahora)["resumen"]["P01"]


def test_validez_ignora_el_dia_sin_ventanas():
    # Mutación: contar filas, incluida la de cero ventanas.
    r = resumen_desde_el_08_11(dt.date(2026, 11, 28), [96] * 19 + [0])
    assert r["dias_validez"] == 19
    assert not r["cumple"]


def test_cobertura_validez_usa_el_plazo():
    # Mutación: dividir por los 20 días con datos en lugar de los 25 autorizados.
    r = resumen_desde_el_08_11(dt.date(2026, 12, 4), [96] * 20)
    assert r["cobertura_validez"] == 0.8


def test_tope_del_02_12():
    assert pa.fin_de(dt.date(2026, 11, 30)) == dt.date(2026, 12, 2)
    assert pa.fin_de(dt.date(2026, 11, 1)) == dt.date(2026, 11, 30)


def test_los_dias_se_cuentan_en_lima():
    utc = dt.datetime(2026, 11, 12, 0, 30, tzinfo=dt.UTC)  # 19:30 del 11/11 en Lima
    assert pa.calcular(datos_sinteticos(), utc)["hoy"] == HOY
    with pytest.raises(ValueError):
        pa.calcular(datos_sinteticos(), dt.datetime(2026, 11, 11, 19))  # noqa: DTZ001 (sin zona, a propósito)


@pytest.mark.parametrize("env", [{"REPORTE_HORAS_SIN_ENVIO": "inf"}, {"REPORTE_HORAS_ATENCION": "nan"},
                                 {"REPORTE_CATALOGO_DESDE": "2099-01-01"}])
def test_umbrales_imposibles(env):
    with pytest.raises(ValueError):
        pa.parametros(env)


def test_parametros_nulos_en_datos_usan_los_de_siempre():
    D = datos_sinteticos()
    D["parametros"]["horas_atencion"] = None
    assert pa.calcular(D, AHORA)["parametros"]["horas_atencion"] == 6.0
    D["parametros"]["horas_sin_envio"] = "24"
    with pytest.raises(ValueError):
        pa.calcular(D, AHORA)


# ------------------------------------------------- privacidad de datos.json

UUID_1 = "3f2b8a1e-9c4d-4e5f-8a7b-1c2d3e4f5a6b"






def test_extraer_anonimiza_antes_de_escribir():
    texto = (AQUI / "extraer.py").read_text(encoding="utf-8")
    assert texto.index("pa.anonimizar(datos)") < texto.index("salida.write_text(")


def extraer_sin_base():
    """extraer.py importado con un psycopg falso: solo para leer sus consultas, ya armadas."""
    import importlib
    import types

    falso = types.ModuleType("psycopg")
    falso.Error = Exception
    previo = sys.modules.get("psycopg")
    sys.modules["psycopg"] = falso
    sys.modules.pop("extraer", None)
    try:
        return importlib.import_module("extraer")
    finally:
        sys.modules.pop("extraer", None)
        if previo is None:
            sys.modules.pop("psycopg", None)
        else:
            sys.modules["psycopg"] = previo


def consultas() -> dict[str, str]:
    """Las consultas tal como se ejecutan (las de movilidad se arman con _GEO y _metros())."""
    ex = extraer_sin_base()
    assert not set(ex.SUPABASE) & set(ex.PC), "una consulta con el mismo nombre en las dos bases"
    assert not set(ex.DEV) & (set(ex.SUPABASE) | set(ex.PC)), "una consulta de dev con el nombre de otra"
    return {**ex.SUPABASE, **ex.PC, **ex.DEV}


def test_consultas_del_historico_solo_con_datos_reales():
    # eventos_origen agrupa justamente por origen, para contar real frente a prueba.
    sin_filtro = [n for n, sql in consultas().items()
                  if re.search(r"\bingesta\.\w+", sql) and n != "eventos_origen"
                  and "origen = 'real'" not in sql and "->>'origen' = 'real'" not in sql]
    assert len(consultas()) > 20
    assert sin_filtro == []


def test_fechas_y_horas_en_lima():
    malas = []
    for n, sql in consultas().items():
        # epoch de una resta es una duración: ahí la zona horaria no cambia nada.
        for m in re.finditer(r"extract\(\s*(\w+)\s+from\s+([^)]*?)\)", sql):
            if m.group(1) != "epoch" and "at time zone 'America/Lima'" not in m.group(2):
                malas.append((n, m.group(0)))
        for m in re.finditer(r"\)::date", sql):
            if "at time zone 'America/Lima'" not in sql[max(0, m.start() - 70):m.start()]:
                malas.append((n, sql[max(0, m.start() - 50):m.end()]))
    assert malas == []


def test_coordenadas_solo_para_contar():
    """Fuera de las consultas de movilidad, una coordenada solo se usa para ver si está."""
    geo = set(extraer_sin_base().GEOMETRICAS)
    assert geo, "extraer.py ya no tiene consultas de movilidad: revisar esta prueba"
    for n, sql in consultas().items():
        if n in geo:
            continue
        for m in re.finditer(r"\b(latitud|longitud)\b", sql):
            assert re.match(r"\s+is\s+(not\s+)?null", sql[m.end():]), (n, sql[m.start() - 30:m.end() + 30])


# Columnas con coordenadas en las CTE de movilidad (y las de las tablas).
COORDENADA = re.compile(r"\b(?:\w+\.)?(latitud|longitud|la|lo|\w+_la|\w+_lo|la_\w+|lo_\w+)\b")
INICIO_DISTANCIA = "(2 * 6371000.0 * asin("


def sin_distancias(texto: str) -> str:
    """Quita cada distancia armada por extraer._metros(): ahí las coordenadas entran y sale un número de metros."""
    while (i := texto.find(INICIO_DISTANCIA)) >= 0:
        prof = 0
        for j in range(i, len(texto)):
            prof += {"(": 1, ")": -1}.get(texto[j], 0)
            if prof == 0:
                break
        texto = texto[:i] + "0" + texto[j + 1:]
    return texto


def select_principal(sql: str) -> str:
    """Lo que va del select principal (fuera de toda CTE) a su from."""
    s = re.sub(r"--[^\n]*", "", sql)
    prof = 0
    for j, c in enumerate(s):
        prof += {"(": 1, ")": -1}.get(c, 0)
        if prof == 0 and re.match(r"select\b", s[j:], re.IGNORECASE) and not (j and (s[j - 1].isalnum() or s[j - 1] == "_")):
            return s[j:]
    raise AssertionError("consulta sin select principal")


def test_movilidad_no_saca_coordenadas():
    """En las consultas de movilidad, el select principal solo puede usar coordenadas dentro de una distancia."""
    ex = extraer_sin_base()
    for n, sql in ex.GEOMETRICAS.items():
        principal = select_principal(sql)
        cabeza = principal[:re.search(r"\n\s*from\b", principal).start()]
        quedan = COORDENADA.findall(sin_distancias(cabeza))
        assert quedan == [], (n, quedan)
    # Cada tabla de movilidad tiene además el control de números de revisar_privacidad().
    assert set(ex.GEOMETRICAS) == pa.SIN_NEGATIVOS


def columnas_de_cada_select(sql: str) -> list[tuple[str, str]]:
    """(expresión, nombre) de cada columna de cada select de la consulta, también los de las CTE."""
    s = re.sub(r"--[^\n]*", "", sql)
    out = []
    for m in re.finditer(r"(?<![\w.])select\b", s, re.IGNORECASE):
        prof, ini, partes = 0, m.end(), []
        for j in range(m.end(), len(s)):
            c = s[j]
            if c == "(":
                prof += 1
            elif c == ")":
                prof -= 1
                if prof < 0:  # se cerró la subconsulta sin from
                    partes.append(s[ini:j])
                    break
            elif prof == 0 and c == ",":
                partes.append(s[ini:j])
                ini = j + 1
            elif prof == 0 and re.match(r"from\b", s[j:], re.IGNORECASE) and not (s[j - 1].isalnum() or s[j - 1] == "_"):
                partes.append(s[ini:j])
                break
        for p in partes:
            p = re.sub(r"^\s*distinct\s+on\s*\([^)]*\)", "", p.strip(), flags=re.IGNORECASE)
            alias = re.search(r"\bas\s+(\w+)\s*$", p, re.IGNORECASE)
            nombre = alias.group(1) if alias else re.findall(r"\w+", p)[-1]
            out.append((p[:alias.start()] if alias else p, nombre))
    return out


def columnas_que_esconden_coordenadas(sql: str) -> list[str]:
    """Columnas calculadas con una coordenada (fuera de una distancia o de «is null») con un nombre que no lo dice.

    Así una coordenada no puede cambiar de nombre en una CTE (avg(la) as cy) y salir
    por el select principal sin que test_movilidad_no_saca_coordenadas la vea.
    """
    malas = []
    for expr, nombre in columnas_de_cada_select(sql):
        limpia = re.sub(r"\b[\w.]+\s+is\s+(not\s+)?null\b", "", sin_distancias(expr), flags=re.IGNORECASE)
        if COORDENADA.search(limpia) and not COORDENADA.fullmatch(nombre):
            malas.append(nombre)
    return malas


def test_una_coordenada_no_cambia_de_nombre():
    ex = extraer_sin_base()
    for n, sql in ex.GEOMETRICAS.items():
        assert columnas_de_cada_select(sql), n
        assert columnas_que_esconden_coordenadas(sql) == [], n


@pytest.mark.parametrize("cte, columna", [
    ("avg(la) as cy", "abs(max(c.cy))::float as radio_m"),
    ("max(lo) + 0 as dist", "max(c.dist)::float as radio_m"),
    ("(la * 1)::float8 as y", "abs(max(c.y))::float as radio_m"),
])
def test_la_revision_detecta_una_coordenada_renombrada(cte, columna):
    """Lo que encontró el probador el 12/11: renombrar la coordenada en una CTE la escondía."""
    sql = extraer_sin_base().GEOMETRICAS["movilidad_dia"]
    roto = sql.replace("avg(la) as c_la", cte, 1)
    roto = re.sub(r"round\(sqrt\(avg\(power.*?as radio_m", columna, roto, count=1, flags=re.DOTALL)
    assert roto.count(cte) == 1 and roto.count(columna) == 1
    assert columnas_que_esconden_coordenadas(roto)


@pytest.mark.parametrize("cambio", [
    "max(s.la) as km", "avg(c.c_lo)::float as km", "min(s.t_la) as km", "max(latitud) as km",
    "round(avg(p.latitud)::numeric, 4) as km",
])
def test_la_revision_de_movilidad_detecta_una_coordenada(cambio):
    """La prueba de arriba tiene que fallar si el select saca una coordenada en cualquier forma."""
    sql = extraer_sin_base().GEOMETRICAS["movilidad_dia"]
    roto = re.sub(r"round\(\(coalesce\(sum.*?as km", cambio, sql, count=1, flags=re.DOTALL)
    assert roto != sql
    principal = select_principal(roto)
    cabeza = principal[:re.search(r"\n\s*from\b", principal).start()]
    assert COORDENADA.findall(sin_distancias(cabeza))


# ------------------------------------------------- segunda pasada del probador (12/11)

def test_tope_en_la_fila_y_en_la_ficha():
    D = escenario("tope")
    M = pa.calcular(D, ahora_de(D))
    r = M["filas"]["P02"]
    assert (r["fin"], r["dia"], r["estado"], r["cobertura"], r["dias_vacios"]) == (
        dt.date(2026, 12, 2), 13, "terminó", 1.0, 0)
    assert len(pa.datos_ficha(M, "P02")["dias"]) == 13
    p01 = M["filas"]["P01"]
    assert (p01["fin"], p01["dia"], p01["estado"]) == (dt.date(2026, 12, 1), 30, "terminó")


def test_el_dia_30_todavia_recolecta():
    D = datos_sinteticos()
    for q in D["participantes"]:
        if q["codigo"] == "P02":
            q["inicio"] = _dia(29)
    r = pa.calcular(D, AHORA)["filas"]["P02"]
    assert r["dia"] == 30 and r["terminado"] is False and r["estado"] == "sin enviar"


def test_cobertura_no_pasa_de_100():
    D = datos_sinteticos()
    for r in D["cobertura"]:
        if r["codigo"] == "P01" and r["dia"] in (_dia(4), _dia(3), _dia(2)):
            r["ventanas"] = 120
    assert pa.calcular(D, AHORA)["filas"]["P01"]["cobertura"] == 1.0


def test_despues_del_dia_30_no_cuenta_nada():
    D = escenario("termino")
    for n in range(10, 0, -1):  # 10 días de uso después del día 30 (no deberían existir, pero no cuentan)
        D["usos_dia_part"].append({"codigo": "P04", "dia": _dia(n), "n": 500, "criticas": 0, "segundos": 1})
    M = pa.calcular(D, AHORA)
    assert M["filas"]["P04"]["aperturas_dia"] == 80
    assert M["dias_con_uso"]["P04"] == 30
    C = M["cobertura"]
    fila = M["codigos"].index("P04")
    assert np.isnan(C["matriz"][fila, C["dias"].index(dt.date.fromisoformat(_dia(5)))])


def test_umbral_booleano_y_catalogo_nulo():
    D = datos_sinteticos()
    D["parametros"]["horas_atencion"] = True
    with pytest.raises(ValueError):
        pa.calcular(D, AHORA)
    D = datos_sinteticos()
    del D["parametros"]
    D["catalogo_desde"] = None
    assert pa.calcular(D, AHORA)["parametros"]["catalogo_desde"] == "2026-11-08"








def test_extraer_anonimiza_de_verdad():
    """La llamada está en main(), sin comentar, fuera de un try, y antes de escribir."""
    arbol = ast.parse((AQUI / "extraer.py").read_text(encoding="utf-8"))
    main = next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    orden = []
    for nodo in main.body:  # solo el nivel de main: dentro de un try o un if no cuenta
        for sub in ast.walk(nodo) if not isinstance(nodo, (ast.Try, ast.If)) else []:
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                if sub.func.attr == "anonimizar" and getattr(sub.func.value, "id", "") == "pa":
                    orden.append("anonimizar")
                elif sub.func.attr == "write_text":
                    orden.append("escribir")
    assert "anonimizar" in orden and orden.index("anonimizar") < orden.index("escribir")


# ------------------------------------------------- tercera pasada del probador (12/11)

SHA = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"


def test_termino_manda_aunque_haya_enviado_hace_poco():
    D = escenario("termino")
    for r in D["ultimo_envio"]:
        if r["codigo"] == "P04":  # dentro de los 3 días de gracia del servidor
            r["recibido"] = (AHORA - dt.timedelta(hours=1)).isoformat()
    assert pa.calcular(D, AHORA)["filas"]["P04"]["estado"] == "terminó"


def test_sin_ningun_envio():
    D = datos_sinteticos()
    D["ultimo_envio"] = [r for r in D["ultimo_envio"] if r["codigo"] != "P02"]
    r = pa.calcular(D, AHORA)["filas"]["P02"]
    assert r["estado"] == "sin datos" and r["horas_sin_envio"] is None


def test_un_dia_sin_datos_cuenta_como_vacio():
    D = datos_sinteticos()
    D["cobertura"] = [r for r in D["cobertura"] if not (r["codigo"] == "P01" and r["dia"] == _dia(5))]
    r = pa.calcular(D, AHORA)["filas"]["P01"]
    assert (r["dias_vacios"], r["dias_con"]) == (1, 5)


def test_catalogo_de_hoy_es_valido():
    hoy = dt.datetime.now(pa.LIMA).date().isoformat()
    assert pa.parametros({"REPORTE_CATALOGO_DESDE": hoy})["catalogo_desde"] == hoy










@pytest.mark.parametrize("inicio, hoy, esperado", [
    (dt.date(2026, 11, 20), dt.date(2026, 12, 4), (13, 13, 9, "día 13 de 13")),  # el tope corta
    (dt.date(2026, 11, 6), dt.date(2026, 11, 11), (27, 6, 9, "día 6 de 27")),
    (dt.date(2026, 11, 12), dt.date(2026, 11, 11), (21, 0, 9, "día 0 de 21")),  # empieza mañana
    # Mutación: tomar SIMULACROS como primer día aunque aún no haya empezado.
    (dt.date(2026, 11, 26), dt.date(2026, 11, 27), (7, 2, 7, "día 2 de 7")),
    (dt.date(2026, 10, 20), dt.date(2026, 10, 21), (30, 2, 0, "día 2 de 30")),  # sin días de simulacro
])
def test_barra_del_gantt(inicio, hoy, esperado):
    b = pa.barra_gantt(inicio, hoy)
    assert (b["total"], b["hecho"], b["simulacro"], b["etiqueta"]) == esperado
    assert b["fin"] == pa.fin_de(inicio)


def test_dias_totales_con_el_tope():
    D = escenario("tope")
    F = pa.calcular(D, ahora_de(D))["filas"]
    assert F["P02"]["dias_total"] == 13 and F["P01"]["dias_total"] == 30


def test_revisar_pdf_falla_con_un_texto_malo(monkeypatch, tmp_path):
    import revisar_pdf as rv

    monkeypatch.setattr(rv, "ESPERADO", {"x": (["debe estar"], ["no debe estar"])})
    monkeypatch.setattr(sys, "argv", ["revisar_pdf.py", str(tmp_path)])
    for texto in ("otra cosa", "debe estar y no debe estar"):
        monkeypatch.setattr(rv, "texto", lambda _pdf, t=texto: t)
        with pytest.raises(SystemExit):
            rv.main()
    monkeypatch.setattr(rv, "texto", lambda _pdf: "debe estar")
    rv.main()  # el texto correcto pasa


# ------------------------------------------------- cuarta pasada del probador: privacidad (12/11)





def test_extraer_anonimiza_sin_nada_alrededor():
    """La llamada es una sentencia suelta de main(): ni dentro de un with (suppress), ni de un try o un if."""
    arbol = ast.parse((AQUI / "extraer.py").read_text(encoding="utf-8"))
    main = next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    sueltas = [n for n in main.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
               and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "anonimizar"]
    assert len(sueltas) == 1


def test_calcular_trabaja_en_hora_de_lima():
    utc = dt.datetime(2026, 11, 12, 0, 30, tzinfo=dt.UTC)  # 19:30 del 11/11 en Lima
    M = pa.calcular(datos_sinteticos(), utc)
    assert M["ahora"].utcoffset() == dt.timedelta(hours=-5)
    assert M["filas"]["P01"]["dia"] == 6  # contado en Lima; en UTC serían 7


# ------------------------------------------------- privacidad: lista blanca (12/11)

def con_fila(tabla: str, **fila) -> dict:
    return {"participantes": [{"id": UUID_1, "codigo": "P01"}], tabla: [fila]}


def test_anonimizar_cambia_el_uuid_por_el_codigo():
    datos = {"participantes": [{"id": UUID_1, "codigo": "P01"}],
             "usos_dia_part": [{"id": UUID_1, "dia": "2026-11-10", "n": 3}],
             "apps_distintas": [{"id": "desconocido", "apps": 1}, {"id": "", "apps": 2}]}
    pa.anonimizar(datos)
    assert datos["participantes"] == [{"codigo": "P01"}]
    assert datos["usos_dia_part"] == [{"codigo": "P01", "dia": "2026-11-10", "n": 3}]
    assert datos["apps_distintas"] == [{"codigo": "?", "apps": 1}, {"codigo": "?", "apps": 2}]


def test_anonimizar_sin_id_en_participantes():
    datos = {"participantes": [{"codigo": "P01"}], "cobertura": [{"codigo": "P01", "dia": "2026-11-10"}]}
    assert pa.anonimizar(datos) == {"participantes": [{"codigo": "P01"}],
                                    "cobertura": [{"codigo": "P01", "dia": "2026-11-10"}]}


@pytest.mark.parametrize("columna", ["latitud", "LATITUD", "latitude", "lat", "lng_prom", "lat_prom", "x", "y",
                                     "centro", "email", "correo", "paquete_hash", "participante_id", "usuario_id",
                                     "\u200blat", " codigo", UUID_1, "ana.perez@gmail.com", "-12.0464,-77.0428"])
def test_columna_fuera_del_esquema(columna):
    with pytest.raises(ValueError, match="ESQUEMA"):
        pa.anonimizar(con_fila("apps_part", codigo="P01", **{columna: 1}))


@pytest.mark.parametrize("datos", [{"participantes": [], "meta": {"id": "x"}},
                                   {"participantes": [], "puntos": [{"codigo": "P01"}]},
                                   {"participantes": [], "por_correo": {"ana@gmail.com": 3}}])
def test_tabla_fuera_del_esquema(datos):
    with pytest.raises(ValueError, match="tabla"):
        pa.anonimizar(datos)


@pytest.mark.parametrize("valor", [[-12.0464, -77.0428], [-77.0428, -12.0464], (-12.0464, -77.0428), (UUID_1,),
                                   {"lat": -12.0464}, [-12.0464, None, -77.0428]])
def test_solo_valores_sueltos(valor):
    with pytest.raises(ValueError, match="sueltos"):
        pa.anonimizar(con_fila("eventos_tipo_dia", codigo="P01", tipo=valor))


def test_valor_que_no_es_json():
    import uuid

    with pytest.raises(ValueError):
        pa.anonimizar(con_fila("eventos_tipo_dia", codigo="P01", tipo=uuid.UUID(UUID_1)))


@pytest.mark.parametrize("texto", [
    UUID_1, UUID_1.upper(), UUID_1.replace("-", ""), "u" + UUID_1.replace("-", ""), SHA, SHA.upper(), "id_" + SHA,
    "ana.perez@gmail.com", "ana.perez@uni.edu.pe", "escribir a ana@x.com mañana",
    "-12.0464,-77.0428", "-12.046,-77.043", "-12.0464 ,-77.0428", "-12.0464;-77.0428", "-12.0464 -77.0428",
    "-12.0464|-77.0428", "-12.0464/-77.0428", "-12,0464; -77,0428", "POINT(-77.0428 -12.0464)",
    "lat=-12.0464 lon=-77.0428", "−12.0464,−77.0428", "estuvo en -12.0464,-77.0428 a las 9",
])
def test_texto_con_datos_personales(texto):
    with pytest.raises(ValueError):
        pa.anonimizar(con_fila("eventos_tipo_dia", codigo="P01", tipo=texto))


@pytest.mark.parametrize("tabla, fila", [
    ("apps_part", {"codigo": "P01", "paquete": "com.whatsapp", "n": 3, "segundos": 120, "desde_catalogo": True}),
    ("participantes", {"codigo": "P02", "modelo_celular": "Xiaomi 2201117TG", "version_android": 34,
                       "inicio": "2026-11-10", "retirado": False, "consentimiento": "2026-11"}),
    ("celular", {"codigo": "P01", "dia": "2026-11-10", "bateria": 60.5, "cargando": 0.25, "ahorro": 0.0}),
    ("eventos_tipo_dia", {"codigo": "P01", "tipo": "pe.uni.contextapp.uso.registrado", "dia": "2026-11-10",
                          "n": 10}),
    ("usos_categoria", {"categoria": "mensajeria", "es_critica": False, "n": -12, "segundos": None}),
    ("tamano", {"base": "10 MB", "bytes": 10_000_000}),
])
def test_lo_legitimo_pasa(tabla, fila):
    pa.anonimizar(con_fila(tabla, **fila))


@pytest.mark.parametrize("parametros", [{"otro": 1}, {"horas_atencion": [6]}, {"catalogo_desde": UUID_1}])
def test_parametros_con_forma_esperada(parametros):
    with pytest.raises(ValueError):
        pa.revisar_privacidad({"participantes": [], "parametros": parametros})


ESCENARIOS = ["normal", "dia1", "termino", "nadie", "tope", "varios", "empate", "difieren"]


@pytest.mark.parametrize("nombre", ESCENARIOS)
def test_los_escenarios_pasan_la_revision(nombre):
    pa.anonimizar(escenario(nombre))  # el camino de extraer.py: anonimizar reduce el modelo a la marca


def test_cada_escenario_se_arma_y_se_revisa_en_el_ci():
    """Un escenario nuevo tiene que ir en revisar_pdf.ESPERADO y en el bucle de reporte.yml."""
    import revisar_pdf

    assert list(revisar_pdf.ESPERADO) == ESCENARIOS
    yml = (AQUI.parent.parent / ".github" / "workflows" / "reporte.yml").read_text(encoding="utf-8")
    assert f"for e in {' '.join(ESCENARIOS)}; do" in yml


def test_el_esquema_cubre_cada_consulta():
    nombres = set(consultas())
    assert nombres - set(pa.ESQUEMA) == set(), "una consulta de extraer.py sin su lista en ESQUEMA"
    # supabase_tamano es una consulta suelta de main(); las de la corrida de ml/ salen de sus CSV.
    ex = extraer_sin_base()
    assert set(pa.ESQUEMA) - nombres == {"supabase_tamano", *ex.CSV_MODELOS, "modelos_corrida"}, \
        "ESQUEMA con una tabla que extraer.py ya no saca"




# ------------------------------------------------- quinta pasada del probador: privacidad (12/11)

def test_paquete_fuera_del_catalogo_no_sale():
    datos = {"participantes": [{"id": UUID_1, "codigo": "P01"}],
             "catalogo": [{"paquete": "com.whatsapp", "nombre": "WhatsApp", "categoria": "mensajeria",
                           "es_critica": False}],
             "apps_part": [{"id": UUID_1, "paquete": "com.grindrapp.android", "n": 3},
                           {"id": UUID_1, "paquete": "com.whatsapp", "n": 5}],
             "apps_hora_part": [{"id": UUID_1, "paquete": "com.grindrapp.android", "hora": 9, "n": 1}]}
    pa.anonimizar(datos)
    assert [r["paquete"] for r in datos["apps_part"]] == [None, "com.whatsapp"]
    assert datos["apps_hora_part"][0]["paquete"] is None
    assert "grindr" not in json.dumps(datos)


def test_sin_catalogo_ningun_paquete_sale():
    datos = {"participantes": [], "apps_part": [{"codigo": "P01", "paquete": "com.whatsapp", "n": 1}]}
    assert pa.anonimizar(datos)["apps_part"][0]["paquete"] is None


def test_cada_fila_recibe_su_codigo():
    otro = UUID_1.replace("3f2b", "4a5c")
    datos = {"participantes": [{"id": UUID_1, "codigo": "P01"}, {"id": otro, "codigo": "P02"}],
             "cobertura": [{"id": otro, "dia": "2026-11-10"}, {"id": UUID_1, "dia": "2026-11-10"}]}
    pa.anonimizar(datos)
    assert [r["codigo"] for r in datos["cobertura"]] == ["P02", "P01"]


@pytest.mark.parametrize("valor", ["ana-@x.com", "x" + UUID_1, "a" * 300 + UUID_1])
def test_texto_con_datos_personales_en_cualquier_lugar(valor):
    with pytest.raises(ValueError):
        pa.anonimizar(con_fila("eventos_tipo_dia", codigo="P01", tipo=valor, n=1))


@pytest.mark.parametrize("suelto, valor", [("extraido_en", ["-12.0464,-77.0428"]), ("extraido_en", UUID_1),
                                           ("catalogo_desde", UUID_1), ("extraido_en", 3)])
def test_valores_sueltos_del_nivel_superior(suelto, valor):
    with pytest.raises(ValueError):
        pa.revisar_privacidad({"participantes": [], suelto: valor})


# ------------------------------------------------- sexta pasada del probador: privacidad (12/11)

def columnas_del_select(sql: str) -> set[str]:
    """Las columnas del select principal de una consulta (alias o último nombre), con id como codigo."""
    # El select principal, no el de una CTE (las de movilidad empiezan con «with»).
    s = select_principal(sql)
    i = len("select")
    prof, ini, partes = 0, i, []
    for j in range(i, len(s)):
        c = s[j]
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
        elif prof == 0 and c == ",":
            partes.append(s[ini:j])
            ini = j + 1
        elif prof == 0 and re.match(r"from\b", s[j:], re.IGNORECASE) and not (s[j - 1].isalnum() or s[j - 1] == "_"):
            partes.append(s[ini:j])
            break
    else:
        partes.append(s[ini:])
    out = set()
    for p in partes:
        m = re.search(r"\bas\s+(\w+)\s*$", p.strip(), re.IGNORECASE)
        nombre = m.group(1) if m else re.findall(r"\w+", p)[-1]
        out.add("codigo" if nombre == "id" else nombre)
    return out


def test_las_columnas_de_cada_consulta_son_las_del_esquema():
    """Agregar latitud a una consulta, o quitar una columna de ESQUEMA, tiene que fallar aquí."""
    distintas = {n: (sorted(columnas_del_select(sql)), sorted(pa.ESQUEMA[n]))
                 for n, sql in consultas().items() if columnas_del_select(sql) != pa.ESQUEMA[n]}
    assert distintas == {}


@pytest.mark.parametrize("modelo, sale", [
    ("Xiaomi 23053RN02L", "Xiaomi"), ("samsung SM-G991B/DS", "Samsung"), ("motorola moto e(7) plus", "Motorola"),
    ("TECNO KI5q", "Tecno"), ("latitud -12.0464 longitud -77.0428", "Otra"), ("Celular de Ana Pérez", "Otra"),
    ("3f2b8a1e_9c4d_4e5f_8a7b_1c2d3e4f5a6b", "Otra"), ("+51 987 654 321", "Otra"),
    ("Samsung Ana Pérez 987654321", "Samsung"), (None, None),
])
def test_del_modelo_solo_sale_la_marca(modelo, sale):
    datos = pa.anonimizar({"participantes": [{"id": UUID_1, "codigo": "P01", "modelo_celular": modelo}]})
    assert datos["participantes"][0]["modelo_celular"] == sale
    assert "Ana" not in json.dumps(datos) and "987" not in json.dumps(datos)


def test_bordes_del_hash():
    def catalogo(nombre):
        return {"participantes": [], "catalogo": [{"paquete": "com.x", "nombre": nombre, "categoria": "otro",
                                                  "es_critica": False}]}
    pa.anonimizar(catalogo("a" * 31))
    with pytest.raises(ValueError):
        pa.anonimizar(catalogo("a" * 32))


def test_una_tabla_tiene_que_ser_lista():
    with pytest.raises(ValueError):
        pa.revisar_privacidad({"participantes": ({"codigo": "P01"},)})
    pa.revisar_privacidad({"participantes": [], "catalogo_desde": "2026-11-08"})  # un datos.json viejo


def correr_extraer(tmp_path, monkeypatch, env_archivo: str = "", entorno: dict | None = None,
                   falla: str | None = None, cobertura: tuple | None = None,
                   ultimo: tuple | None = None) -> tuple[dict, list]:
    """extraer.main() con una base falsa. Devuelve el datos.json escrito y las consultas con sus parámetros."""
    import importlib
    import types

    registro, lecturas = [], []

    class Col:
        def __init__(self, n):
            self.name = n

    class Cur:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            registro.append((sql, params))
            if falla and falla in sql:
                raise falso.Error("la base falló")
            if "from public.participantes p" in sql:
                self.description = [Col("id"), Col("codigo"), Col("modelo_celular")]
                self.filas = [(UUID_1, "P01", "Xiaomi Ana 987654321")]
            elif "calidad.cobertura_diaria" in sql:
                self.description = [Col("id"), Col("dia"), Col("ventanas"), Col("eventos")]
                self.filas = [cobertura or (UUID_1, "2026-11-10", 90, 300)]
            elif ultimo and "max(recibido_en)" in sql:
                self.description, self.filas = [Col("id"), Col("recibido")], [ultimo]
            else:
                self.description, self.filas = [], []

        def fetchall(self):
            return self.filas

    class Con:
        read_only = False
        rollbacks = 0

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            lecturas.append(self.read_only)
            return Cur()

        def rollback(self):
            Con.rollbacks += 1

    falso = types.ModuleType("psycopg")
    falso.Error = type("Error", (Exception,), {})
    falso.connect = lambda *a, **k: Con()
    monkeypatch.setitem(sys.modules, "psycopg", falso)
    sys.modules.pop("extraer", None)
    extraer = importlib.import_module("extraer")
    raiz = tmp_path / "raiz"
    (raiz / "infra").mkdir(parents=True)
    (raiz / "infra" / ".env").write_text("SUPABASE_DB_URL=x\nSERVICIOS_DB_URL=y\n" + env_archivo, encoding="utf-8")
    salida = tmp_path / "datos.json"
    monkeypatch.setattr(sys, "argv", ["extraer.py", str(raiz), str(salida)])
    for k in [k for k in os.environ if k.startswith("REPORTE_")]:
        monkeypatch.delenv(k)
    for k, v in (entorno or {}).items():
        monkeypatch.setenv(k, v)
    extraer.main()
    sys.modules.pop("extraer", None)
    datos = json.loads(salida.read_text(encoding="utf-8"))
    datos["_rollbacks"] = Con.rollbacks
    datos["_lecturas"] = lecturas
    return datos, registro


def test_extraer_escribe_solo_la_marca(tmp_path, monkeypatch):
    """De punta a punta: el archivo escrito no lleva el UUID, ni el modelo completo, y sí el código."""
    datos, _ = correr_extraer(tmp_path, monkeypatch)
    texto = (tmp_path / "datos.json").read_text(encoding="utf-8")
    assert UUID_1 not in texto and "Ana" not in texto and "987654321" not in texto
    assert datos["participantes"] == [{"codigo": "P01", "modelo_celular": "Xiaomi"}]
    assert datos["cobertura"] == [{"dia": "2026-11-10", "ventanas": 90, "eventos": 300, "codigo": "P01"}]


def test_extraer_pasa_la_fecha_del_catalogo_a_sus_consultas(tmp_path, monkeypatch):
    _, registro = correr_extraer(tmp_path, monkeypatch, env_archivo="REPORTE_CATALOGO_DESDE=2026-11-09\n")
    con_fecha = [(sql, p) for sql, p in registro if p]
    assert con_fecha and all(p == {"desde": "2026-11-09"} for _, p in con_fecha)
    assert all("%(desde)s" in sql for sql, _ in con_fecha)
    assert all(not p for sql, p in registro if "%(desde)s" not in sql)  # filas() pasa ()


def test_el_entorno_manda_sobre_el_env(tmp_path, monkeypatch):
    datos, _ = correr_extraer(tmp_path, monkeypatch, env_archivo="REPORTE_HORAS_SIN_ENVIO=24\n",
                              entorno={"REPORTE_HORAS_SIN_ENVIO": "48"})
    assert datos["parametros"]["horas_sin_envio"] == 48.0


def test_una_consulta_que_falla_queda_vacia(tmp_path, monkeypatch):
    datos, _ = correr_extraer(tmp_path, monkeypatch, falla="calidad.cobertura_diaria")
    assert datos["cobertura"] == [] and datos["_rollbacks"] == 1
    assert datos["participantes"][0]["codigo"] == "P01"  # siguió con el resto


# ------------------------------------------------- séptima pasada del probador: formatos (12/11)

@pytest.mark.parametrize("texto, sale", [("2026-11", True), ("2026-10,2026-11", True),
                                         ("Ana Pérez Quispe 987654321", True), ("DNI 45678912", True),
                                         ("1204-64,7704-28", True), (None, False)])
def test_del_consentimiento_solo_sale_si_hay(texto, sale):
    datos = pa.anonimizar({"participantes": [{"id": UUID_1, "codigo": "P01", "consentimiento": texto}]})
    assert datos["participantes"][0]["consentimiento"] == sale
    assert "Ana" not in json.dumps(datos) and "456" not in json.dumps(datos) and "1204" not in json.dumps(datos)


@pytest.mark.parametrize("texto", [
    "latitud -12.0464 longitud -77.0428", "12.0464S 77.0428W", "12°02'47\"S 77°02'34\"W", "12.0464,77.0428",
    "-12.05 -77.04", "3f2b8a1e_9c4d_4e5f_8a7b_1c2d3e4f5a6b", "3f2b8a1e 9c4d 4e5f 8a7b 1c2d3e4f5a6b",
    "ana.perez @gmail.com", "ana.perez(at)gmail.com", "Ana Pérez", "+51 987 654 321",
])
def test_ningun_texto_libre_en_una_columna_cerrada(texto):
    with pytest.raises(ValueError, match="FORMATOS"):
        pa.revisar_privacidad({"participantes": [], "eventos_tipo_dia": [{"codigo": "P01", "tipo": texto}]})


def test_una_columna_de_texto_sin_formato_no_pasa(monkeypatch):
    monkeypatch.setitem(pa.ESQUEMA, "alertas", pa.ESQUEMA["alertas"] | {"nota"})
    with pytest.raises(ValueError, match="FORMATOS"):
        pa.revisar_privacidad({"participantes": [], "alertas": [{"codigo": "sin_datos", "nota": "hola"}]})
    with pytest.raises(ValueError, match="FORMATOS"):  # en alertas, codigo es el tipo de alerta
        pa.revisar_privacidad({"participantes": [], "alertas": [{"codigo": "P01 Ana", "n": 1}]})


@pytest.mark.parametrize("fabricante, sale", [("ZTE 8045", "Zte"), ("HMD Global", "Hmd"), ("LGE LM-K420", "Lge"),
                                              ("INFINIX MOBILITY LIMITED", "Infinix"), ("Google Pixel 7", "Google"),
                                              ("OnePlus", "Oneplus"), ("TECNO TECNO KJ5", "Tecno"), ("", "Otra")])
def test_marcas_de_fabricantes_reales(fabricante, sale):
    assert pa.marca(fabricante) == sale


def test_revisar_algo_que_no_es_un_objeto():
    with pytest.raises(ValueError):
        pa.revisar_privacidad([])


def test_extraer_con_los_tipos_reales_de_psycopg(tmp_path, monkeypatch):
    """psycopg devuelve date, datetime con zona y Decimal: filas() los pasa a texto ISO y a float."""
    from decimal import Decimal

    datos, _ = correr_extraer(tmp_path, monkeypatch, cobertura=(UUID_1, dt.date(2026, 11, 10), 90, Decimal(300)),
                              ultimo=(UUID_1, dt.datetime(2026, 11, 10, 9, 30, tzinfo=pa.LIMA)))
    assert datos["cobertura"] == [{"dia": "2026-11-10", "ventanas": 90, "eventos": 300.0, "codigo": "P01"}]
    assert datos["ultimo_envio"] == [{"recibido": "2026-11-10T09:30:00-05:00", "codigo": "P01"}]


def test_extraer_abre_las_dos_bases_en_solo_lectura(tmp_path, monkeypatch):
    datos, _ = correr_extraer(tmp_path, monkeypatch)
    assert datos["_lecturas"] == [True, True]


# ------------------------------------------------- octava pasada del probador: cada formato (12/11)

@pytest.mark.parametrize("tabla, columna, malo", [
    ("participantes", "codigo", "P01 Ana"), ("participantes", "codigo", "P12345"),
    ("cobertura", "dia", "2026-11-10 Ana"), ("cobertura", "dia", "Ana"),
    ("participantes", "creado", "2026-11-10x"), ("participantes", "inicio", "10/11/2026"),
    ("ultimo_envio", "recibido", "2026-11-10T09:30:00"),  # sin zona horaria
    ("ultimo_envio", "ocurrido", "2026-11-10T09:30:00-05:00 Ana"),
    ("eventos_origen", "primero", "ayer"), ("eventos_origen", "ultimo_guardado", "2026-11-10"),
    ("eventos_origen", "origen", "real Ana"),
    ("participantes", "modelo_celular", "Samsung Galaxy"), ("participantes", "modelo_celular", "samsung"),
    ("participantes", "flavor", "recoleccion 1"), ("movimiento", "actividad", "a pie"),
    ("movimiento_todo", "transicion", "e" * 31), ("red", "red", "ana perez"),
    ("usos_categoria", "categoria", "Banca"), ("simulacros", "escenario", "Ana"),
    ("perfil_edad", "valor", "ana perez"), ("lugares", "tipo", "casa de Ana"),
    ("eventos_tipo_dia", "tipo", "pe.uni.contextapp.uso registrado"),
    ("catalogo", "paquete", "Ana Perez"), ("catalogo", "nombre", "Ana: 987"), ("catalogo", "nombre", "a" * 61),
    ("tamano", "base", "Ana"), ("tamano", "base", "51 MB Ana"),
    ("alertas", "codigo", "P01"),
])
def test_cada_formato_rechaza_un_valor_malo(tabla, columna, malo):
    with pytest.raises(ValueError, match="FORMATOS"):
        pa.revisar_privacidad({"participantes": [], tabla: [{columna: malo}]})


@pytest.mark.parametrize("tabla, columna, bueno", [
    ("participantes", "codigo", "P1000"), ("catalogo", "paquete", "com.UCMobile.intl"),
    ("catalogo", "nombre", "X (Twitter)"), ("tamano", "base", "1.2 PB"), ("eventos_origen", "origen", "?"),
    ("ultimo_envio", "recibido", "2026-11-10T09:30:00Z"), ("ultimo_envio", "recibido", "2026-11-10T09:30:00.5+00:00"),
    ("eventos_tipo_dia", "tipo", "pe.uni.contextapp.uso.registrado.v1"),
])
def test_cada_formato_acepta_lo_legitimo(tabla, columna, bueno):
    pa.revisar_privacidad({"participantes": [], tabla: [{columna: bueno}]})


@pytest.mark.parametrize("nombre", ["id 3f2b8a1e-9c4d-4e5f-8a7b-1c2d3e4f5a6b", "3f2b8a1e_9c4d_4e5f_8a7b_1c2d3e4f5a6b",
                                    "-12.0464 -77.0428"])
def test_segunda_capa_en_un_texto_permitido(nombre):
    """«nombre» admite espacios y guiones: ahí actúan los detectores de UUID y de coordenadas."""
    with pytest.raises(ValueError, match="UUID|coordenadas"):
        pa.revisar_privacidad({"participantes": [], "catalogo": [{"nombre": nombre}]})


def test_una_fila_que_no_es_objeto():
    with pytest.raises(ValueError):
        pa.revisar_privacidad({"participantes": [[-12.0464, -77.0428]]})


def test_extraer_conserva_nulos_y_el_tamano_de_supabase(tmp_path, monkeypatch):
    datos, _ = correr_extraer(tmp_path, monkeypatch, ultimo=(UUID_1, None))
    assert datos["ultimo_envio"] == [{"recibido": None, "codigo": "P01"}]
    assert "supabase_tamano" in datos


# ------------------------------------------------- novena pasada del probador (12/11): veredicto limpio

def test_extraer_no_imprime_datos_crudos(tmp_path, monkeypatch, capsys):
    correr_extraer(tmp_path, monkeypatch)
    consola = capsys.readouterr().out
    assert UUID_1 not in consola and "Ana" not in consola and "987654321" not in consola


def test_coordenada_con_tres_decimales():
    with pytest.raises(ValueError, match="coordenadas"):
        pa.revisar_privacidad({"participantes": [], "catalogo": [{"nombre": "-12.046 -77.043"}]})


@pytest.mark.parametrize("datos", [{"participantes": [[UUID_1]]}, {"participantes": [], "apps_part": ["oculto"]}])
def test_anonimizar_con_filas_que_no_son_objeto(datos):
    with pytest.raises(ValueError):
        pa.anonimizar(datos)


# ------------------------------------------------- movilidad (12/11)

def test_movilidad_solo_en_dias_completos_con_gps_suficiente():
    F = pa.calcular(datos_sinteticos(), AHORA)["filas"]
    r = F["P01"]
    # Cuentan hace 4, 3 (justo 12 horas) y 1: km 10, 4 y 6; ni el día 1, ni hoy, ni el de 11 horas.
    assert r["dias_movilidad"] == 3
    assert r["km_dia"] == 6.0
    assert r["radio_km"] == 2.0
    assert r["lugares_dia"] == 2
    assert r["entropia"] == pytest.approx(0.45)  # mediana de 0,9 y 0,0; el día sin lugares (nulo) no cuenta


def test_en_casa_y_en_transito_con_los_mismos_dias():
    M = pa.calcular(datos_sinteticos(), AHORA)
    r = M["filas"]["P01"]
    # 8 puntos en casa, 2 en tránsito y 2 en el trabajo; los 100 del día de 11 horas y los de hoy no cuentan.
    assert r["pct_casa"] == pytest.approx(8 / 12)
    assert r["pct_transito"] == pytest.approx(2 / 12)
    m = pa.matriz_estados(M, "P01")
    assert m.shape == (24, len(pa.ESTADOS))
    assert m[3, pa.ESTADOS.index("casa")] == 1.0
    assert m[8, pa.ESTADOS.index("trabajo")] == m[8, pa.ESTADOS.index("transito")] == 0.5
    assert np.isnan(m[9]).all() and np.isnan(m[0]).all()
    np.testing.assert_allclose(np.nansum(m, axis=1)[[3, 8]], 1.0)


def test_aperturas_en_lugar_habitual():
    M = pa.calcular(datos_sinteticos(), AHORA)
    r = M["filas"]["P01"]
    # Críticas con ubicación: 12 casa + 4 otro lugar + 2 parada + 2 tránsito → 16 de 20 (justo el mínimo).
    assert r["pct_habitual_criticas"] == pytest.approx(0.8)
    assert r["criticas_ubicadas"] == 20
    # Todas: (12 + 4 + 20 + 10) de (20 + 40) con ubicación.
    assert r["pct_habitual"] == pytest.approx(46 / 60)
    assert M["filas"]["P02"]["pct_habitual"] is None  # solo aperturas sin ubicación
    assert M["filas"]["P02"]["pct_habitual_criticas"] is None
    crit = pa.reparto_aperturas(M, True)
    todas = pa.reparto_aperturas(M, False)
    np.testing.assert_allclose(crit[0], [12 / 25, 4 / 25, 4 / 25, 5 / 25])
    np.testing.assert_allclose(todas[0], [32 / 125, 14 / 125, 14 / 125, 65 / 125])
    np.testing.assert_allclose(todas[1], [0, 0, 0, 1])
    assert np.isnan(crit[1]).all()  # P02 no tiene aperturas críticas


def test_con_pocas_aperturas_ubicadas_no_hay_porcentaje():
    D = datos_sinteticos()
    for r in D["aperturas_lugar"]:
        if r["codigo"] == "P01" and r["es_critica"] and r["estado"] == "transito":
            r["n"] = 1  # 19 críticas con ubicación
    r = pa.calcular(D, AHORA)["filas"]["P01"]
    assert r["criticas_ubicadas"] == 19
    assert r["pct_habitual_criticas"] is None
    assert r["pct_habitual"] == pytest.approx(46 / 59)  # todas: 59 con ubicación, sí alcanza


def test_aperturas_solo_del_dia_1_al_30():
    """La app guarda lo de antes del primer envío y el servidor lo acepta: eso no es del estudio."""
    D = escenario("termino")
    D["aperturas_lugar"] += [
        {"codigo": "P01", "dia": _dia(6), "es_critica": True, "estado": "transito", "n": 1000},  # antes del día 1
        {"codigo": "P01", "dia": _dia(5), "es_critica": True, "estado": "casa", "n": 4},  # el día 1 cuenta
        {"codigo": "P01", "dia": _dia(0), "es_critica": True, "estado": "casa", "n": 4},  # hoy cuenta
        {"codigo": "P04", "dia": _dia(40), "es_critica": True, "estado": "casa", "n": 10},  # su día 1
        {"codigo": "P04", "dia": _dia(11), "es_critica": True, "estado": "casa", "n": 10},  # su día 30
        {"codigo": "P04", "dia": _dia(10), "es_critica": True, "estado": "transito", "n": 1000},  # ya terminó
    ]
    F = pa.calcular(D, AHORA)["filas"]
    assert F["P01"]["criticas_ubicadas"] == 28
    assert F["P01"]["pct_habitual_criticas"] == pytest.approx(24 / 28)
    assert F["P04"]["criticas_ubicadas"] == 24
    assert F["P04"]["pct_habitual_criticas"] == 1.0


def test_sin_movilidad_todo_queda_vacio():
    F = pa.calcular(datos_sinteticos(), AHORA)["filas"]["P02"]
    assert F["dias_movilidad"] == 0
    assert all(F[k] is None for k in ("km_dia", "radio_km", "lugares_dia", "entropia", "pct_casa", "pct_transito"))


def test_movilidad_de_quien_no_cuenta_se_ignora():
    D = datos_sinteticos()
    D["movilidad_dia"].append({"codigo": "P03", "dia": _dia(2), "puntos": 90, "horas_gps": 24, "km": 1.0,
                               "radio_m": 10.0, "lugares": 1, "entropia": 0.0})
    D["estado_hora"].append({"codigo": "P03", "dia": _dia(2), "hora": 1, "estado": "casa", "n": 3})
    D["aperturas_lugar"].append({"codigo": "P03", "dia": _dia(2), "es_critica": True, "estado": "casa", "n": 3})
    D["estado_hora"].append({"codigo": "P01", "dia": _dia(4), "hora": 5, "estado": "desconocido", "n": 9})
    M = pa.calcular(D, AHORA)  # P03 no tiene día 1; un estado desconocido no suma
    assert "P03" not in M["filas"]
    assert M["filas"]["P01"]["pct_casa"] == pytest.approx(8 / 12)


def test_movilidad_corta_en_el_dia_30():
    D = escenario("termino")
    D["movilidad_dia"] += [{"codigo": "P04", "dia": _dia(n), "puntos": 90, "horas_gps": 24, "km": float(n),
                            "radio_m": 100.0, "lugares": 1, "entropia": 0.0} for n in (39, 12, 11, 5)]
    F = pa.calcular(D, AHORA)["filas"]["P04"]
    # Su día 1 fue hace 40 días y el 30, hace 11: cuentan hace 39, 12 y 11; hace 5 ya terminó.
    assert F["dias_movilidad"] == 3
    assert F["km_dia"] == 12.0


@pytest.mark.parametrize("tabla, fila", [
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "km": -12.0464}),
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "radio_m": -77.0428}),
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "entropia": float("nan")}),
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "km": float("-inf")}),
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "km": float("inf")}),
    ("estado_hora", {"codigo": "P01", "dia": "2026-11-10", "hora": 3, "estado": "casa", "n": -1}),
    ("aperturas_lugar", {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "casa", "n": -3}),
    ("aperturas_lugar", {"codigo": "P01", "dia": _dia(2), "es_critica": True, "estado": "-12.0464 -77.0428", "n": 3}),
    ("estado_hora", {"codigo": "P01", "dia": "2026-11-10", "hora": 3, "estado": "Casa de Ana", "n": 1}),
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "latitud": 12.0464}),
])
def test_movilidad_no_deja_pasar_coordenadas(tabla, fila):
    with pytest.raises(ValueError):
        pa.anonimizar(con_fila(tabla, **fila))


@pytest.mark.parametrize("tabla, fila", [
    ("movilidad_dia", {"codigo": "P01", "dia": "2026-11-10", "puntos": 80, "horas_gps": 20, "km": 0.0,
                       "radio_m": 10.0, "lugares": 0, "entropia": None}),
    ("estado_hora", {"codigo": "P01", "dia": "2026-11-10", "hora": 0, "estado": "transito", "n": 1}),
    ("aperturas_lugar", {"codigo": "P01", "dia": _dia(2), "es_critica": False, "estado": "sin_ubicacion", "n": 0}),
])
def test_movilidad_legitima_pasa(tabla, fila):
    pa.anonimizar(con_fila(tabla, **fila))


def test_los_negativos_solo_se_frenan_en_las_tablas_de_movilidad():
    pa.anonimizar(con_fila("usos_categoria", categoria="otro", es_critica=False, n=-1, segundos=None))


def test_nombres_de_cada_estado():
    """Los estados que saca extraer.py, los que acepta la privacidad y los que nombra el reporte son los mismos."""
    assert set(pa.NOMBRE_ESTADO) == set(pa.ESTADOS) | {"sin_ubicacion"} == set(pa._GRUPO_APERTURA)
    assert pa.FORMATOS["estado"].pattern.split("|") == pa.ESTADOS + ["sin_ubicacion"]
    sql = "".join(extraer_sin_base().GEOMETRICAS.values())
    assert set(re.findall(r"'([a-z_]+)'", sql)) - {"real"} == set(pa.NOMBRE_ESTADO)


# ------------------------------------------------- modelo y prueba de campo (01/12)

def test_resumen_del_modelo():
    R = pa.resumen_modelos(con_modelo({}))
    assert R["corte"] == dt.date(2026, 12, 1)
    assert [v["codigo"] for v in R["validez"]] == ["P01", "P02"]  # por cobertura, de mayor a menor
    assert R["validos"] == ["P01"]
    # Ordenados por su mejor AUC, no por nombre: knn iría antes que bosque.
    assert R["algoritmos"] == ["bosque", "knn"] and R["mejor"] == "bosque"
    assert R["mejor_grupo"] == {"T": pytest.approx(0.70), "LT": pytest.approx(0.94), "LTM": pytest.approx(0.95)}
    # Solo la prueba cruzada: en validación los AUC son 0,01 más altos.
    assert R["media_grupo"]["T"] == pytest.approx(0.65)
    assert R["calor"][("knn", "LTM")] == pytest.approx(0.74)
    e = R["elegidos"][0]
    assert (e["prueba"]["auc_roc"], e["validacion"]["auc_roc"]) == (pytest.approx(0.95), pytest.approx(0.96))
    assert R["resumen"]["auc_roc"] == (pytest.approx(0.95), None)  # un dueño: sin dispersión
    m = pa.matriz_calor(R)
    assert m.shape == (2, 3) and m[0, 2] == pytest.approx(0.95)


def test_la_dispersion_es_entre_duenos_como_en_ml():
    D = con_modelo({})
    D["modelos_validez"].append({**D["modelos_validez"][1], "codigo": "P03"})
    D["modelos_seleccion"].append({**D["modelos_seleccion"][0], "codigo": "P03"})
    D["modelos_metricas"] += [{**r, "codigo": "P03", "auc_roc": r["auc_roc"] - 0.1} for r in D["modelos_metricas"]]
    media, desv = pa.resumen_modelos(D)["resumen"]["auc_roc"]
    assert media == pytest.approx(0.90) and desv == pytest.approx(np.std([0.95, 0.85], ddof=1))


def test_sin_corrida_ni_campo_no_hay_seccion():
    assert pa.resumen_modelos({}) is None and pa.resumen_campo({}) is None
    assert pa.modelo_de(None, "P01") is None
    assert pa.modelo_de(pa.resumen_modelos(con_modelo({})), "P09") is None


def test_resumen_de_la_prueba_de_campo():
    C = pa.resumen_campo(con_modelo({}))
    assert (C["total"], C["activas"], C["pin_activas"], C["ocultas_activas"]) == (13, 6, 1, 0)
    assert (C["fui_yo"], C["no_fui_yo"]) == (1, 2)
    assert [(x["dia"], x["modo"], x["n"], x["pin"], x["alto"]) for x in C["dias"]] == [
        (dt.date(2026, 11, 27), "sombra", 7, 5, 5), (dt.date(2026, 11, 29), "activo", 6, 1, 0)]
    assert C["latencia"]["mediana"] == 12.5


def test_los_datos_del_modelo_pasan_la_revision_de_privacidad():
    pa.anonimizar(con_modelo({"participantes": []}))
    for tabla, columna, valor in [("campo_modelos", "version", "2026-11-25-" + "a" * 32),
                                  ("campo_modelos", "version", "3f580c43-58ce-4dbc-8e66-01a8271a4d7b"),
                                  ("modelos_validez", "motivo", "Cobertura baja"),
                                  ("modelos_metricas", "grupo", "LTMX")]:
        D = con_modelo({"participantes": []})
        D[tabla][0][columna] = valor
        with pytest.raises(ValueError):
            pa.anonimizar(D)
    D = con_modelo({"participantes": []})
    D["modelos_metricas"][0]["latitud"] = 1.0
    with pytest.raises(ValueError):
        pa.anonimizar(D)


def _corrida(carpeta: Path, corte: str, auc: str = "0.9", estado: str | None = "validez_plan") -> Path:
    carpeta.mkdir(parents=True)
    corrida = {"corte": corte} | ({"estado_muestra": estado} if estado else {})
    (carpeta / "corrida.json").write_text(json.dumps(corrida), encoding="utf-8")
    (carpeta / "validez.csv").write_text(
        "codigo,inicio_ventana,dias_con_datos,cobertura,valido,motivo,cumple_original\n"
        "P01,2026-11-03 00:00:00-05:00,24,0.821181,True,cumple,False\n", encoding="utf-8")
    (carpeta / "seleccion.csv").write_text(
        "codigo,grupo,algoritmo,criterio,auc_validacion,calibracion,version,exportado\n"
        "P01,LTM,bosque,x,0.95,criticas,2026-12-01-ltm-24bdf80,True\n", encoding="utf-8")
    cols = sorted(pa.ESQUEMA["modelos_metricas"]) + ["accuracy", "estado_muestra"]
    filas = []
    for conjunto in ("validacion", "prueba_cruzados", "prueba_A"):
        r = {c: "0.5" for c in cols}
        r.update(codigo="P01", grupo="LTM", algoritmo="bosque", conjunto=conjunto, calibracion="",
                 n_dueno="2000", auc_roc=auc, estado_muestra="validez_plan")
        filas.append(",".join(r[c] for c in cols))
    (carpeta / "metricas.csv").write_text(",".join(cols) + "\n" + "\n".join(filas) + "\n", encoding="utf-8")
    (carpeta / "importancias.csv").write_text(
        "nivel,variable,auc_base,caida_auc_media,caida_auc_desviacion,repeticiones,filas,codigo,grupo,algoritmo,"
        "estado_muestra,conjunto\n"
        "bloque,L,0.9,0.35,0.01,5,1000,P01,LTM,bosque,validez_plan,validacion\n"
        "variable,log_distancia_knn,0.9,0.12,0.01,5,1000,P01,LTM,bosque,validez_plan,validacion\n"
        "bloque,L,0.9,0.5,0.01,5,1000,P01,LT,knn,validez_plan,validacion\n", encoding="utf-8")
    return carpeta


def test_leer_modelos_toma_el_corte_mas_reciente(tmp_path):
    ex = extraer_sin_base()
    assert ex.leer_modelos(tmp_path) == {}
    _corrida(tmp_path / "control_b_corte_2026-11-27", "2026-11-27", "0.1")
    _corrida(tmp_path / "control_a_corte_2026-12-01", "2026-12-01", "0.93")
    _corrida(tmp_path / "campo_2026-12-02", "2026-12-02", "0.2")  # no es de control
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_corrida"] == [{"corte": "2026-12-01", "estado_muestra": "validez_plan",
                                         "corrida": "control"}]
    assert [r["conjunto"] for r in datos["modelos_metricas"]] == ["validacion", "prueba_cruzados"]
    r = datos["modelos_metricas"][1]
    assert (r["auc_roc"], r["n_dueno"], r["calibracion"]) == (0.93, 2000, None)
    assert set(r) == pa.ESQUEMA["modelos_metricas"]
    v = datos["modelos_validez"][0]
    assert (v["valido"], v["dias_con_datos"], v["cobertura"]) == (True, 24, 0.821181)
    assert set(v) == pa.ESQUEMA["modelos_validez"]  # sin inicio_ventana ni cumple_original
    pa.anonimizar({"participantes": [], **datos})


# ------------------------------------------------- lo que dejó el probador en el reporte (01/12)

def test_leer_modelos_prefiere_la_corrida_del_plan_a_una_exploratoria(tmp_path):
    # F6: la exploratoria es más nueva, pero mide como dueños a quienes no cumplen la regla.
    ex = extraer_sin_base()
    _corrida(tmp_path / "control_corte_2026-11-27", "2026-11-27", "0.91")
    _corrida(tmp_path / "control_2026-12-03", "2026-11-30", "0.4", estado="exploratorio")
    assert ex.leer_modelos(tmp_path)["modelos_corrida"][0] == {"corte": "2026-11-27",
                                                               "estado_muestra": "validez_plan",
                                                               "corrida": "control"}
    solo = tmp_path / "solo"
    _corrida(solo / "control_x", "2026-11-30", estado="exploratorio")
    assert ex.leer_modelos(solo)["modelos_corrida"][0]["estado_muestra"] == "exploratorio"
    sin = tmp_path / "sin"
    _corrida(sin / "control_y", "2026-11-30", estado=None)
    assert ex.leer_modelos(sin)["modelos_corrida"][0]["estado_muestra"] == "desconocido"


def test_la_corrida_del_plan_gana_a_una_de_estado_desconocido(tmp_path):
    ex = extraer_sin_base()
    _corrida(tmp_path / "control_a", "2026-11-27", "0.9")
    _corrida(tmp_path / "oficial_b", "2026-12-06", "0.2", estado=None)
    assert ex.leer_modelos(tmp_path)["modelos_corrida"][0] == {"corte": "2026-11-27",
                                                               "estado_muestra": "validez_plan",
                                                               "corrida": "control"}


def test_con_el_mismo_corte_gana_la_ultima_escrita(tmp_path):
    ex = extraer_sin_base()
    vieja = _corrida(tmp_path / "control_a", "2026-12-01", "0.1")
    nueva = _corrida(tmp_path / "control_b", "2026-12-01", "0.8")
    os.utime(vieja / "metricas.csv", (2_000_000_000, 2_000_000_000))
    os.utime(nueva / "metricas.csv", (1_000_000_000, 1_000_000_000))
    assert ex.leer_modelos(tmp_path)["modelos_metricas"][1]["auc_roc"] == 0.1


def test_el_ensayo_y_la_oficial_llegan_al_reporte_y_campo_no(tmp_path):
    """Hasta el 03/12 solo se leían las control_*: la oficial del 06/12 habría quedado fuera."""
    ex = extraer_sin_base()
    _corrida(tmp_path / "control_2026-12-01_corte_2026-11-27", "2026-11-27", "0.1")
    _corrida(tmp_path / "ensayo_2026-12-03_shap", "2026-12-03", "0.6")
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_corrida"][0] == {"corte": "2026-12-03", "estado_muestra": "validez_plan",
                                           "corrida": "ensayo"}
    assert datos["modelos_metricas"][1]["auc_roc"] == 0.6
    _corrida(tmp_path / "oficial_2026-12-06", "2026-12-06", "0.8")
    _corrida(tmp_path / "campo_2026-12-07", "2026-12-07", "0.2")
    _corrida(tmp_path / "diag_2026-12-08", "2026-12-08", "0.3")
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_corrida"][0]["corrida"] == "oficial"
    assert datos["modelos_metricas"][1]["auc_roc"] == 0.8
    pa.anonimizar({"participantes": [], **datos})


def test_el_tipo_de_corrida_tiene_forma_cerrada():
    D = {"participantes": [], "modelos_corrida": [{"corte": "2026-12-06", "estado_muestra": "validez_plan",
                                                    "corrida": "oficial"}]}
    pa.anonimizar(D)
    D["modelos_corrida"][0]["corrida"] = "otra_cosa"
    with pytest.raises(ValueError, match="FORMATOS"):
        pa.anonimizar(D)


@pytest.mark.parametrize("valor, pasa", [("control", True), ("ensayo", True), ("oficial", True),
                                         ("campo", False), ("ENSAYO", False), (None, False), (True, False),
                                         (17, False), (12.345678, False)])
def test_la_lista_blanca_de_la_corrida(valor, pasa):
    D = {"participantes": [], "modelos_corrida": [{"corte": "2026-12-06", "estado_muestra": "validez_plan",
                                                    "corrida": valor}]}
    if pasa:
        assert pa.anonimizar(D)["modelos_corrida"][0]["corrida"] == valor
    else:
        with pytest.raises(ValueError):
            pa.anonimizar(D)


@pytest.mark.parametrize("columna, valor", [("corte", 20261206), ("corte", True), ("corte", 2026.1206),
                                           ("estado_muestra", 5), ("estado_muestra", True), ("corrida", 17)])
def test_la_corrida_solo_lleva_texto_en_sus_tres_columnas(columna, valor):
    fila = {"corte": "2026-12-06", "estado_muestra": "validez_plan", "corrida": "oficial"} | {columna: valor}
    with pytest.raises(ValueError, match="TEXTO_OBLIGATORIO"):
        pa.anonimizar({"participantes": [], "modelos_corrida": [fila]})


def test_solo_cuenta_el_prefijo_exacto_de_la_carpeta(tmp_path):
    """En Windows glob no distingue mayúsculas: ENSAYO_x coincidía con ensayo_* y detenía la extracción."""
    ex = extraer_sin_base()
    _corrida(tmp_path / "control_base", "2026-12-01", "0.7")
    for nombre in ("ENSAYO_x", "controlx_x", "Oficial_y", "oficialx", "ensayo"):
        _corrida(tmp_path / nombre, "2026-12-08", "0.1")
    (tmp_path / "oficial_archivo").write_text("no es una carpeta", encoding="utf-8")
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_corrida"][0] == {"corte": "2026-12-01", "estado_muestra": "validez_plan",
                                           "corrida": "control"}
    assert datos["modelos_metricas"][1]["auc_roc"] == 0.7
    pa.anonimizar({"participantes": [], **datos})


def test_el_corte_mas_nuevo_gana_aunque_se_haya_escrito_antes(tmp_path):
    ex = extraer_sin_base()
    oficial = _corrida(tmp_path / "oficial_a", "2026-12-06", "0.8")
    control = _corrida(tmp_path / "control_b", "2026-11-27", "0.1")
    os.utime(oficial / "metricas.csv", (1_000_000_000, 1_000_000_000))
    os.utime(control / "metricas.csv", (2_000_000_000, 2_000_000_000))
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_corrida"][0]["corrida"] == "oficial"
    assert datos["modelos_metricas"][1]["auc_roc"] == 0.8


def test_una_ruta_de_corridas_que_no_es_carpeta_no_trae_modelos(tmp_path):
    ex = extraer_sin_base()
    archivo = tmp_path / "corridas"
    archivo.write_text("no es una carpeta", encoding="utf-8")
    assert ex.leer_modelos(archivo) == {}
    assert ex.leer_modelos(tmp_path / "no_existe") == {}


def test_con_el_mismo_corte_entre_tipos_gana_la_ultima_escrita(tmp_path):
    ex = extraer_sin_base()
    control = _corrida(tmp_path / "control_a", "2026-12-06", "0.1")
    oficial = _corrida(tmp_path / "oficial_a", "2026-12-06", "0.8")
    for nueva, vieja, tipo in ((oficial, control, "oficial"), (control, oficial, "control")):
        os.utime(nueva / "metricas.csv", (2_000_000_000, 2_000_000_000))
        os.utime(vieja / "metricas.csv", (1_000_000_000, 1_000_000_000))
        assert ex.leer_modelos(tmp_path)["modelos_corrida"][0]["corrida"] == tipo


def test_un_datos_sin_tipo_de_corrida_es_de_control():
    D = con_modelo({})
    assert "corrida" not in D["modelos_corrida"][0]
    assert pa.resumen_modelos(D)["corrida"] == "control"


def test_una_corrida_sin_corte_no_se_elige(tmp_path):
    ex = extraer_sin_base()
    _corrida(tmp_path / "control_bien", "2026-11-27")
    rota = tmp_path / "control_rota"
    _corrida(rota, "2026-12-01")
    (rota / "corrida.json").write_text(json.dumps({"corte": None}), encoding="utf-8")
    assert ex.leer_modelos(tmp_path)["modelos_corrida"][0]["corte"] == "2026-11-27"


@pytest.mark.parametrize("corte", [{"corte": None}, {}], ids=["nulo", "ausente"])
def test_una_corrida_del_plan_mas_reciente_sin_corte_no_se_elige(tmp_path, corte):
    ex = extraer_sin_base()
    buena = _corrida(tmp_path / "control_bien", "2026-11-27")
    rota = _corrida(tmp_path / "control_rota", "2026-12-01")
    (rota / "corrida.json").write_text(json.dumps({"estado_muestra": "validez_plan"} | corte),
                                       encoding="utf-8")
    os.utime(buena / "metricas.csv", (1_000_000_000, 1_000_000_000))
    os.utime(rota / "metricas.csv", (2_000_000_000, 2_000_000_000))
    assert ex.leer_modelos(tmp_path)["modelos_corrida"][0]["corte"] == "2026-11-27"


def test_las_medias_son_solo_de_los_duenos_validos():
    # F5: P02 no es válido; si sus filas entraran, el bosque LTM bajaría de 0,95 a 0,725.
    D = con_modelo({})
    D["modelos_metricas"] += [{**r, "codigo": "P02", "auc_roc": 0.5} for r in D["modelos_metricas"]]
    R = pa.resumen_modelos(D)
    assert R["calor"][("bosque", "LTM")] == pytest.approx(0.95)
    assert R["media_grupo"]["T"] == pytest.approx(0.65)
    assert R["duenos"] == ["P01"]
    # En una exploratoria cuentan los que tienen modelo elegido.
    D["modelos_corrida"][0]["estado_muestra"] = "exploratorio"
    D["modelos_seleccion"].append({**D["modelos_seleccion"][0], "codigo": "P02"})
    R = pa.resumen_modelos(D)
    assert R["duenos"] == ["P01", "P02"] and R["calor"][("bosque", "LTM")] == pytest.approx(0.725)


def test_una_celda_sin_dato_queda_vacia_en_el_mapa():
    D = con_modelo({})
    D["modelos_metricas"] = [r for r in D["modelos_metricas"] if (r["algoritmo"], r["grupo"]) != ("knn", "LTM")]
    assert np.isnan(pa.matriz_calor(pa.resumen_modelos(D))[1, 2])


@pytest.mark.parametrize("version", ["Juan Perez", "2026-11-25-lt-12345678", "2026-11-25-criticas-lt-92105EE",
                                     "ensayo-2026-11-25-x-92105ee"])
def test_la_version_del_modelo_tiene_forma_cerrada(version):
    D = con_modelo({"participantes": []})
    D["campo_modelos"][0]["version"] = version
    with pytest.raises(ValueError):
        pa.anonimizar(D)


# ------------------------------------------------- aporte de cada variable (01/12)

def test_resumen_del_aporte_de_cada_variable():
    D = con_modelo({})
    R = pa.resumen_modelos(D)
    I = pa.resumen_importancia(D, R)
    assert [(b, m) for b, m, _ in I["bloques"]] == [("T", 0.04), ("L", 0.35), ("M", 0.01)]
    assert [v["variable"] for v in I["variables"]] == ["log_distancia_knn", "hora_sin", "mov_quieto", "cat_banca"]
    assert [v["bloque"] for v in I["variables"]] == ["L", "T", "M", "T"]
    assert I["variables"][0]["etiqueta"] == "Distancia a su historial de ubicaciones"
    assert I["variables"][3]["etiqueta"] == "Categoría de la app: banca"
    assert (I["sin_aporte"], I["total"]) == (1, 4)
    assert len(pa.resumen_importancia(D, R, n=2)["variables"]) == 2


def test_el_aporte_es_solo_de_los_duenos():
    D = con_modelo({})
    D["modelos_importancias"].append({**D["modelos_importancias"][1], "codigo": "P02", "caida_auc_media": 0.95})
    I = pa.resumen_importancia(D, pa.resumen_modelos(D))
    assert dict((b, m) for b, m, _ in I["bloques"])["L"] == pytest.approx(0.35)


def test_sin_analisis_no_hay_aporte():
    D = con_modelo({})
    R = pa.resumen_modelos(D)
    D["modelos_importancias"] = []
    assert pa.resumen_importancia(D, R) is None
    assert pa.resumen_importancia(con_modelo({}), None) is None


def test_etiquetas_y_bloques_de_las_variables():
    assert pa.etiqueta_variable("ant_mensajeria") == "Categoría anterior: mensajería"
    assert pa.etiqueta_variable("mov_en_vehiculo") == "Movimiento: en vehículo"
    assert pa.etiqueta_variable("algo_nuevo") == "algo nuevo"
    assert [pa.bloque_de(v) for v in ("frecuencia_franja_lugar", "velocidad_ms", "es_habil")] == ["L", "M", "T"]


def test_leer_modelos_trae_solo_las_importancias_del_modelo_elegido(tmp_path):
    ex = extraer_sin_base()
    _corrida(tmp_path / "control_x", "2026-12-01")
    imp = ex.leer_modelos(tmp_path)["modelos_importancias"]
    assert [(r["variable"], r["algoritmo"]) for r in imp] == [("L", "bosque"), ("log_distancia_knn", "bosque")]
    assert set(imp[0]) == pa.ESQUEMA["modelos_importancias"]


# ------------------------------------------------- aporte: lo que dejó el probador (01/12)

def test_el_aporte_cuenta_cero_para_quien_no_usa_el_bloque():
    # F4: con P01 (LTM) y P03 (T), desordenar el lugar no le cambia nada a P03. La media de los
    # dueños es 0,175, no 0,35: contar solo a quien lo usa inflaba el lugar en la figura de H1.
    D = con_modelo({})
    D["modelos_validez"].append({**D["modelos_validez"][1], "codigo": "P03"})
    D["modelos_seleccion"].append({**D["modelos_seleccion"][0], "codigo": "P03", "grupo": "T"})
    D["modelos_metricas"] += [{**r, "codigo": "P03"} for r in D["modelos_metricas"] if r["grupo"] == "T"]
    D["modelos_importancias"] += [
        {**r, "codigo": "P03", "grupo": "T"} for r in D["modelos_importancias"]
        if r["variable"] in ("T", "hora_sin", "cat_banca")]
    I = pa.resumen_importancia(D, pa.resumen_modelos(D))
    bloques = {b: (m, n) for b, m, n in I["bloques"]}
    assert bloques["L"] == (pytest.approx(0.175), 2) and bloques["T"] == (pytest.approx(0.04), 2)
    variables = {v["variable"]: (v["caida"], v["n"]) for v in I["variables"]}
    assert variables["log_distancia_knn"] == (pytest.approx(0.06), 2)
    assert variables["hora_sin"] == (pytest.approx(0.005), 2)
    assert I["duenos"] == 2


def test_una_caida_vacia_no_cuenta():
    D = con_modelo({})
    D["modelos_importancias"].append({**D["modelos_importancias"][3], "variable": "es_habil",
                                      "caida_auc_media": None})
    I = pa.resumen_importancia(D, pa.resumen_modelos(D))
    assert "es_habil" not in [v["variable"] for v in I["variables"]] and I["total"] == 4


def test_el_bloque_de_cada_variable_es_el_de_ml():
    import sys as _sys
    raiz_ml = Path(__file__).resolve().parents[2] / "ml"
    if str(raiz_ml) not in _sys.path:
        _sys.path.insert(0, str(raiz_ml))
    from contextapp_ml import features
    nombres = features.nombres("LTM")
    t, lt = len(features.nombres("T")), len(features.nombres("LT"))
    esperado = ["T"] * t + ["L"] * (lt - t) + ["M"] * (len(nombres) - lt)
    assert [pa.bloque_de(n) for n in nombres] == esperado


@pytest.mark.parametrize("valor, pasa", [("T", True), ("cat_banca", True), ("log_distancia_knn", True),
                                         ("Juan Perez", False), ("12345678", False), ("com.bcp.app", False),
                                         ("TL", False)])
def test_la_variable_tiene_forma_cerrada(valor, pasa):
    D = con_modelo({"participantes": []})
    D["modelos_importancias"][0]["variable"] = valor
    if pasa:
        pa.anonimizar(D)
    else:
        with pytest.raises(ValueError):
            pa.anonimizar(D)


def test_leer_modelos_separa_el_grupo_del_modelo_elegido(tmp_path):
    # E1: mismo dueño y algoritmo, otro grupo: no es el modelo elegido.
    ex = extraer_sin_base()
    carpeta = _corrida(tmp_path / "control_x", "2026-12-01")
    with (carpeta / "importancias.csv").open("a", encoding="utf-8") as f:
        f.write("bloque,L,0.9,0.7,0.01,5,1000,P01,LT,bosque,validez_plan,validacion\n")
    assert [r["grupo"] for r in ex.leer_modelos(tmp_path)["modelos_importancias"]] == ["LTM", "LTM"]


if __name__ == "__main__" and len(sys.argv) in (3, 4) and sys.argv[1] == "escribir":
    D = escenario(sys.argv[3] if len(sys.argv) == 4 else "normal")
    Path(sys.argv[2]).write_text(json.dumps(D, ensure_ascii=False), encoding="utf-8")
    print("ok", sys.argv[2])


# ------------------------------------------------- la regla de solo ubicación y la escala (05/12)

def test_resumen_regla_toma_la_prueba_cruzada_y_cuenta_donde_gana_el_modelo():
    D = con_modelo({})
    D["modelos_regla"].append({**D["modelos_regla"][0], "conjunto": "prueba_A", "auc_regla_mean": 0.1})
    G = pa.resumen_regla(D)
    assert set(G["filas"]) == {(a, v) for a in ("todas", "criticas") for v in ("pin", "acepta")}
    assert G["filas"][("todas", "pin")]["auc_regla_mean"] == 0.805  # no la del simulacro A
    # P01: el modelo (0,9) le gana a la regla en todas (0,8) y pierde en las críticas (0,95).
    assert G["gana"] == {"todas": (1, 1), "criticas": (0, 1)}
    assert G["participantes"] == {"todas": 1, "criticas": 1}


def test_resumen_regla_un_empate_no_es_una_victoria_del_modelo():
    D = con_modelo({})
    for r in D["modelos_regla_dueno"]:
        r["auc_regla"] = r["auc_modelo"]
    assert pa.resumen_regla(D)["gana"] == {"todas": (0, 1), "criticas": (0, 1)}


def test_resumen_regla_sin_gps_solo_con_todas_las_aperturas():
    D = con_modelo({})
    for r in D["modelos_regla_dueno"]:
        if r["aperturas"] == "criticas":
            r["sin_ubicacion_otros"], r["sin_ubicacion_dueno"] = 0.9, 0.7
    assert pa.resumen_regla(D)["sin_gps"] == (pytest.approx(0.15), pytest.approx(0.5))


def test_resumen_regla_cuenta_los_duenos_de_cada_media():
    D = con_modelo({})
    for r in D["modelos_regla"]:
        r["participantes"] = 4 if r["aperturas"] == "todas" else 3
    assert pa.resumen_regla(D)["participantes"] == {"todas": 4, "criticas": 3}
    D["modelos_regla"] = [r for r in D["modelos_regla"] if r["aperturas"] == "criticas"]
    assert pa.resumen_regla(D)["participantes"] == {"criticas": 3}


def test_resumen_regla_cuenta_solo_la_variante_que_pide_pin():
    D = con_modelo({})
    for r in D["modelos_regla_dueno"]:
        if r["variante"] == "acepta":
            r["auc_regla"] = 0.1
    assert pa.resumen_regla(D)["gana"] == {"todas": (1, 1), "criticas": (0, 1)}
    D["modelos_regla_dueno"][0]["auc_regla"] = None
    assert pa.resumen_regla(D)["gana"]["todas"] == (0, 0)


def test_sin_regla_no_hay_resumen():
    D = con_modelo({})
    D["modelos_regla"] = []
    assert pa.resumen_regla(D) is None and pa.resumen_regla({}) is None


def test_resumen_escala_con_las_cuentas_a_mano():
    D = con_modelo({})
    E = pa.resumen_escala(D)
    # Solo P01 (P02 no tuvo candidatos): 10 + 70 + 6 + 4 = 90 s, sin los 500 s de análisis.
    assert (E["duenos"], E["segundos_dueno"], E["segundos_max"], E["segundos_entrenar"]) == (1, 90, 90, 70)
    assert (E["filas"], E["filas_otros"], E["impostores"]) == (10000, 8000, (1, 1))
    assert E["horas_fija"] == pytest.approx(1000 * 90 / 3600)
    # Con 2 participantes en el corte, P01 tiene 1 de impostor; con 1000, 999: 2000 + 8000 × 999 filas.
    assert E["segundos_todos"] == pytest.approx(90 * (2000 + 8000 * 999) / 10000)
    assert E["horas_todos"] == pytest.approx(1000 * E["segundos_todos"] / 3600)
    assert (E["bytes_modelo"], E["bytes_total"]) == (250000, 250000 * 1000)


def test_resumen_escala_promedia_entre_duenos_y_toma_el_maximo():
    D = con_modelo({})
    D["modelos_tiempos"].append({**D["modelos_tiempos"][0], "codigo": "P03", "segundos_entrenar": 170.0,
                                 "bytes_modelo": 350000})
    E = pa.resumen_escala(D)
    assert (E["duenos"], E["segundos_dueno"], E["segundos_max"]) == (2, 140, 190)
    assert E["bytes_modelo"] == 300000


def test_resumen_escala_toma_la_mediana_del_peso():
    D = con_modelo({})
    D["modelos_tiempos"] = [{**D["modelos_tiempos"][0], "codigo": c, "bytes_modelo": b}
                            for c, b in (("P01", 100000), ("P03", 200000), ("P05", 900000))]
    E = pa.resumen_escala(D)
    assert (E["bytes_modelo"], E["bytes_total"]) == (200000, 200000 * 1000)


def test_resumen_escala_usa_los_impostores_de_cada_dueno_y_no_solo_el_grupo():
    """F2 del probador: la corrida oficial lista solo el grupo en validez.csv, pero los impostores son todos."""
    D = con_modelo({})
    D["modelos_tiempos"][0]["impostores"] = 10  # 8000 filas de 10 participantes; con 1000, de 999
    E = pa.resumen_escala(D)
    assert E["segundos_todos"] == pytest.approx(90 * (2000 + 8000 * 999 / 10) / 10000)
    assert E["impostores"] == (10, 10)
    D["modelos_tiempos"].append({**D["modelos_tiempos"][0], "codigo": "P03", "impostores": 7})
    assert pa.resumen_escala(D)["impostores"] == (7, 10)


def test_resumen_escala_sin_impostores_no_proyecta_todos():
    D = con_modelo({})
    D["modelos_tiempos"][0]["impostores"] = 0
    E = pa.resumen_escala(D)
    assert E["segundos_todos"] is None and E["horas_todos"] is None and E["horas_fija"] == 25
    # Si a un dueño le faltan, tampoco: la media sería de otros dueños.
    D["modelos_tiempos"].append({**D["modelos_tiempos"][0], "codigo": "P03", "impostores": 5})
    assert pa.resumen_escala(D)["segundos_todos"] is None


def test_resumen_escala_sin_tiempos_o_sin_pesos():
    D = con_modelo({})
    D["modelos_tiempos"][0]["bytes_modelo"] = None
    E = pa.resumen_escala(D)
    assert E["bytes_modelo"] is None and E["bytes_total"] is None
    D["modelos_tiempos"] = [D["modelos_tiempos"][1]]  # solo uno sin candidatos
    assert pa.resumen_escala(D) is None and pa.resumen_escala({}) is None


def _tiempos_y_regla(carpeta: Path, variante: str = "pin") -> None:
    (carpeta / "tiempos.csv").write_text(
        "codigo,candidatos,filas_dueno,filas_otros,impostores,segundos_preparar,segundos_entrenar,segundos_analisis,"
        "segundos_prueba,segundos_exportar,bytes_modelo\n"
        "P01,21,2000,8000,10,10.5,70.25,500.0,6.0,4.0,250000\n", encoding="utf-8")
    (carpeta / "regla_ubicacion").mkdir()
    (carpeta / "regla_ubicacion" / "resumen.csv").write_text(
        "conjunto,aperturas,variante,auc_modelo_mean,auc_modelo_std,auc_regla_mean,far_modelo_mean,frr_modelo_mean,"
        "far_regla_mean,frr_regla_mean,far_modelo_a_frr_regla_mean,far_regla_a_frr_modelo_mean,participantes,"
        "modelo_a\n"
        f"prueba_cruzados,todas,{variante},0.9,0.08,0.805,0.396,0.092,0.037,0.455,0.009,0.66,4,0.5\n"
        f"prueba_A,todas,{variante},0.7,0.08,0.6,0.3,0.092,0.1,0.455,0.009,0.5,2,0.5\n",
        encoding="utf-8")
    (carpeta / "regla_ubicacion" / "por_dueno.csv").write_text(
        "codigo,grupo,algoritmo,conjunto,aperturas,variante,n_dueno,n_otros,sin_ubicacion_dueno,"
        "sin_ubicacion_otros,auc_modelo,eer_modelo,far_modelo,frr_modelo,auc_regla,eer_regla,far_regla,frr_regla,"
        "far_modelo_a_frr_regla,far_regla_a_frr_modelo\n"
        f"P01,LTM,bosque,prueba_cruzados,todas,{variante},3027,19204,0.15,0.49,0.95,0.12,0.1,0.13,0.86,0.18,0.07,"
        "0.21,0.01,0.32\n"
        f"P01,LTM,bosque,prueba_A,todas,{variante},3027,40,0.15,0.2,0.7,0.3,0.2,0.13,0.6,0.4,0.1,0.21,0.01,0.32\n",
        encoding="utf-8")


def test_leer_modelos_trae_los_tiempos_y_la_regla_de_la_misma_corrida(tmp_path):
    ex = extraer_sin_base()
    vieja = _corrida(tmp_path / "ensayo_2026-12-03_shap", "2026-12-03", "0.6")
    _tiempos_y_regla(vieja)
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_tiempos"] == [{"codigo": "P01", "candidatos": 21, "filas_dueno": 2000, "filas_otros": 8000,
                                         "impostores": 10, "segundos_preparar": 10.5, "segundos_entrenar": 70.25,
                                         "segundos_analisis": 500.0, "segundos_prueba": 6.0,
                                         "segundos_exportar": 4.0, "bytes_modelo": 250000}]
    # F1 del probador: con simulacros la regla deja filas prueba_A, que no van al reporte.
    assert [r["conjunto"] for r in datos["modelos_regla"] + datos["modelos_regla_dueno"]] == ["prueba_cruzados"] * 2
    r = datos["modelos_regla"][0]
    assert set(r) == pa.ESQUEMA["modelos_regla"]  # sin las desviaciones ni modelo_a
    assert (r["aperturas"], r["variante"], r["far_regla_a_frr_modelo_mean"], r["participantes"]) == (
        "todas", "pin", 0.66, 4)
    d = datos["modelos_regla_dueno"][0]
    assert set(d) == pa.ESQUEMA["modelos_regla_dueno"]  # sin el grupo, las filas ni los EER
    assert (d["codigo"], d["auc_modelo"], d["auc_regla"]) == ("P01", 0.95, 0.86)
    pa.anonimizar({"participantes": [], **datos})
    # Una corrida más nueva sin tiempos ni regla no hereda los de la anterior.
    _corrida(tmp_path / "oficial_2026-12-06", "2026-12-06", "0.8")
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_tiempos"] == datos["modelos_regla"] == datos["modelos_regla_dueno"] == []


@pytest.mark.parametrize("tabla, columna, valor", [
    ("modelos_regla", "variante", "otra"), ("modelos_regla", "aperturas", "algunas"),
    ("modelos_regla_dueno", "variante", "PIN"), ("modelos_regla_dueno", "codigo", "3f580c43-58ce-4dbc-8e66"),
    ("modelos_tiempos", "codigo", "Juan Pérez")])
def test_la_regla_y_los_tiempos_tienen_forma_cerrada(tabla, columna, valor):
    pa.anonimizar(con_modelo({"participantes": []}))
    D = con_modelo({"participantes": []})
    D[tabla][0][columna] = valor
    with pytest.raises(ValueError):
        pa.anonimizar(D)


# --- Correlación entre las variables (contextapp_ml.correlaciones) ---


def test_resumen_correlacion_arma_la_matriz_simetrica_de_las_variables_con_nombre():
    K = pa.resumen_correlacion(con_modelo({"participantes": []}))
    vs, m = K["variables"], K["matriz"]
    assert vs == pa.VARIABLES_CON_NOMBRE and len(vs) == 17 and len(m) == 17
    i, j = vs.index("log_distancia_lugar"), vs.index("log_distancia_knn")
    assert m[i][j] == m[j][i] == 0.78
    assert all(m[k][k] is None for k in range(17))  # la diagonal no se dibuja
    v = vs.index("velocidad_ms")
    assert all(x is None for x in m[v])  # sin pares: constante para todos
    # Las categorías binarias no entran en la matriz, aunque cuentan en los pares.
    assert "cat_banca" not in vs and K["pares"] == 7 and K["duenos"] == 1
    assert K["etiquetas"][vs.index("hora_sin")] == "Hora del día (seno)"


def test_resumen_correlacion_ordena_los_pares_fuertes_y_dice_por_que_van_juntos():
    K = pa.resumen_correlacion(con_modelo({"participantes": []}))
    assert [(f["a"], f["b"]) for f in K["fuertes"]] == [
        ("tiene_ubicacion", "log_distancia_knn"), ("en_lugar_habitual", "frecuencia_franja_lugar"),
        ("log_distancia_lugar", "log_distancia_knn"), ("dia_cos", "es_habil"), ("es_critica", "criticas_en_sesion")]
    razon = {(f["a"], f["b"]): f["construccion"] for f in K["fuertes"]}
    assert razon[("log_distancia_lugar", "log_distancia_knn")] is None
    assert razon[("dia_cos", "es_habil")] is None
    assert razon[("tiene_ubicacion", "log_distancia_knn")] == pa._SIN_GPS
    assert razon[("es_critica", "criticas_en_sesion")] == "el conteo incluye la apertura actual"
    f = K["fuertes"][3]
    assert (f["rho"], f["minimo"], f["maximo"], f["etiqueta_b"]) == (-0.74, -0.74, -0.74, "Día hábil")


@pytest.mark.parametrize("rho, fuerte", [(0.7, True), (-0.7, True), (0.6999, False), (-0.6999, False)])
def test_resumen_correlacion_el_umbral_de_fuerte_es_0_7_incluido(rho, fuerte):
    D = {"modelos_correlacion": [{"variable_a": "hora_sin", "variable_b": "hora_cos", "rho_media": rho,
                                  "rho_desviacion": None, "rho_min": rho, "rho_max": rho, "duenos": 2}]}
    assert bool(pa.resumen_correlacion(D)["fuertes"]) is fuerte


def test_resumen_correlacion_descarta_los_pares_sin_valor():
    fila = {"variable_a": "hora_sin", "variable_b": "hora_cos", "rho_desviacion": None, "rho_min": None,
            "rho_max": None, "duenos": 0}
    assert pa.resumen_correlacion({}) is None
    assert pa.resumen_correlacion({"modelos_correlacion": []}) is None
    assert pa.resumen_correlacion({"modelos_correlacion": [{**fila, "rho_media": None}]}) is None
    assert pa.resumen_correlacion({"modelos_correlacion": [{**fila, "rho_media": float("nan")}]}) is None
    K = pa.resumen_correlacion({"modelos_correlacion": [{**fila, "rho_media": float("nan")},
                                                        {**fila, "variable_b": "dia_sin", "rho_media": 0.1,
                                                         "duenos": 3}]})
    assert K["pares"] == 1 and K["duenos"] == 3
    assert K["matriz"][0][1] is None and K["matriz"][0][2] == 0.1


@pytest.mark.parametrize("a, b, razon", [
    ("cat_banca", "cat_redes", "categorías excluyentes de una misma variable"),
    ("ant_ninguna", "ant_banca", "categorías excluyentes de una misma variable"),
    ("mov_quieto", "mov_a_pie", "categorías excluyentes de una misma variable"),
    ("criticas_en_sesion", "es_critica", "el conteo incluye la apertura actual"),  # en cualquier orden
    ("log_distancia_lugar", "tiene_ubicacion", "sin GPS, la otra toma un valor fijo"),
    ("ant_ninguna", "posicion_en_sesion", "la primera app de la sesión no tiene anterior"),
    ("cat_banca", "ant_banca", None),  # la categoría actual y la anterior son dos variables distintas
    ("mov_quieto", "velocidad_ms", None),  # la velocidad no es una categoría de movimiento
    ("hora_sin", "hora_cos", None), ("log_distancia_lugar", "log_distancia_knn", None),
])
def test_por_construccion(a, b, razon):
    assert pa.por_construccion(a, b) == razon


def test_leer_modelos_trae_la_correlacion_de_la_misma_corrida(tmp_path):
    ex = extraer_sin_base()
    vieja = _corrida(tmp_path / "ensayo_2026-12-03_shap", "2026-12-03", "0.6")
    (vieja / "correlaciones").mkdir()
    (vieja / "correlaciones" / "por_par.csv").write_text(
        "variable_a,variable_b,rho_media,rho_desviacion,rho_min,rho_max,duenos\n"
        "hora_sin,hora_cos,0.25,0.1,0.1,0.4,4\n"
        "tiene_ubicacion,log_distancia_knn,-0.92,,-0.92,-0.92,1\n", encoding="utf-8")
    datos = ex.leer_modelos(tmp_path)
    assert datos["modelos_correlacion"] == [
        {"variable_a": "hora_sin", "variable_b": "hora_cos", "rho_media": 0.25, "rho_desviacion": 0.1,
         "rho_min": 0.1, "rho_max": 0.4, "duenos": 4},
        {"variable_a": "tiene_ubicacion", "variable_b": "log_distancia_knn", "rho_media": -0.92,
         "rho_desviacion": None, "rho_min": -0.92, "rho_max": -0.92, "duenos": 1}]
    pa.anonimizar({"participantes": [], **datos})
    # Una corrida más nueva sin correlación no hereda la de la anterior.
    _corrida(tmp_path / "oficial_2026-12-06", "2026-12-06", "0.8")
    assert ex.leer_modelos(tmp_path)["modelos_correlacion"] == []


@pytest.mark.parametrize("columna", ["variable_a", "variable_b"])
@pytest.mark.parametrize("valor, pasa", [("cat_banca", True), ("log_distancia_knn", True), ("T", False),
                                         ("P01", False), ("Juan Perez", False), ("com.bcp.app", False),
                                         ("3f580c43-58ce-4dbc-8e66-1c2d3e4f5a6b", False)])
def test_la_correlacion_tiene_forma_cerrada(columna, valor, pasa):
    D = con_modelo({"participantes": []})
    D["modelos_correlacion"][0][columna] = valor
    if pasa:
        pa.anonimizar(D)
    else:
        with pytest.raises(ValueError):
            pa.anonimizar(D)


def _dos_duenos() -> dict:
    """con_modelo con P02 también válido y con cifras propias, y un P03 no válido con cifras extremas."""
    D = con_modelo({})
    D["modelos_validez"][0]["valido"] = True
    D["modelos_validez"].append({"codigo": "P03", "cobertura": 0.1, "dias_con_datos": 3, "motivo": "x",
                                 "valido": False})
    base = [r for r in D["modelos_metricas"] if r["codigo"] == "P01"]
    D["modelos_metricas"] += [{**r, "codigo": "P02", "auc_roc": r["auc_roc"] - 0.10, "eer": 0.30,
                               "frr_medio": 0.05, "far_medio": 0.40} for r in base]
    D["modelos_metricas"] += [{**r, "codigo": "P03", "auc_roc": 0.0, "eer": 1.0, "frr_medio": 1.0,
                               "far_medio": 1.0} for r in base]
    return D


def test_cada_algoritmo_lleva_media_y_desviacion_entre_duenos_validos():
    R = pa.resumen_modelos(_dos_duenos())
    assert R["duenos"] == ["P01", "P02"]  # P03 no es válido: sus cifras extremas no entran
    media, desv = R["por_metrica"]["eer"][("bosque", "LT")]
    assert media == pytest.approx(0.21) and desv == pytest.approx(np.std([0.12, 0.30], ddof=1))
    # Solo la prueba cruzada: en validación el AUC es 0,01 más alto.
    assert R["por_metrica"]["auc_roc"][("knn", "T")][0] == pytest.approx((0.60 + 0.50) / 2)
    assert R["por_metrica"]["frr_medio"][("bosque", "LTM")][0] == pytest.approx(0.09)
    assert R["por_metrica"]["far_medio"][("knn", "LT")][0] == pytest.approx(0.245)
    medias, desvs = pa.matriz_metrica(R, "auc_roc")
    assert medias.shape == desvs.shape == (2, 3)
    assert medias[0, 1] == pytest.approx(0.89) and desvs[0, 1] == pytest.approx(np.std([0.94, 0.84], ddof=1))


def test_un_solo_dueno_no_tiene_desviacion_y_una_celda_sin_dato_es_nan():
    D = con_modelo({})
    D["modelos_metricas"] = [r for r in D["modelos_metricas"] if (r["algoritmo"], r["grupo"]) != ("knn", "LTM")]
    R = pa.resumen_modelos(D)
    medias, desvs = pa.matriz_metrica(R, "eer")
    assert np.isnan(medias[1, 2]) and np.isnan(desvs[1, 2])
    assert medias[0, 0] == pytest.approx(0.12) and np.isnan(desvs[0, 0])


def test_h1_por_algoritmo_es_la_media_de_las_diferencias_de_cada_dueno():
    D = _dos_duenos()
    # A P02 le falta el knn LT: en T → LT del knn solo cuenta P01, no la media de grupos distintos.
    D["modelos_metricas"] = [r for r in D["modelos_metricas"]
                             if (r["codigo"], r["algoritmo"], r["grupo"]) != ("P02", "knn", "LT")]
    filas = {f["algoritmo"]: f for f in pa.resumen_modelos(D)["h1_algoritmos"]}
    assert list(filas) == ["bosque", "knn"]
    assert filas["bosque"][("T", "LT")] == (pytest.approx(0.24), 2)
    assert filas["bosque"][("LT", "LTM")] == (pytest.approx(0.01), 2)
    assert filas["knn"][("T", "LT")] == (pytest.approx(0.15), 1)
    assert filas["knn"][("LT", "LTM")] == (pytest.approx(-0.01), 1)
    assert filas["knn"][("T", "LTM")] == (pytest.approx(0.14), 2)


def test_h1_sin_pares_queda_vacio():
    assert pa.h1_por_algoritmo([], ["bosque"]) == [{"algoritmo": "bosque", ("T", "LT"): (None, 0),
                                                   ("T", "LTM"): (None, 0), ("LT", "LTM"): (None, 0)}]
    R = {"algoritmos": [], "por_metrica": {"eer": {}}}
    medias, desvs = pa.matriz_metrica(R, "eer")
    assert medias.shape == desvs.shape == (0, 3)


def test_h1_por_algoritmo_usa_solo_la_prueba_y_salta_los_nan():
    D = _dos_duenos()
    for r in D["modelos_metricas"]:
        if (r["codigo"], r["algoritmo"], r["grupo"]) == ("P01", "bosque", "LT"):
            if r["conjunto"] == "validacion":
                r["auc_roc"] = 0.99   # la validación no entra en H1
    filas = {f["algoritmo"]: f for f in pa.resumen_modelos(D)["h1_algoritmos"]}
    assert filas["bosque"][("T", "LT")] == (pytest.approx(0.24), 2)
    prueba = [r for r in D["modelos_metricas"] if r["conjunto"] == "prueba_cruzados" and r["codigo"] != "P03"]
    for r in prueba:
        if (r["codigo"], r["algoritmo"], r["grupo"]) == ("P02", "bosque", "LT"):
            r["auc_roc"] = float("nan")
    f = pa.h1_por_algoritmo(prueba, ["bosque"])[0]
    assert f[("T", "LT")] == (pytest.approx(0.24), 1)


def test_h1_por_algoritmo_promedia_ganancias_distintas_y_solo_de_la_prueba():
    D = _dos_duenos()
    for r in D["modelos_metricas"]:
        if (r["codigo"], r["algoritmo"], r["grupo"], r["conjunto"]) == ("P02", "bosque", "LT", "prueba_cruzados"):
            r["auc_roc"] = 0.70   # P02: T 0,60 → LT 0,70, gana 0,10; P01 gana 0,24
        if (r["codigo"], r["algoritmo"], r["grupo"], r["conjunto"]) == ("P01", "bosque", "LT", "validacion"):
            r["auc_roc"] = 0.99
    # La validación al final: si entrara en H1, pisaría a la prueba con la misma clave.
    D["modelos_metricas"].sort(key=lambda r: r["conjunto"] == "validacion")
    filas = {f["algoritmo"]: f for f in pa.resumen_modelos(D)["h1_algoritmos"]}
    assert filas["bosque"][("T", "LT")] == (pytest.approx(0.17), 2)


@pytest.mark.parametrize("malo", [float("nan"), float("inf")])
def test_h1_salta_un_auc_no_finito_en_cualquiera_de_los_dos_grupos(malo):
    prueba = [r for r in _dos_duenos()["modelos_metricas"]
              if r["conjunto"] == "prueba_cruzados" and r["codigo"] != "P03"]
    for r in prueba:
        if (r["codigo"], r["algoritmo"], r["grupo"]) == ("P02", "bosque", "T"):
            r["auc_roc"] = malo
    assert pa.h1_por_algoritmo(prueba, ["bosque"])[0][("T", "LT")] == (pytest.approx(0.24), 1)
