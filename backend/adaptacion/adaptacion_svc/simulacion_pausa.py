"""¿Lo que el launcher evalúa en pausa cuenta para el dueño? La simulación de la decisión L.

Compara tres reglas con las funciones reales del juicio (`tasa_pin`,
`cambio_de_habitos`, `recalibrar`) y con cuántas aperturas críticas tiene de
verdad cada participante por día (solo esos conteos: ni quién, ni cuándo, ni
dónde).

    A  la pausa cuenta en la tasa de PIN y en la recalibración (antes del 22/11)
    B  la pausa no cuenta en nada
    C  la pausa cuenta en la tasa, pero nunca en la recalibración (decisión L)

Con un segundo botón, «Voy a prestar el celular», el launcher no evalúa nada
mientras otra persona lo usa: si el voluntario lo usa bien, el préstamo no
existe para el juicio; si usa «Pausar» en su lugar, queda como en C.

    cd backend
    uv run --env-file ../infra/.env python -m adaptacion_svc.simulacion_pausa

Los días son los mismos que cuenta el reporte (infra/reporte/participantes.py):
los completos, del día 2 al 30 de cada participante y antes de hoy, con al menos
una apertura. El día 1 empieza a medias, y la app guarda lo de antes del primer
envío: contarlos baja la cantidad de aperturas por día.

Supuestos (por eso compara reglas y no predice cifras): el día del préstamo, la
mitad de las aperturas críticas son de la otra persona; a ella se le pide el PIN
el 52 % de las veces (1 - el FAR medio de 48 % del piloto del 02/11); el dueño
que se molesta pausa la mitad de los días. El resultado del 22/11 está en
docs/HALLAZGOS.md.
"""

from __future__ import annotations

import argparse
import os
import random
import statistics as st
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from statistics import NormalDist
from zoneinfo import ZoneInfo

from .cambio_habitos import cambio_de_habitos, tasa_pin
from .juicio import DIAS_RECALIBRACION
from .recalibracion import PERCENTIL_MEDIO, recalibrar

P_IMPOSTOR = 0.52
PARTE_AJENA = 0.5  # de las aperturas del día del préstamo
LIMA = ZoneInfo("America/Lima")
DIAS_DE_ANTES = 7  # la ventana de la recalibración hasta el 25/11 (M17)
# Los de infra/reporte/participantes.py (plan 2.3): 30 días desde el primer envío,
# con tope el 15/12 para todos.
DIAS_RECOLECCION = 30
TOPE = date(2026, 12, 15)

# En la PC: aperturas críticas por participante y día de Lima. Los días con
# aperturas pero ninguna crítica cuentan con 0, como en el reporte. En orden,
# para que la misma semilla dé siempre las mismas cifras.
APERTURAS_SQL = """
select participante_id::text, (abierta_en at time zone 'America/Lima')::date,
       count(*) filter (where es_critica)
  from ingesta.usos
 where origen = 'real'
 group by 1, 2
 order by 1, 2
"""
# En Supabase: el día 1 de cada participante, en Lima.
INICIOS_SQL = """
select id::text, (inicio_recoleccion at time zone 'America/Lima')::date
  from public.participantes
 where inicio_recoleccion is not null and retirado_en is null
"""


def fin_de(inicio: date) -> date:
    """El último día de recolección: el día 30, o el tope si llega antes."""
    return min(inicio + timedelta(days=DIAS_RECOLECCION - 1), TOPE)


def dias_completos(
    aperturas: Iterable[tuple[str, date, int]], inicios: dict[str, date], hoy: date
) -> list[int]:
    """Las aperturas críticas de cada día completo, del día 2 al 30 y antes de hoy."""
    return [
        n
        for participante, dia, n in aperturas
        if (inicio := inicios.get(participante)) is not None
        and inicio < dia < hoy
        and dia <= fin_de(inicio)
    ]


def ajenas(n: int) -> int:
    """Cuántas de las `n` aperturas del día del préstamo son de la otra persona."""
    return round(n * PARTE_AJENA)


def leer_aperturas(con) -> list[tuple[str, date, int]]:
    return con.execute(APERTURAS_SQL).fetchall()


def leer_inicios(con) -> dict[str, date]:
    return dict(con.execute(INICIOS_SQL).fetchall())


