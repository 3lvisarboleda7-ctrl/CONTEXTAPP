"""Las consultas de movilidad de extraer.py, ejecutadas en un Postgres desechable.

    docker run --rm -d --name contextapp-reporte-sql -e POSTGRES_PASSWORD=postgres \
        -p 127.0.0.1:5435:5432 postgres:17
    REPORTE_PRUEBA_DB_URL=postgresql://postgres:postgres@127.0.0.1:5435/postgres \
        uv run --no-project --python 3.12 --with "numpy==2.5.4" --with pytest \
        --with "psycopg[binary]==3.3.6" pytest -q infra/reporte

Sin REPORTE_PRUEBA_DB_URL se saltan; el CI (reporte.yml) las corre siempre, con
un servicio postgres, y falla si alguna se salta. Crean los esquemas paradas e
ingesta con las columnas que usan las consultas, cargan recorridos inventados
cuyo resultado se conoce de antemano y los borran al terminar. Se niegan a
correr si la base ya tiene esos esquemas: nunca contra la Fase 1.

A, día 1 (cada 15 min): casa de 00:00 a 07:45 con ruido de ±22 m, cuatro puntos
en camino al trabajo (uno por km), un salto del GPS a 98 km a las 08:07,
trabajo, almuerzo en un sitio que no se repite, trabajo, vuelta a casa. Día 2:
tres puntos en un lugar habitual lejano, uno a 44 m de la casa (y a 56 m de otro
lugar habitual: gana la casa), uno a 56 m de la casa y 44 m del otro (gana el
otro, aunque su lugar_id es mayor), y dos en el borde de los 65 m.
B: un solo punto, 5 min antes de una apertura de A.
C: sin lugares ni paradas propios. Pasa por la casa de A mientras A está en
una parada ahí (no debe tomar ni el lugar ni la parada de A), y tiene un salto
justo a las 00:00, que se quita mirando el último punto del día anterior, como
en ml/ (por participante, sin cortar en la medianoche). Un día con un solo punto.
D: solo una apertura, sin ningún punto.
E: tres puntos en autopista, a 50 m/s. F: su primer punto va seguido de un viaje rápido de verdad.
"""

from __future__ import annotations

import collections
import copy
import datetime as dt
import importlib
import math
import os
import sys
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

URL = os.environ.get("REPORTE_PRUEBA_DB_URL")
pytestmark = pytest.mark.skipif(not URL, reason="sin REPORTE_PRUEBA_DB_URL (la corre el CI)")

LIMA = ZoneInfo("America/Lima")
R = 6_371_000.0
A, B, C, D, E, F, G = (str(uuid.UUID(int=i)) for i in (1, 2, 3, 4, 5, 6, 7))
D1, D2, D3 = dt.date(2026, 11, 10), dt.date(2026, 11, 11), dt.date(2026, 11, 12)
KM = 0.009  # grados de latitud: 1000,75 m


def pos(dla: float, dlo: float = 0.0) -> tuple[float, float]:
    # 4 decimales, como numeric(6,4) y numeric(7,4): lo que se guarda es lo que se compara.
    return (round(-12.0 + dla, 4), round(-77.0 + dlo, 4))


CASA, TRABAJO = pos(0), pos(5 * KM)
ALMUERZO = pos(5 * KM, 0.0092)  # ~1 km al este del trabajo, sin lugar habitual
LEJOS = pos(0, 0.9)  # otro lugar habitual, ~98 km al este
CERCA_CASA = pos(0.0009)  # otro lugar habitual, 100 m al norte de la casa (lugar_id 3)
BORDE_DENTRO = pos(-0.0005, 0.0003)  # 64,5 m de la casa
BORDE_FUERA = pos(-0.0001, -0.0006)  # 66,2 m de la casa
APENAS_FUERA = pos(0, 0.0006)  # 65,3 m de la casa
Y = pos(0.1)  # 11 km al norte, lejos de todo


