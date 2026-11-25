"""Los resultados de la prueba de campo del launcher, para el informe (PLAN §15).

Con lo que el launcher dejó en el outbox de dev (decisión J): el FRR real por
persona con su intervalo, la latencia, los modos, los «fui yo» y lo detectado en
simulacros. Solo lee, y solo entrega conteos y métricas por código: ni
coordenadas, ni identificadores, ni qué app se abrió.

    cd backend
    uv run --env-file <entorno de dev> python -m adaptacion_svc.resultados \\
        --desde 2026-11-29 --hasta 2026-12-05 --codigo P05=P02 --json salida.json

**Qué mide el FRR.** La fracción de aperturas críticas del dueño que pidieron PIN
u ocultaron (nivel medio o alto), en cualquier modo: en sombra y en pausa el
nivel es el que habría tocado, así que se mide igual aunque el launcher no
actúe. Lo marcado «no fui yo» y los simulacros son de otra persona y no cuentan.
Una falla del modelo no llega como evaluación: el launcher pide el PIN sin
enviar nada, y aquí no se ve.

**El intervalo** es el de Wilson al 95 %. Supone aperturas independientes, y las de
una misma sesión no lo son: es un mínimo de la incertidumbre. El total junta
personas muy distintas (una aporta casi todas las aperturas), así que se informa
por persona y el total solo acompaña.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import psycopg
from contextapp_comun import bucle
from contextapp_comun import observabilidad as obs
from contextapp_comun import sobre as sb

from . import juicio
from .cambio_habitos import tasa_pin
from .recalibracion import percentil
from .umbrales import ACTIVO, ALTO, MEDIO, PAUSADO, SOMBRA

Z95 = 1.959963984540054
# El contrato no le pone máximo. Más de una hora no es una espera: es un reloj roto,
# y un entero de cientos de cifras ni siquiera cabe en un decimal.
LATENCIA_MAXIMA_MS = 3_600_000
# El código de una cuenta, como lo exige la 0001.
CODIGO = re.compile(r"P[0-9]{2,4}")


@dataclass(frozen=True, slots=True)
class Proporcion:
    """`k` de `n`, con su intervalo de Wilson al 95 %. Sin datos, todo nulo."""

    k: int
    n: int
    valor: float | None
    inferior: float | None
    superior: float | None


@dataclass(frozen=True, slots=True)
class Resultado:
    dias: int
    frr: Proporcion
    frr_oculta: Proporcion  # la parte de nivel alto
    por_modo: dict[str, Proporcion]
    tasa_por_dia: dict[str, float | None]  # nula con menos de 5 evaluaciones
    primer_dia_activo: str | None  # dentro de las fechas pedidas
    sin_puntaje: int  # el modelo no dio un número (M4)
    latencia_n: int
    latencia_mediana_ms: float | None
    latencia_p95_ms: float | None
    latencia_max_ms: int | None
    latencias_imposibles: int  # más de LATENCIA_MAXIMA_MS: no entran en las de arriba
    pin_pedidos: int  # en activo: el launcher actuó
    fui_yo: int
    no_fui_yo: int
    sin_responder: int
    # Nivel medio o alto con otra persona: fuera de activo, lo que habría tocado.
    simulacro_detectado: Proporcion
    versiones: list[str]


def wilson(k: int, n: int) -> Proporcion:
    if not 0 <= k <= n:
        raise ValueError(f"{k} de {n} no es una proporción")
    if n == 0:
        return Proporcion(0, 0, None, None, None)
    p = k / n
    d = 1 + Z95**2 / n
    centro = (p + Z95**2 / (2 * n)) / d
    medio = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n**2)) / d
    return Proporcion(k, n, p, max(0.0, centro - medio), min(1.0, centro + medio))


def _con_pin(s: sb.Sobre) -> bool:
    return s.campo("nivel") in (MEDIO, ALTO)


def resumir(pares: Sequence[tuple[sb.Sobre, date, bool | None]]) -> Resultado:
    """De una persona (o de todas): cada evaluación, su día de Lima y su «fui yo»."""
    dueno = [(s, d, f) for s, d, f in pares if not s.es_simulacro and f is not False]
    otros = [s for s, _, _ in pares if s.es_simulacro]
    propias = [s for s, _, _ in dueno]
    por_dia: dict[date, list[str]] = defaultdict(list)
    for s, d, _ in dueno:
        por_dia[d].append(s.campo("nivel"))
    # La latencia es del celular, no de quién lo usa: cuentan todas.
    todas = [x for s, _, _ in pares if (x := s.campo("latenciaMs")) is not None]
    latencias = [x for x in todas if x <= LATENCIA_MAXIMA_MS]
    pedidos = [
        (s, f) for s, _, f in pares
        if not s.es_simulacro and s.campo("modo") == ACTIVO and _con_pin(s)
    ]
    respuestas = Counter(f for _, f in pedidos)
    activos = [d for s, d, _ in pares if s.campo("modo") == ACTIVO]
    return Resultado(
        dias=len(por_dia),
        frr=wilson(sum(map(_con_pin, propias)), len(propias)),
        frr_oculta=wilson(sum(s.campo("nivel") == ALTO for s in propias), len(propias)),
        por_modo={
            modo: wilson(sum(map(_con_pin, de_modo)), len(de_modo))
            for modo in (SOMBRA, ACTIVO, PAUSADO)
            for de_modo in [[s for s in propias if s.campo("modo") == modo]]
        },
        tasa_por_dia={d.isoformat(): tasa_pin(por_dia[d]) for d in sorted(por_dia)},
        primer_dia_activo=min(activos).isoformat() if activos else None,
        sin_puntaje=sum(s.campo("puntaje") is None for s, _, _ in pares),
        latencia_n=len(latencias),
        latencia_mediana_ms=percentil(latencias, 50) if latencias else None,
        latencia_p95_ms=percentil(latencias, 95) if latencias else None,
        latencia_max_ms=max(latencias) if latencias else None,
        latencias_imposibles=len(todas) - len(latencias),
        pin_pedidos=len(pedidos),
        fui_yo=respuestas[True],
        no_fui_yo=respuestas[False],
        sin_responder=respuestas[None],
        simulacro_detectado=wilson(sum(map(_con_pin, otros)), len(otros)),
        versiones=sorted({s.campo("modeloVersion") for s, _, _ in pares}),
    )


def calcular(
    sobres: Iterable[sb.Sobre],
    codigos: dict[str, str],
    desde: date,
    hasta: date,
    nombres: dict[str, str] | None = None,
) -> dict[str, Resultado]:
    """Por código, y «todos» si hay más de una persona. `desde` y `hasta`, días de
    Lima, los dos incluidos. `nombres` cambia el código de dev por el del estudio."""
    pares: dict[str, list[tuple[sb.Sobre, date, bool | None]]] = defaultdict(list)
    for s, dia, fui_yo in juicio.emparejar(sobres):
        if desde <= dia <= hasta:
            codigo = codigos[s.participante]
            pares[(nombres or {}).get(codigo, codigo)].append((s, dia, fui_yo))
    resultados = {c: resumir(pares[c]) for c in sorted(pares)}
    if len(pares) > 1:
        resultados["todos"] = resumir([p for lista in pares.values() for p in lista])
    return resultados


def _pct(p: Proporcion) -> str:
    if p.valor is None:
        return "—"
    return f"{p.valor:.1%} ({p.k} de {p.n}; IC 95 % {p.inferior:.1%} a {p.superior:.1%})"


def texto(resultados: dict[str, Resultado]) -> str:
    if not resultados:
        return "sin evaluaciones en esas fechas"
    partes = []
    for codigo, r in resultados.items():
        modos = ", ".join(f"{m} {p.n}" for m, p in r.por_modo.items())
        latencia = (
            f"mediana {r.latencia_mediana_ms:.0f} ms, P95 {r.latencia_p95_ms:.0f} ms,"
            f" máxima {r.latencia_max_ms} ms ({r.latencia_n})"
            if r.latencia_n else "—"
        )
        if r.latencias_imposibles:
            latencia += f", {r.latencias_imposibles} imposibles descartadas"
        tasas = ", ".join(
            f"{d[5:]} {'—' if t is None else f'{t:.0%}'}" for d, t in r.tasa_por_dia.items()
        )
        partes.append(
            f"== {codigo}\n"
            f"   FRR (PIN u ocultar al dueño): {_pct(r.frr)}\n"
            f"   de eso, ocultar:              {_pct(r.frr_oculta)}\n"
            f"   evaluaciones del dueño:       {r.frr.n} en {r.dias} días ({modos})\n"
            f"   tasa por día:                 {tasas or '—'}\n"
            f"   primer día activo:            {r.primer_dia_activo or 'ninguno en estas fechas'}\n"
            f"   PIN pedidos en activo:        {r.pin_pedidos}"
            f" (fui yo {r.fui_yo}, no fui yo {r.no_fui_yo}, sin responder {r.sin_responder})\n"
            f"   latencia:                     {latencia}\n"
            f"   sin puntaje (M4):             {r.sin_puntaje}\n"
            f"   simulacros detectados:        {_pct(r.simulacro_detectado)}\n"
            f"   modelos:                      {', '.join(r.versiones)}"
        )
    return "\n".join(partes)


def _equivalencia(par: str) -> tuple[str, str]:
    dev, _, estudio = par.partition("=")
    if not CODIGO.fullmatch(dev) or not CODIGO.fullmatch(estudio):
        raise argparse.ArgumentTypeError(f"{par}: se espera DEV=ESTUDIO, como P05=P02")
    return dev, estudio


async def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m adaptacion_svc.resultados", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--desde", type=date.fromisoformat, required=True,
                   help="primer día de Lima (AAAA-MM-DD)")
    p.add_argument("--hasta", type=date.fromisoformat, required=True,
                   help="último día de Lima, incluido")
    p.add_argument("--codigo", type=_equivalencia, action="append", default=[],
                   metavar="DEV=ESTUDIO",
                   help="el código del estudio de una cuenta de dev; se puede repetir")
    p.add_argument("--json", type=Path, default=None, help="guardar también las métricas aquí")
    args = p.parse_args(argv)
    if args.desde > args.hasta:
        p.error("--desde va después de --hasta")
    for lado in zip(*args.codigo, strict=True):
        if len(set(lado)) != len(lado):
            # Dos cuentas con el mismo código se sumarían como una sola persona, y
            # una cuenta con dos códigos saldría con cualquiera de ellos.
            p.error("cada cuenta de dev lleva un solo --codigo, y cada código una sola cuenta")
    log: logging.Logger = obs.configurar_log("resultados")
    url = juicio._url("SUPABASE_DB_URL")
    async with await psycopg.AsyncConnection.connect(url, autocommit=True) as datos:
        sobres, codigos = await juicio.leer_outbox(datos, log)
    nombres = dict(args.codigo)
    if faltan := set(nombres) - set(codigos.values()):
        log.warning("sin evaluaciones de %s", ", ".join(sorted(faltan)))
    if repetidos := set(nombres.values()) & (set(codigos.values()) - set(nombres)):
        p.error(f"{', '.join(sorted(repetidos))} ya es el código de otra cuenta de dev")
    resultados = calcular(sobres, codigos, args.desde, args.hasta, nombres)
    print(texto(resultados))
    if args.json:
        args.json.write_text(
            json.dumps({c: asdict(r) for c, r in resultados.items()}, ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    bucle.ejecutar(main())
