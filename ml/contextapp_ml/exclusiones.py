"""Lo que se sabe que no es uso natural de su dueño, y por eso no entra al modelo.

Dos casos, los dos del equipo probando la app:

- **Uso inducido:** el dueño abrió apps solo para probar. Es `origen: real` y lo
  hizo él, pero no es su costumbre: en la prueba contaría como un rechazo falso,
  y como impostor cruzado de los demás tampoco sería un uso de verdad.
- **Simulacro técnico:** se abrió para comprobar un fallo, sin otra persona. Con
  él, `prueba_A` o `prueba_B` tendría al dueño haciendo de impostor.

Nada se borra de las bases: se quita al limpiar, con su motivo escrito aquí, y
el informe lo declara. Solo entra lo que el propio dueño dijo, con su hora; un
uso raro que nadie explicó se queda, porque es justo lo que hay que medir.

Se conservan la ubicación y el movimiento del tramo, que sí son del dueño, y la
cobertura, que mide si la app capturó.
"""

from dataclasses import dataclass

import pandas as pd

ZONA = "America/Lima"


@dataclass(frozen=True)
class Tramo:
    """`[desde, hasta)` en hora de Lima."""

    codigo: str
    desde: str
    hasta: str
    motivo: str

    def contiene(self, codigos: pd.Series, tiempos: pd.Series) -> pd.Series:
        desde = pd.Timestamp(self.desde, tz=ZONA)
        hasta = pd.Timestamp(self.hasta, tz=ZONA)
        return (codigos == self.codigo) & (tiempos >= desde) & (tiempos < hasta)


USO_INDUCIDO = (
    # Solo ese toque, de 1 segundo: lo que abrió después, hasta el simulacro, es suyo.
    Tramo("P02", "2026-11-25 08:41:53", "2026-11-25 08:41:55",
          "Abrió una app crítica para la misma prueba, antes de iniciar el simulacro (lo confirmó"
          " el mismo día)"),
    Tramo("P02", "2026-11-25 08:43:28", "2026-11-25 08:49:35",
          "Simulacro de prueba en dev: en recolección quedó como uso real del dueño, que abrió"
          " apps críticas solo para probar (lo confirmó el mismo día)"),
)
SIMULACROS_TECNICOS = (
    Tramo("P04", "2026-11-25 00:32:11", "2026-11-25 00:32:13",
          "Comprobar si el aviso de «no hay internet» de dev también salía en recolección;"
          " 73 segundos y sin otra persona"),
)


def excluir(tablas: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Sin los usos inducidos ni los simulacros técnicos; lo demás queda igual."""
    salida = dict(tablas)
    for nombre, columna, tramos in (
        ("usos", "abierta_en", USO_INDUCIDO),
        ("simulacros", "iniciado_en", SIMULACROS_TECNICOS),
    ):
        df = tablas.get(nombre)
        if df is None or df.empty:
            continue
        codigos = _codigos(df, tablas.get("participantes"))
        tiempos = pd.to_datetime(df[columna], utc=True)
        fuera = pd.Series(False, index=df.index)
        for tramo in tramos:
            fuera |= tramo.contiene(codigos, tiempos)
        salida[nombre] = df[~fuera].reset_index(drop=True)
    return salida


def _codigos(df: pd.DataFrame, participantes: pd.DataFrame | None) -> pd.Series:
    """El código de cada fila: la extracción lo pone; si no, sale de los metadatos."""
    if "codigo" in df:
        return df["codigo"]
    if participantes is None or "codigo" not in participantes:
        return pd.Series(None, index=df.index, dtype="object")
    por_id = dict(zip(participantes["participante_id"].astype(str), participantes["codigo"],
                      strict=True))
    return df["participante_id"].astype(str).map(por_id)