def metros(a, b) -> float:
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def t(dia: dt.date, h: int, m: int = 0) -> dt.datetime:
    return dt.datetime.combine(dia, dt.time(h, m), LIMA)


def cada_15(dia, desde, hasta):
    x = t(dia, *desde)
    while x <= t(dia, *hasta):
        yield x
        x += dt.timedelta(minutes=15)


def ruido(i: int) -> float:
    return 0.0002 if i % 2 else -0.0002


def recorrido():
    """Puntos (participante, instante, posición, estado esperado), saltos, paradas y lugares."""
    p = []
    for i, x in enumerate(cada_15(D1, (0, 0), (7, 45))):
        p.append((A, x, pos(ruido(i)), "casa"))
    for i, x in enumerate(cada_15(D1, (8, 0), (8, 45))):
        p.append((A, x, pos((i + 1) * KM), "transito"))
    for i, x in enumerate(cada_15(D1, (9, 0), (11, 45))):
        p.append((A, x, pos(5 * KM + ruido(i)), "trabajo"))
    for x in cada_15(D1, (12, 0), (12, 30)):
        p.append((A, x, ALMUERZO, "parada"))
    for i, x in enumerate(cada_15(D1, (12, 45), (17, 0))):
        p.append((A, x, pos(5 * KM + ruido(i)), "trabajo"))
    for i, x in enumerate(cada_15(D1, (17, 15), (18, 0))):
        p.append((A, x, pos((4 - i) * KM), "transito"))
    for i, x in enumerate(cada_15(D1, (18, 15), (23, 45))):
        p.append((A, x, pos(ruido(i)), "casa"))
    for x in cada_15(D2, (10, 0), (10, 30)):
        p.append((A, x, LEJOS, "otro_lugar"))
    p += [(A, t(D2, 12), pos(0.0004), "casa"), (A, t(D2, 12, 30), pos(0.0005), "otro_lugar"),
          (A, t(D2, 13), BORDE_DENTRO, "casa"), (A, t(D2, 13, 15), BORDE_FUERA, "transito"),
          (A, t(D2, 13, 30), APENAS_FUERA, "transito")]
    p.append((B, t(D1, 3, 5), pos(0.3), "transito"))
    p += [(C, t(D1, 6), CASA, "transito"), (C, t(D1, 6, 15), CASA, "transito"),
          (C, t(D1, 23, 30), Y, "transito"), (C, t(D1, 23, 45), Y, "transito"),
          (C, t(D2, 0, 15), Y, "transito"), (C, t(D2, 0, 30), Y, "transito"),
          (C, t(D3, 10), Y, "transito")]
    # E, en autopista: 3 km por minuto (50 m/s) es rápido, pero no un salto (55 m/s).
    p += [(E, t(D1, 5) + dt.timedelta(minutes=i), pos(0.2 + i * 0.027), "transito") for i in range(3)]
    # F: su primer punto va seguido de un salto que no vuelve (un viaje de verdad). Se conservan
    # los dos, como en ml/: al primero no se llega desde ningún lado.
    p += [(F, t(D1, 20), pos(0), "transito"), (F, t(D1, 20, 1), Y, "transito"), (F, t(D1, 20, 15), Y, "transito")]
    # G: al revés que F, su último punto llega con un salto y no hay otro después. También se
    # conserva, como en ml/: de él no se sale hacia ningún lado.
    p += [(G, t(D1, 8), pos(0), "transito"), (G, t(D1, 8, 15), pos(0), "transito"),
          (G, t(D1, 8, 16), LEJOS, "transito")]
    # Picos: se llega y se sale a más de 55 m/s. El de C es el primer punto de su día.
    saltos = [(A, t(D1, 8, 7), LEJOS), (C, t(D2, 0, 0), pos(0.1, 0.9))]
    paradas = [(t(D1, 0), t(D1, 7, 45), CASA), (t(D1, 9), t(D1, 11, 45), TRABAJO),
               (t(D1, 12), t(D1, 12, 30), ALMUERZO), (t(D1, 12, 45), t(D1, 17), TRABAJO),
               (t(D1, 18, 15), t(D1, 23, 45), CASA)]
    lugares = [(0, CASA, "casa"), (1, TRABAJO, "trabajo"), (2, LEJOS, "otro"), (3, CERCA_CASA, "otro")]
    return p, saltos, paradas, lugares


