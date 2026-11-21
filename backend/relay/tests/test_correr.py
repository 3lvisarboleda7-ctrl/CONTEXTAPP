"""`correr()` del relay: si la ida o la vuelta mueren, se detiene todo y el log dice cuál.

Sin RabbitMQ ni Supabase: las dos tareas se reemplazan por corutinas falsas.
"""

from __future__ import annotations

import asyncio
import re

import pytest
import relay_svc.__main__ as principal


async def _hasta_parar(parar: asyncio.Event, log) -> None:  # noqa: ARG001
    await parar.wait()


@pytest.fixture
def vuelta_quieta(monkeypatch):
    monkeypatch.setattr(principal, "_vuelta", _hasta_parar)


async def test_si_la_ida_termina_cancelada_se_registra_como_caida(
    monkeypatch, vuelta_quieta, capsys
):
    """Que la ida termine cancelada sin que nadie lo pidiera es una caída. Si
    `correr` relanzara el CancelledError, el proceso moriría sin decir cuál
    tarea y el log lo haría pasar por un apagado normal."""

    async def ida_cancelada(parar, log):  # noqa: ARG001
        raise asyncio.CancelledError()

    monkeypatch.setattr(principal, "_ida", ida_cancelada)
    parar = asyncio.Event()

    with pytest.raises(RuntimeError, match="ida terminó cancelada"):
        await asyncio.wait_for(principal.correr(parar), timeout=5)

    # En nivel ERROR: con LOG_NIVEL=WARNING, un INFO desaparecería del log.
    assert re.search(r"ERROR\s+\[relay\] ida murió", capsys.readouterr().out)
    assert parar.is_set(), "la vuelta tiene que detenerse también"


async def test_si_la_ida_muere_por_un_error_se_registra_y_se_relanza(
    monkeypatch, vuelta_quieta, capsys
):
    async def ida_rota(parar, log):  # noqa: ARG001
        raise ValueError("se cortó el LISTEN")

    monkeypatch.setattr(principal, "_ida", ida_rota)
    parar = asyncio.Event()

    with pytest.raises(ValueError, match="LISTEN"):
        await asyncio.wait_for(principal.correr(parar), timeout=5)

    assert "ida murió: ValueError" in capsys.readouterr().out
    assert parar.is_set()


async def test_un_apagado_pedido_termina_sin_error(monkeypatch, vuelta_quieta, capsys):
    """Con `parar` puesto, la ida sale sola y no hay nada que registrar."""
    monkeypatch.setattr(principal, "_ida", _hasta_parar)
    parar = asyncio.Event()

    tarea = asyncio.create_task(principal.correr(parar))
    await asyncio.sleep(0.05)
    parar.set()
    await asyncio.wait_for(tarea, timeout=5)

    assert "murió" not in capsys.readouterr().out
