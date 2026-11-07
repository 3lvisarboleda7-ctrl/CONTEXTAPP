"""Referencia sintética eventos → 49 variables, para Features.kt (#95).

Desde ml/: python -m contextapp_ml.paridad_features --salida paridad/features_demo.json
Con --comprobar verifica un archivo existente sin sobrescribirlo.
No requiere bases, modelos ONNX ni datos de participantes.
"""

import argparse
import hashlib
import json
import math
import struct
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from contextapp_ml import features as F
from contextapp_ml import geo

TOLERANCIA = 1e-4
ARCHIVO = Path(__file__).resolve().parents[1] / "paridad/features_demo.json"
FAMILIAS = (
    "primer_uso", "dos_criticas_seguidas", "sin_ubicacion", "coordenada_parcial",
    "sin_movimiento", "medianoche_lima", "domingo_a_lunes", "movimiento_limite",
    "movimiento_vencido", "movimiento_futuro", "salida_de_actividad",
    "actividad_del_uso_prioritaria", "solo_velocidad", "perfil_vacio",
    "dentro_radio", "fuera_radio", "distancia_tope", "sesiones_distintas",
    "mismo_instante", "uso_futuro", "historial_corto", "cinco_vecinos",
    "duracion_anterior", "movimientos_desordenados", "franjas_horarias",
)


def float32(valor):
    return struct.unpack("<f", struct.pack("<f", valor))[0]


def _jsonable(objeto):
    if isinstance(objeto, datetime):
        return objeto.isoformat()
    if isinstance(objeto, dict):
        return {k: _jsonable(v) for k, v in objeto.items()}
    if isinstance(objeto, (list, tuple)):
        return [_jsonable(v) for v in objeto]
    return objeto


def _instante(texto):
    instante = datetime.fromisoformat(texto)
    if instante.tzinfo is None:
        raise ValueError("Cada instante necesita zona horaria")
    return instante


def _uso(datos):
    return F.Uso(**{**datos, "abierta_en": _instante(datos["abierta_en"])})


def _movimiento(datos):
    return F.Movimiento(**{**datos, "cambiado_en": _instante(datos["cambiado_en"])})


def _perfil(datos):
    return F.PerfilDueno(
        lugares=tuple(F.Lugar(**{**l, "frecuencia_franja": tuple(l["frecuencia_franja"])})
                      for l in datos["lugares"]),
        historial=tuple(tuple(p) for p in datos["historial"]),
    )


def calcular(caso, perfiles):
    """Una salida por uso, en el orden del JSON, filtrando el futuro en features.py."""
    usos = [_uso(u) for u in caso["usos"]]
    movimientos = [_movimiento(m) for m in caso["movimientos"]]
    perfil = _perfil(perfiles[caso["perfil_id"]])
    return [[float32(v) for v in F.variables(u, usos, movimientos, perfil, "LTM")]
            for u in usos]


def _perfiles():
    lugar = F.Lugar(0.0, 0.0, (0.6, 0.2, 0.1, 0.7))
    otro = F.Lugar(0.002, 0.002, (0.3, 0.7, 0.8, 0.2))
    return {
        "vacio": F.PerfilDueno((), ()),
        "corto": F.PerfilDueno((lugar,), ((0.0, 0.0), (0.0001, 0.0), (0.0, 0.0001))),
        "dos_lugares": F.PerfilDueno(
            (lugar, otro), tuple((i * 0.0001, 0.0) for i in range(8)) + ((0.002, 0.002),)
        ),
    }