# (participante, hora, crítica, origen, estado esperado). El día de cada una sale en hora de Lima.
APERTURAS = [
    (A, t(D1, 3, 10), True, "real", "casa"),  # el punto de B de las 03:05 no es suyo
    (A, t(D1, 8, 20), False, "real", "transito"),
    (A, t(D1, 8, 10), True, "real", "transito"),  # con el salto de las 08:07 sería otro_lugar
    (A, t(D1, 12, 10), True, "real", "parada"),
    (A, t(D1, 10, 5), False, "real", "trabajo"),
    (A, t(D2, 9), False, "real", "sin_ubicacion"),  # el punto anterior es de ayer
    (A, t(D2, 10), True, "real", "otro_lugar"),  # a la misma hora que el punto: cuenta
    (A, t(D2, 10, 20), True, "real", "otro_lugar"),
    (A, t(D2, 12), False, "real", "casa"),
    (A, t(D2, 12, 15), True, "real", "casa"),  # justo 15 min: cuenta
    (A, t(D2, 12, 16), False, "real", "sin_ubicacion"),
    (A, t(D1, 3, 10), True, "prueba", None),  # no cuenta
    (B, t(D1, 3, 10), True, "real", "transito"),
    (C, t(D1, 6, 10), False, "real", "transito"),  # ni la casa ni la parada de A
    (C, t(D2, 0, 5), True, "real", "sin_ubicacion"),  # el salto de las 00:00 no cuenta; 23:45 es de hace 20 min
    (D, t(D1, 3, 10), True, "real", "sin_ubicacion"),  # sin ningún punto
    (C, t(D1, 23, 58), True, "real", "transito"),  # un día distinto de la de las 00:05
]

DDL = """
create schema paradas;
create schema ingesta;
create table paradas.puntos (
  evento_id uuid primary key, participante_id uuid not null, dia date not null,
  capturado_en timestamptz not null, latitud numeric(6,4) not null, longitud numeric(7,4) not null);
create table paradas.paradas (
  participante_id uuid not null, inicio timestamptz not null, fin timestamptz not null, dia date not null,
  duracion_s integer not null, latitud numeric(6,4) not null, longitud numeric(7,4) not null,
  n_puntos integer not null, lugar_id integer, primary key (participante_id, inicio));
create table paradas.lugares (
  participante_id uuid not null, lugar_id integer not null, latitud numeric(6,4) not null,
  longitud numeric(7,4) not null, tiempo_s integer not null, visitas integer not null, tipo text not null,
  primary key (participante_id, lugar_id));
create table ingesta.usos (
  participante_id uuid not null, abierta_en timestamptz not null, es_critica boolean not null,
  origen text not null);
"""


def test_los_datos_de_prueba_son_los_que_dicen():
    """Los bordes de la prueba, medidos: si un redondeo los corre, la prueba no probaría nada."""
    assert 64 < metros(CASA, BORDE_DENTRO) < 65 < metros(CASA, BORDE_FUERA) < 67
    assert metros(CASA, pos(0.0004)) < metros(CERCA_CASA, pos(0.0004)) < 65
    assert metros(CERCA_CASA, pos(0.0005)) < metros(CASA, pos(0.0005)) < 65
    assert 65 < metros(CASA, APENAS_FUERA) < 65.5
    assert metros(CERCA_CASA, BORDE_DENTRO) > 65 and metros(CERCA_CASA, BORDE_FUERA) > 65
    assert metros(CERCA_CASA, APENAS_FUERA) > 65
    autopista = [q for p, _, q, _ in recorrido()[0] if p == E]
    assert all(45 < metros(a, b) / 60 < 55 for a, b in zip(autopista, autopista[1:]))
    viaje = [q for p, _, q, _ in recorrido()[0] if p == F]
    assert metros(viaje[0], viaje[1]) / 60 > 55 and metros(viaje[1], viaje[2]) == 0
    llegada = [q for p, _, q, _ in recorrido()[0] if p == G]
    assert metros(llegada[0], llegada[1]) == 0 and metros(llegada[1], llegada[2]) / 60 > 55
    for pid, x, lugar in recorrido()[1]:
        antes = max((q for q in recorrido()[0] if q[0] == pid and q[1] < x), key=lambda q: q[1])
        despues = min((q for q in recorrido()[0] if q[0] == pid and q[1] > x), key=lambda q: q[1])
        assert metros(antes[2], lugar) / (x - antes[1]).total_seconds() > 55
        assert metros(lugar, despues[2]) / (despues[1] - x).total_seconds() > 55


