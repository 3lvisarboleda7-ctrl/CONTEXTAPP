"""Validez de los dueños según PLAN §6.1: 28 días y 70 % de cobertura.

La cobertura proviene de calidad.cobertura_diaria (cualquier evento, por fecha
de recepción del servidor). No se infiere a partir de aperturas de apps.
"""

import pandas as pd

ZONA = "America/Lima"
DIAS_PERIODO = 30
VENTANAS_DIA = 96
MIN_DIAS = 28
MIN_PORCENTAJE = 70
COLUMNAS = [
    "participante_id", "codigo", "inicio_ventana", "fin_ventana_exclusivo",
    "dias_con_datos", "ventanas_cubiertas", "ventanas_esperadas", "cobertura",
    "valido", "motivo",
]


def seleccionar(informe, codigos=None):
    """Elegir el grupo que terminó su periodo; conserva el resto como impostores."""
    if codigos is None:
        return informe
    solicitados = set(codigos)
    if not solicitados:
        raise ValueError("La lista de códigos no puede estar vacía")
    faltantes = solicitados - set(informe["codigo"].dropna().astype(str))
    if faltantes:
        raise ValueError(f"Códigos sin usos reales o sin identificación: {sorted(faltantes)}")
    return informe[informe["codigo"].astype(str).isin(solicitados)].copy()


def _cobertura(tabla):
    """Una fila por persona y fecha local, como garantiza la PK del servicio."""
    requeridas = {"participante_id", "dia", "ventanas"}
    if not requeridas.issubset(tabla.columns):
        raise ValueError("La cobertura necesita participante_id, dia y ventanas")
    tabla = tabla.copy()
    if tabla["participante_id"].isna().any():
        raise ValueError("La cobertura contiene un participante nulo")
    tabla["participante_id"] = tabla["participante_id"].astype(str)
    dias = pd.to_datetime(tabla["dia"], errors="raise")
    if dias.dt.tz is not None or (dias != dias.dt.normalize()).any() or dias.isna().any():
        raise ValueError("dia debe ser una fecha de Lima, sin hora ni zona")
    tabla["dia"] = dias.dt.tz_localize(ZONA)
    ventanas = pd.to_numeric(tabla["ventanas"], errors="raise")
    if not (ventanas.notna() & ventanas.between(0, VENTANAS_DIA) & ventanas.mod(1).eq(0)).all():
        raise ValueError("ventanas debe ser un entero entre 0 y 96")
    tabla["ventanas"] = ventanas.astype(int)
    if tabla.duplicated(["participante_id", "dia"]).any():
        raise ValueError("Hay filas duplicadas de cobertura por participante y día")
    return tabla


def participantes(tablas):
    """Informe por dueño candidato; una persona sin evidencia no se declara válida.

    Candidatos: cuentas con usos reales. Los demás participantes siguen
    disponibles como impostores cruzados en los días que se solapan (PLAN §6.2).
    Sin inicio oficial o sin cobertura exportada, el motivo queda explícito.
    """
    usos = tablas["usos"]
    reales = usos[usos["origen"] == "real"]
    ids = sorted(reales["participante_id"].astype(str).unique())
    metadatos = tablas.get("participantes")
    por_id = {}
    if metadatos is not None and not metadatos.empty:
        metadatos = metadatos.copy()
        metadatos["participante_id"] = metadatos["participante_id"].astype(str)
        if metadatos["participante_id"].duplicated().any():
            raise ValueError("Hay participantes duplicados en los metadatos")
        por_id = metadatos.set_index("participante_id").to_dict("index")
    cobertura = _cobertura(tablas["cobertura"]) if "cobertura" in tablas else None
    esperadas = DIAS_PERIODO * VENTANAS_DIA
    filas = []
    for pid in ids:
        meta = por_id.get(pid, {})
        propios = reales[reales["participante_id"].astype(str) == pid]
        codigo = meta.get("codigo")
        if pd.isna(codigo) and "codigo" in propios:
            codigo = propios["codigo"].iloc[0]
        inicio = pd.to_datetime(meta.get("inicio_recoleccion"), utc=True)
        fin, dias, ventanas, proporcion = pd.NaT, None, None, None
        motivos = []
        if inicio is None or pd.isna(inicio):
            inicio = pd.NaT
            motivos.append("sin_inicio_oficial")
        else:
            inicio = inicio.tz_convert(ZONA).normalize()
            fin = inicio + pd.Timedelta(days=DIAS_PERIODO)
        if cobertura is None:
            motivos.append("sin_cobertura_exportada")
        elif pd.notna(inicio):
            periodo = cobertura[
                (cobertura["participante_id"] == pid)
                & (cobertura["dia"] >= inicio) & (cobertura["dia"] < fin)
            ]
            dias = int((periodo["ventanas"] > 0).sum())
            ventanas = int(periodo["ventanas"].sum())
            proporcion = ventanas / esperadas
            if dias < MIN_DIAS:
                motivos.append("menos_de_28_dias")
            # Comparar enteros evita que el redondeo decida el límite del 70 %.
            if ventanas * 100 < MIN_PORCENTAJE * esperadas:
                motivos.append("cobertura_inferior_70")
        if pd.notna(meta.get("retirado_en")):
            motivos.append("retirado")
        filas.append({
            "participante_id": pid, "codigo": codigo, "inicio_ventana": inicio,
            "fin_ventana_exclusivo": fin, "dias_con_datos": dias,
            "ventanas_cubiertas": ventanas, "ventanas_esperadas": esperadas,
            "cobertura": proporcion, "valido": not motivos,
            "motivo": ";".join(motivos) if motivos else "cumple",
        })
    return pd.DataFrame(filas, columns=COLUMNAS)
