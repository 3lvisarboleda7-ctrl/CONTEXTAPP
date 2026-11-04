"""Registro y métricas. Lo que Grafana lee para el panel de cobertura.

Dos reglas que valen para todo el backend:

1. **En el log nunca va un dato del participante.** Ni coordenadas, ni el
   paquete de una app, ni el perfil. Solo el uid acortado a 8 caracteres, que
   alcanza para seguir un evento por los logs y no para reidentificar a nadie.
   Un log con coordenadas es una filtración que nadie audita.
2. **Las etiquetas de Prometheus tienen cardinalidad acotada.** Nunca el uid ni
   el id del evento como etiqueta: serían 20 series por métrica hoy y miles si
   el estudio crece, y Prometheus se cae. El participante va en las consultas
   SQL de Grafana, no en las métricas.
"""

from __future__ import annotations

import logging
import os
import sys

from prometheus_client import Counter, Gauge, Histogram

# --- Registro ----------------------------------------------------------------


def configurar_log(servicio: str) -> logging.Logger:
    """Un logger por servicio, a stdout, para que Docker lo recoja."""
    nivel = os.getenv("LOG_NIVEL", "INFO").upper()
    manejador = logging.StreamHandler(sys.stdout)
    manejador.setFormatter(
        logging.Formatter(
            fmt=f"%(asctime)s %(levelname)-7s [{servicio}] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    log = logging.getLogger(servicio)
    log.setLevel(nivel)
    log.handlers = [manejador]
    log.propagate = False
    return log


def corto(uid: str | None) -> str:
    """Un uid para el log: 8 caracteres. No sirve para reidentificar."""
    return uid[:8] if uid else "--------"


# --- Métricas ----------------------------------------------------------------
# `servicio` y `tipo` (la routing key, no el type completo) son las únicas
# etiquetas: ambas tienen un número fijo y pequeño de valores.

EVENTOS_RECIBIDOS = Counter(
    "contextapp_eventos_recibidos",
    "Eventos que llegaron del bus.",
    ["servicio", "tipo"],
)

EVENTOS_PROCESADOS = Counter(
    "contextapp_eventos_procesados",
    "Eventos procesados correctamente.",
    ["servicio", "tipo"],
)

EVENTOS_REPETIDOS = Counter(
    "contextapp_eventos_repetidos",
    "Eventos que ya estaban procesados y se ignoraron. Entrega al-menos-una-vez: "
    "que esto suba no es un problema.",
    ["servicio", "tipo"],
)

EVENTOS_DESCARTADOS = Counter(
    "contextapp_eventos_descartados",
    "Eventos rechazados sin reintento, por un fallo permanente: sobre inválido, "
    "schema desconocido. Van a la DLQ. Si esto sube, hay un error en la app.",
    ["servicio", "motivo"],
)

EVENTOS_REINTENTADOS = Counter(
    "contextapp_eventos_reintentados",
    "Eventos devueltos a la cola por un fallo transitorio (la base no responde). "
    "Siguen en la cola hasta que se puedan procesar: no van a la DLQ.",
    ["servicio"],
)

DURACION = Histogram(
    "contextapp_duracion_segundos",
    "Cuánto tarda procesar un evento.",
    ["servicio", "tipo"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

# --- Métricas del relay ------------------------------------------------------

RELAY_PUBLICADOS = Counter(
    "contextapp_relay_publicados",
    "Filas del outbox publicadas al bus y marcadas.",
)

RELAY_PENDIENTES = Gauge(
    "contextapp_relay_pendientes",
    "Filas del outbox con publicado_en nulo. Si esto crece y no baja, el relay "
    "no está dando vuelta: es la alerta más importante del backend.",
)

RELAY_RETRASO = Gauge(
    "contextapp_relay_retraso_segundos",
    "Antigüedad de la fila pendiente más vieja. Con la PC apagada sube sin "
    "parar; al encenderla tiene que volver a cerca de cero.",
)

RELAY_CONECTADO = Gauge(
    "contextapp_relay_conectado",
    "1 si el relay tiene abiertas sus dos conexiones (Supabase y RabbitMQ).",
)
