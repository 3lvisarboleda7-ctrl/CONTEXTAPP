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

import logging

import psycopg
from contextapp_comun import Permanente, Sobre
from contextapp_comun import observabilidad as obs
from contextapp_comun.modelos import publicar_modelo


async def aplicar_resultado(
    con: psycopg.AsyncConnection, s: Sobre, log: logging.Logger
) -> None:
    """Deja en Supabase el resultado que produjo un servicio de la PC."""
    match s.routing_key:
        case "modelo.publicado":
            await publicar_modelo(con, s, log)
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
