"""Métricas por participante, compartidas por el PDF y el cuaderno.

El PDF (reporte.py) y el cuaderno (participantes.ipynb) leen el mismo
datos.json y calculan todo aquí, para que las cifras sean idénticas en ambos.
Recibe solo agregados por código Pxx (extraer.py): nada de coordenadas,
UUID ni el hash de las apps que no están en el catálogo.
"""

from __future__ import annotations

import collections
import datetime as dt
import math
import re
from collections.abc import Mapping
from zoneinfo import ZoneInfo

import numpy as np

LIMA = ZoneInfo("America/Lima")

# Umbrales del reporte. Se configuran en infra/.env (ver infra/.env.example);
# extraer.py los guarda en datos.json, así un reporte viejo se vuelve a calcular
# con los mismos con que se hizo, aunque el .env haya cambiado después.
# - catalogo_desde: primer día completo con el catálogo de apps comunes
#   (migración 0018, 07/11). Antes, WhatsApp o Facebook llegaban como hash y no
#   se pueden nombrar, así que el uso por app se cuenta desde ahí.
# - horas_atencion / horas_sin_envio: el celular manda en tandas, así que unas
#   horas sin datos son normales; más de 24 h ya pide contactar al participante
#   (como la alerta sin_datos).
# La meta del 70 % de cobertura NO es un umbral del reporte: es el criterio de
# validez del plan (§ criterios de éxito) y está fija también en Grafana.
PARAMETROS: dict[str, tuple[str, object]] = {
    "catalogo_desde": ("REPORTE_CATALOGO_DESDE", "2026-11-08"),
    "horas_atencion": ("REPORTE_HORAS_ATENCION", 6.0),
    "horas_sin_envio": ("REPORTE_HORAS_SIN_ENVIO", 24.0),
}

FUERA = "Fuera del catálogo"

# El corte de la migración 0019 (fn_fin_recoleccion): el último día es el 30
# (día 1 = el de inicio en hora de Lima), con tope el 02/12 para todos. Después,
# el servidor rechaza lo que llega: esos días no son «vacíos» ni falta de envío.
# Es la misma fecha que fn_tope_recoleccion() en la migración 0024; no va en el .env porque tiene que
# coincidir con la base.
DIAS_RECOLECCION = 30
TOPE = dt.date(2026, 12, 2)
SIMULACROS = dt.date(2026, 11, 24)

# ---- Movilidad (pedido del 12/11) ---------------------------------------------
# Un día entra en las métricas de movilidad si es completo y tiene GPS en al
# menos 12 horas distintas. Con menos, los kilómetros y el radio de giro miden
# los huecos del muestreo y no a la persona. El 12/11 los días se repartían en
# dos grupos sin nada en medio: de 13 a 24 horas con GPS, o de 1 a 8 (ahorro de
# batería). 12, la mitad del día, cae en ese hueco. No va en el .env: es una
# regla del método, no un umbral de aviso.
MIN_HORAS_GPS = 12
# Estados de un punto (extraer._GEO), en el orden de las figuras.
ESTADOS = ["casa", "trabajo", "otro_lugar", "parada", "transito"]
NOMBRE_ESTADO = {"casa": "Casa", "trabajo": "Trabajo o estudio", "otro_lugar": "Otro lugar habitual",
                 "parada": "Otra parada", "transito": "En tránsito", "sin_ubicacion": "Sin ubicación"}
HABITUALES = ("casa", "trabajo", "otro_lugar")
# Dónde se abre una app: casa, otro lugar habitual, fuera de ellos o sin ubicación.
LUGAR_APERTURA = ["En casa", "Trabajo u otro lugar habitual", "Fuera de lugares habituales", "Sin ubicación"]
_GRUPO_APERTURA = {"casa": 0, "trabajo": 1, "otro_lugar": 1, "parada": 2, "transito": 2, "sin_ubicacion": 3}
# La parte de aperturas en un lugar habitual se da con 20 aperturas con ubicación o más: con
# menos, una sola mueve la cifra 5 puntos o más (el 12/11, P11 tenía 4 críticas y salía «100 %»).
MIN_APERTURAS_UBICADAS = 20

# ---- Privacidad de datos.json (ver anonimizar()) -----------------------------
# Lista blanca: datos.json solo puede llevar estas tablas y estas columnas, con
# valores sueltos (texto, número, booleano o nulo). Cualquier otra cosa detiene
# la extracción. Una lista negra (buscar UUID, coordenadas o correos en todas
# sus formas) siempre deja pasar una forma nueva: lo probó el probador el 12/11
# con el orden GeoJSON, tuplas, «POINT(…)» o claves {"x", "y"}. Agregar una
# consulta a extraer.py exige agregar aquí sus columnas: es a propósito.
ESQUEMA: dict[str, set[str]] = {
    "participantes": {"codigo", "consentimiento", "creado", "flavor", "inicio", "modelo_celular", "retirado",
                      "tiene_perfil", "version_android"},
    "perfil_edad": {"n", "valor"}, "perfil_civil": {"n", "valor"},
    "perfil_ingresos": {"n", "valor"}, "perfil_ocupacion": {"n", "valor"},
    "ubicaciones_dia": {"codigo", "dia", "n"},
    "simulacros": {"escenario", "n"}, "simulacros_part": {"codigo", "escenario", "minutos", "n"},
    "catalogo": {"categoria", "es_critica", "nombre", "paquete"},
    "outbox": {"pendientes", "total"}, "supabase_tamano": {"bytes"}, "tamano": {"base", "bytes"},
    "eventos_tipo_dia": {"codigo", "dia", "n", "tipo"},
    "eventos_origen": {"n", "origen", "primero", "ultimo_guardado"},
    "cobertura": {"codigo", "dia", "eventos", "ventanas"}, "alertas": {"codigo", "n"},
    "usos_hora": {"criticas", "dow", "hora", "n"}, "usos_categoria": {"categoria", "es_critica", "n", "segundos"},
    "usos_participante": {"aperturas", "codigo", "con_gps", "criticas", "dias"},
    "gps_en_aperturas": {"aperturas", "codigo", "con_gps", "es_critica"},
    "usos_posicion": {"es_critica", "n", "posicion"},
    "sesiones": {"apps_abiertas", "apps_criticas_abiertas", "codigo", "dia", "duracion_s"},
    "movimiento": {"actividad", "n"}, "movimiento_todo": {"actividad", "n", "transicion"},
    "celular": {"ahorro", "bateria", "cargando", "codigo", "dia", "muestras"}, "red": {"n", "red"},
    "lugares": {"codigo", "n", "tipo"}, "paradas_dia": {"codigo", "dia", "paradas", "segundos"},
    "usos_hora_part": {"codigo", "criticas", "dow", "hora", "n"},
    "usos_dia_part": {"codigo", "criticas", "dia", "n", "segundos"},
    "apps_part": {"codigo", "criticas", "desde_catalogo", "n", "paquete", "segundos"},
    "apps_hora_part": {"codigo", "hora", "n", "paquete", "segundos"},
    "apps_distintas": {"apps", "codigo"}, "categoria_part": {"categoria", "codigo", "criticas", "n"},
    "movimiento_part": {"actividad", "codigo", "n"}, "ultimo_envio": {"codigo", "ocurrido", "recibido"},
    "movilidad_dia": {"codigo", "dia", "entropia", "horas_gps", "km", "lugares", "puntos", "radio_m"},
    "estado_hora": {"codigo", "dia", "estado", "hora", "n"},
    "aperturas_lugar": {"codigo", "dia", "es_critica", "estado", "n"},
    # La última corrida de control de ml/ (extraer.leer_modelos): solo métricas por Pxx.
    "modelos_corrida": {"corte", "estado_muestra", "corrida"},
    "modelos_validez": {"codigo", "cobertura", "dias_con_datos", "motivo", "valido"},
    "modelos_seleccion": {"algoritmo", "auc_validacion", "calibracion", "codigo", "grupo"},
    "modelos_metricas": {"algoritmo", "auc_pr", "auc_roc", "calibracion", "codigo", "conjunto", "eer", "far_alto",
                         "far_medio", "frr_alto", "frr_medio", "grupo", "n_dueno", "n_otros", "umbral_alto",
                         "umbral_medio"},
    # Solo con `pipeline --analisis`: el aporte de cada variable en el modelo elegido de cada dueño.
    "modelos_importancias": {"algoritmo", "caida_auc_desviacion", "caida_auc_media", "codigo", "grupo", "nivel",
                             "variable"},
    # Lo que costó cada dueño en la corrida (pipeline: tiempos.csv), para la escala a 1000 usuarios.
    "modelos_tiempos": {"bytes_modelo", "candidatos", "codigo", "filas_dueno", "filas_otros", "impostores",
                        "segundos_analisis", "segundos_entrenar", "segundos_exportar", "segundos_preparar",
                        "segundos_prueba"},
    # La comparación con la regla de solo ubicación (contextapp_ml.regla_ubicacion), media y por dueño.
    "modelos_regla": {"aperturas", "auc_modelo_mean", "auc_regla_mean", "conjunto", "far_modelo_a_frr_regla_mean",
                      "far_modelo_mean", "far_regla_a_frr_modelo_mean", "far_regla_mean", "frr_modelo_mean",
                      "frr_regla_mean", "participantes", "variante"},
    "modelos_regla_dueno": {"aperturas", "auc_modelo", "auc_regla", "codigo", "conjunto", "far_modelo", "far_regla",
                            "frr_modelo", "frr_regla", "sin_ubicacion_dueno", "sin_ubicacion_otros", "variante"},
    # Spearman entre cada par de variables del modelo, resumida entre los dueños (contextapp_ml.correlaciones).
    "modelos_correlacion": {"duenos", "rho_desviacion", "rho_max", "rho_media", "rho_min", "variable_a",
                            "variable_b"},
    # La prueba de campo del launcher, en las cuentas de prueba de dev (extraer.DEV).
    # Sus códigos son los de dev: P04 de dev no es la misma persona que P04 de real.
    "campo_dia": {"codigo", "dia", "modo", "n", "nivel"},
    "campo_latencia": {"maximo", "mediana", "n", "p95"},
    "campo_modelos": {"codigo", "publicado", "umbral_alto", "umbral_medio", "version"},
    "campo_respuestas": {"fui_yo", "n"},
}
# Tablas que se calculan con coordenadas dentro de la base (extraer.GEOMETRICAS).
# Todos sus números son distancias, conteos o bits: nunca negativos. En el Perú
# toda coordenada es negativa (sur y oeste), así que una consulta que por error
# devolviera una latitud o una longitud como número se detiene aquí.
SIN_NEGATIVOS = {"movilidad_dia", "estado_hora", "aperturas_lugar"}
# Tablas con el nombre de la app: solo puede ir si está en el catálogo.
# Del modelo del celular solo sale la marca, y solo si es una conocida: el
# participante puede editar ese texto (migración 0001) y un cliente modificado
# podría escribir ahí un nombre, un teléfono o una coordenada. El reporte usa
# solo la marca.
MARCAS = {"samsung", "xiaomi", "redmi", "poco", "motorola", "moto", "huawei", "honor", "oppo", "vivo", "realme",
          "zte", "nokia", "google", "oneplus", "apple", "lg", "sony", "tecno", "infinix", "itel", "alcatel", "tcl",
          "lenovo", "asus", "nothing", "blu", "hmd", "lge"}

