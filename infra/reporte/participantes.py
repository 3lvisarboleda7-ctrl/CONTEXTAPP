"""Métricas por participante, compartidas por el PDF y el cuaderno.

El PDF (reporte.py) y el cuaderno (participantes.ipynb) leen el mismo
datos.json y calculan todo aquí, para que las cifras sean idénticas en ambos.
Recibe solo agregados por código Pxx (extraer.py): nada de coordenadas,
UUID ni el hash de las apps que no están en el catálogo.
"""

from __future__ import annotations

import collections
import datetime as dt
from collections.abc import Mapping
from zoneinfo import ZoneInfo

import numpy as np

LIMA = ZoneInfo("America/Lima")

# Umbrales del reporte. Se configuran en infra/.env (ver infra/.env.example);
# extraer.py los guarda en datos.json, así un reporte viejo se vuelve a calcular
# con los mismos con que se hizo, aunque el .env haya cambiado después.
# - catalogo_desde: primer día completo con el catálogo de apps comunes
#   (migración 0018, 07/11). Antes, WhatsApp o Facebook llegaban como hash y no
#   se pueden nombrar, así que el uso por app se cuenta desde ahí.
# - horas_atencion / horas_sin_envio: el celular manda en tandas, así que unas
#   horas sin datos son normales; más de 24 h ya pide contactar al participante
#   (como la alerta sin_datos).
# La meta del 70 % de cobertura NO es un umbral del reporte: es el criterio de
# validez del plan (§ criterios de éxito) y está fija también en Grafana.
PARAMETROS: dict[str, tuple[str, object]] = {
    "catalogo_desde": ("REPORTE_CATALOGO_DESDE", "2026-11-08"),
    "horas_atencion": ("REPORTE_HORAS_ATENCION", 6.0),
    "horas_sin_envio": ("REPORTE_HORAS_SIN_ENVIO", 24.0),
}

FUERA = "Fuera del catálogo"

CATEGORIAS = {"redes": "Redes sociales", "mensajeria": "Mensajería", "otro": "Otras",
              "productividad": "Productividad", "navegador": "Navegador",
              "entretenimiento": "Entretenimiento", "correo": "Correo",
              "billetera": "Billetera digital", "transporte": "Transporte", "banca": "Banca",
              "pagos": "Pagos", "autenticador": "Autenticador", "compras": "Compras",
              "utilidades": "Utilidades"}
ACTIVIDADES = {"quieto": "Quieto", "a_pie": "A pie", "en_vehiculo": "En vehículo",
               "desconocida": "Desconocida"}


def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s[:10])


def parametros(env: Mapping[str, str]) -> dict:
    """Lee los umbrales REPORTE_* del entorno; sin valor, usa el de PARAMETROS.

    Falla con un mensaje claro si un valor no tiene sentido, antes de consultar
    ninguna base: un reporte con un umbral mal escrito saldría con estados falsos.
    """
    out: dict[str, object] = {}
    for clave, (var, defecto) in PARAMETROS.items():
        texto = (env.get(var) or "").strip()
        try:
            if not texto:
                out[clave] = defecto
            elif isinstance(defecto, str):
                out[clave] = dt.date.fromisoformat(texto).isoformat()
            else:
                out[clave] = float(texto)
        except ValueError:
            raise ValueError(f"{var}={texto!r} no es válido en infra/.env") from None
    if not 0 < out["horas_atencion"] < out["horas_sin_envio"]:
        raise ValueError("En infra/.env debe cumplirse 0 < REPORTE_HORAS_ATENCION < REPORTE_HORAS_SIN_ENVIO "
                         f"(hay {out['horas_atencion']:g} y {out['horas_sin_envio']:g})")
    return out


def parametros_de(D: dict) -> dict:
    """Los umbrales con que se extrajo D (un datos.json anterior al 11/11 no los trae)."""
    P = parametros({})
    if "catalogo_desde" in D:
        P["catalogo_desde"] = D["catalogo_desde"]
    P.update(D.get("parametros") or {})
    return P