@pytest.fixture(scope="module")
def resultados():
    import psycopg

    sys.modules.pop("extraer", None)
    extraer = importlib.import_module("extraer")
    puntos, saltos, paradas, lugares = recorrido()
    with psycopg.connect(URL, autocommit=True, connect_timeout=20) as con, con.cursor() as cur:
        cur.execute("select count(*) from information_schema.schemata where schema_name in ('paradas', 'ingesta')")
        if cur.fetchone()[0]:
            pytest.fail("la base ya tiene los esquemas paradas o ingesta: no es desechable, no se toca")
        try:
            cur.execute(DDL)
            filas = [(pid, x, q) for pid, x, q, _ in puntos] + saltos
            # Un duplicado exacto de un punto: debe contar una vez, como en paradas_svc y ml/.
            filas.append(filas[0])
            for pid, x, (la, lo) in filas:
                cur.execute("insert into paradas.puntos values (gen_random_uuid(), %s, %s, %s, %s, %s)",
                            (pid, x.astimezone(LIMA).date(), x, la, lo))
            for ini, fin, (la, lo) in paradas:
                cur.execute("insert into paradas.paradas values (%s, %s, %s, %s, %s, %s, %s, 2, null)",
                            (A, ini, fin, ini.date(), int((fin - ini).total_seconds()), la, lo))
            for i, (la, lo), tipo in lugares:
                cur.execute("insert into paradas.lugares values (%s, %s, %s, %s, 3600, 2, %s)", (A, i, la, lo, tipo))
            for pid, x, crit, origen, _ in APERTURAS:
                cur.execute("insert into ingesta.usos values (%s, %s, %s, %s)", (pid, x, crit, origen))
            yield {k: extraer.filas(cur, sql) for k, sql in extraer.GEOMETRICAS.items()}
        finally:
            cur.execute("drop schema if exists paradas cascade; drop schema if exists ingesta cascade")


def por_dia(resultados) -> dict:
    return {(r["id"], r["dia"]): r for r in resultados["movilidad_dia"]}


def posiciones(pid, dia):
    return [q for p, x, q, _ in recorrido()[0] if p == pid and x.date() == dia]


def _entropia(conteos):
    tot = sum(conteos)
    return -sum(n / tot * math.log2(n / tot) for n in conteos)


def test_kilometros_sin_saltos_ni_ruido(resultados):
    dias = por_dia(resultados)
    # A, día 1: el recorrido por los centros de las paradas (el ruido de ±22 m no suma) y sin el salto.
    n = [pos(i * KM) for i in (1, 2, 3, 4)]
    via = [CASA, *n, TRABAJO, ALMUERZO, TRABAJO, *n[::-1], CASA]
    km1 = sum(metros(a, b) for a, b in zip(via, via[1:])) / 1000
    assert dias[(A, "2026-11-10")]["km"] == pytest.approx(round(km1, 1))
    assert 12.0 <= km1 <= 12.1
    # A, día 2: sin paradas, punto a punto; el primero del día no suma (least(1, NULL) sumaba 20 015 km).
    d2 = posiciones(A, D2)
    assert dias[(A, "2026-11-11")]["km"] == pytest.approx(round(sum(metros(a, b) for a, b in zip(d2, d2[1:])) / 1000, 1))
    # C: el día 1 cruza 11 km; el 2 no se mueve (sin su salto de las 00:00, que sumaría 196 km); el 3 tiene un punto.
    assert dias[(C, "2026-11-10")]["km"] == pytest.approx(round(metros(CASA, Y) / 1000, 1))
    assert dias[(C, "2026-11-11")]["km"] == 0.0
    assert dias[(C, "2026-11-12")]["km"] == 0.0
    for pid in (E, F, G):
        pts = posiciones(pid, D1)
        assert dias[(pid, "2026-11-10")]["km"] == pytest.approx(round(sum(metros(a, b) for a, b in zip(pts, pts[1:])) / 1000, 1))