TABLAS_CON_PAQUETE = {"apps_part", "apps_hora_part"}
# Lo que no es una tabla: la hora de la extracción y los umbrales.
SUELTOS = {"extraido_en": str, "catalogo_desde": str, "parametros": dict}

# Cada columna de texto tiene una forma cerrada: un texto que no la cumple, o una
# columna de texto sin formato aquí, detiene la extracción. Así un texto libre
# (un nombre, un DNI, una coordenada) no puede viajar en ninguna columna, en la
# forma que sea: la segunda capa de abajo ya no hace falta para eso.
_FECHA = r"\d{4}-\d{2}-\d{2}"
_INSTANTE = _FECHA + r"T\d{2}:\d{2}:\d{2}(\.\d{1,6})?([+-]\d{2}:\d{2}|Z)"
_ENUM = r"[a-z_]{1,30}"
FORMATOS: dict[str, re.Pattern] = {k: re.compile(v) for k, v in {
    "codigo": r"P\d{2,4}|\?",  # el check de la 0001 admite P01…P9999
    "dia": _FECHA, "creado": _FECHA, "inicio": _FECHA, "catalogo_desde": _FECHA,
    "extraido_en": _INSTANTE, "ocurrido": _INSTANTE, "recibido": _INSTANTE, "primero": _INSTANTE,
    "ultimo_guardado": _INSTANTE,
    "modelo_celular": r"[A-Z][a-z]{1,15}",  # la marca, ya reducida por marca()
    "flavor": _ENUM, "actividad": _ENUM, "transicion": _ENUM, "red": _ENUM, "origen": _ENUM + r"|\?",
    "categoria": _ENUM, "escenario": r"[A-Z]",
    "valor": r"[a-z0-9_+\-]{1,30}",  # perfil: 18-24, 1026_2500, prefiero_no_responder
    "tipo": r"pe\.uni\.contextapp(\.[a-z_]+)+(\.v\d{1,2})?|" + _ENUM,  # tipo de evento, o de lugar (casa, otro…)
    "paquete": r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+",  # com.UCMobile.intl; y además en el catálogo
    "nombre": r"[\w .&'+\-()]{1,60}",  # app del catálogo, p. ej. «X (Twitter)»: lo fija una migración
    "base": r"\d+(\.\d+)? (bytes|kB|MB|GB|TB|PB)",
    "estado": r"casa|trabajo|otro_lugar|parada|transito|sin_ubicacion",
    # Del modelo: la corrida de ml/ y la prueba de campo.
    "corte": _FECHA, "publicado": _FECHA, "estado_muestra": _ENUM, "motivo": r"[a-z0-9_;]{1,80}",
    "corrida": r"control|ensayo|oficial",  # extraer.CORRIDAS
    "grupo": r"T|LT|LTM", "algoritmo": _ENUM, "conjunto": _ENUM, "calibracion": _ENUM,
    "modo": _ENUM, "nivel": _ENUM,
    # La regla de solo ubicación: en qué aperturas se mide y qué hace sin GPS (pedir PIN o dejar pasar).
    "aperturas": r"todas|criticas", "variante": r"pin|acepta",
    # Nombre de una variable del modelo (features.nombres) o de un bloque (T, L, M).
    "variable": r"[TLM]|[a-z][a-z0-9_]{1,40}",
    # Las dos variables de un par de la correlación: siempre variables, nunca un bloque.
    "variable_a": r"[a-z][a-z0-9_]{1,40}", "variable_b": r"[a-z][a-z0-9_]{1,40}",
    # 2026-11-27-criticas-ltm-24bdf80 o ensayo-…: la fecha del corte, el grupo y 7 del commit.
    "version": r"(ensayo-)?\d{4}-\d{2}-\d{2}(-[a-z]+)?-(t|lt|ltm)-[0-9a-f]{7}",
}.items()}
# Cómo se nombra cada corrida de ml/ (extraer.CORRIDAS) en el PDF y en el cuaderno, que dicen lo mismo.
TITULO_MODELO = {"control": "Resultados preliminares del modelo", "ensayo": "Resultados provisionales del modelo",
                 "oficial": "Resultados del modelo"}
NOMBRE_CORRIDA = {"control": "de la corrida de control", "ensayo": "del ensayo",
                  "oficial": "de la corrida oficial"}
# Columnas que solo pueden ser texto: un número o un booleano esquivaría FORMATOS (que mira el texto).
TEXTO_OBLIGATORIO: dict[str, set[str]] = {"modelos_corrida": {"corte", "estado_muestra", "corrida"}}
# Donde una columna significa otra cosa: en alertas, «codigo» es el tipo de alerta.
FORMATOS_POR_TABLA: dict[tuple[str, str], re.Pattern] = {("alertas", "codigo"): re.compile(_ENUM)}

# Segunda capa, sobre el texto de cada valor permitido.
# Con guiones, guiones bajos, espacios o dos puntos entre los bloques.
UUID = re.compile(r"[0-9a-f]{8}[-_ :]?[0-9a-f]{4}[-_ :]?[0-9a-f]{4}[-_ :]?[0-9a-f]{4}[-_ :]?[0-9a-f]{12}", re.IGNORECASE)
# 32 o más hexadecimales seguidos, aunque vayan pegados a otras letras: un UUID
# sin guiones o el hash (sha256) de una app.
HEX_LARGO = re.compile(r"[0-9a-f]{32,}", re.IGNORECASE)
CORREO = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Una coordenada del Perú escrita como texto, con cualquier separador.
COORD_TEXTO = re.compile(r"[-−]\d{1,2}[.,]\d{3,}\D{1,5}[-−]\d{2,3}[.,]\d{3,}")

CATEGORIAS = {"redes": "Redes sociales", "mensajeria": "Mensajería", "otro": "Otras",
              "productividad": "Productividad", "navegador": "Navegador",
              "entretenimiento": "Entretenimiento", "correo": "Correo",
              "billetera": "Billetera digital", "transporte": "Transporte", "banca": "Banca",
              "pagos": "Pagos", "autenticador": "Autenticador", "compras": "Compras",
              "utilidades": "Utilidades"}
ACTIVIDADES = {"quieto": "Quieto", "a_pie": "A pie", "en_vehiculo": "En vehículo",
               "desconocida": "Desconocida"}


def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s[:10])


def fin_de(inicio: dt.date) -> dt.date:
    """Último día de recolección: el día 30, o el tope si llega antes."""
    return min(inicio + dt.timedelta(days=DIAS_RECOLECCION - 1), TOPE)


def en_lima(ahora: dt.datetime) -> dt.datetime:
    """Los días se cuentan en hora de Lima: en UTC, el día de un limeño se corta a las 19:00."""
    if ahora.tzinfo is None:
        raise ValueError("ahora tiene que llevar zona horaria")
    return ahora.astimezone(LIMA)


