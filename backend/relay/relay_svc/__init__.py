"""Relay: el puente entre Supabase y RabbitMQ, en los dos sentidos.

    Supabase.eventos_entrada  --(ida)--->  RabbitMQ contextapp.eventos
    RabbitMQ relay.salida.q   --(vuelta)-> Supabase.modelos

Es el único componente que conoce las dos mitades del sistema, y por eso es el
único que tiene la clave de Supabase. El celular nunca sabe que RabbitMQ
existe, y los consumidores nunca ven la `service_role` (ADR 0001).

La PC solo hace conexiones **de salida**: los participantes capturan en
cualquier parte de Lima y esta PC no es alcanzable desde internet. Con la PC
apagada no se pierde nada —el outbox acumula— solo se retrasa el procesamiento.
"""

from .ida import publicar_pendientes
from .vuelta import aplicar_resultado

__all__ = ["aplicar_resultado", "publicar_pendientes"]