def test_puntos_horas_lugares_y_entropia(resultados):
    dias = por_dia(resultados)
    esperado = {
        (A, "2026-11-10"): (96, 24, 2),  # sin el salto ni el duplicado
        (A, "2026-11-11"): (8, 3, 3),
        (B, "2026-11-10"): (1, 1, 0),
        (C, "2026-11-10"): (4, 2, 0),
        (C, "2026-11-11"): (2, 1, 0),  # sin el salto de las 00:00
        (C, "2026-11-12"): (1, 1, 0),  # un solo punto: el día no desaparece
        (E, "2026-11-10"): (3, 1, 0),  # a 50 m/s no es un salto
        (F, "2026-11-10"): (3, 1, 0),  # el primer punto se conserva
        (G, "2026-11-10"): (3, 1, 0),  # el último punto también
    }
    assert {k: (r["puntos"], r["horas_gps"], r["lugares"]) for k, r in dias.items()} == esperado
    assert dias[(A, "2026-11-10")]["entropia"] == pytest.approx(round(_entropia([55, 30]), 2))
    assert dias[(A, "2026-11-11")]["entropia"] == pytest.approx(round(_entropia([3, 2, 1]), 2))
    assert all(dias[k]["entropia"] is None for k in dias if k[0] != A)  # sin lugares habituales


def test_radio_de_giro(resultados):
    for (pid, dia), r in por_dia(resultados).items():
        pts = posiciones(pid, dt.date.fromisoformat(dia))
        centro = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        radio = math.sqrt(sum(metros(p, centro) ** 2 for p in pts) / len(pts))
        assert abs(r["radio_m"] - radio) <= 5, (pid, dia)  # se redondea a 10 m
    assert por_dia(resultados)[(C, "2026-11-12")]["radio_m"] == 0.0


def test_estado_de_cada_hora(resultados):
    esperado = collections.Counter((pid, x.date().isoformat(), x.hour, e) for pid, x, _, e in recorrido()[0])
    obtenido = collections.Counter({(r["id"], r["dia"], r["hora"], r["estado"]): r["n"]
                                    for r in resultados["estado_hora"]})
    assert obtenido == esperado


def test_lugar_de_cada_apertura(resultados):
    esperado = collections.Counter((pid, x.date().isoformat(), crit, e)
                                   for pid, x, crit, origen, e in APERTURAS if origen == "real")
    obtenido = collections.Counter({(r["id"], r["dia"], r["es_critica"], r["estado"]): r["n"]
                                    for r in resultados["aperturas_lugar"]})
    assert obtenido == esperado


def test_ninguna_columna_lleva_una_coordenada(resultados):
    """Lo que devuelve la base pasa la lista blanca y el control de negativos de participantes.py."""
    import participantes as pa

    # Una copia: anonimizar() cambia las filas y el fixture es de todo el módulo.
    datos = {"participantes": [{"id": x, "codigo": f"P0{i}"} for i, x in enumerate((A, B, C, D, E, F, G), 1)],
             **copy.deepcopy(resultados)}
    pa.anonimizar(datos)
    for tabla in resultados:
        for fila in datos[tabla]:
            assert set(fila) <= pa.ESQUEMA[tabla]
