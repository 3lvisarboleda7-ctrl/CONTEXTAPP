"""Validez de los dueños (PLAN §6.1, #169): 20 días y 70 % de cobertura.

El periodo de cada persona va de su inicio oficial a su último día autorizado (el
30, o el 02/12 si llega antes) y, en un corte preliminar, hasta el día anterior
al corte. Antes del 25/11 eran 28 días y el 70 % de 30 días completos: con el
tope del 02/12, quien empezó después del 05/11 no podía cumplirla. El informe
dice también quién cumple esa regla original.

La cobertura proviene de calidad.cobertura_diaria (cualquier evento, por fecha
de recepción del servidor). No se infiere a partir de aperturas de apps.
"""

import pandas as pd

from contextapp_ml import conjuntos

ZONA = "America/Lima"
DIAS_PERIODO = 30
VENTANAS_DIA = 96
MIN_DIAS = 20
MIN_DIAS_ORIGINAL = 28
MIN_PORCENTAJE = 70
COLUMNAS = [
    "participante_id", "codigo", "inicio_ventana", "fin_ventana_exclusivo",
    "dias_con_datos", "ventanas_cubiertas", "ventanas_esperadas", "cobertura",
    "valido", "motivo", "cumple_original",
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


def participantes(tablas, corte=None):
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
    tope = pd.Timestamp(conjuntos.TOPE_RECOLECCION, tz=ZONA) + pd.Timedelta(days=1)
    if corte is not None:
        tope = min(tope, pd.Timestamp(corte, tz=ZONA))
    filas = []
    for pid in ids:
        meta = por_id.get(pid, {})
        propios = reales[reales["participante_id"].astype(str) == pid]
        codigo = meta.get("codigo")
        if pd.isna(codigo) and "codigo" in propios:
            codigo = propios["codigo"].iloc[0]
        inicio = pd.to_datetime(meta.get("inicio_recoleccion"), utc=True)
        fin, dias, ventanas, proporcion = pd.NaT, None, None, None
        esperadas, original = None, False
        motivos = []
        if inicio is None or pd.isna(inicio):
            inicio = pd.NaT
            motivos.append("sin_inicio_oficial")
        else:
            inicio = inicio.tz_convert(ZONA).normalize()
            # Quien empieza el día del corte o después no tiene ningún día.
            fin = max(min(inicio + pd.Timedelta(days=DIAS_PERIODO), tope), inicio)
            esperadas = (fin - inicio).days * VENTANAS_DIA
        if cobertura is None:
            motivos.append("sin_cobertura_exportada")
        elif pd.notna(inicio):
            periodo = cobertura[
                (cobertura["participante_id"] == pid)
                & (cobertura["dia"] >= inicio) & (cobertura["dia"] < fin)
            ]
            dias = int((periodo["ventanas"] > 0).sum())
            ventanas = int(periodo["ventanas"].sum())
            proporcion = ventanas / esperadas if esperadas else None
            if dias < MIN_DIAS:
                motivos.append(f"menos_de_{MIN_DIAS}_dias")
            # Comparar enteros evita que el redondeo decida el límite del 70 %.
            if ventanas * 100 < MIN_PORCENTAJE * esperadas:
                motivos.append("cobertura_inferior_70")
            original = (dias >= MIN_DIAS_ORIGINAL and ventanas * 100
                        >= MIN_PORCENTAJE * DIAS_PERIODO * VENTANAS_DIA)
        if pd.notna(meta.get("retirado_en")):
            motivos.append("retirado")
        filas.append({
            "participante_id": pid, "codigo": codigo, "inicio_ventana": inicio,
            "fin_ventana_exclusivo": fin, "dias_con_datos": dias,
            "ventanas_cubiertas": ventanas, "ventanas_esperadas": esperadas,
            "cobertura": proporcion, "valido": not motivos,
            "motivo": ";".join(motivos) if motivos else "cumple",
            "cumple_original": original and pd.isna(meta.get("retirado_en")),
        })
    return pd.DataFrame(filas, columns=COLUMNAS)
