"""`bus.motivo`: qué va al log cuando falla un evento.

Con un error real de Postgres (que trae `diag`) lo cubren las pruebas de
integración; aquí, los que no lo traen: una excepción armada a mano o un corte
de conexión, donde el texto del error es todo lo que hay.
"""

from __future__ import annotations

import pytest
from contextapp_comun import bus
from psycopg import errors as pg


@pytest.mark.parametrize(
    "error,esperado",
    [
        (
            pg.ForeignKeyViolation("depende de otra fila"),
            "ForeignKeyViolation: depende de otra fila",
        ),
        (pg.OperationalError("connection refused"), "OperationalError: connection refused"),
        (pg.CheckViolation(), "CheckViolation: "),
        (ValueError("x"), "ValueError: x"),
        (bus.Permanente("no sé qué es"), "Permanente: no sé qué es"),
    ],
)
def test_sin_diag_va_el_texto_del_error(error, esperado):
    assert bus.motivo(error) == esperado
