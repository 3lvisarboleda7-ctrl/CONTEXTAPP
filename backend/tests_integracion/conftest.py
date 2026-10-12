"""Entorno de las pruebas de integración.

Necesitan RabbitMQ y dos bases de verdad. Se saltean si no están, para que
`uv run pytest` siga funcionando sin Docker; `levantar.sh` las levanta.

La base que hace de Supabase es la MISMA imagen que usan los proyectos
(`supabase/postgres`) con las migraciones aplicadas: así una prueba que pasa
aquí dice algo sobre lo que va a pasar en la nube. Un `postgres:17` normal no
tendría `auth.uid()` ni los roles, y las escrituras con `service_role` pasarían
por motivos equivocados.
"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import UTC, datetime, timedelta, timezone

import psycopg
import pytest
from contextapp_comun import bucle

# psycopg async no funciona con el ProactorEventLoop, que es el que asyncio usa
# por defecto en Windows. pytest-asyncio crea el bucle con la politica vigente,
# asi que hay que fijarla antes de que lo cree (ver comun/bucle.py).
bucle.preparar_politica()


@pytest.fixture(scope="session")
def event_loop_policy():
    bucle.preparar_politica()
    return asyncio.get_event_loop_policy()

LIMA = timezone(timedelta(hours=-5))

FALTA = [
    v
    for v in ("AMQP_URL", "SUPABASE_DB_URL", "SERVICIOS_DB_URL")
    if not os.getenv(v)
]

# Lo consume test_flujo.py: un `pytestmark` definido en un conftest NO se
# aplica a los modulos de prueba, solo dentro del propio modulo.
SIN_ENTORNO = pytest.mark.skipif(
    bool(FALTA),
    reason=(
        f"faltan {', '.join(FALTA) or 'variables de entorno'}: "
        "correr bash backend/tests_integracion/levantar.sh"
    ),
)


@pytest.fixture
def participante() -> str:
    """Un uid nuevo por prueba, para que no se pisen entre sí."""
    return str(uuid.uuid4())


@pytest.fixture
async def datos():
    """Conexión a la base que hace de Supabase."""
    con = await psycopg.AsyncConnection.connect(
        os.environ["SUPABASE_DB_URL"], autocommit=True
    )
    yield con
    await con.close()


@pytest.fixture
async def servicios():
    """Conexión a la base local de los servicios."""
    con = await psycopg.AsyncConnection.connect(
        os.environ["SERVICIOS_DB_URL"], autocommit=True
    )
    yield con
    await con.close()


@pytest.fixture
async def alta(datos, participante):
    """Da de alta al participante y le otorga todos los consentimientos.

    Se hace con SQL directo y no con las funciones, porque estas pruebas miran
    el backend y no la autorización: eso ya lo cubren las suites de
    `supabase/tests/`.
    """
    async with datos.cursor() as cur:
        await cur.execute(
            "insert into auth.users (id, aud, role) values (%s, 'authenticated', 'authenticated')",
            (participante,),
        )
        for tipo in ("uso_apps", "ubicacion", "movimiento", "perfil", "simulacros"):
            await cur.execute(
                "insert into public.consentimientos (participante_id, tipo, version_texto)"
                " values (%s, %s, '2026-10')",
                (participante, tipo),
            )
    return participante


def sobre(
    tipo: str,
    data: dict,
    participante: str,
    *,
    origen: str = "real",
    momento: datetime | None = None,
    sesion: str | None = None,
    evento_id: str | None = None,
) -> dict:
    """Un sobre completo, como el que deja `fn_publicar_evento`."""
    momento = momento or datetime(2026, 10, 20, 8, 15, 0, tzinfo=LIMA)
    eid = evento_id or str(uuid.uuid4())
    return {
        "specversion": "1.0",
        "id": eid,
        "source": "/contextapp/mobile",
        "type": f"pe.uni.contextapp.{tipo}",
        "time": momento.isoformat(),
        "subject": participante,
        "datacontenttype": "application/json",
        "dataschema": f"contracts/eventos/{tipo}.json",
        "correlationid": sesion or eid,
        "origen": origen,
        "recibidoen": momento.astimezone(UTC)
        .isoformat()
        .replace("+00:00", "Z"),
        "data": data,
    }


def como_json(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False)