def _url(nombre: str) -> str:
    if url := os.getenv(nombre):
        return url
    raise SystemExit(f"Falta {nombre}: correr con --env-file ../infra/.env")


def conteos_de_las_bases(hoy: date | None = None) -> list[int]:
    import psycopg

    servicios, supabase = _url("SERVICIOS_DB_URL"), _url("SUPABASE_DB_URL")
    with psycopg.connect(supabase) as con:
        inicios = leer_inicios(con)
    with psycopg.connect(servicios) as con:
        aperturas = leer_aperturas(con)
    return dias_completos(aperturas, inicios, hoy or datetime.now(LIMA).date())


class Simulacion:
    def __init__(self, conteos: list[int], semilla: int = 20261121, n: int = 20000):
        if not conteos:
            raise ValueError("sin conteos de aperturas")
        self.conteos, self.r, self.n = conteos, random.Random(semilla), n

    def _dia(self, n: int, p_pin: float) -> list[str]:
        return ["medio" if self.r.random() < p_pin else "bajo" for _ in range(n)]

    def _prestado(self, n: int, p_dueno: float) -> list[str]:
        otra = ajenas(n)
        return self._dia(otra, P_IMPOSTOR) + self._dia(n - otra, p_dueno)

    @staticmethod
    def _juzgar(dias, pausados, sin_la_pausa: bool) -> bool:
        return cambio_de_habitos(
            [None if sin_la_pausa and i in pausados else tasa_pin(d) for i, d in enumerate(dias)]
        )

    def prestamo(self, p_dueno: float, dias_prestados: int, total: int = 5) -> dict:
        """% de dueños sin cambio a los que el juicio les ve un cambio de hábitos."""
        res = {"sin_prestar": 0, "cuenta": 0, "no_cuenta": 0}
        for _ in range(self.n):
            prestados = set(self.r.sample(range(1, total), dias_prestados))
            base, mezcla = [], []
            for i in range(total):
                n = self.r.choice(self.conteos)
                base.append(self._dia(n, p_dueno))
                mezcla.append(self._prestado(n, p_dueno) if i in prestados else base[-1])
            res["sin_prestar"] += self._juzgar(base, set(), False)
            res["cuenta"] += self._juzgar(mezcla, prestados, False)
            res["no_cuenta"] += self._juzgar(mezcla, prestados, True)
        return {k: round(100 * v / self.n, 1) for k, v in res.items()}

    def molestia(self, p_dueno: float, p_nuevo: float, prob_pausa: float, total=5) -> dict:
        """% de cambios reales (desde el día 2) que el juicio ve."""
        res = {"cuenta": 0, "no_cuenta": 0}
        for _ in range(self.n):
            dias, pausados = [], set()
            for i in range(total):
                dias.append(self._dia(self.r.choice(self.conteos), p_dueno if i == 0 else p_nuevo))
                if i >= 1 and self.r.random() < prob_pausa:
                    pausados.add(i)
            res["cuenta"] += self._juzgar(dias, pausados, False)
            res["no_cuenta"] += self._juzgar(dias, pausados, True)
        return {k: round(100 * v / self.n, 1) for k, v in res.items()}

    def contaminacion(
        self, dias_prestados: int, total: int = DIAS_RECALIBRACION, veces: int = 2000
    ) -> dict:
        """Detección del impostor en el umbral medio recalibrado, con y sin lo de la pausa.

        `total` es la ventana de la recalibración: por defecto, la del juicio.
        `recalibran` es el % de las `veces` en que la regla de la decisión L
        (solo lo del dueño) junta los 100 puntajes que pide `recalibrar`; la
        detección es la media de esas. None si ninguna alcanza.
        """
        dueno = NormalDist(0, 1)
        # El impostor se mide en el percentil que usa `recalibrar` (P92 desde el 01/12).
        medio = dueno.inv_cdf(PERCENTIL_MEDIO / 100)
        impostor = NormalDist(medio - NormalDist().inv_cdf(1 - P_IMPOSTOR), 1)
        con, sin, recalibran = [], [], 0
        for _ in range(veces):
            prestados = set(self.r.sample(range(total), dias_prestados))
            propios, ajenos = [], []
            for i in range(total):
                n = self.r.choice(self.conteos)
                a = ajenas(n) if i in prestados else 0
                ajenos += [impostor.inv_cdf(self._u()) for _ in range(a)]
                propios += [dueno.inv_cdf(self._u()) for _ in range(n - a)]
            u_con, u_sin = recalibrar(propios + ajenos), recalibrar(propios)
            if u_sin is None:
                continue
            recalibran += 1
            con.append(1 - impostor.cdf(u_con[0]))
            sin.append(1 - impostor.cdf(u_sin[0]))
        pct = round(100 * recalibran / veces, 1)
        if not sin:
            return {"cuenta": None, "no_cuenta": None, "recalibran": pct}
        return {"cuenta": round(100 * st.mean(con), 1), "no_cuenta": round(100 * st.mean(sin), 1),
                "recalibran": pct}

    def _u(self) -> float:
        return min(max(self.r.random(), 1e-12), 1 - 1e-12)


