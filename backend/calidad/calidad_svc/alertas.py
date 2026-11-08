"""Publica `calidad.alerta.v1` cuando un participante baja del umbral.

La alerta no va al participante: va **al equipo**, que es quien lo va a llamar
para que revise la optimización de batería de su marca. El relay la recoge de
`relay.salida.q` y la deja en el log y en Grafana (PLAN §8.3).

Se revisa **el día cerrado de ayer**, no el de hoy. El de hoy siempre está
incompleto y daría una alerta por participante cada mañana.

Una alerta por participante, día y código: `alertas_enviadas` lo garantiza. Sin
eso, un participante que abandonó el estudio generaría una alerta diaria hasta
el 22/11 y el equipo dejaría de mirarlas, que es la forma más común de que un
sistema de alertas deje de servir.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, date, datetime, time, timedelta

from contextapp_comun import Publicador
from contextapp_comun import sobre as sb
from psycopg import AsyncCursor

from . import cobertura

CODIGO_SIN_DATOS = "sin_datos"
CODIGO_COBERTURA_BAJA = "cobertura_baja"


def _sobre_alerta(
    participante: str,
    codigo: str,
    con_datos: int,
    esperadas: int,
    dia: date,
) -> dict:
    """Arma el sobre. Se valida antes de publicarlo, como cualquier otro."""
    inicio = datetime.combine(dia, time.min, tzinfo=UTC)
    ahora = datetime.now(UTC)
    evento_id = str(uuid.uuid4())
    return {
        "specversion": "1.0",
        "id": evento_id,
        "source": "/contextapp/calidad",
        "type": "pe.uni.contextapp.calidad.alerta.v1",
        "time": ahora.isoformat().replace("+00:00", "Z"),
        "subject": participante,
        "datacontenttype": "application/json",
        "dataschema": "contracts/eventos/calidad.alerta.v1.json",
        "correlationid": evento_id,
        "origen": "real",
        "recibidoen": ahora.isoformat().replace("+00:00", "Z"),
        "data": {
            "codigo": codigo,
            "cobertura": round(con_datos / esperadas, 4) if esperadas else 0.0,
            "ventanasEsperadas": esperadas,
            "ventanasConDatos": con_datos,
            "desde": inicio.isoformat().replace("+00:00", "Z"),
            "hasta": (inicio + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        },
    }


async def revisar(
    cur: AsyncCursor,
    publicador: Publicador,
    log: logging.Logger,
    *,
    dia: date | None = None,
) -> int:
    """Revisa anteayer (ver `dia_a_revisar`) y alerta por cada quien esté bajo.

    Devuelve cuántas alertas publicó. Es idempotente: correrla dos veces el
    mismo día no manda nada la segunda vez.
    """
    dia = dia or cobertura.dia_a_revisar()

    # Quiénes tenían datos hasta ayer. A quien nunca mandó nada no se le puede
    # avisar de nada: no está en la tabla, y si nunca instaló la app tampoco
    # hay a quién llamar. Eso lo ve el equipo en la hoja de reclutamiento.
    await cur.execute(
        "select distinct participante::text from calidad.cobertura_diaria"
        " where dia <= %s",
        (dia,),
    )
    participantes = [f[0] for f in await cur.fetchall()]

    enviadas = 0
    for p in participantes:
        con_datos, esperadas, prop = await cobertura.cobertura_de(cur, p, dia)

        if con_datos == 0:
            codigo = CODIGO_SIN_DATOS
        elif prop < cobertura.UMBRAL_ALERTA:
            codigo = CODIGO_COBERTURA_BAJA
        else:
            continue

        await cur.execute(
            "insert into calidad.alertas_enviadas (participante, dia, codigo)"
            " values (%s, %s, %s) on conflict do nothing",
            (p, dia, codigo),
        )
        if cur.rowcount == 0:
            continue  # ya se avisó por esto

        crudo = _sobre_alerta(p, codigo, con_datos, esperadas, dia)
        # Se valida contra contracts/ antes de publicar: un evento que nace en
        # la PC no pasa por fn_publicar_evento, así que este es el único
        # control que tiene.
        await publicador.publicar(sb.leer(json.dumps(crudo)))
        enviadas += 1
        log.warning(
            "alerta %s para %s: %d de %d ventanas (%.0f%%) el %s",
            codigo,
            p[:8],
            con_datos,
            esperadas,
            prop * 100,
            dia,
        )

    if enviadas == 0:
        log.info("cobertura del %s revisada: nadie bajo el umbral", dia)
    return enviadas
