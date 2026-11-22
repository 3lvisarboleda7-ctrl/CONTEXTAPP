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

from datetime import date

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


DIAS_RECOLECCION = 30
DIA_SIMULACROS = 24
# fn_tope_recoleccion() y fn_apertura_simulacros() de la `0024` (22/11): la
# recolección termina el 02/12 para todos (antes, el 15/12), y desde el 24/11
# cualquiera puede abrir un simulacro aunque no haya llegado a su día 24. Tienen
# que coincidir con la base.
TOPE_RECOLECCION = date(2026, 12, 2)
APERTURA_SIMULACROS = date(2026, 11, 24)
# El tope de la app (`topeSimulacro` en mobile/lib/dominio/modelos/simulacro.dart):
# si el dueño se olvida de terminarlo, la app lo cierra a los 60 min justos, y
# ese simulacro es válido.
DURACION_MAXIMA_SIMULACRO = pd.Timedelta(minutes=60)


def simulacros_validos(simulacros: pd.DataFrame, inicios: pd.Series) -> pd.DataFrame:
    """Los simulacros que cuentan para la evaluación (#42, hallazgo S13).

    Cerrados, de hasta 60 min (el tope de la app) y empezados dentro de la
    misma ventana que exige el servidor (`0021` y `0024`): desde el día 24 de
    su dueño o el 24/11, lo que llegue primero, hasta su último día (el 30, o
    el 02/12 si llega antes), contando desde su inicio oficial ([inicios], por
    participante). Sin ella, los que se abrieron probando la app en el día 1 o
    2 entraban a `prueba_A` y `prueba_B` como si fueran de un impostor. Un
    simulacro cuyo dueño no tiene día 1 no se puede ubicar y no cuenta.
    """
    cerrados = simulacros[simulacros["terminado_en"].notna()]
    if cerrados.empty:
        return cerrados
    # Con un diccionario y no con la Series: mapear con una Series de fechas
    # vacía (nadie tiene día 1) lanza TypeError en pandas.
    por_participante = {str(k): v for k, v in inicios.items()}
    inicio = dia_lima(pd.to_datetime(
        cerrados["participante_id"].astype(str).map(por_participante), utc=True))
    iniciado = pd.to_datetime(cerrados["iniciado_en"], utc=True)
    terminado = pd.to_datetime(cerrados["terminado_en"], utc=True)
    desde = (inicio + pd.Timedelta(days=DIA_SIMULACROS - 1)).clip(
        upper=_en_lima(APERTURA_SIMULACROS))
    hasta = (inicio + pd.Timedelta(days=DIAS_RECOLECCION - 1)).clip(
        upper=_en_lima(TOPE_RECOLECCION))
    duracion = terminado - iniciado
    validos = (
        inicio.notna()
        & dia_lima(iniciado).between(desde, hasta)
        & (duracion >= pd.Timedelta(0))
        & (duracion <= DURACION_MAXIMA_SIMULACRO)
    )
    return cerrados[validos.fillna(False).astype(bool)]


def _en_lima(dia: date) -> pd.Timestamp:
    """Las 00:00 de ese día en Lima. Se lee al llamar: las pruebas cambian las fechas."""
    return pd.Timestamp(dia).tz_localize("America/Lima")


def asignar_escenario(
    usos: pd.DataFrame, simulacros: pd.DataFrame, participantes: pd.DataFrame | None = None
) -> pd.Series:
    """El escenario del simulacro en el que cayó cada evento de simulacro; nulo si ninguno.

    Solo delimitan los simulacros válidos ([simulacros_validos]): uno sin
    cerrar, demasiado largo o fuera de la ventana deja sus eventos sin
    escenario, y así no entran a ningún conjunto de prueba.
    """
    escenario = pd.Series(None, index=usos.index, dtype="object")
    es_sim = usos["origen"] == "simulacro"
    if usos.empty:
        return escenario
    cerrados = simulacros_validos(simulacros, inicios_recoleccion(usos, participantes))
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
        escenario=asignar_escenario(usos, simulacros, participantes),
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