def informe(conteos: list[int], n: int = 20000, veces: int = 2000) -> list[str]:
    s = Simulacion(conteos, n=n)
    lineas = [f"{len(conteos)} días completos; mediana {st.median(conteos)} aperturas críticas;"
              f" {100 * sum(c >= 5 for c in conteos) / len(conteos):.0f} % con 5 o más"]
    for p_dueno in (0.05, 0.15):
        lineas.append(f"\nDueño con PIN en el {p_dueno:.0%} de sus aperturas, 5 días:")
        for d in (1, 2):
            lineas.append(f"  falsa alarma, {d} día(s) prestado(s) con la pausa:"
                          f" {s.prestamo(p_dueno, d)}")
        lineas.append(f"  cambio real a 30 %, pausa la mitad de los días:"
                      f" {s.molestia(p_dueno, 0.30, 0.5)}")
        lineas.append(f"  cambio real a 30 %, nunca pausa: {s.molestia(p_dueno, 0.30, 0.0)}")
    for total, cual, prestados in ((DIAS_DE_ANTES, "la de antes del 25/11", (1, 2)),
                                   (DIAS_RECALIBRACION, "la del juicio", (2, 5))):
        lineas.append(f"\nRecalibración con {total} días ({cual}); sin préstamo, 52 %:")
        for d in prestados:
            r = s.contaminacion(d, total=total, veces=veces)
            texto = (f"detección del impostor {r['cuenta']} % si la pausa cuenta,"
                     f" {r['no_cuenta']} % si no" if r["cuenta"] is not None
                     else "no alcanza: ninguna ventana juntó 100 puntajes")
            lineas.append(f"  {d} prestado(s): recalibran el {r['recalibran']} % de las"
                          f" ventanas; {texto}")
    return lineas


def leer_conteos(ruta: str) -> list[int]:
    """Un conteo por línea; cualquier problema termina con un mensaje, sin traceback."""
    try:
        # utf-8-sig: PowerShell 5.1 escribe UTF-8 con BOM (`Out-File -Encoding utf8`).
        with open(ruta, encoding="utf-8-sig") as f:
            conteos = [int(x) for x in f if x.strip()]
    except OSError as e:  # no existe, es una carpeta, no hay permiso
        raise SystemExit(f"{ruta}: no se puede leer ({e.strerror or type(e).__name__})") from None
    except (UnicodeDecodeError, ValueError) as e:
        raise SystemExit(f"{ruta}: hace falta un entero no negativo por línea, en UTF-8"
                         f" ({type(e).__name__})") from None
    if any(c < 0 for c in conteos):
        raise SystemExit(f"{ruta}: hace falta un entero no negativo por línea, en UTF-8"
                         " (hay un negativo)")
    return conteos


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m adaptacion_svc.simulacion_pausa",
                                description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--conteos", help="un archivo con un conteo por línea, en vez de las bases")
    args = p.parse_args(argv)
    if args.conteos is not None:  # `--conteos ""` es un archivo que no existe, no las bases
        conteos = leer_conteos(args.conteos)
    else:
        conteos = conteos_de_las_bases()
    if not conteos:
        raise SystemExit("ningún día completo todavía")
    print("\n".join(informe(conteos)))


if __name__ == "__main__":
    main()
