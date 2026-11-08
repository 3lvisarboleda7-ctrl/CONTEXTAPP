"""Vuelta: `relay.salida.q` → tablas de Supabase que la app lee.

Dos eventos nacen en la PC y tienen que llegar al celular, y el celular solo
habla con Supabase. El relay es quien los deja ahí:

    modelo.publicado  -> public.modelos        (el launcher baja su ONNX)
    calidad.alerta    -> public.eventos_riesgo no; se registra para el equipo

`calidad.alerta` no tiene tabla propia en el esquema: su destino es el equipo,
no el participante (PLAN §8.3 dice «consumidores: equipo»). Se deja en el log y
en las métricas, que es de donde lo lee Grafana. Si más adelante se quiere que
la app muestre «tu cobertura está baja», hará falta una tabla y una migración;
hoy inventarla sería adelantarse.

Escribe con `service_role`, que es la única clave que puede tocar `modelos`.
Esa clave vive en `infra/.env` de esta PC y en los secretos del CI, y no sale
de ahí.
"""

from __future__ import annotations

import json
import logging

import psycopg
from contextapp_comun import Permanente, Sobre
from contextapp_comun import observabilidad as obs


async def aplicar_resultado(
    con: psycopg.AsyncConnection, s: Sobre, log: logging.Logger
) -> None:
    """Deja en Supabase el resultado que produjo un servicio de la PC."""
    match s.routing_key:
        case "modelo.publicado":
            await _publicar_modelo(con, s, log)
        case "calidad.alerta":
            # Para el equipo: va al log y a Grafana, no a una tabla.
            log.warning(
                "cobertura de %s: %s (%.0f%%, %s de %s ventanas entre %s y %s)",
                obs.corto(s.participante),
                s.campo("codigo"),
                float(s.campo("cobertura", 0)) * 100,
                s.campo("ventanasConDatos"),
                s.campo("ventanasEsperadas"),
                s.campo("desde"),
                s.campo("hasta"),
            )
        case otro:
            # La cola está enlazada solo a esos dos. Si llega otro, alguien
            # cambió definitions.json sin tocar esto: a la DLQ, no a reintentos.
            raise Permanente(f"el relay no sabe qué hacer con {otro!r}")


async def _publicar_modelo(
    con: psycopg.AsyncConnection, s: Sobre, log: logging.Logger
) -> None:
    """Inserta la versión en `modelos` y la deja como la única vigente.

    Las dos cosas en una transacción: si se marcara la nueva como vigente y
    fallara el apagado de la anterior, el índice único
    `modelos_vigente_por_participante` rechazaría el insert, pero al revés
    —apagar y no insertar— dejaría al participante sin ningún modelo vigente y
    su launcher sin nada que descargar.
    """
    async with con.transaction(), con.cursor() as cur:
        await cur.execute(
            "update public.modelos set vigente = false"
            " where participante_id = %s and vigente",
            (s.participante,),
        )
        await cur.execute(
            "insert into public.modelos"
            " (id, participante_id, version, ruta_onnx, sha256, familia, grupo_variables,"
            "  umbral_medio, umbral_alto, metricas, vigente)"
            " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true)"
            " on conflict (participante_id, version) do update set"
            "  ruta_onnx = excluded.ruta_onnx,"
            "  sha256 = excluded.sha256,"
            "  umbral_medio = excluded.umbral_medio,"
            "  umbral_alto = excluded.umbral_alto,"
            "  metricas = excluded.metricas,"
            "  vigente = true",
            (
                s.campo("modeloId"),
                s.participante,
                s.campo("version"),
                s.campo("rutaOnnx"),
                s.campo("sha256"),
                s.campo("familia"),
                s.campo("grupoVariables"),
                s.campo("umbralMedio"),
                s.campo("umbralAlto"),
                json.dumps(s.campo("metricas", {})),
            ),
        )

    log.info(
        "modelo %s (%s, %s) vigente para %s: umbrales %.4f / %.4f",
        s.campo("version"),
        s.campo("familia"),
        s.campo("grupoVariables"),
        obs.corto(s.participante),
        float(s.campo("umbralMedio")),
        float(s.campo("umbralAlto")),
    )
