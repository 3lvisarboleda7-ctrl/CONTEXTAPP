"""`_procesar` sin bases: qué transacción abre, en qué orden y qué mide.

Las conexiones son falsas y anotan cada `begin`/`commit`. Así se ve, sin
Supabase ni la PC, que la transacción en Supabase solo se abre para los tipos
de `A_SUPABASE` (20/11: vacía costaba ~200 ms por evento), que va antes que la
de la PC (donde queda la marca de procesado) y que `PASO` mide cada base con su
etiqueta. Con las bases reales lo prueba
`test_flujo.py::test_lo_que_no_escribe_en_supabase_no_abre_transaccion_alla`.
"""

from __future__ import annotations

import contextlib
import logging
from types import SimpleNamespace

import pytest
from ingesta_svc import consumidor
from ingesta_svc.normalizador import A_SUPABASE, CONOCIDOS
from prometheus_client import REGISTRY

LOG = logging.getLogger("prueba.ingesta")


class Conexion:
    def __init__(self, nombre: str, diario: list[str]) -> None:
        self.nombre = nombre
        self.diario = diario

    @contextlib.asynccontextmanager
    async def transaction(self):
        self.diario.append(f"{self.nombre}:begin")
        yield
        self.diario.append(f"{self.nombre}:commit")

    @contextlib.asynccontextmanager
    async def cursor(self):
        yield SimpleNamespace(conexion=self.nombre)


class Diario(list):
    """Lo que pasó, en orden, y los ids que `ya_procesado` da por vistos."""

    def __init__(self) -> None:
        super().__init__()
        self.repetidos: set[str] = set()


@pytest.fixture
def diario(monkeypatch):
    d = Diario()
    repetidos = d.repetidos

    async def ya_procesado(cur, esquema, evento_id):  # noqa: ARG001
        return evento_id in repetidos

    async def marcar(cur, esquema, evento_id, participante, tipo):  # noqa: ARG001
        d.append(f"{cur.conexion}:marca")

    async def olvidar(cur, esquema, participante):  # noqa: ARG001
        return 0

    async def a_supabase(cur, s, log):  # noqa: ARG001
        d.append(f"{cur.conexion}:a_supabase")

    async def a_la_pc(cur, s, log):  # noqa: ARG001
        d.append(f"{cur.conexion}:a_la_pc")

    monkeypatch.setattr(consumidor.idempotencia, "ya_procesado", ya_procesado)
    monkeypatch.setattr(consumidor.idempotencia, "marcar", marcar)
    monkeypatch.setattr(consumidor.idempotencia, "olvidar_participante", olvidar)
    monkeypatch.setattr(consumidor, "a_supabase", a_supabase)
    monkeypatch.setattr(consumidor, "a_la_pc", a_la_pc)
    return d


def _sobre(tipo: str, evento_id: str = "e1") -> SimpleNamespace:
    return SimpleNamespace(
        routing_key=tipo,
        tipo=f"pe.uni.contextapp.{tipo}.v1",
        id=evento_id,
        participante="7f3a1c20-0000-4000-8000-0000000000bb",
    )


def _medidos(paso: str) -> float:
    return REGISTRY.get_sample_value(
        "contextapp_ingesta_paso_segundos_count", {"paso": paso}
    ) or 0.0


async def _procesar(diario, tipo: str, evento_id: str = "e1") -> dict[str, float]:
    antes = {p: _medidos(p) for p in ("supabase", "pc")}
    await consumidor._procesar(
        Conexion("pc", diario), Conexion("supabase", diario), _sobre(tipo, evento_id), LOG
    )
    return {p: _medidos(p) - antes[p] for p in ("supabase", "pc")}


@pytest.mark.parametrize("tipo", sorted(CONOCIDOS - A_SUPABASE))
async def test_sin_escritura_en_supabase_no_se_abre_transaccion_alla(diario, tipo):
    medidos = await _procesar(diario, tipo)

    assert not [x for x in diario if x.startswith("supabase:")], diario
    assert diario == ["pc:begin", "pc:a_la_pc", "pc:marca", "pc:commit"]
    assert medidos == {"supabase": 0, "pc": 1}


@pytest.mark.parametrize("tipo", sorted(A_SUPABASE))
async def test_con_escritura_en_supabase_va_antes_que_la_marca_en_la_pc(diario, tipo):
    """Supabase primero: si el proceso muere entre las dos, el evento no quedó
    marcado y se reintenta. Al revés quedaría marcado sin su parte en Supabase."""
    medidos = await _procesar(diario, tipo)

    assert diario == [
        "supabase:begin",
        "supabase:a_supabase",
        "supabase:commit",
        "pc:begin",
        "pc:a_la_pc",
        "pc:marca",
        "pc:commit",
    ]
    assert medidos == {"supabase": 1, "pc": 1}


async def test_un_repetido_no_abre_ninguna_transaccion_ni_se_mide(diario):
    diario.repetidos.add("e9")

    medidos = await _procesar(diario, "ubicacion.muestreada", "e9")

    assert diario == []
    assert medidos == {"supabase": 0, "pc": 0}