def estado_envio(horas: float | None, P: dict, terminado: bool) -> str:
    """«terminó» manda: después de su día 30 el celular deja de enviar a propósito."""
    if terminado:
        return "terminó"
    if horas is None:
        return "sin datos"
    if horas < P["horas_atencion"]:
        return "al día"
    return "atención" if horas < P["horas_sin_envio"] else "sin enviar"


def marca(modelo) -> str:
    """La marca del celular si es una conocida (MARCAS), o «Otra»."""
    primera = str(modelo).split()[0].lower() if str(modelo).split() else ""
    return primera.capitalize() if primera in MARCAS else "Otra"


def anonimizar(datos: dict) -> dict:
    """Cambia el UUID por el código Pxx y comprueba que no quede nada identificable.

    Se aplica en extraer.py antes de escribir datos.json. Si queda una tabla o
    una columna fuera de ESQUEMA, o un texto con forma de UUID, hash, correo o
    coordenada, falla: es preferible no tener reporte a subir un archivo con
    datos personales.

    Un paquete que no está en el catálogo pasa a nulo (en el reporte cuenta como
    «Fuera del catálogo»): el servidor no exige que esté, porque el celular
    decide con su copia del catálogo, y el celular nunca es autoridad sobre la
    privacidad. Así no sale el nombre de una app de salud, religión o citas.
    """
    codigos = {p["id"]: p["codigo"] for p in datos["participantes"] if "id" in p}
    catalogo = {r.get("paquete") for r in datos.get("catalogo") or [] if isinstance(r, dict)}
    for k, v in datos.items():
        if isinstance(v, list):
            for fila in v:
                if not isinstance(fila, dict):
                    continue
                if "id" in fila:
                    i = fila.pop("id")
                    if k != "participantes":
                        fila["codigo"] = codigos.get(i, "?")
                if k in TABLAS_CON_PAQUETE and fila.get("paquete") not in catalogo:
                    fila["paquete"] = None
                if k == "participantes" and fila.get("modelo_celular") is not None:
                    fila["modelo_celular"] = marca(fila["modelo_celular"])
                # La versión la escribe el participante por RPC (texto libre de 40, que
                # puede llevar dígitos de un DNI o una coordenada): el reporte solo
                # necesita saber si hay un consentimiento vigente.
                if k == "participantes" and "consentimiento" in fila:
                    fila["consentimiento"] = bool(fila["consentimiento"])
    revisar_privacidad(datos)
    return datos


def barra_gantt(inicio: dt.date, hoy: dt.date) -> dict:
    """La barra de cada participante en el Gantt: días totales (30 o hasta el tope), hechos y de simulacro."""
    fin = fin_de(inicio)
    total = (fin - inicio).days + 1
    hecho = max(0, min(total, (hoy - inicio).days + 1))
    primero = max(inicio, SIMULACROS)
    return {"fin": fin, "total": total, "hecho": hecho, "simulacro": max(0, (fin - primero).days + 1),
            "etiqueta": f"día {hecho} de {total}"}


def revisar_privacidad(datos: dict) -> None:
    """Lista blanca de tablas y columnas (ESQUEMA), valores sueltos, y nada con forma de UUID, hash, correo o coordenada."""
    def texto(v, ruta, columna, tabla=None):
        if not isinstance(v, str):
            return
        formato = FORMATOS_POR_TABLA.get((tabla, columna)) or FORMATOS.get(columna)
        if formato is None or not formato.fullmatch(v):
            raise ValueError(f"{ruta}: el texto no tiene la forma permitida para «{columna}» (FORMATOS)")
        if UUID.search(v) or HEX_LARGO.search(v):
            raise ValueError(f"datos.json no puede llevar un UUID ni un hash ({ruta})")
        if CORREO.search(v):
            raise ValueError(f"datos.json no puede llevar un correo ({ruta})")
        if COORD_TEXTO.search(v):
            raise ValueError(f"datos.json no puede llevar coordenadas ({ruta})")

    if not isinstance(datos, dict):
        raise ValueError("datos.json tiene que ser un objeto")
    for tabla, filas in datos.items():
        if tabla in SUELTOS:
            if not isinstance(filas, SUELTOS[tabla]):
                raise ValueError(f"datos.{tabla} no tiene el tipo esperado")
            if tabla == "parametros":
                if set(filas) - set(PARAMETROS) or any(type(v) not in (str, int, float) for v in filas.values()):
                    raise ValueError("datos.parametros solo puede llevar los umbrales de PARAMETROS")
                for k, v in filas.items():
                    texto(v, f"datos.parametros.{k}", k)
            else:
                texto(filas, f"datos.{tabla}", tabla)
            continue
        if tabla not in ESQUEMA:
            raise ValueError(f"datos.json no puede llevar la tabla «{tabla}»: agregarla a ESQUEMA si es a propósito")
        if not isinstance(filas, list):
            raise ValueError(f"datos.{tabla} tiene que ser una lista de filas")
        for i, fila in enumerate(filas):
            if not isinstance(fila, dict):
                raise ValueError(f"datos.{tabla}[{i}] tiene que ser una fila (objeto)")
            for k, v in fila.items():
                ruta = f"datos.{tabla}[{i}].{k}"
                if k not in ESQUEMA[tabla]:
                    raise ValueError(f"{ruta}: la columna «{k}» no está en ESQUEMA")
                if v is not None and type(v) not in (str, int, float, bool):
                    raise ValueError(f"{ruta}: solo se permiten valores sueltos, no {type(v).__name__}")
                if k in TEXTO_OBLIGATORIO.get(tabla, ()) and not isinstance(v, str):
                    raise ValueError(f"{ruta}: tiene que ser texto (TEXTO_OBLIGATORIO)")
                if tabla in SIN_NEGATIVOS and type(v) in (int, float) and not (math.isfinite(v) and v >= 0):
                    raise ValueError(f"{ruta}: en una tabla calculada con coordenadas, un número negativo o no "
                                     "finito puede ser una coordenada (SIN_NEGATIVOS)")
                texto(v, ruta, k, tabla)


def parametros(env: Mapping[str, str]) -> dict:
    """Lee los umbrales REPORTE_* del entorno; sin valor, usa el de PARAMETROS.

    Falla con un mensaje claro si un valor no tiene sentido, antes de consultar
    ninguna base: un reporte con un umbral mal escrito saldría con estados falsos.
    """
    out: dict[str, object] = {}
    for clave, (var, defecto) in PARAMETROS.items():
        texto = (env.get(var) or "").strip()
        try:
            if not texto:
                out[clave] = defecto
            elif isinstance(defecto, str):
                out[clave] = dt.date.fromisoformat(texto).isoformat()
            else:
                out[clave] = float(texto)
                if not math.isfinite(out[clave]):
                    raise ValueError
        except ValueError:
            raise ValueError(f"{var}={texto!r} no es válido en infra/.env") from None
    validar(out, "infra/.env")
    return out


def validar(P: dict, origen: str) -> None:
    a, s = P.get("horas_atencion"), P.get("horas_sin_envio")
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (a, s)):
        raise ValueError(f"En {origen}, horas_atencion y horas_sin_envio tienen que ser números (hay {a!r} y {s!r})")
    if not 0 < a < s:
        raise ValueError(f"En {origen} debe cumplirse 0 < REPORTE_HORAS_ATENCION < REPORTE_HORAS_SIN_ENVIO "
                         f"(hay {a:g} y {s:g})")
    try:
        desde = dt.date.fromisoformat(str(P.get("catalogo_desde")))
    except ValueError:
        raise ValueError(f"En {origen}, catalogo_desde={P.get('catalogo_desde')!r} no es una fecha AAAA-MM-DD") from None
    if desde > dt.datetime.now(LIMA).date():
        raise ValueError(f"En {origen}, REPORTE_CATALOGO_DESDE={desde} es una fecha futura")


def parametros_de(D: dict) -> dict:
    """Los umbrales con que se extrajo D (un datos.json anterior al 11/11 no los trae)."""
    P = parametros({})
    if D.get("catalogo_desde"):
        P["catalogo_desde"] = D["catalogo_desde"]
    P.update({k: v for k, v in (D.get("parametros") or {}).items() if v is not None})
    validar(P, "datos.json")
    return P


def activos(D: dict) -> list[dict]:
    """Participantes con día 1 fijado y sin retirarse, ordenados por código."""
    out = []
    for p in D["participantes"]:
        if p["inicio"] and not p["retirado"]:
            q = dict(p)
            q["inicio"] = d(p["inicio"]) if isinstance(p["inicio"], str) else p["inicio"]
            out.append(q)
    return sorted(out, key=lambda p: p["codigo"])


