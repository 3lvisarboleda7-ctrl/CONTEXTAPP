"""La ida del relay por lotes, sin Supabase ni RabbitMQ.

Lo que se cuida aquí: que se publique en orden de `seq`, que solo se marque lo
que RabbitMQ confirmó, que las confirmaciones vayan en vuelo a la vez (sin eso
se vuelve a los ~150 eventos por minuto del 20/11) y que un lote entero de
sobres inválidos no deje el barrido dando vueltas para siempre. Que el orden se
mantenga también en un RabbitMQ real lo prueba
`tests_integracion/test_flujo.py::test_el_relay_publica_un_lote_en_orden`.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

import pytest
from contextapp_comun import observabilidad as obs
from relay_svc import ida, outbox

LOG = logging.getLogger("prueba.relay")
P = "7f3a1c20-0000-4000-8000-0000000000bb"


def _sobre(evento_id: str) -> dict:
    return {
        "specversion": "1.0",
        "id": evento_id,
        "source": "/contextapp/mobile",
        "type": "pe.uni.contextapp.sesion.iniciada.v1",
        "time": "2026-10-20T08:15:00-05:00",
        "subject": P,
        "datacontenttype": "application/json",
        "dataschema": "contracts/eventos/sesion.iniciada.v1.json",
        "correlationid": evento_id,
        "origen": "real",
        "recibidoen": "2026-10-20T13:15:00Z",
        "data": {"sesionId": "7f3a1c20-0000-4000-8000-0000000000aa"},
    }


def _fila(seq: int, *, valida: bool = True) -> dict[str, Any]:
    eid = str(uuid.uuid4())
    s = _sobre(eid)
    if not valida:
        del s["correlationid"]
    return {"id": eid, "seq": seq, "tipo": s["type"], "sobre": s}


class Outbox:
    """El outbox en memoria, con la misma consulta que outbox.pendientes."""

    def __init__(self, filas: list[dict[str, Any]]) -> None:
        self.filas = filas
        self.marcadas: set[str] = set()
        self.consultas: list[int] = []
        self.marcas: list[list[str]] = []

    async def pendientes(self, con, limite=outbox.TAMANO_LOTE, despues_de=0):  # noqa: ARG002
        self.consultas.append(despues_de)
        if len(self.consultas) > 50:
            raise AssertionError("el barrido no termina: pide lotes sin avanzar")
        return sorted(
            (f for f in self.filas if f["id"] not in self.marcadas and f["seq"] > despues_de),
            key=lambda f: f["seq"],
        )[:limite]

    async def marcar_publicados(self, con, ids):  # noqa: ARG002
        ids = list(ids)
        self.marcas.append(ids)
        nuevas = set(ids) - self.marcadas
        self.marcadas |= nuevas
        return len(nuevas)


class Publicador:
    """Registra el orden en que se pidió cada publicación y cuántas van en vuelo."""

    def __init__(self, *, falla: set[str] | None = None, demora: float = 0.0) -> None:
        self.pedidos: list[str] = []
        self.falla = falla or set()
        self.demora = demora
        self.en_vuelo = 0
        self.max_en_vuelo = 0

    async def publicar(self, s) -> None:
        self.pedidos.append(s.id)
        self.en_vuelo += 1
        self.max_en_vuelo = max(self.max_en_vuelo, self.en_vuelo)
        try:
            await asyncio.sleep(self.demora)
            if s.id in self.falla:
                raise RuntimeError(f"nack de {s.id}")
        finally:
            self.en_vuelo -= 1


@pytest.fixture
def ob(monkeypatch):
    def armar(filas):
        o = Outbox(filas)
        monkeypatch.setattr(outbox, "pendientes", o.pendientes)
        monkeypatch.setattr(outbox, "marcar_publicados", o.marcar_publicados)
        return o

    return armar


async def test_publica_en_orden_de_seq_y_marca_todo_en_un_viaje(ob):
    filas = [_fila(s) for s in (7, 3, 12, 5)]
    o = ob(filas)
    pub = Publicador()

    assert await ida.publicar_pendientes(None, pub, LOG) == 4

    en_orden = [f["id"] for f in sorted(filas, key=lambda f: f["seq"])]
    assert pub.pedidos == en_orden
    assert o.marcas == [en_orden], "un solo update por lote, con todo lo confirmado"


async def test_las_confirmaciones_van_en_vuelo_a_la_vez(ob):
    """De a una, 200 confirmaciones de 350 ms son más de un minuto (20/11)."""
    ob([_fila(s) for s in range(1, 201)])
    pub = Publicador(demora=0.05)

    n = await asyncio.wait_for(ida.publicar_pendientes(None, pub, LOG), timeout=2)

    assert n == 200
    assert pub.max_en_vuelo == 200


async def test_un_lote_lleno_pide_el_siguiente_desde_su_ultimo_seq(ob):
    filas = [_fila(s) for s in range(1, outbox.TAMANO_LOTE + 6)]
    o = ob(filas)
    pub = Publicador()

    assert await ida.publicar_pendientes(None, pub, LOG) == outbox.TAMANO_LOTE + 5

    assert o.consultas == [0, outbox.TAMANO_LOTE]
    assert pub.pedidos == [f["id"] for f in filas]


async def test_un_sobre_invalido_no_se_publica_ni_se_marca(ob):
    buena1, mala, buena2 = _fila(1), _fila(2, valida=False), _fila(3)
    o = ob([buena1, mala, buena2])
    pub = Publicador()

    assert await ida.publicar_pendientes(None, pub, LOG) == 2

    assert pub.pedidos == [buena1["id"], buena2["id"]]
    assert mala["id"] not in o.marcadas


async def test_un_lote_entero_de_invalidos_no_deja_el_barrido_dando_vueltas(ob):
    """Las inválidas quedan pendientes a propósito: el barrido tiene que pasar
    de largo y seguir con lo que viene detrás."""
    malas = [_fila(s, valida=False) for s in range(1, outbox.TAMANO_LOTE + 1)]
    buena = _fila(outbox.TAMANO_LOTE + 1)
    o = ob([*malas, buena])
    pub = Publicador()

    assert await ida.publicar_pendientes(None, pub, LOG) == 1

    assert pub.pedidos == [buena["id"]]
    assert o.marcadas == {buena["id"]}


async def test_si_una_falla_se_marca_lo_confirmado_y_se_propaga_el_error(ob):
    filas = [_fila(s) for s in range(1, 6)]
    o = ob(filas)
    pub = Publicador(falla={filas[2]["id"]})
    antes = obs.RELAY_PUBLICADOS._value.get()

    with pytest.raises(RuntimeError, match="nack"):
        await ida.publicar_pendientes(None, pub, LOG)

    confirmadas = [f["id"] for i, f in enumerate(filas) if i != 2]
    assert o.marcas == [confirmadas]
    assert filas[2]["id"] not in o.marcadas, "lo que no se confirmó queda pendiente"
    assert obs.RELAY_PUBLICADOS._value.get() - antes == 4


class PublicadorQueSeCancela(Publicador):
    """aiormq lanza CancelledError si el canal se cierra con la publicación en vuelo."""

    def __init__(self, cancelada: str) -> None:
        super().__init__()
        self.cancelada = cancelada

    async def publicar(self, s) -> None:
        self.pedidos.append(s.id)
        await asyncio.sleep(0)
        if s.id == self.cancelada:
            raise asyncio.CancelledError()


async def test_una_publicacion_cancelada_no_se_marca(ob):
    """Si se tratara como confirmada, la fila quedaría marcada sin estar en el
    bus, y el barrido nunca la volvería a mandar: un evento perdido."""
    filas = [_fila(s) for s in range(1, 4)]
    o = ob(filas)
    pub = PublicadorQueSeCancela(filas[1]["id"])

    # Sale como un error común y no como CancelledError: nadie canceló la ida,
    # y así correr() la registra como caída y no como un apagado pedido.
    with pytest.raises(RuntimeError, match="canceló") as e:
        await ida.publicar_pendientes(None, pub, LOG)
    assert isinstance(e.value.__cause__, asyncio.CancelledError)

    assert filas[1]["id"] not in o.marcadas
    assert o.marcas == [[filas[0]["id"], filas[2]["id"]]]


class PublicadorConErrores(Publicador):
    def __init__(self, errores: dict[str, tuple[float, Exception]]) -> None:
        super().__init__()
        self.errores = errores

    async def publicar(self, s) -> None:
        self.pedidos.append(s.id)
        if s.id in self.errores:
            demora, e = self.errores[s.id]
            await asyncio.sleep(demora)
            raise e


async def test_con_dos_fallos_se_propaga_el_del_primer_seq(ob):
    """El primero por `seq`, no el primero en llegar: es el que explica el log."""
    filas = [_fila(s) for s in range(1, 4)]
    ob(filas)
    pub = PublicadorConErrores(
        {
            filas[0]["id"]: (0.05, ValueError("uno")),
            filas[2]["id"]: (0.0, ValueError("tres")),
        }
    )

    with pytest.raises(ValueError, match="uno"):
        await ida.publicar_pendientes(None, pub, LOG)


async def test_sin_pendientes_no_publica_ni_marca(ob):
    o = ob([])
    pub = Publicador()

    assert await ida.publicar_pendientes(None, pub, LOG) == 0

    assert pub.pedidos == []
    assert o.marcas == []


async def test_cuenta_los_publicados_en_la_metrica(ob):
    ob([_fila(s) for s in range(1, 4)])
    antes = obs.RELAY_PUBLICADOS._value.get()

    await ida.publicar_pendientes(None, Publicador(), LOG)

    assert obs.RELAY_PUBLICADOS._value.get() - antes == 3
