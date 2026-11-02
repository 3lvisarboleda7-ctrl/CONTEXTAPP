"""Vectores y modelos sintéticos para integrar la inferencia Android, sin datos del piloto.

Ejemplo: python -m contextapp_ml.paridad --salida ./paridad/demo
El lote tiene 200 entradas float32 y puntajes Python esperados. No mide AUC,
FAR ni FRR, ni sustituye la comprobación posterior en Kotlin/Android.
"""

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from contextapp_ml import features
from contextapp_ml.exportar_onnx import exportar
from contextapp_ml.modelos import ALGORITMOS, crear


def vectores_demo():
    rng = np.random.default_rng(20261102)
    perfil = features.PerfilDueno(
        lugares=(features.Lugar(0.0, 0.0, (0.25, 0.25, 0.25, 0.25)),),
        historial=((0.0, 0.0), (0.001, 0.001)),
    )
    entradas = []
    for i in range(200):
        instante = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=137 * i)
        anterior = features.Uso(
            sesion_id=f"ejemplo-{i}", abierta_en=instante - timedelta(seconds=90),
            categoria=features.CATEGORIAS[(i + 3) % len(features.CATEGORIAS)],
            es_critica=False, posicion_en_sesion=1, segundos_desde_desbloqueo=0,
            categoria_anterior=None, duracion_s=60,
        )
        sin_gps = i % 3 == 0
        uso = features.Uso(
            sesion_id=f"ejemplo-{i}", abierta_en=instante,
            categoria=features.CATEGORIAS[i % len(features.CATEGORIAS)],
            es_critica=i % 4 == 0, posicion_en_sesion=2,
            segundos_desde_desbloqueo=90, categoria_anterior=anterior.categoria,
            duracion_s=0,
            latitud=None if sin_gps else float(rng.uniform(-0.003, 0.003)),
            longitud=None if sin_gps else float(rng.uniform(-0.003, 0.003)),
            actividad=features.ACTIVIDADES[i % len(features.ACTIVIDADES)],
        )
        entradas.append(features.variables(uso, [anterior], [], perfil, "LTM"))
    return np.round(np.asarray(entradas, dtype=np.float32), 7).astype(np.float32)


def modelo_demo(nombre, x, y):
    """Ajuste pequeño y reproducible, solo para comprobar la conversión."""
    modelo = crear(nombre)
    if nombre in ("bosque", "isolation_forest"):
        from sklearn.ensemble import IsolationForest, RandomForestClassifier
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        if nombre == "bosque":
            modelo.tuberia = make_pipeline(
                StandardScaler(),
                RandomForestClassifier(n_estimators=7, min_samples_leaf=3,
                                       class_weight="balanced", random_state=0),
            ).fit(x, y)
        else:
            modelo.tuberia = make_pipeline(
                StandardScaler(), IsolationForest(n_estimators=7, random_state=0)
            ).fit(x[y == 0])
    else:
        if nombre == "autoencoder":
            modelo.epocas = 10
        modelo.ajustar(x, y)
    return modelo


def generar_demo(salida: Path):
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    x = vectores_demo()
    # Datos controlados para probar conversiones, sin interpretación de personas.
    y = (np.arange(len(x)) % 2).astype(int)
    manifiesto = {
        "version": 1, "origen": "sintetico", "estado": "solo_prueba_tecnica",
        "grupo": "LTM", "entrada": "entrada", "salida": "puntaje", "tipo_entrada": "float32", "tipo_salida": "float64",
        "tolerancia_absoluta": 1e-4, "nombres": features.nombres("LTM"),
        "entradas": x.astype(float).tolist(), "modelos": {},
        "validacion_android": "pendiente",
    }
    for nombre in ALGORITMOS:
        modelo = modelo_demo(nombre, x[:120], y[:120])
        archivo = f"{nombre}_demo.onnx"
        control = exportar(modelo, salida / archivo, x, "LTM")
        manifiesto["modelos"][nombre] = {
            "archivo": archivo, **control,
            "puntajes_python": modelo.puntaje(x).astype(float).tolist(),
        }
    (salida / "vectores_demo.json").write_text(
        json.dumps(manifiesto, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf8",
    )
    return manifiesto


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    manifiesto = generar_demo(args.salida)
    print(json.dumps({
        "vectores": len(manifiesto["entradas"]),
        "modelos": list(manifiesto["modelos"]),
        "validacion_android": "pendiente",
    }))


if __name__ == "__main__":
    main()
