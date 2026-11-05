"""Experimentos de control: lo que tiene que dar el pipeline completo, sin importar el algoritmo.

Las demás pruebas miran cada pieza. Estas miran si el resultado se puede creer: si dueño e
impostores se comportan igual, no debe haber nada que detectar. Un AUC lejos de 0,5 aquí es una
fuga de información, no un buen modelo. Datos inventados: ningún dato real entra aquí.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from contextapp_ml import evaluar, features
from contextapp_ml.exportar_onnx import convertir, familia_contrato
from contextapp_ml.modelos import ALGORITMOS, crear

LIMA = ZoneInfo("America/Lima")
INICIO = datetime(2026, 11, 2, tzinfo=LIMA)
CATEGORIAS = ["mensajeria", "redes", "banca", "navegador", "correo", "utilidades", "billetera"]
PESOS = [0.35, 0.25, 0.08, 0.12, 0.08, 0.07, 0.05]
CONTRATO = Path(__file__).resolve().parents[2] / "contracts/eventos/modelo.publicado.v1.json"


def poblacion(personas: int = 4, dias: int = 35, semilla: int = 7) -> dict[str, pd.DataFrame]:
    """Todos con la misma distribución de hora, apps, sesiones y lugares."""
    rng = np.random.default_rng(semilla)
    usos, ubicaciones = [], []
    for k in range(personas):
        pid = f"{k + 1:08d}-0000-4000-8000-000000000000"
        for d in range(dias):
            dia = INICIO + timedelta(days=d)
            for s in range(rng.poisson(4) + 1):
                hora = float(np.clip(rng.normal(14, 4.5), 0, 23.5))
                t = dia + timedelta(hours=hora)
                previa, desde = None, int(rng.integers(1, 30))
                for pos in range(1, rng.integers(1, 5) + 1):
                    cat = str(rng.choice(CATEGORIAS, p=PESOS))
                    dur = int(rng.lognormal(3.5, 1.0))
                    usos.append(
                        {
                            "participante_id": pid,
                            "codigo": f"P{k + 1:02d}",
                            "evento_id": f"{k}-{d}-{s}-{pos}",
                            "sesion_id": f"{k}-{d}-{s}",
                            "categoria": cat,
                            "es_critica": cat in ("banca", "billetera"),
                            "abierta_en": t,
                            "duracion_s": dur,
                            "posicion_en_sesion": pos,
                            "segundos_desde_desbloqueo": desde,
                            "categoria_anterior": previa,
                            "latitud": -12.05 + rng.normal(0, 2e-4),
                            "longitud": -77.04 + rng.normal(0, 2e-4),
                            "actividad": None,
                            "origen": "real",
                            "paquete": f"app.{cat}.{k}",
                            "paquete_hash": f"{k:064d}",
                        }
                    )
                    t += timedelta(seconds=dur + 5)
                    desde += dur + 5
                    previa = cat
            for minuto in range(0, 24 * 60, 60):
                ubicaciones.append(
                    {
                        "participante_id": pid,
                        "capturado_en": dia + timedelta(minutes=minuto),
                        "latitud": -12.05 + rng.normal(0, 2e-4),
                        "longitud": -77.04 + rng.normal(0, 2e-4),
                        "origen": "real",
                    }
                )
    usos_df, ubicaciones_df = pd.DataFrame(usos), pd.DataFrame(ubicaciones)
    usos_df["abierta_en"] = pd.to_datetime(usos_df["abierta_en"])
    ubicaciones_df["capturado_en"] = pd.to_datetime(ubicaciones_df["capturado_en"])
    return {"usos": usos_df, "ubicaciones": ubicaciones_df}


@pytest.fixture(scope="module")
def iguales():
    return poblacion()


@pytest.mark.parametrize("grupo", ["T", "LTM"])
@pytest.mark.parametrize("algoritmo", ["regresion_logistica", "arbol", "knn"])
def test_si_nadie_se_distingue_no_hay_nada_que_detectar(iguales, grupo, algoritmo):
    """El control nulo. Si esto falla, algo le está pasando la respuesta al modelo."""
    aucs = []
    for dueno in sorted(iguales["usos"]["participante_id"].unique()):
        r = evaluar.evaluar_dueno(iguales, dueno, grupo, algoritmos=(algoritmo,))
        aucs.append(r.loc[r["conjunto"] == "prueba_cruzados", "auc_roc"].iloc[0])
    assert abs(np.mean(aucs) - 0.5) < 0.08, f"AUC medio {np.mean(aucs):.3f}: posible fuga"


def test_la_identidad_de_la_app_no_cambia_ninguna_variable(iguales):
    """La regla de fondo: el modelo no aprende a reconocer otro celular."""
    usos = iguales["usos"].head(200)
    otra = usos.assign(paquete="otra.app.distinta", paquete_hash="f" * 64)
    perfil = features.PerfilDueno((), ())
    vacio = evaluar._movimiento_vacio()
    assert np.array_equal(
        features.matriz(usos, vacio, perfil, "T"), features.matriz(otra, vacio, perfil, "T")
    )


def test_los_dias_de_prueba_no_cambian_los_umbrales(iguales):
    """Si cambiaran, el modelo o los umbrales habrían visto el futuro."""
    dueno = iguales["usos"]["participante_id"].min()
    corte = pd.Timestamp(INICIO + timedelta(days=28))
    alterado = {nombre: tabla.copy() for nombre, tabla in iguales.items()}
    futuro = alterado["usos"]["abierta_en"] >= corte
    alterado["usos"].loc[futuro, "duracion_s"] = 99999
    alterado["usos"].loc[futuro, "latitud"] = 10.0
    alterado["ubicaciones"].loc[alterado["ubicaciones"]["capturado_en"] >= corte, "latitud"] = 10.0

    algoritmos = ("arbol", "knn")
    base = evaluar.evaluar_dueno(iguales, dueno, "LTM", algoritmos=algoritmos)
    otro = evaluar.evaluar_dueno(alterado, dueno, "LTM", algoritmos=algoritmos)
    assert base["umbral_medio"].tolist() == otro["umbral_medio"].tolist()
    assert base["umbral_alto"].tolist() == otro["umbral_alto"].tolist()


def test_el_bosque_real_cabe_en_la_meta_de_tamano():
    """Con la configuración de verdad y filas realistas (≈150 usos al día durante 21 días, y
    cinco impostores). Las pruebas de paridad usan un bosque de 7 árboles y no lo verían."""
    rng = np.random.default_rng(3)
    n_dueno, n_otros = 3150, 15750
    d = len(features.nombres("LTM"))
    x = rng.normal(0, 1, size=(n_dueno + n_otros, d)) + rng.normal(0, 0.5, size=(1, d))
    y = np.r_[np.zeros(n_dueno), np.ones(n_otros)].astype(int)
    modelo = crear("bosque").ajustar(x, y)
    assert len(convertir(modelo, "LTM").SerializeToString()) < 5 * 1024 * 1024


@pytest.mark.parametrize("nombre", ALGORITMOS)
def test_cada_algoritmo_tiene_su_nombre_en_el_contrato(nombre):
    """`modelo.publicado` y `public.modelos` solo aceptan estos valores: `bosque` no."""
    contrato = json.loads(CONTRATO.read_text(encoding="utf-8"))
    assert familia_contrato(nombre) in contrato["properties"]["familia"]["enum"]
