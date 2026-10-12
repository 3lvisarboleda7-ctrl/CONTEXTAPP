"""Infraestructura compartida por todos los servicios.

Los servicios NO se importan entre sí: solo se comunican por eventos. Esto es
lo único que comparten, y a propósito no tiene nada de la lógica del estudio.

    from contextapp_comun import bus, idempotencia, observabilidad, salud, sobre

Los puntos de entrada usan `bucle.ejecutar(main())` y **no** `asyncio.run()`:
en Windows el bucle por defecto no sirve para psycopg asíncrono (ver bucle.py).
"""

from . import bucle, bus, idempotencia, observabilidad, salud, sobre
from .bucle import ejecutar, preparar_politica
from .bus import Permanente, Publicador, Transitorio, consumir
from .sobre import Sobre, SobreInvalido, leer

__all__ = [
    "Permanente",
    "Publicador",
    "Sobre",
    "SobreInvalido",
    "Transitorio",
    "bucle",
    "bus",
    "consumir",
    "ejecutar",
    "idempotencia",
    "leer",
    "observabilidad",
    "preparar_politica",
    "salud",
    "sobre",
]