def _caso(familia, variante, numero):
    t = datetime(2026, 11, 2, 15, 30, 15, tzinfo=UTC) + timedelta(days=variante)
    # Alternar UTC y -05:00 sin perder el instante.
    if variante % 2:
        t = t.astimezone(F.ZONA)
    categoria = F.CATEGORIAS[numero % len(F.CATEGORIAS)]
    u = F.Uso(
        sesion_id=f"sintetica-{numero:03d}", abierta_en=t, categoria=categoria,
        es_critica=categoria in ("banca", "billetera", "pagos"), posicion_en_sesion=1,
        segundos_desde_desbloqueo=variante * 13, categoria_anterior=None,
        duracion_s=30 + variante, latitud=0.0, longitud=0.0, actividad=None,
    )
    usos, movimientos, perfil = [u], [], "dos_lugares"
    if familia in ("primer_uso", "sin_ubicacion"):
        usos = [replace(u, latitud=None, longitud=None)]
    elif familia == "dos_criticas_seguidas":
        a = replace(u, categoria="banca", es_critica=True, duracion_s=40 + variante)
        usos = [a, replace(a, abierta_en=t + timedelta(seconds=60), categoria="billetera",
                           posicion_en_sesion=2, segundos_desde_desbloqueo=60,
                           categoria_anterior="banca", duracion_s=900)]
    elif familia == "coordenada_parcial":
        usos = [replace(u, latitud=None) if variante % 2 else replace(u, longitud=None)]
    elif familia in ("medianoche_lima", "domingo_a_lunes"):
        dia = 7 if familia == "medianoche_lima" else 9
        medianoche = datetime(2026, 11, dia, 5, tzinfo=UTC) + timedelta(weeks=variante)
        a = replace(u, abierta_en=medianoche - timedelta(seconds=1))
        usos = [a, replace(a, abierta_en=medianoche, posicion_en_sesion=2,
                           segundos_desde_desbloqueo=1, categoria_anterior=a.categoria)]
    elif familia in ("movimiento_limite", "movimiento_vencido", "movimiento_futuro"):
        segundos = {"movimiento_limite": -1800, "movimiento_vencido": -1801,
                    "movimiento_futuro": 1}[familia]
        movimientos = [F.Movimiento(t + timedelta(seconds=segundos), "en_vehiculo", "entro", 12.5)]
    elif familia == "salida_de_actividad":
        movimientos = [F.Movimiento(t - timedelta(minutes=10), "quieto", "entro", 0.0),
                       F.Movimiento(t - timedelta(seconds=1), "quieto", "salio", 2.5)]
    elif familia == "actividad_del_uso_prioritaria":
        usos = [replace(u, actividad="a_pie")]
        movimientos = [F.Movimiento(t - timedelta(minutes=1), "en_vehiculo", "entro", 8.0)]
    elif familia == "solo_velocidad":
        movimientos = [F.Movimiento(t, "en_vehiculo", "salio", 6.25)]
    elif familia == "perfil_vacio":
        perfil = "vacio"
    elif familia in ("dentro_radio", "fuera_radio"):
        metros = (64.5 if familia == "dentro_radio" else 65.5) + variante * 0.05
        usos = [replace(u, latitud=math.degrees(metros / geo.RADIO_TIERRA_M))]
        perfil = "corto"
    elif familia == "distancia_tope":
        usos = [replace(u, latitud=45.0 + variante, longitud=80.0)]
    elif familia == "sesiones_distintas":
        usos = [replace(u, sesion_id="otra-sesion", abierta_en=t - timedelta(minutes=1),
                        es_critica=True, duracion_s=900), u]
    elif familia == "mismo_instante":
        usos = [u, replace(u, posicion_en_sesion=2, categoria_anterior=u.categoria,
                           es_critica=True)]
    elif familia == "uso_futuro":
        # La posición inferior tampoco permite que un evento futuro sea previo.
        usos = [replace(u, posicion_en_sesion=2),
                replace(u, abierta_en=t + timedelta(seconds=1), es_critica=True, duracion_s=900)]
    elif familia == "historial_corto":
        perfil = "corto"
        usos = [replace(u, latitud=0.00005, longitud=0.00005)]
    elif familia == "cinco_vecinos":
        usos = [replace(u, latitud=0.00035 + variante * 0.00001, longitud=0.00002)]
    elif familia == "duracion_anterior":
        a = replace(u, duracion_s=(0, 1, 120, 3600)[variante])
        usos = [a, replace(u, abierta_en=t + timedelta(seconds=4000), posicion_en_sesion=2,
                           segundos_desde_desbloqueo=4000, categoria_anterior=a.categoria,
                           duracion_s=99999)]
    elif familia == "movimientos_desordenados":
        movimientos = [F.Movimiento(t - timedelta(seconds=1), "a_pie", "entro", 1.5),
                       F.Movimiento(t - timedelta(minutes=40), "quieto", "entro", 0.0),
                       F.Movimiento(t + timedelta(seconds=1), "en_vehiculo", "entro", 25.0),
                       F.Movimiento(t - timedelta(minutes=10), "quieto", "entro", None)]
    elif familia == "franjas_horarias":
        usos = [replace(u, abierta_en=t.astimezone(F.ZONA).replace(hour=6 * variante, minute=0))]
    # sin_movimiento conserva deliberadamente la lista vacía.
    return {
        "id": f"{numero:03d}-{familia}-{variante}", "borde": familia,
        "perfil_id": perfil, "usos": [_jsonable(asdict(a)) for a in usos],
        "movimientos": [_jsonable(asdict(m)) for m in movimientos],
    }


