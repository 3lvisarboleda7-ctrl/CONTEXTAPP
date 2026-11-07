"""Conjuntos de entrenamiento, validación y prueba de un dueño (PLAN §9.4 y §9.5).

Etiqueta: 0 = el dueño, 1 = otra persona. División temporal por participante,
contando desde su inicio oficial: de 30 días, 16 entrenan, 7 validan y fijan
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


def inicios_recoleccion(
    usos: pd.DataFrame, participantes: pd.DataFrame | None = None
) -> pd.Series:
    """Día oficial en Lima; sin metadato o con nulo, primer uso real como respaldo.

    El respaldo conserva los datasets anteriores y los ensayos sintéticos.
    Una fecha oficial válida prevalece aunque no haya usos ese día.
    """
    reales = usos["origen"] == "real"
    inicio = dia_lima(usos.loc[reales, "abierta_en"]).groupby(
        usos.loc[reales, "participante_id"].astype(str)
    ).min()
    if participantes is None or "inicio_recoleccion" not in participantes:
        return inicio
    ids = participantes["participante_id"].astype(str)
    if ids.duplicated().any():
        raise ValueError("Hay participantes duplicados en los metadatos de inicio")
    fechas = pd.to_datetime(participantes["inicio_recoleccion"], utc=True)
    oficiales = pd.Series(fechas.dt.tz_convert("America/Lima").dt.normalize().array,
                          index=ids)
    return oficiales.combine_first(inicio)


def asignar_division(
    usos: pd.DataFrame, participantes: pd.DataFrame | None = None
) -> pd.Series:
    """División desde el día oficial; nunca entrenar con datos anteriores a él."""
    dia = dia_lima(usos["abierta_en"])
    reales = usos["origen"] == "real"
    division = pd.Series("prueba", index=usos.index)
    if not reales.any():
        return division
    inicio = inicios_recoleccion(usos, participantes)
    dias = (dia - usos["participante_id"].astype(str).map(inicio)).dt.days
    division[dias < DIAS_ENTRENAMIENTO + DIAS_VALIDACION] = "validacion"
    division[dias < DIAS_ENTRENAMIENTO] = "entrenamiento"
    division[dias < 0] = "fuera_de_periodo"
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
    usos: pd.DataFrame, simulacros: pd.DataFrame, dueno_id: str,
    participantes: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    usos = usos.assign(
        participante_id=usos["participante_id"].astype(str),
        division=asignar_division(usos, participantes),
        escenario=asignar_escenario(usos, simulacros),
        dia=dia_lima(usos["abierta_en"]),
    )
    dueno_id = str(dueno_id)
    del_dueno = usos["participante_id"] == dueno_id
    reales = (usos["origen"] == "real") & usos["division"].ne("fuera_de_periodo")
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
            & usos["division"].ne("fuera_de_periodo")
        ]
        conjuntos[f"prueba_{escenario}"] = _etiquetar(prueba_dueno, simulados)
    return conjuntos