def activos(D: dict) -> list[dict]:
    """Participantes con día 1 fijado y sin retirarse, ordenados por código."""
    out = []
    for p in D["participantes"]:
        if p["inicio"] and not p["retirado"]:
            q = dict(p)
            q["inicio"] = d(p["inicio"]) if isinstance(p["inicio"], str) else p["inicio"]
            out.append(q)
    return sorted(out, key=lambda p: p["codigo"])


def cobertura(D: dict, codigos: list[str], inicio: dict[str, dt.date], ahora: dt.datetime) -> dict:
    """Matriz de cobertura diaria y resumen por participante.

    La cobertura acumulada se cuenta solo en días completos, como las alertas
    (infra/README → «El panel de cobertura»): sin el día 1, que empieza a medio
    día, y sin hoy ni ayer, porque los eventos llegan en tandas y esos días
    todavía se están llenando.
    """
    hoy = ahora.date()
    ventanas_hoy = max(1, (ahora.hour * 60 + ahora.minute) // 15)
    cob: dict[str, dict] = collections.defaultdict(dict)
    for r in D["cobertura"]:
        cob[r["codigo"]][d(r["dia"])] = r
    dia0 = min(min(inicio.values()), min((d(r["dia"]) for r in D["cobertura"]), default=hoy))
    dias = [dia0 + dt.timedelta(days=i) for i in range((hoy - dia0).days + 1)]
    matriz = np.full((len(codigos), len(dias)), np.nan)
    ultimo_completo = hoy - dt.timedelta(days=2)
    resumen = {}
    for i, c in enumerate(codigos):
        esperadas = vistas = dias_con = vacios = 0
        for j, dia in enumerate(dias):
            r = cob[c].get(dia)
            esp = ventanas_hoy if dia == hoy else 96
            if r and r["ventanas"] > 0:
                matriz[i, j] = min(1.0, r["ventanas"] / esp)
            elif dia >= inicio[c]:
                matriz[i, j] = 0.0
            if dia >= inicio[c]:
                tiene = bool(r and r["ventanas"] > 0)
                dias_con += tiene
                vacios += (not tiene) and dia < hoy
            if inicio[c] < dia <= ultimo_completo:
                esperadas += 96
                vistas += r["ventanas"] if r else 0
        resumen[c] = {"cobertura": vistas / esperadas if esperadas else None,
                      "completos": esperadas // 96, "dias_con": dias_con, "dias_vacios": vacios,
                      "dia": min(30, (hoy - inicio[c]).days + 1)}
    return {"cob": cob, "dia0": dia0, "dias": dias, "matriz": matriz, "resumen": resumen,
            "ultimo_completo": ultimo_completo}


def _mediana(v) -> float | None:
    return float(np.median(v)) if len(v) else None


def nombres_catalogo(D: dict) -> dict[str, str]:
    """paquete → nombre. TikTok tiene dos paquetes y un solo nombre."""
    return {r["paquete"]: r["nombre"] for r in D.get("catalogo", [])}


def calcular(D: dict, ahora: dt.datetime) -> dict:
    """Todo lo que se dibuja o se tabula por participante."""
    hoy = ahora.date()
    act = activos(D)
    codigos = [p["codigo"] for p in act]
    inicio = {p["codigo"]: p["inicio"] for p in act}
    C = cobertura(D, codigos, inicio, ahora)
    nombre = nombres_catalogo(D)
    P = parametros_de(D)
    desde = d(P["catalogo_desde"])

    def completo(c: str, dia: dt.date) -> bool:
        # Días completos para promedios diarios: sin el día 1 ni hoy.
        return inicio[c] < dia < hoy

    # ---- uso por día y por hora
    dia_uso: dict[str, dict[dt.date, list[int]]] = collections.defaultdict(dict)
    for r in D.get("usos_dia_part", []):
        dia_uso[r["codigo"]][d(r["dia"])] = [r["n"], r["criticas"], r["segundos"] or 0]
    hora = {c: np.zeros(24) for c in codigos}
    hora_crit = {c: np.zeros(24) for c in codigos}
    dow_hora = {c: np.zeros((7, 24)) for c in codigos}
    for r in D.get("usos_hora_part", []):
        c = r["codigo"]
        if c not in hora:
            continue
        hora[c][r["hora"]] += r["n"]
        hora_crit[c][r["hora"]] += r["criticas"]
        dow_hora[c][r["dow"] - 1, r["hora"]] += r["n"]

    # ---- uso por app (solo desde que existe el catálogo de apps comunes)
    apps: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    apps_seg: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    apps_crit: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    for r in D.get("apps_part", []):
        c = r["codigo"]
        if c not in apps or not r["desde_catalogo"]:
            continue
        n = nombre.get(r["paquete"], FUERA) if r["paquete"] else FUERA
        apps[c][n] += r["n"]
        apps_seg[c][n] += r["segundos"] or 0
        apps_crit[c][n] += r["criticas"]
    apps_hora: dict[str, dict[str, np.ndarray]] = {c: {} for c in codigos}
    for r in D.get("apps_hora_part", []):
        c = r["codigo"]
        if c not in apps_hora:
            continue
        n = nombre.get(r["paquete"], FUERA)
        apps_hora[c].setdefault(n, np.zeros(24))[r["hora"]] += r["n"]
    # Días con aperturas desde que hay catálogo (los mismos que suma apps_part,
    # hoy incluido), para pasar el uso por app a «por día».
    dias_catalogo = {c: max(1, len([x for x in dia_uso[c] if x >= desde])) for c in codigos}

    categorias: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    for r in D.get("categoria_part", []):
        if r["codigo"] in categorias:
            categorias[r["codigo"]][r["categoria"]] += r["n"]

    # ---- contexto
    gps_ap = collections.defaultdict(lambda: {True: [0, 0], False: [0, 0]})
    for r in D.get("gps_en_aperturas", []):
        gps_ap[r["codigo"]][r["es_critica"]][0] += r["aperturas"]
        gps_ap[r["codigo"]][r["es_critica"]][1] += r["con_gps"]
    gps_dia = collections.defaultdict(list)
    for r in D.get("ubicaciones_dia", []):
        c, dia = r["codigo"], d(r["dia"])
        if c in inicio and completo(c, dia):
            gps_dia[c].append(r["n"])
    cel = collections.defaultdict(list)
    for r in D.get("celular", []):
        c, dia = r["codigo"], d(r["dia"])
        if c in inicio and completo(c, dia):
            cel[c].append(r)
    lugares = collections.defaultdict(collections.Counter)
    for r in D.get("lugares", []):
        lugares[r["codigo"]][r["tipo"]] += r["n"]
    paradas = collections.defaultdict(list)
    for r in D.get("paradas_dia", []):
        c = r["codigo"]
        if c in inicio and completo(c, d(r["dia"])):
            paradas[c].append(r["paradas"])
    mov = collections.defaultdict(collections.Counter)
    for r in D.get("movimiento_part", []):
        mov[r["codigo"]][r["actividad"]] += r["n"]
    ses = collections.defaultdict(list)
    for s in D.get("sesiones", []):
        ses[s["codigo"]].append(s)
    simul = collections.defaultdict(collections.Counter)
    for r in D.get("simulacros_part", []):
        simul[r["codigo"]][r["escenario"]] += r["n"]
    distintas = {r["codigo"]: r["apps"] for r in D.get("apps_distintas", [])}
    ultimo = {r["codigo"]: dt.datetime.fromisoformat(r["recibido"]) for r in D.get("ultimo_envio", [])}

    filas = {}
    for c in codigos:
        R = C["resumen"][c]
        du = dia_uso[c]
        comp = [v for x, v in du.items() if completo(c, x)]
        total = sum(v[0] for v in du.values())
        crit = sum(v[1] for v in du.values())
        s_c = [s for s in ses[c] if s.get("dia") and completo(c, d(s["dia"]))]
        dur = [s["duracion_s"] / 60 for s in ses[c]]
        nap = [s["apps_abiertas"] or 0 for s in ses[c]]
        t_gps = gps_ap[c][True][0] + gps_ap[c][False][0]
        con_gps = gps_ap[c][True][1] + gps_ap[c][False][1]
        ct = gps_ap[c][True]
        h = hora[c]
        n_cat = sum(v for k, v in apps[c].items() if k != FUERA)
        n_app = sum(apps[c].values())
        top = [k for k, _ in apps[c].most_common() if k != FUERA][:2]
        horas = (ahora - ultimo[c]).total_seconds() / 3600 if c in ultimo else None
        estado = ("sin datos" if horas is None else "al día" if horas < P["horas_atencion"]
                  else "atención" if horas < P["horas_sin_envio"] else "sin enviar")
        mov_c = mov[c]
        filas[c] = {
            "codigo": c,
            "inicio": inicio[c],
            "fin": inicio[c] + dt.timedelta(days=29),
            "dia": R["dia"],
            "dias_con": R["dias_con"],
            "dias_vacios": R["dias_vacios"],
            "cobertura": R["cobertura"],
            "horas_sin_envio": horas,
            "estado": estado,
            "gps_dia": _mediana(gps_dia[c]),
            "celular_dia": _mediana([r["muestras"] for r in cel[c]]),
            "bateria": float(np.mean([r["bateria"] for r in cel[c]])) if cel[c] else None,
            "cargando": float(np.mean([r["cargando"] for r in cel[c]])) if cel[c] else None,
            "ahorro": float(np.mean([r["ahorro"] for r in cel[c]])) if cel[c] else None,
            "aperturas": total,
            "criticas": crit,
            "pct_criticas": crit / total if total else None,
            "aperturas_dia": float(np.mean([v[0] for v in comp])) if comp else None,
            "minutos_dia": float(np.mean([v[2] for v in comp])) / 60 if comp else None,
            "apps_distintas": distintas.get(c, 0),
            "pct_con_nombre": n_cat / n_app if n_app else None,
            "app_top": top[0] if top else "—",
            "apps_top": ", ".join(top) if top else "—",
            "sesiones": len(ses[c]),
            "sesiones_dia": (len(s_c) / len({s["dia"] for s in s_c})) if s_c else None,
            "sesion_mediana_min": _mediana(dur),
            "apps_por_sesion": _mediana(nap),
            "pct_sesiones_criticas": (float(np.mean([(s["apps_criticas_abiertas"] or 0) > 0 for s in ses[c]]))
                                      if ses[c] else None),
            "hora_pico": int(np.argmax(h)) if h.sum() else None,
            "pct_noche": float(h[0:6].sum() / h.sum()) if h.sum() else None,
            "pct_gps": con_gps / t_gps if t_gps else None,
            "pct_gps_criticas": ct[1] / ct[0] if ct[0] else None,
            "casa": lugares[c].get("casa", 0) > 0,
            "trabajo": lugares[c].get("trabajo", 0),
            "otros_lugares": sum(v for k, v in lugares[c].items() if k not in ("casa", "trabajo")),
            "paradas_dia": _mediana(paradas[c]),
            "actividad_top": mov_c.most_common(1)[0][0] if mov_c else None,
            "cambios_actividad": sum(mov_c.values()),
            "simulacros_a": simul[c].get("A", 0),
            "simulacros_b": simul[c].get("B", 0),
        }

    # Días completos con datos de cada día de la semana, para promediar por hora.
    dias_semana = {c: np.zeros(7) for c in codigos}
    dias_con_uso = {c: 0 for c in codigos}
    for c in codigos:
        for dia, r in C["cob"][c].items():
            if r["eventos"] > 0 and dia < hoy:
                dias_semana[c][dia.isoweekday() - 1] += 1
        dias_con_uso[c] = len([x for x in dia_uso[c] if x < hoy])

    return {
        "ahora": ahora, "hoy": hoy, "codigos": codigos, "inicio": inicio, "cobertura": C,
        "filas": filas, "dia_uso": dia_uso, "hora": hora, "hora_crit": hora_crit, "dow_hora": dow_hora,
        "dias_con_uso": dias_con_uso, "dias_semana": dias_semana,
        "apps": apps, "apps_seg": apps_seg, "apps_crit": apps_crit, "apps_hora": apps_hora,
        "dias_catalogo": dias_catalogo, "categorias": categorias, "catalogo_desde": desde,
        "parametros": P,
        "sin_inicio": sorted(p["codigo"] for p in D["participantes"]
                             if p["consentimiento"] and not p["inicio"] and not p["retirado"]),
    }


def apps_globales(M: dict, n: int = 12) -> list[str]:
    """Las n apps del catálogo con más aperturas en total (orden fijo)."""
    total = collections.Counter()
    for c in M["codigos"]:
        for k, v in M["apps"][c].items():
            if k != FUERA:
                total[k] += v
    return [k for k, _ in total.most_common(n)]


def matriz_apps(M: dict, apps: list[str]) -> np.ndarray:
    """Participante × app: % de sus aperturas (desde el catálogo), + «Fuera del catálogo»."""
    cols = apps + [FUERA]
    m = np.full((len(M["codigos"]), len(cols)), np.nan)
    for i, c in enumerate(M["codigos"]):
        tot = sum(M["apps"][c].values())
        if tot:
            for j, a in enumerate(cols):
                m[i, j] = M["apps"][c].get(a, 0) / tot
    return m


def matriz_horas(M: dict) -> np.ndarray:
    """Participante × hora: % de sus aperturas en cada hora."""
    m = np.full((len(M["codigos"]), 24), np.nan)
    for i, c in enumerate(M["codigos"]):
        h = M["hora"][c]
        if h.sum():
            m[i] = h / h.sum()
    return m


def apps_por_hora(M: dict, apps: list[str], codigos: list[str] | None = None) -> np.ndarray:
    """App × hora: % de las aperturas de cada app en cada hora (fila = 100 %)."""
    m = np.zeros((len(apps), 24))
    for c in codigos or M["codigos"]:
        for i, a in enumerate(apps):
            if a in M["apps_hora"][c]:
                m[i] += M["apps_hora"][c][a]
    tot = m.sum(axis=1, keepdims=True)
    return np.divide(m, tot, out=np.full_like(m, np.nan), where=tot > 0)


def uso_apps_global(M: dict, apps: list[str]) -> tuple[list[float], list[float]]:
    """Aperturas y minutos por día de cada app, promediados entre participantes."""
    ap, mi = [], []
    for a in apps:
        ap.append(float(np.mean([M["apps"][c].get(a, 0) / M["dias_catalogo"][c] for c in M["codigos"]])))
        mi.append(float(np.mean([M["apps_seg"][c].get(a, 0) / 60 / M["dias_catalogo"][c]
                                 for c in M["codigos"]])))
    return ap, mi


def datos_ficha(M: dict, c: str, n_apps: int = 8, n_horas: int = 6) -> dict:
    """Argumentos de graficos.ficha() para un participante."""
    hoy, ini = M["hoy"], M["inicio"][c]
    dias = [ini + dt.timedelta(days=i) for i in range((hoy - ini).days + 1)]
    du = M["dia_uso"][c]
    n_dias = max(1, M["dias_con_uso"][c])
    dc = M["dias_catalogo"][c]
    top = M["apps"][c].most_common(n_apps)
    nombradas = [k for k, _ in M["apps"][c].most_common() if k != FUERA][:n_horas]
    return {
        "codigo": c, "dias": dias, "dia1": ini,
        "aperturas": [du.get(x, [0, 0, 0])[0] for x in dias],
        "criticas": [du.get(x, [0, 0, 0])[1] for x in dias],
        "hora": M["hora"][c] / n_dias, "hora_crit": M["hora_crit"][c] / n_dias,
        "apps": [(k, v / dc, M["apps_seg"][c][k] / 60 / dc) for k, v in top],
        "apps_h": (nombradas, apps_por_hora(M, nombradas, [c])),
    }