def cobertura(D: dict, codigos: list[str], inicio: dict[str, dt.date], ahora: dt.datetime) -> dict:
    """Matriz de cobertura diaria y resumen por participante.

    La cobertura acumulada se cuenta solo en días completos, como las alertas
    (infra/README → «El panel de cobertura»): sin el día 1, que empieza a medio
    día, y sin hoy ni ayer, porque los eventos llegan en tandas y esos días
    todavía se están llenando.
    """
    ahora = en_lima(ahora)
    hoy = ahora.date()
    ventanas_hoy = max(1, (ahora.hour * 60 + ahora.minute) // 15)
    cob: dict[str, dict] = collections.defaultdict(dict)
    for r in D["cobertura"]:
        cob[r["codigo"]][d(r["dia"])] = r
    dia0 = min([*inicio.values(), *(d(r["dia"]) for r in D["cobertura"])], default=hoy)
    dias = [dia0 + dt.timedelta(days=i) for i in range((hoy - dia0).days + 1)]
    matriz = np.full((len(codigos), len(dias)), np.nan)
    ultimo_completo = hoy - dt.timedelta(days=2)
    resumen = {}
    for i, c in enumerate(codigos):
        fin = fin_de(inicio[c])
        esperadas = vistas = dias_con = vacios = 0
        for j, dia in enumerate(dias):
            r = cob[c].get(dia)
            esp = ventanas_hoy if dia == hoy else 96
            dentro = inicio[c] <= dia <= fin
            if r and r["ventanas"] > 0:
                matriz[i, j] = min(1.0, r["ventanas"] / esp)
            elif dentro:
                matriz[i, j] = 0.0
            if dentro:
                tiene = bool(r and r["ventanas"] > 0)
                dias_con += tiene
                vacios += (not tiene) and dia < hoy
            if inicio[c] < dia <= min(ultimo_completo, fin):
                esperadas += 96
                vistas += min(96, r["ventanas"]) if r else 0
        # Para validez entra el día 1 y se cierra en la víspera del corte (hora de Lima).
        hasta = min(fin, hoy - dt.timedelta(days=1))
        dias_plazo = max(0, (hasta - inicio[c]).days + 1)
        ventanas = [r["ventanas"] for dia, r in cob[c].items() if inicio[c] <= dia <= hasta]
        dias_validez = sum(v > 0 for v in ventanas)
        vistas_validez = sum(ventanas)
        resumen[c] = {"cobertura": vistas / esperadas if esperadas else None,
                      "dias_validez": dias_validez,
                      "cobertura_validez": vistas_validez / (96 * dias_plazo) if dias_plazo else None,
                      "cumple": dias_validez >= 20 and vistas_validez * 10 >= 7 * 96 * dias_plazo,
                      "cumple_original": dias_validez >= 28 and vistas_validez * 10 >= 7 * 96 * 30,
                      "completos": esperadas // 96, "dias_con": dias_con, "dias_vacios": vacios,
                      "dia": (min(hoy, fin) - inicio[c]).days + 1, "fin": fin, "terminado": hoy > fin}
    return {"cob": cob, "dia0": dia0, "dias": dias, "matriz": matriz, "resumen": resumen,
            "ultimo_completo": ultimo_completo}


def _mediana(v) -> float | None:
    return float(np.median(v)) if len(v) else None


def nombres_catalogo(D: dict) -> dict[str, str]:
    """paquete → nombre. TikTok tiene dos paquetes y un solo nombre."""
    return {r["paquete"]: r["nombre"] for r in D.get("catalogo", [])}


def calcular(D: dict, ahora: dt.datetime) -> dict:
    """Todo lo que se dibuja o se tabula por participante."""
    ahora = en_lima(ahora)
    hoy = ahora.date()
    act = activos(D)
    codigos = [p["codigo"] for p in act]
    inicio = {p["codigo"]: p["inicio"] for p in act}
    C = cobertura(D, codigos, inicio, ahora)
    nombre = nombres_catalogo(D)
    P = parametros_de(D)
    desde = d(P["catalogo_desde"])

    fin = {c: fin_de(inicio[c]) for c in codigos}

    def completo(c: str, dia: dt.date) -> bool:
        # Días completos para promedios diarios: sin el día 1, ni hoy, ni después del día 30.
        return inicio[c] < dia < hoy and dia <= fin[c]

    # ---- uso por día y por hora
    dia_uso: dict[str, dict[dt.date, list[int]]] = collections.defaultdict(dict)
    for r in D.get("usos_dia_part", []):
        dia_uso[r["codigo"]][d(r["dia"])] = [r["n"], r["criticas"], r["segundos"] or 0]
    hora = {c: np.zeros(24) for c in codigos}
    hora_crit = {c: np.zeros(24) for c in codigos}
    dow_hora = {c: np.zeros((7, 24)) for c in codigos}
    for r in D.get("usos_hora_part", []):
        c = r["codigo"]
        if c not in hora:
            continue
        hora[c][r["hora"]] += r["n"]
        hora_crit[c][r["hora"]] += r["criticas"]
        dow_hora[c][r["dow"] - 1, r["hora"]] += r["n"]

    # ---- uso por app (solo desde que existe el catálogo de apps comunes)
    apps: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    apps_seg: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    apps_crit: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    for r in D.get("apps_part", []):
        c = r["codigo"]
        if c not in apps or not r["desde_catalogo"]:
            continue
        n = nombre.get(r["paquete"], FUERA) if r["paquete"] else FUERA
        apps[c][n] += r["n"]
        apps_seg[c][n] += r["segundos"] or 0
        apps_crit[c][n] += r["criticas"]
    apps_hora: dict[str, dict[str, np.ndarray]] = {c: {} for c in codigos}
    for r in D.get("apps_hora_part", []):
        c = r["codigo"]
        if c not in apps_hora:
            continue
        n = nombre.get(r["paquete"], FUERA)
        apps_hora[c].setdefault(n, np.zeros(24))[r["hora"]] += r["n"]
    # Días con aperturas desde que hay catálogo (los mismos que suma apps_part,
    # hoy incluido), para pasar el uso por app a «por día».
    dias_catalogo = {c: max(1, len([x for x in dia_uso[c] if x >= desde])) for c in codigos}

    categorias: dict[str, collections.Counter] = {c: collections.Counter() for c in codigos}
    for r in D.get("categoria_part", []):
        if r["codigo"] in categorias:
            categorias[r["codigo"]][r["categoria"]] += r["n"]

    # ---- contexto
    gps_ap = collections.defaultdict(lambda: {True: [0, 0], False: [0, 0]})
    for r in D.get("gps_en_aperturas", []):
        gps_ap[r["codigo"]][r["es_critica"]][0] += r["aperturas"]
        gps_ap[r["codigo"]][r["es_critica"]][1] += r["con_gps"]
    gps_dia = collections.defaultdict(list)
    for r in D.get("ubicaciones_dia", []):
        c, dia = r["codigo"], d(r["dia"])
        if c in inicio and completo(c, dia):
            gps_dia[c].append(r["n"])
    cel = collections.defaultdict(list)
    for r in D.get("celular", []):
        c, dia = r["codigo"], d(r["dia"])
        if c in inicio and completo(c, dia):
            cel[c].append(r)
    lugares = collections.defaultdict(collections.Counter)
    for r in D.get("lugares", []):
        lugares[r["codigo"]][r["tipo"]] += r["n"]
    paradas = collections.defaultdict(list)
    for r in D.get("paradas_dia", []):
        c = r["codigo"]
        if c in inicio and completo(c, d(r["dia"])):
            paradas[c].append(r["paradas"])
    mov = collections.defaultdict(collections.Counter)
    for r in D.get("movimiento_part", []):
        mov[r["codigo"]][r["actividad"]] += r["n"]
    ses = collections.defaultdict(list)
    for s in D.get("sesiones", []):
        ses[s["codigo"]].append(s)
    simul = collections.defaultdict(collections.Counter)
    for r in D.get("simulacros_part", []):
        simul[r["codigo"]][r["escenario"]] += r["n"]
    distintas = {r["codigo"]: r["apps"] for r in D.get("apps_distintas", [])}
    ultimo = {r["codigo"]: dt.datetime.fromisoformat(r["recibido"]) for r in D.get("ultimo_envio", [])}

    # ---- movilidad: solo días completos con GPS en MIN_HORAS_GPS horas o más.
    # El estado por hora usa esos mismos días, para que «% en casa» y los
    # kilómetros hablen de los mismos días.
    mov_dias: dict[str, list[dict]] = collections.defaultdict(list)
    for r in D.get("movilidad_dia", []):
        c = r["codigo"]
        if c in inicio and completo(c, d(r["dia"])) and r["horas_gps"] >= MIN_HORAS_GPS:
            mov_dias[c].append(r)
    validos = {c: {d(r["dia"]) for r in mov_dias[c]} for c in codigos}
    estado_hora = {c: np.zeros((24, len(ESTADOS))) for c in codigos}
    for r in D.get("estado_hora", []):
        c = r["codigo"]
        if c in estado_hora and d(r["dia"]) in validos[c] and r["estado"] in ESTADOS:
            estado_hora[c][r["hora"], ESTADOS.index(r["estado"])] += r["n"]
    # Las aperturas, del día 1 al último (hoy incluido): el lugar de cada una no
    # depende de que el día tenga GPS todo el día, sino de un punto en sus 15 min
    # previos. Las de antes del día 1 (la app guarda lo de antes del primer envío)
    # o después del día 30 no cuentan.
    ap_lugar = {c: {True: np.zeros(len(LUGAR_APERTURA)), False: np.zeros(len(LUGAR_APERTURA))} for c in codigos}
    for r in D.get("aperturas_lugar", []):
        c = r["codigo"]
        if c in ap_lugar and inicio[c] <= d(r["dia"]) <= fin[c] and r["estado"] in _GRUPO_APERTURA:
            ap_lugar[c][bool(r["es_critica"])][_GRUPO_APERTURA[r["estado"]]] += r["n"]

    def en_habitual(v: np.ndarray) -> float | None:
        """De las aperturas con ubicación, la parte en un lugar habitual (casa u otro); None si son pocas."""
        con_ubicacion = v[:3].sum()
        return float(v[:2].sum() / con_ubicacion) if con_ubicacion >= MIN_APERTURAS_UBICADAS else None

    filas = {}
    for c in codigos:
        R = C["resumen"][c]
        du = dia_uso[c]
        comp = [v for x, v in du.items() if completo(c, x)]
        total = sum(v[0] for v in du.values())
        crit = sum(v[1] for v in du.values())
        s_c = [s for s in ses[c] if s.get("dia") and completo(c, d(s["dia"]))]
        dur = [s["duracion_s"] / 60 for s in ses[c]]
        nap = [s["apps_abiertas"] or 0 for s in ses[c]]
        t_gps = gps_ap[c][True][0] + gps_ap[c][False][0]
        con_gps = gps_ap[c][True][1] + gps_ap[c][False][1]
        ct = gps_ap[c][True]
        h = hora[c]
        n_cat = sum(v for k, v in apps[c].items() if k != FUERA)
        n_app = sum(apps[c].values())
        top = [k for k, _ in apps[c].most_common() if k != FUERA][:2]
        horas = (ahora - ultimo[c]).total_seconds() / 3600 if c in ultimo else None
        estado = estado_envio(horas, P, R["terminado"])
        mov_c = mov[c]
        md = mov_dias[c]
        eh = estado_hora[c].sum(axis=0)
        filas[c] = {
            "codigo": c,
            "inicio": inicio[c],
            "fin": fin[c],
            "dias_total": (fin[c] - inicio[c]).days + 1,  # 30, o menos si el tope del 02/12 corta antes
            "terminado": R["terminado"],
            "dia": R["dia"],
            "dias_con": R["dias_con"],
            "dias_vacios": R["dias_vacios"],
            "cobertura": R["cobertura"],
            "horas_sin_envio": horas,
            "estado": estado,
            "gps_dia": _mediana(gps_dia[c]),
            "celular_dia": _mediana([r["muestras"] for r in cel[c]]),
            "bateria": float(np.mean([r["bateria"] for r in cel[c]])) if cel[c] else None,
            "cargando": float(np.mean([r["cargando"] for r in cel[c]])) if cel[c] else None,
            "ahorro": float(np.mean([r["ahorro"] for r in cel[c]])) if cel[c] else None,
            "aperturas": total,
            "criticas": crit,
            "pct_criticas": crit / total if total else None,
            "aperturas_dia": float(np.mean([v[0] for v in comp])) if comp else None,
            "minutos_dia": float(np.mean([v[2] for v in comp])) / 60 if comp else None,
            "apps_distintas": distintas.get(c, 0),
            "pct_con_nombre": n_cat / n_app if n_app else None,
            "app_top": top[0] if top else "—",
            "apps_top": ", ".join(top) if top else "—",
            "sesiones": len(ses[c]),
            "sesiones_dia": (len(s_c) / len({s["dia"] for s in s_c})) if s_c else None,
            "sesion_mediana_min": _mediana(dur),
            "apps_por_sesion": _mediana(nap),
            "pct_sesiones_criticas": (float(np.mean([(s["apps_criticas_abiertas"] or 0) > 0 for s in ses[c]]))
                                      if ses[c] else None),
            "hora_pico": int(np.argmax(h)) if h.sum() else None,
            "pct_noche": float(h[0:6].sum() / h.sum()) if h.sum() else None,
            "pct_gps": con_gps / t_gps if t_gps else None,
            "pct_gps_criticas": ct[1] / ct[0] if ct[0] else None,
            "casa": lugares[c].get("casa", 0) > 0,
            "trabajo": lugares[c].get("trabajo", 0),
            "otros_lugares": sum(v for k, v in lugares[c].items() if k not in ("casa", "trabajo")),
            "paradas_dia": _mediana(paradas[c]),
            "actividad_top": mov_c.most_common(1)[0][0] if mov_c else None,
            "cambios_actividad": sum(mov_c.values()),
            "simulacros_a": simul[c].get("A", 0),
            "simulacros_b": simul[c].get("B", 0),
            # Movilidad: medianas por día con GPS suficiente.
            "dias_movilidad": len(md),
            "km_dia": _mediana([r["km"] for r in md]),
            "radio_km": _mediana([r["radio_m"] / 1000 for r in md]),
            "lugares_dia": _mediana([r["lugares"] for r in md]),
            "entropia": _mediana([r["entropia"] for r in md if r["entropia"] is not None]),
            "pct_casa": float(eh[ESTADOS.index("casa")] / eh.sum()) if eh.sum() else None,
            "pct_transito": float(eh[ESTADOS.index("transito")] / eh.sum()) if eh.sum() else None,
            "pct_habitual": en_habitual(ap_lugar[c][True] + ap_lugar[c][False]),
            "pct_habitual_criticas": en_habitual(ap_lugar[c][True]),
            "criticas_ubicadas": int(ap_lugar[c][True][:3].sum()),
        }

    # Días completos con datos de cada día de la semana, para promediar por hora.
    dias_semana = {c: np.zeros(7) for c in codigos}
    dias_con_uso = {c: 0 for c in codigos}
    for c in codigos:
        for dia, r in C["cob"][c].items():
            if r["eventos"] > 0 and dia < hoy:
                dias_semana[c][dia.isoweekday() - 1] += 1
        dias_con_uso[c] = len([x for x in dia_uso[c] if x < hoy and x <= fin[c]])

    return {
        "ahora": ahora, "hoy": hoy, "codigos": codigos, "inicio": inicio, "fin": fin, "cobertura": C,
        "filas": filas, "dia_uso": dia_uso, "hora": hora, "hora_crit": hora_crit, "dow_hora": dow_hora,
        "dias_con_uso": dias_con_uso, "dias_semana": dias_semana,
        "apps": apps, "apps_seg": apps_seg, "apps_crit": apps_crit, "apps_hora": apps_hora,
        "dias_catalogo": dias_catalogo, "categorias": categorias, "catalogo_desde": desde,
        "parametros": P, "estado_hora": estado_hora, "aperturas_lugar": ap_lugar,
        "sin_inicio": sorted(p["codigo"] for p in D["participantes"]
                             if p["consentimiento"] and not p["inicio"] and not p["retirado"]),
    }


def apps_globales(M: dict, n: int = 12) -> list[str]:
    """Las n apps del catálogo con más aperturas en total (orden fijo)."""
    total = collections.Counter()
    for c in M["codigos"]:
        for k, v in M["apps"][c].items():
            if k != FUERA:
                total[k] += v
    return [k for k, _ in total.most_common(n)]


def matriz_apps(M: dict, apps: list[str]) -> np.ndarray:
    """Participante × app: % de sus aperturas (desde el catálogo), + «Fuera del catálogo»."""
    cols = apps + [FUERA]
    m = np.full((len(M["codigos"]), len(cols)), np.nan)
    for i, c in enumerate(M["codigos"]):
        tot = sum(M["apps"][c].values())
        if tot:
            for j, a in enumerate(cols):
                m[i, j] = M["apps"][c].get(a, 0) / tot
    return m


def matriz_horas(M: dict) -> np.ndarray:
    """Participante × hora: % de sus aperturas en cada hora."""
    m = np.full((len(M["codigos"]), 24), np.nan)
    for i, c in enumerate(M["codigos"]):
        h = M["hora"][c]
        if h.sum():
            m[i] = h / h.sum()
    return m


def apps_por_hora(M: dict, apps: list[str], codigos: list[str] | None = None) -> np.ndarray:
    """App × hora: % de las aperturas de cada app en cada hora (fila = 100 %)."""
    m = np.zeros((len(apps), 24))
    for c in codigos or M["codigos"]:
        for i, a in enumerate(apps):
            if a in M["apps_hora"][c]:
                m[i] += M["apps_hora"][c][a]
    tot = m.sum(axis=1, keepdims=True)
    return np.divide(m, tot, out=np.full_like(m, np.nan), where=tot > 0)


def uso_apps_global(M: dict, apps: list[str]) -> tuple[list[float], list[float]]:
    """Aperturas y minutos por día de cada app, promediados entre participantes."""
    ap, mi = [], []
    for a in apps:
        ap.append(float(np.mean([M["apps"][c].get(a, 0) / M["dias_catalogo"][c] for c in M["codigos"]])))
        mi.append(float(np.mean([M["apps_seg"][c].get(a, 0) / 60 / M["dias_catalogo"][c]
                                 for c in M["codigos"]])))
    return ap, mi


def matriz_estados(M: dict, c: str) -> np.ndarray:
    """Hora × ESTADOS de un participante: parte de sus puntos en cada estado (cada hora con datos suma 1)."""
    m = M["estado_hora"][c]
    tot = m.sum(axis=1, keepdims=True)
    return np.divide(m, tot, out=np.full_like(m, np.nan), where=tot > 0)


def reparto_aperturas(M: dict, solo_criticas: bool) -> np.ndarray:
    """Participante × LUGAR_APERTURA: parte de sus aperturas (o solo las críticas) en cada lugar."""
    m = np.full((len(M["codigos"]), len(LUGAR_APERTURA)), np.nan)
    for i, c in enumerate(M["codigos"]):
        v = M["aperturas_lugar"][c][True] + (0 if solo_criticas else M["aperturas_lugar"][c][False])
        if v.sum():
            m[i] = v / v.sum()
    return m


def datos_ficha(M: dict, c: str, n_apps: int = 8, n_horas: int = 6) -> dict:
    """Argumentos de graficos.ficha() para un participante."""
    hoy, ini = M["hoy"], M["inicio"][c]
    dias = [ini + dt.timedelta(days=i) for i in range((min(hoy, M["fin"][c]) - ini).days + 1)]
    du = M["dia_uso"][c]
    n_dias = max(1, M["dias_con_uso"][c])
    dc = M["dias_catalogo"][c]
    top = M["apps"][c].most_common(n_apps)
    nombradas = [k for k, _ in M["apps"][c].most_common() if k != FUERA][:n_horas]
    return {
        "codigo": c, "dias": dias, "dia1": ini,
        "aperturas": [du.get(x, [0, 0, 0])[0] for x in dias],
        "criticas": [du.get(x, [0, 0, 0])[1] for x in dias],
        "hora": M["hora"][c] / n_dias, "hora_crit": M["hora_crit"][c] / n_dias,
        "apps": [(k, v / dc, M["apps_seg"][c][k] / 60 / dc) for k, v in top],
        "apps_h": (nombradas, apps_por_hora(M, nombradas, [c])),
    }


# ------------------------------------------------------------------ modelo

GRUPOS = ("T", "LT", "LTM")
ALGORITMOS = {"bosque": "Bosque aleatorio", "mlp": "MLP", "regresion_logistica": "Regresión logística",
              "arbol": "Árbol de decisión", "isolation_forest": "Isolation Forest", "knn": "kNN",
              "autoencoder": "Autoencoder"}
SUPERVISADOS = {"bosque", "mlp", "regresion_logistica", "arbol"}


def _media(v: list[float]) -> float | None:
    v = [x for x in v if x is not None and math.isfinite(x)]
    return float(np.mean(v)) if v else None


def _desviacion(v: list[float]) -> float | None:
    """Como pandas (ddof=1): entre participantes. Con uno solo no hay dispersión."""
    v = [x for x in v if x is not None and math.isfinite(x)]
    return float(np.std(v, ddof=1)) if len(v) > 1 else None


def resumen_modelos(D: dict) -> dict | None:
    """Los resultados de la última corrida de ml/ (control, ensayo u oficial), o None si no hay.

    Todo sobre la prueba con impostores cruzados (los simulacros A y B se reportan
    aparte, nunca promediados con ella). La media de cada celda es entre dueños
    válidos, como en ml/: un resultado por participante, no por apertura.
    """
    corrida = D.get("modelos_corrida") or []
    if not corrida:
        return None
    validez = sorted(D.get("modelos_validez") or [], key=lambda r: (-(r["cobertura"] or 0), r["codigo"]))
    seleccion = D.get("modelos_seleccion") or []
    estado = corrida[0]["estado_muestra"]
    validos = [r["codigo"] for r in validez if r["valido"]]
    # Las medias son de los dueños válidos. Una corrida exploratoria (o una sin validez.csv)
    # mide como dueños a otros: ahí cuentan los que tienen modelo elegido, y el PDF lo dice.
    duenos = set(validos) if estado == "validez_plan" and validez else {s["codigo"] for s in seleccion}
    metricas = [r for r in D.get("modelos_metricas") or [] if r["codigo"] in duenos]
    prueba = [r for r in metricas if r["conjunto"] == "prueba_cruzados"]
    celdas: dict[tuple[str, str], list[float]] = collections.defaultdict(list)
    for r in prueba:
        celdas[(r["algoritmo"], r["grupo"])].append(r["auc_roc"])
    calor = {k: _media(v) for k, v in celdas.items()}
    # Ordenados por su mejor AUC (con lugar): el ganador arriba.
    algoritmos = sorted({a for a, _ in calor}, key=lambda a: (
        -max((calor.get((a, g)) or 0) for g in GRUPOS), a))
    media_grupo = {g: _media([r["auc_roc"] for r in prueba if r["grupo"] == g]) for g in GRUPOS}
    mejor = algoritmos[0] if algoritmos else None

    def fila(codigo, grupo, algoritmo, conjunto):
        return next((r for r in metricas if (r["codigo"], r["grupo"], r["algoritmo"], r["conjunto"])
                     == (codigo, grupo, algoritmo, conjunto)), None)

    elegidos = []
    for s in sorted(seleccion, key=lambda r: r["codigo"]):
        elegidos.append({**s, "prueba": fila(s["codigo"], s["grupo"], s["algoritmo"], "prueba_cruzados"),
                         "validacion": fila(s["codigo"], s["grupo"], s["algoritmo"], "validacion")})
    en_prueba = [e["prueba"] for e in elegidos if e["prueba"]]
    resumen = {m: (_media([r[m] for r in en_prueba]), _desviacion([r[m] for r in en_prueba]))
               for m in ("auc_roc", "auc_pr", "eer", "far_medio", "frr_medio", "far_alto", "frr_alto")}
    # Las mismas cifras que las figuras de ml/ (analisis/prueba_cruzados_*.png): media y
    # desviación entre dueños de cada algoritmo y grupo, no solo la del modelo elegido.
    por_metrica = {m: {(a, g): (_media(v := [r.get(m) for r in prueba if (r["algoritmo"], r["grupo"]) == (a, g)]),
                                _desviacion(v))
                       for a in algoritmos for g in GRUPOS}
                   for m in METRICAS_ALGORITMO}
    return {
        "corte": d(corrida[0]["corte"]), "estado": estado,
        # Un datos.json anterior al 03/12 no la trae: entonces solo se leían controles.
        "corrida": corrida[0].get("corrida", "control"),
        "validez": validez, "validos": validos, "duenos": sorted(duenos),
        "calor": calor, "algoritmos": algoritmos, "media_grupo": media_grupo, "mejor": mejor,
        "mejor_grupo": {g: calor.get((mejor, g)) for g in GRUPOS} if mejor else {},
        "elegidos": elegidos, "resumen": resumen,
        "por_metrica": por_metrica, "h1_algoritmos": h1_por_algoritmo(prueba, algoritmos),
    }


# Las métricas que se comparan entre algoritmos (FRR y FAR al umbral medio: el que pide el PIN).
METRICAS_ALGORITMO = ("auc_roc", "eer", "frr_medio", "far_medio")
# Las comparaciones de H1, como ml/contextapp_ml/ablacion_h1.py: (base, con más variables).
PARES_H1 = (("T", "LT"), ("T", "LTM"), ("LT", "LTM"))


def h1_por_algoritmo(prueba: list[dict], algoritmos: list[str]) -> list[dict]:
    """Cuánto cambia el AUC-ROC de cada algoritmo al sumar variables, como `analisis/h1.csv` de ml/.

    La diferencia es por dueño (cada uno contra sí mismo) y después la media entre dueños;
    solo cuentan los dueños con los dos grupos medidos. None si ninguno los tiene.
    """
    auc = {(r["codigo"], r["algoritmo"], r["grupo"]): r.get("auc_roc") for r in prueba}
    filas = []
    for a in algoritmos:
        fila: dict = {"algoritmo": a}
        for base, mas in PARES_H1:
            difs = [auc[(c, a, mas)] - v for (c, a2, g), v in auc.items()
                    if a2 == a and g == base and _finito(v) and _finito(auc.get((c, a, mas)))]
            fila[(base, mas)] = (_media(difs), len(difs))
        filas.append(fila)
    return filas


def _finito(v) -> bool:
    return v is not None and math.isfinite(v)


def matriz_metrica(R: dict, metrica: str) -> tuple[np.ndarray, np.ndarray]:
    """(medias, desviaciones) de una métrica por algoritmo (filas, en el orden de R['algoritmos'])
    y grupo (T, LT, LTM); NaN donde falta."""
    celdas = R["por_metrica"][metrica]
    medias = np.array([[np.nan if celdas[(a, g)][0] is None else celdas[(a, g)][0] for g in GRUPOS]
                       for a in R["algoritmos"]], dtype=float).reshape(len(R["algoritmos"]), len(GRUPOS))
    desv = np.array([[np.nan if celdas[(a, g)][1] is None else celdas[(a, g)][1] for g in GRUPOS]
                     for a in R["algoritmos"]], dtype=float).reshape(len(R["algoritmos"]), len(GRUPOS))
    return medias, desv


def matriz_calor(R: dict) -> np.ndarray:
    """AUC por algoritmo (filas, en el orden de R['algoritmos']) y grupo (T, LT, LTM); NaN si falta."""
    return np.array([[R["calor"].get((a, g)) if R["calor"].get((a, g)) is not None else np.nan
                      for g in GRUPOS] for a in R["algoritmos"]], dtype=float)


def modelo_de(R: dict | None, codigo: str) -> dict | None:
    """El modelo elegido para un participante (o por qué no tiene), para su ficha."""
    if R is None:
        return None
    elegido = next((e for e in R["elegidos"] if e["codigo"] == codigo), None)
    validez = next((v for v in R["validez"] if v["codigo"] == codigo), None)
    if elegido is None and validez is None:
        return None
    return {"elegido": elegido, "validez": validez}


def resumen_campo(D: dict) -> dict | None:
    """La prueba de campo del launcher en las cuentas de prueba (dev), o None si no se extrajo.

    «Pide PIN» cuenta los niveles medio y alto, como la regla de la sombra.
    """
    dias = D.get("campo_dia") or []
    modelos = D.get("campo_modelos") or []
    if not dias and not modelos:
        return None
    por: dict[tuple[str, str], dict] = {}
    for r in dias:
        k = (r["codigo"], r["dia"])
        x = por.setdefault(k, {"codigo": r["codigo"], "dia": d(r["dia"]), "n": 0, "pin": 0, "alto": 0,
                               "modos": collections.Counter()})
        x["n"] += r["n"]
        x["pin"] += r["n"] if r["nivel"] in ("medio", "alto") else 0
        x["alto"] += r["n"] if r["nivel"] == "alto" else 0
        x["modos"][r["modo"]] += r["n"]
    filas = sorted(por.values(), key=lambda x: (x["codigo"], x["dia"]))
    for x in filas:
        x["modo"] = x["modos"].most_common(1)[0][0]
    activas = [r for r in dias if r["modo"] == "activo"]
    respuestas = {bool(r["fui_yo"]): r["n"] for r in D.get("campo_respuestas") or []}
    lat = (D.get("campo_latencia") or [None])[0]
    return {
        "dias": filas, "modelos": sorted(modelos, key=lambda r: r["codigo"]),
        "total": sum(r["n"] for r in dias),
        "activas": sum(r["n"] for r in activas),
        "pin_activas": sum(r["n"] for r in activas if r["nivel"] in ("medio", "alto")),
        "ocultas_activas": sum(r["n"] for r in activas if r["nivel"] == "alto"),
        "fui_yo": respuestas.get(True, 0), "no_fui_yo": respuestas.get(False, 0),
        "latencia": lat,
    }


# Nombres legibles de las variables del modelo (ml/contextapp_ml/features.py), para las figuras.
ETIQUETAS_VARIABLE = {
    "hora_sin": "Hora del día (seno)", "hora_cos": "Hora del día (coseno)",
    "dia_sin": "Día de la semana (seno)", "dia_cos": "Día de la semana (coseno)", "es_habil": "Día hábil",
    "es_critica": "La app es crítica", "posicion_en_sesion": "Posición en la sesión",
    "log_segundos_desde_desbloqueo": "Tiempo desde el desbloqueo", "ant_ninguna": "Primera app de la sesión",
    "criticas_en_sesion": "Críticas abiertas en la sesión", "log_duracion_anterior": "Duración de la app anterior",
    "tiene_ubicacion": "Hay GPS reciente", "en_lugar_habitual": "Está en un lugar habitual",
    "log_distancia_lugar": "Distancia al lugar habitual", "frecuencia_franja_lugar": "Rutina: ese lugar a esa hora",
    "log_distancia_knn": "Distancia a su historial de ubicaciones", "velocidad_ms": "Velocidad",
}
BLOQUES = {"T": "Tiempo y aplicación (T)", "L": "Lugar (L)", "M": "Movimiento (M)"}
# Los bloques que usa cada grupo de variables (ml/contextapp_ml/features.GRUPOS).
BLOQUES_DEL_GRUPO = {"T": {"T"}, "LT": {"T", "L"}, "LTM": {"T", "L", "M"}}
# Bajo esta caída, la variable «casi no aporta»: el mismo número que dice el texto del PDF.
SIN_APORTE = 0.001


def etiqueta_variable(nombre: str) -> str:
    if nombre in ETIQUETAS_VARIABLE:
        return ETIQUETAS_VARIABLE[nombre]
    for prefijo, texto, nombres in (("cat_", "Categoría de la app", CATEGORIAS), ("ant_", "Categoría anterior", CATEGORIAS),
                                    ("mov_", "Movimiento", ACTIVIDADES)):
        if nombre.startswith(prefijo):
            valor = nombre[len(prefijo):]
            return f"{texto}: {nombres.get(valor, valor.replace('_', ' ')).lower()}"
    return nombre.replace("_", " ")


def bloque_de(nombre: str) -> str:
    """T, L o M, como interpretabilidad.bloques(): por el grupo al que pertenece la variable."""
    if nombre in ("tiene_ubicacion", "en_lugar_habitual", "log_distancia_lugar", "frecuencia_franja_lugar",
                  "log_distancia_knn"):
        return "L"
    if nombre.startswith("mov_") or nombre == "velocidad_ms":
        return "M"
    return "T"


def resumen_importancia(D: dict, R: dict | None, n: int = 12) -> dict | None:
    """El aporte de cada variable en el modelo elegido de cada dueño, o None sin `pipeline --analisis`.

    Es la caída media de AUC-ROC en validación al desordenar la variable (o el
    bloque entero), promediada entre los dueños. Las variables correlacionadas se
    reparten el aporte, así que la suma de las individuales no es la del bloque.
    """
    filas = D.get("modelos_importancias") or []
    if R is None or not filas:
        return None
    duenos = set(R["duenos"])
    filas = [r for r in filas if r["codigo"] in duenos and r["caida_auc_media"] is not None
             and math.isfinite(r["caida_auc_media"])]
    grupo = {e["codigo"]: e["grupo"] for e in R["elegidos"]}
    con_analisis = sorted({r["codigo"] for r in filas if r["codigo"] in grupo})

    def media_por(nivel, bloque):
        # Una media entre TODOS los dueños con análisis: si el modelo de un dueño no usa la
        # variable (un modelo LT no tiene movimiento), desordenarla no le cambia nada y cuenta 0.
        # Sin ese 0, la media sería solo de quienes la usan y el lugar o el movimiento saldrían inflados.
        valores = {(r["codigo"], r["variable"]): r["caida_auc_media"] for r in filas if r["nivel"] == nivel}
        out = {}
        for nombre in {v for _, v in valores}:
            lista = []
            for c in con_analisis:
                if (c, nombre) in valores:
                    lista.append(valores[(c, nombre)])
                elif bloque(nombre) not in BLOQUES_DEL_GRUPO.get(grupo[c], {"T", "L", "M"}):
                    lista.append(0.0)
            out[nombre] = (_media(lista), len(lista))
        return out

    bloques = media_por("bloque", lambda b: b)
    variables = sorted(media_por("variable", bloque_de).items(), key=lambda kv: (-kv[1][0], kv[0]))
    return {
        "bloques": [(b, *bloques[b]) for b in ("T", "L", "M") if b in bloques],
        "variables": [{"variable": k, "etiqueta": etiqueta_variable(k), "bloque": bloque_de(k), "caida": m, "n": c}
                      for k, (m, c) in variables[:n]],
        "sin_aporte": sum(1 for _, (m, _) in variables if m < SIN_APORTE),
        "total": len(variables),
        "duenos": len(con_analisis),
    }


def resumen_regla(D: dict) -> dict | None:
    """La comparación del modelo con la regla «fuera de un lugar habitual → PIN», o None sin ella.

    Sale de `contextapp_ml.regla_ubicacion` sobre la misma corrida: la misma prueba con
    impostores cruzados y los mismos dueños. La regla tiene dos variantes según lo que hace
    sin ubicación reciente: pedir PIN («pin») o dejar pasar («acepta»).
    """
    filas = {(r["aperturas"], r["variante"]): r for r in D.get("modelos_regla") or []
             if r["conjunto"] == "prueba_cruzados"}
    if not filas:
        return None
    por_dueno = [r for r in D.get("modelos_regla_dueno") or [] if r["conjunto"] == "prueba_cruzados"
                 and r["variante"] == "pin" and r["auc_modelo"] is not None and r["auc_regla"] is not None]
    gana = {}
    for aperturas in ("todas", "criticas"):
        xs = [r for r in por_dueno if r["aperturas"] == aperturas]
        gana[aperturas] = (sum(r["auc_modelo"] > r["auc_regla"] for r in xs), len(xs))
    # Aperturas sin GPS reciente, del dueño y de los impostores (M15): la media entre dueños.
    todas = [r for r in por_dueno if r["aperturas"] == "todas"]
    sin_gps = (_media([r["sin_ubicacion_dueno"] for r in todas]), _media([r["sin_ubicacion_otros"] for r in todas]))
    # Cuántos dueños entran en cada media: en las críticas pueden ser menos (alguno sin críticas en la prueba).
    participantes = {a: max((r["participantes"] or 0) for (ap, _), r in filas.items() if ap == a)
                     for a in ("todas", "criticas") if any(ap == a for ap, _ in filas)}
    return {"filas": filas, "gana": gana, "sin_gps": sin_gps, "participantes": participantes}


# Para cuántos usuarios se estima el costo de actualizar los modelos (pedido del profesor, 01/12).
USUARIOS_ESCALA = 1000


# Las variables con nombre propio, en el orden de features.nombres("LTM"): las de la figura de
# correlación. Las otras 32 son las categorías binarias (cat_, ant_, mov_); sus pares fuertes van en la tabla.
VARIABLES_CON_NOMBRE = [
    "hora_sin", "hora_cos", "dia_sin", "dia_cos", "es_habil", "es_critica", "posicion_en_sesion",
    "log_segundos_desde_desbloqueo", "ant_ninguna", "criticas_en_sesion", "log_duracion_anterior",
    "tiene_ubicacion", "en_lugar_habitual", "log_distancia_lugar", "frecuencia_franja_lugar", "log_distancia_knn",
    "velocidad_ms",
]
# Las 49 variables del modelo LTM, en el orden de features.nombres("LTM") (ml/contextapp_ml/features.py),
# para la figura con todas. No hay paquete compartido con ml/ a propósito: test_reporte compara esta lista
# con la de features.py.
_CATEGORIAS_ML = ("banca", "billetera", "pagos", "correo", "autenticador", "mensajeria", "redes",
                  "entretenimiento", "productividad", "navegador", "compras", "transporte", "utilidades", "otro")
VARIABLES_LTM = (
    ["hora_sin", "hora_cos", "dia_sin", "dia_cos", "es_habil"]
    + [f"cat_{c}" for c in _CATEGORIAS_ML]
    + ["es_critica", "posicion_en_sesion", "log_segundos_desde_desbloqueo"]
    + [f"ant_{c}" for c in _CATEGORIAS_ML]
    + ["ant_ninguna", "criticas_en_sesion", "log_duracion_anterior"]
    + ["tiene_ubicacion", "en_lugar_habitual", "log_distancia_lugar", "frecuencia_franja_lugar", "log_distancia_knn"]
    + [f"mov_{a}" for a in ("quieto", "a_pie", "en_vehiculo", "desconocida")]
    + ["velocidad_ms"]
)
# Dónde empieza cada grupo de la figura con las 49 (índice en VARIABLES_LTM): se separan con una línea.
GRUPOS_LTM = [(0, "Tiempo"), (5, "Categoría de la app"), (19, "Sesión"), (22, "Categoría anterior"),
              (37, "Sesión"), (39, "Lugar"), (44, "Movimiento")]
# Desde aquí, dos variables «dicen casi lo mismo»: el mismo número que dice el texto del PDF.
CORRELACION_FUERTE = 0.7
# Pares que van juntos por cómo se calculan (ml/contextapp_ml/features.py), no por la conducta de nadie.
_SIN_GPS = "sin GPS, la otra toma un valor fijo"
POR_CONSTRUCCION = {
    frozenset({"es_critica", "criticas_en_sesion"}): "el conteo incluye la apertura actual",
    frozenset({"ant_ninguna", "posicion_en_sesion"}): "la primera app de la sesión no tiene anterior",
    frozenset({"ant_ninguna", "log_duracion_anterior"}): "sin app anterior, su duración es 0",
    frozenset({"en_lugar_habitual", "log_distancia_lugar"}): "estar en el lugar es estar a menos de su radio",
    frozenset({"en_lugar_habitual", "frecuencia_franja_lugar"}): "la rutina solo se cuenta dentro de un lugar",
    **{frozenset({"tiene_ubicacion", v}): _SIN_GPS
       for v in ("en_lugar_habitual", "log_distancia_lugar", "frecuencia_franja_lugar", "log_distancia_knn")},
}


def por_construccion(a: str, b: str) -> str | None:
    """Por qué a y b van juntas por su cálculo, o None si lo que las une son los datos."""
    if frozenset({a, b}) in POR_CONSTRUCCION:
        return POR_CONSTRUCCION[frozenset({a, b})]
    # Las columnas de una misma variable categórica (ant_ninguna incluida) se excluyen entre sí;
    # velocidad_ms no es una categoría de movimiento.
    for prefijo in ("cat_", "ant_", "mov_"):
        if a.startswith(prefijo) and b.startswith(prefijo):
            return "categorías excluyentes de una misma variable"
    return None


def resumen_correlacion(D: dict) -> dict | None:
    """La correlación de Spearman entre las variables, media entre los dueños, o None sin calcularla.

    Sale de `contextapp_ml.correlaciones` sobre la misma corrida: las aperturas de
    entrenamiento de cada dueño (las suyas y las de sus impostores), con las 49 variables.
    Un par constante para todos los dueños no viene y queda sin valor en la matriz.
    """
    filas = [r for r in D.get("modelos_correlacion") or []
             if r["rho_media"] is not None and math.isfinite(r["rho_media"])]
    if not filas:
        return None
    rho = {frozenset((r["variable_a"], r["variable_b"])): r["rho_media"] for r in filas}
    def matriz_de(vs: list[str]) -> list[list[float | None]]:
        return [[None if i == j else rho.get(frozenset((a, b))) for j, b in enumerate(vs)] for i, a in enumerate(vs)]

    vs = VARIABLES_CON_NOMBRE
    matriz = matriz_de(vs)
    fuertes = [{"a": r["variable_a"], "b": r["variable_b"], "etiqueta_a": etiqueta_variable(r["variable_a"]),
                "etiqueta_b": etiqueta_variable(r["variable_b"]), "rho": r["rho_media"], "minimo": r["rho_min"],
                "maximo": r["rho_max"], "duenos": r["duenos"],
                "construccion": por_construccion(r["variable_a"], r["variable_b"])}
               for r in filas if abs(r["rho_media"]) >= CORRELACION_FUERTE]
    fuertes.sort(key=lambda f: (-abs(f["rho"]), f["a"], f["b"]))
    return {
        "variables": vs, "etiquetas": [etiqueta_variable(v) for v in vs], "matriz": matriz,
        # Las 49, para la figura con todas: las mismas correlaciones, en el orden del modelo.
        "etiquetas_todas": [etiqueta_variable(v) for v in VARIABLES_LTM], "matriz_todas": matriz_de(VARIABLES_LTM),
        # Sin ningún par con valor: no cambió en el entrenamiento de ningún dueño, no le aporta nada al modelo.
        "constantes": [v for v in VARIABLES_LTM if not any(v in par for par in rho)],
        "fuertes": fuertes, "pares": len(filas), "duenos": max(int(r["duenos"] or 0) for r in filas),
    }


def resumen_escala(D: dict) -> dict | None:
    """Lo que costaría actualizar los modelos de USUARIOS_ESCALA usuarios, con los tiempos de la corrida.

    Actualizar a un usuario es lo que hace el pipeline con cada dueño: preparar sus
    variables, entrenar y calibrar sus 21 candidatos, medirlos en prueba y exportar el
    elegido. La permutación y SHAP son análisis del estudio: no entran. Con todos los
    demás como impostores, las filas de otros crecen con los usuarios: las de cada dueño
    vienen de sus `impostores` (los participantes que se las aportaron, que no son solo
    los dueños del grupo) y con N usuarios vendrían de N − 1. La proyección supone que
    el tiempo crece en proporción a las filas, así que es una cota inferior.
    """
    medidos = [r for r in D.get("modelos_tiempos") or [] if r["candidatos"]]
    if not medidos:
        return None
    N = USUARIOS_ESCALA

    def segundos(r):
        return sum(r[f"segundos_{k}"] or 0 for k in ("preparar", "entrenar", "prueba", "exportar"))

    por_dueno = [segundos(r) for r in medidos]
    filas = [(r["filas_dueno"] or 0) + (r["filas_otros"] or 0) for r in medidos]
    impostores = [r["impostores"] or 0 for r in medidos]
    proyectados = [seg * ((r["filas_dueno"] or 0) + (r["filas_otros"] or 0) * (N - 1) / k) / f
                   for seg, r, f, k in zip(por_dueno, medidos, filas, impostores) if f and k]
    # Sin impostores en algún dueño no hay de dónde proyectar: mejor nada que una media parcial.
    todos = _media(proyectados) if len(proyectados) == len(medidos) else None
    pesos = [r["bytes_modelo"] for r in medidos if r["bytes_modelo"]]
    media = _media(por_dueno)
    return {
        "usuarios": N, "duenos": len(medidos), "impostores": (min(impostores), max(impostores)),
        "segundos_dueno": media, "segundos_max": max(por_dueno),
        "segundos_entrenar": _media([r["segundos_entrenar"] or 0 for r in medidos]),
        "filas": _media(filas), "filas_otros": _media([r["filas_otros"] or 0 for r in medidos]),
        "horas_fija": N * media / 3600,
        "segundos_todos": todos, "horas_todos": None if todos is None else N * todos / 3600,
        "bytes_modelo": _mediana(pesos), "bytes_total": None if not pesos else N * _mediana(pesos),
    }
