"""`A_SUPABASE` tiene que coincidir con lo que `a_supabase` escribe de verdad.

La ingesta solo abre la transacción en Supabase para esos tipos (20/11: vacía
costaba ~200 ms por evento). Si alguien agrega un caso a `a_supabase` y no lo
suma a la lista, ese evento dejaría de escribirse en Supabase sin ningún error:
esta prueba lo impide recorriendo todos los tipos conocidos.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest
from ingesta_svc.normalizador import A_SUPABASE, CONOCIDOS, a_supabase

LOG = logging.getLogger("prueba.ingesta")


class Cursor:
    """Registra cada sentencia; no hay base detrás."""

    def __init__(self) -> None:
        self.sentencias: list[str] = []
        self.rowcount = 0

    async def execute(self, sql, params=None) -> None:  # noqa: ARG002
        self.sentencias.append(sql)

    async def fetchone(self):
        return None


def _sobre(tipo: str) -> SimpleNamespace:
    return SimpleNamespace(
        routing_key=tipo,
        id="7f3a1c20-0000-4000-8000-0000000000cc",
        participante="7f3a1c20-0000-4000-8000-0000000000bb",
        ocurrido_en="2026-10-20T08:15:00-05:00",
        origen="real",
        campo=lambda nombre: 1.0 if nombre in ("latitud", "longitud", "precisionM") else "x",
    )


def test_a_supabase_es_un_subconjunto_de_los_conocidos():
    assert A_SUPABASE <= CONOCIDOS


@pytest.mark.parametrize("tipo", sorted(CONOCIDOS))
async def test_a_supabase_escribe_solo_los_tipos_de_la_lista(tipo):
    cur = Cursor()

    await a_supabase(cur, _sobre(tipo), LOG)

    if tipo in A_SUPABASE:
        assert cur.sentencias, f"{tipo} está en A_SUPABASE pero a_supabase no escribe nada"
    else:
        assert not cur.sentencias, (
            f"a_supabase escribe para {tipo}, pero no está en A_SUPABASE: la ingesta"
            " no le abriría la transacción y esa escritura se perdería"
        )