def _parametros():
    return {
        "zona_horaria": str(F.ZONA), "categorias": list(F.CATEGORIAS),
        "actividades": list(F.ACTIVIDADES), "radio_lugar_m": F.RADIO_LUGAR_M,
        "radio_tierra_m": geo.RADIO_TIERRA_M, "distancia_tope_m": F.DISTANCIA_TOPE_M,
        "k_vecinos": F.K_VECINOS, "movimiento_vigente_s": F.MOVIMIENTO_VIGENTE_S,
        "horas_por_franja": F.HORAS_POR_FRANJA,
    }


def _huellas():
    return {
        Path(m.__file__).name: hashlib.sha256(
            Path(m.__file__).read_text(encoding="utf8").replace("\r\n", "\n").encode("utf8")
        ).hexdigest() for m in (F, geo)
    }


def generar():
    perfiles = {k: _jsonable(asdict(p)) for k, p in _perfiles().items()}
    casos = [_caso(f, v, 4 * i + v) for i, f in enumerate(FAMILIAS) for v in range(4)]
    for caso in casos:
        caso["variables_esperadas"] = calcular(caso, perfiles)
    return {
        "version": 1, "origen": "sintetico", "estado": "solo_prueba_tecnica",
        "grupo": "LTM", "tipo_salida": "float32", "tolerancia_absoluta": TOLERANCIA,
        "nombres": F.nombres("LTM"), "validacion_features_kotlin": "pendiente",
        "parametros": _parametros(), "sha256_calculo": _huellas(),
        "perfiles": perfiles, "casos": casos,
    }


def comprobar(documento):
    """Recalcula cada salida; rechaza faltantes, no finitos o error >= 1e-4."""
    if documento["version"] != 1:
        raise ValueError("Versión de referencia incompatible")
    if documento["nombres"] != F.nombres("LTM") or documento["grupo"] != "LTM":
        raise ValueError("Orden o grupo de variables incompatible")
    if documento["tipo_salida"] != "float32" or documento["tolerancia_absoluta"] != TOLERANCIA:
        raise ValueError("Tipo o tolerancia incompatible")
    if documento["parametros"] != _parametros() or documento["sha256_calculo"] != _huellas():
        raise ValueError("La referencia corresponde a otros parámetros o código de cálculo")
    if not documento["casos"]:
        raise ValueError("No hay casos")
    ids, filas, maximo = set(), 0, 0.0
    for caso in documento["casos"]:
        if caso["id"] in ids:
            raise ValueError("Identificador de caso duplicado")
        ids.add(caso["id"])
        calculadas = calcular(caso, documento["perfiles"])
        esperadas = caso["variables_esperadas"]
        if not calculadas or len(calculadas) != len(esperadas):
            raise ValueError(f"{caso['id']}: cantidad de salidas incompatible")
        for obtenida, esperada in zip(calculadas, esperadas, strict=True):
            if (len(esperada) != len(F.nombres("LTM"))
                    or not all(map(math.isfinite, obtenida + esperada))):
                raise ValueError(f"{caso['id']}: vector inválido")
            error = max(abs(a - b) for a, b in zip(obtenida, esperada, strict=True))
            if not math.isfinite(error) or error >= TOLERANCIA:
                raise ValueError(f"{caso['id']}: diferencia {error} fuera de tolerancia")
            maximo = max(maximo, error)
            filas += 1
    return {"casos": len(ids), "vectores": filas, "dimension": 49,
            "error_maximo_python": maximo, "validacion_features_kotlin": "pendiente"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--salida", type=Path, help="Escribir una nueva referencia sintética")
    grupo.add_argument("--comprobar", type=Path, help="Comprobar un JSON existente sin escribir")
    args = parser.parse_args()
    if args.comprobar:
        documento = json.loads(args.comprobar.read_text(encoding="utf8"))
    else:
        documento = generar()
    resultado = comprobar(documento)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(documento, ensure_ascii=False, indent=2,
                                         allow_nan=False) + "\n", encoding="utf8")
    print(json.dumps(resultado, ensure_ascii=False))


if __name__ == "__main__":
    main()
