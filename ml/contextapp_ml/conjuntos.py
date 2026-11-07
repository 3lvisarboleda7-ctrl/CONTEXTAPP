"""Conjuntos de entrenamiento, validación y prueba de un dueño (PLAN §9.4 y §9.5).

Etiqueta: 0 = el dueño, 1 = otra persona. División temporal por participante,
contando desde su primer día con datos: de 30 días, 16 entrenan, 7 validan y fijan
umbrales, y los últimos 7 prueban. Las dos últimas partes son semanas completas,
para que estén todos los días de la semana. Nunca aleatoria.

Tres conjuntos de prueba que se reportan por separado y nunca se promedian:
- `prueba_cruzados`: eventos reales de los demás en los días de prueba del dueño,
  sin las categorías que el dueño nunca usa (sin ese filtro el resultado se infla).
- `prueba_A` y `prueba_B`: eventos del celular del dueño durante un simulacro de
  ese escenario. Un evento de simulacro nunca entra a entrenamiento ni validación.
"""

import pandas as pd

DIAS_ENTRENAMIENTO = 16
DIAS_VALIDACION = 7


def dia_lima(tiempos: pd.Series) -> pd.Series:
    return tiempos.dt.tz_convert("America/Lima").dt.normalize()


def asignar_division(usos: pd.DataFrame) -> pd.Series:
    """`entrenamiento`, `validacion` o `prueba` según los días desde el primer uso real."""
    dia = dia_lima(usos["abierta_en"])
    reales = usos["origen"] == "real"
    division = pd.Series("prueba", index=usos.index)
    if not reales.any():
        return division
    inicio = dia[reales].groupby(usos.loc[reales, "participante_id"]).min()
    dias = (dia - usos["participante_id"].map(inicio)).dt.days
    division[dias < DIAS_ENTRENAMIENTO + DIAS_VALIDACION] = "validacion"
    division[dias < DIAS_ENTRENAMIENTO] = "entrenamiento"
    return division


def asignar_escenario(usos: pd.DataFrame, simulacros: pd.DataFrame) -> pd.Series:
    """El escenario del simulacro en el que cayó cada evento de simulacro; nulo si ninguno.

    Un simulacro sin cerrar no delimita nada y sus eventos quedan sin escenario.
    """
    escenario = pd.Series(None, index=usos.index, dtype="object")
    es_sim = usos["origen"] == "simulacro"
    cerrados = simulacros[simulacros["terminado_en"].notna()]
    for s in cerrados.itertuples():
        dentro = (
            es_sim
            & (usos["participante_id"].astype(str) == str(s.participante_id))
            & (usos["abierta_en"] >= s.iniciado_en)
            & (usos["abierta_en"] <= s.terminado_en)
        )
        escenario[dentro] = s.escenario
    return escenario


def _etiquetar(dueno: pd.DataFrame, otros: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([dueno.assign(etiqueta=0), otros.assign(etiqueta=1)], ignore_index=True)


def armar_conjuntos(
    usos: pd.DataFrame, simulacros: pd.DataFrame, dueno_id: str
) -> dict[str, pd.DataFrame]:
    usos = usos.assign(
        participante_id=usos["participante_id"].astype(str),
        division=asignar_division(usos),
        escenario=asignar_escenario(usos, simulacros),
        dia=dia_lima(usos["abierta_en"]),
    )
    dueno_id = str(dueno_id)
    del_dueno = usos["participante_id"] == dueno_id
    reales = usos["origen"] == "real"
    propios = usos[del_dueno & reales]
    categorias = set(propios.loc[propios["division"] == "entrenamiento", "categoria"])
    ajenos = usos[~del_dueno & reales & usos["categoria"].isin(categorias)]

    conjuntos = {}
    for division in ("entrenamiento", "validacion", "prueba"):
        dueno = propios[propios["division"] == division]
        impostores = ajenos[ajenos["dia"].isin(set(dueno["dia"]))]
        nombre = "prueba_cruzados" if division == "prueba" else division
        conjuntos[nombre] = _etiquetar(dueno, impostores)

    prueba_dueno = propios[propios["division"] == "prueba"]
    for escenario in ("A", "B"):
        simulados = usos[
            del_dueno & (usos["origen"] == "simulacro") & (usos["escenario"] == escenario)
        ]
        conjuntos[f"prueba_{escenario}"] = _etiquetar(prueba_dueno, simulados)
    return conjuntos
