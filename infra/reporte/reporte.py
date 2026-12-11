"""Arma el reporte visual en PDF con formato APA 7 (texto en negro).

Uso: python reporte.py <datos.json> <raíz del repo> <salida.pdf> [--docente "Nombre"]

Se corre con infra/reporte/generar.sh. Las cifras salen de datos.json
(extraer.py), del avance de docs/PENDIENTES.md y de contar las pruebas del
repo, así que el texto no se reescribe a mano: se regenera.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import graficos as g
import numpy as np
import participantes as pa
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

# Las imágenes van en binario: sin el acelerador en C, codificarlas en ASCII85 es lento.
# Medido el 02/12: el reporte bajó de 81 a 42 s y de 7,2 a 5,9 MB, con el mismo texto e imágenes.
rl_config.useA85 = 0

LIMA = ZoneInfo("America/Lima")

# ------------------------------------------------------------------ fuentes
# APA pide Times New Roman 12; viene con Windows, que es lo que corre en la PC.
# En el CI (Linux) se usa Liberation Serif, que tiene las mismas medidas que
# Times: el PDF ocupa lo mismo y sirve para comprobar que el reporte se arma
# con datos sintéticos. El que se entrega sale siempre de la PC.
FUENTES = [
    ("C:/Windows/Fonts/", ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf")),
    ("/usr/share/fonts/truetype/liberation/", ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf",
                                               "LiberationSerif-Italic.ttf", "LiberationSerif-BoldItalic.ttf")),
]
F, ARCHIVOS = next(((c, a) for c, a in FUENTES if Path(c + a[0]).exists()), (None, None))
if F is None:
    raise SystemExit("No está Times New Roman (Windows) ni Liberation Serif (Linux: apt install fonts-liberation).")
for nombre, archivo in zip(("TNR", "TNR-B", "TNR-I", "TNR-BI"), ARCHIVOS, strict=True):
    pdfmetrics.registerFont(TTFont(nombre, F + archivo))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")

NEGRO = colors.black
DOBLE = 24          # interlineado doble para 12 pt (APA 7)
SANGRIA = 1.27 * cm
MARGEN = 2.54 * cm
ANCHO_TEXTO = A4[0] - 2 * MARGEN

cuerpo = ParagraphStyle("cuerpo", fontName="TNR", fontSize=12, leading=DOBLE,
                        firstLineIndent=SANGRIA, alignment=TA_LEFT, textColor=NEGRO)
cuerpo_sin = ParagraphStyle("cuerpo_sin", parent=cuerpo, firstLineIndent=0)
vineta = ParagraphStyle("vineta", parent=cuerpo, firstLineIndent=0, leftIndent=SANGRIA,
                        bulletIndent=SANGRIA * 0.45)
h1 = ParagraphStyle("h1", fontName="TNR-B", fontSize=12, leading=DOBLE, alignment=TA_CENTER,
                    spaceBefore=6, textColor=NEGRO)
h2 = ParagraphStyle("h2", fontName="TNR-B", fontSize=12, leading=DOBLE, alignment=TA_LEFT,
                    textColor=NEGRO)
h3 = ParagraphStyle("h3", fontName="TNR-BI", fontSize=12, leading=DOBLE, alignment=TA_LEFT,
                    textColor=NEGRO)
centro = ParagraphStyle("centro", parent=cuerpo, firstLineIndent=0, alignment=TA_CENTER)
titulo_portada = ParagraphStyle("tp", parent=centro, fontName="TNR-B")
fig_num = ParagraphStyle("fn", fontName="TNR-B", fontSize=12, leading=DOBLE, textColor=NEGRO)
fig_tit = ParagraphStyle("ft", fontName="TNR-I", fontSize=12, leading=DOBLE, textColor=NEGRO,
                         spaceAfter=4)
nota = ParagraphStyle("nota", fontName="TNR", fontSize=10.5, leading=14, textColor=NEGRO,
                      spaceBefore=4)
celda = ParagraphStyle("celda", fontName="TNR", fontSize=10.5, leading=13, textColor=NEGRO)
celda_b = ParagraphStyle("celda_b", parent=celda, fontName="TNR-B")
cifra = ParagraphStyle("cifra", fontName="TNR-B", fontSize=24, leading=28, alignment=TA_CENTER,
                       textColor=NEGRO)
cifra_t = ParagraphStyle("cifra_t", fontName="TNR", fontSize=10.5, leading=13,
                         alignment=TA_CENTER, textColor=NEGRO)
referencia = ParagraphStyle("ref", parent=cuerpo, firstLineIndent=-SANGRIA, leftIndent=SANGRIA)
# El título del índice no entra al índice: otro nombre de estilo, el mismo aspecto que h1.
h1_indice = ParagraphStyle("h1_indice", parent=h1)
# Más compacto que el cuerpo (interlineado doble), para que el índice entre en una página.
indice_1 = ParagraphStyle("indice_1", fontName="TNR-B", fontSize=12, leading=16, spaceBefore=4,
                          textColor=NEGRO)
indice_2 = ParagraphStyle("indice_2", fontName="TNR", fontSize=12, leading=15, leftIndent=SANGRIA,
                          textColor=NEGRO)


class Documento(SimpleDocTemplate):
    """Anota cada título de sección (doc.h1 y doc.h2) con su página para el índice.

    Además deja un marcador en el panel lateral del lector de PDF y un enlace
    desde el índice. Necesita multiBuild: el índice se completa en la segunda pasada.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._n = 0
        self._hay_h1 = False

    def beforeDocument(self):
        # multiBuild arma el documento varias veces: con claves distintas en cada pasada
        # el índice nunca se estabiliza.
        self._n = 0
        self._hay_h1 = False

    def afterFlowable(self, flowable):
        nivel = getattr(flowable, "nivel_indice", None)
        if nivel is None:
            return
        texto = flowable.getPlainText()
        clave = f"sec{self._n}"
        self._n += 1
        self.canv.bookmarkPage(clave)
        # Un nivel 1 sin un nivel 0 antes rompe el árbol de marcadores.
        self.canv.addOutlineEntry(texto, clave, level=nivel if self._hay_h1 else 0)
        self._hay_h1 = self._hay_h1 or nivel == 0
        self.notify("TOCEntry", (nivel, texto, self.page, clave))


def miles(n: float) -> str:
    # Espacio duro: con el fino (U+202F), reportlab partía «1 000» entre dos líneas (05/12).
    return f"{int(round(n)):,}".replace(",", "\xa0")


def pct(x: float, dec: int = 0) -> str:
    return f"{x * 100:.{dec}f}".replace(".", ",") + " %"


def num(x: float, dec: int = 1) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def duracion(segundos: float) -> str:
    """Segundos, minutos, horas o días, con la unidad que deja la cifra más legible.

    Decide con la cifra ya redondeada: 119,96 s se escribe «2,0 min», no «120 s».
    """
    if segundos is None or not math.isfinite(segundos):
        return "—"
    for tope, divisor, unidad in ((120, 1, "s"), (120, 60, "min"), (48, 3600, "h"), (math.inf, 86400, "días")):
        v = segundos / divisor
        dec = 0 if round(v, 1) >= 10 else 1
        if round(v, dec) < tope:
            return f"{num(v, dec)} {unidad}"
    raise AssertionError("inalcanzable")


def lista(xs) -> str:
    xs = list(xs)
    if not xs:
        return "ninguno"
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def rango(valores: dict[str, float], fmt) -> tuple[str, str | None, str | None]:
    """(bajo, alto, quienes) de una cifra por participante, para el texto del PDF.

    bajo y alto van como «cifra (códigos)», con todos los que muestran esa cifra.
    Si todos muestran la misma (uno solo, o un empate al redondear), alto es None
    y quienes los nombra: así el texto no dice «de 6,0 km (P01) a 6,0 km (P01)»
    ni habla de una diferencia que no hay. Se compara la cifra ya redondeada.
    """
    cifras = {c: fmt(v) for c, v in valores.items()}
    orden = sorted(valores, key=lambda c: (valores[c], c))
    bajo, alto = cifras[orden[0]], cifras[orden[-1]]
    if bajo == alto:
        return bajo, None, lista(sorted(valores))
    def quienes(cifra):
        return lista(sorted(c for c in valores if cifras[c] == cifra))
    return f"{bajo} ({quienes(bajo)})", f"{alto} ({quienes(alto)})", None


def sin_movilidad(codigos: list[str]) -> str:
    """Cola de la frase de movilidad para quienes aún no tienen un día con GPS suficiente."""
    if not codigos:
        return ""
    return f"; {lista(codigos)} no tiene{'n' if len(codigos) > 1 else ''} ninguno todavía"


def estado_validos(n: int) -> str:
    return "Cumple" if n >= 18 else "En riesgo"


def texto_validez(vigentes: int, originales: int) -> str:
    return (f"Participantes válidos al corte según la regla vigente: {vigentes}. "
            f"Según la regla original: {originales}.")


def fecha(d: dt.date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def titulo_de_seccion(texto: str, estilo, nivel: int) -> Paragraph:
    """Un título que Documento anota en el índice (nivel 0, sección; 1, subsección)."""
    par = Paragraph(texto, estilo)
    par.nivel_indice = nivel
    return par


class Doc:
    def __init__(self, carpeta: Path):
        self.story: list = []
        self.nfig = 0
        self.ntab = 0
        self.anexo = ""
        self.nfig_anexo = 0
        self.carpeta = carpeta

    def p(self, texto: str, estilo=cuerpo):
        self.story.append(Paragraph(texto, estilo))

    def vinetas(self, items: list[str]):
        for t in items:
            self.story.append(Paragraph(t, vineta, bulletText="•"))

    def h1(self, t: str, nueva_pagina: bool = False):
        if nueva_pagina:
            self.story.append(PageBreak())
        else:
            self.story.append(CondPageBreak(4 * cm))
        self.story.append(titulo_de_seccion(t, h1, 0))

    def h2(self, t: str, reserva: float = 3.5 * cm):
        # reserva: lo que ocupa lo que sigue, para que el subtítulo no quede solo al pie de la página.
        self.story.append(CondPageBreak(reserva))
        self.story.append(titulo_de_seccion(t, h2, 1))

    def indice(self):
        """El índice en una página propia: secciones (h1) y subsecciones (h2) con su página."""
        # Sin el relleno por defecto de cada celda (3 pt arriba y abajo): así entra en una página.
        estilo = TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)])
        toc = TableOfContents(levelStyles=[indice_1, indice_2], dotsMinLevel=0, tableStyle=estilo)
        self.story.extend([PageBreak(), Paragraph("Índice", h1_indice), Spacer(1, 6), toc])

    def h3(self, t: str):
        self.story.append(CondPageBreak(3 * cm))
        self.story.append(Paragraph(t, h3))

    def figura(self, ruta: Path, titulo: str, nota_txt: str | None = None,
               ancho: float = ANCHO_TEXTO, alto_max: float = 17.5 * cm) -> int:
        # En un anexo, APA numera aparte: Figura A1, A2…
        if self.anexo:
            self.nfig_anexo += 1
            etiqueta = f"{self.anexo}{self.nfig_anexo}"
        else:
            self.nfig += 1
            etiqueta = str(self.nfig)
        img = Image(str(ruta))
        w, h = img.imageWidth, img.imageHeight
        escala = min(ancho / w, alto_max / h)
        img.drawWidth, img.drawHeight = w * escala, h * escala
        img.hAlign = "CENTER"
        bloque = [Paragraph(f"Figura {etiqueta}", fig_num), Paragraph(titulo, fig_tit), img]
        if nota_txt:
            bloque.append(Paragraph(f"<i>Nota.</i> {nota_txt}", nota))
        bloque.append(Spacer(1, 10))
        self.story.append(KeepTogether(bloque))
        return self.nfig

    def tabla(self, titulo: str, filas: list[list], anchos: list[float],
              nota_txt: str | None = None, alinear_derecha: tuple[int, ...] = ()) -> int:
        self.ntab += 1
        datos = []
        for i, fila in enumerate(filas):
            est = celda_b if i == 0 else celda
            datos.append([c if not isinstance(c, str) else Paragraph(c, est) for c in fila])
        t = Table(datos, colWidths=[a * ANCHO_TEXTO for a in anchos], repeatRows=1, hAlign="LEFT")
        estilo = [
            ("LINEABOVE", (0, 0), (-1, 0), 1.0, NEGRO),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, NEGRO),
            ("LINEBELOW", (0, -1), (-1, -1), 1.0, NEGRO),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
        t.setStyle(TableStyle(estilo))
        cabeza = [Paragraph(f"Tabla {self.ntab}", fig_num), Paragraph(titulo, fig_tit)]
        pie = [Paragraph(f"<i>Nota.</i> {nota_txt}", nota)] if nota_txt else []
        if len(filas) <= 14:
            self.story.append(KeepTogether(cabeza + [t] + pie + [Spacer(1, 10)]))
        else:
            # Larga: se parte entre páginas (repeatRows repite el encabezado). Juntarla entera la
            # mandaba a la página siguiente y dejaba media página en blanco; el título no queda
            # solo al pie porque, con menos de 5 cm libres, empieza en la página siguiente.
            self.story.append(CondPageBreak(5 * cm))
            self.story.extend(cabeza + [t])
            self.story.extend(pie + [Spacer(1, 10)])
        return self.ntab

    def cifras(self, items: list[tuple[str, str]], por_fila: int = 4):
        filas = []
        for i in range(0, len(items), por_fila):
            trozo = items[i:i + por_fila]
            filas.append([Paragraph(v, cifra) for v, _ in trozo] + [""] * (por_fila - len(trozo)))
            filas.append([Paragraph(e, cifra_t) for _, e in trozo] + [""] * (por_fila - len(trozo)))
        t = Table(filas, colWidths=[ANCHO_TEXTO / por_fila] * por_fila)
        estilo = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                  ("LINEABOVE", (0, 0), (-1, 0), 1.0, NEGRO),
                  ("LINEBELOW", (0, -1), (-1, -1), 1.0, NEGRO),
                  ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]
        for r in range(2, len(filas), 2):
            estilo.append(("LINEABOVE", (0, r), (-1, r), 0.4, colors.Color(0.6, 0.6, 0.6)))
        t.setStyle(TableStyle(estilo))
        self.story.append(t)
        self.story.append(Spacer(1, 14))


def numero_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("TNR", 12)
    canvas.setFillColor(NEGRO)
    canvas.drawRightString(A4[0] - MARGEN, A4[1] - 1.5 * cm, str(doc.page))
    canvas.restoreState()


# ------------------------------------------------------------------ datos
TIPOS = [
    ("uso.registrado", "Aperturas de apps"),
    ("sesion.", "Sesiones (inicio y fin)"),
    ("ubicacion.muestreada", "Ubicación (GPS)"),
    ("celular.muestreado", "Estado del celular"),
    ("movimiento.cambiado", "Movimiento"),
]
# Los nombres viven en participantes.py para que el cuaderno no tenga que importar
# este archivo (que registra las fuentes de Windows al cargarse).
CATEGORIAS = pa.CATEGORIAS
ACTIVIDADES = pa.ACTIVIDADES
PERFIL = {
    "perfil_edad": ("Rango de edad", ["18-24", "25-34", "35-49", "50-64", "65+", "prefiero_no_responder"]),
    "perfil_civil": ("Estado civil", ["soltero", "casado_o_conviviente", "divorciado_o_separado",
                                      "viudo", "prefiero_no_responder"]),
    "perfil_ingresos": ("Ingreso mensual", ["sin_ingresos", "hasta_1025", "1026_2500", "2501_5000",
                                            "5001_10000", "mas_de_10000", "prefiero_no_responder"]),
    "perfil_ocupacion": ("Ocupación", ["estudia", "trabaja", "ambos", "otro", "prefiero_no_responder"]),
}
ETIQ_PERFIL = {"18-24": "18 a 24", "25-34": "25 a 34", "35-49": "35 a 49", "50-64": "50 a 64",
               "65+": "65 o más", "prefiero_no_responder": "Prefiere no decir",
               "soltero": "Soltero(a)", "casado_o_conviviente": "Casado(a) o conviviente",
               "divorciado_o_separado": "Divorciado(a)", "viudo": "Viudo(a)",
               "sin_ingresos": "Sin ingresos", "hasta_1025": "Hasta S/ 1025",
               "1026_2500": "S/ 1026–2500", "2501_5000": "S/ 2501–5000",
               "5001_10000": "S/ 5001–10 000", "mas_de_10000": "Más de S/ 10 000",
               "estudia": "Estudia", "trabaja": "Trabaja", "ambos": "Estudia y trabaja",
               "otro": "Otra"}


def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s[:10])


# ------------------------------------------------------------------ repo
def contar_pruebas(raiz: Path) -> dict[str, int]:
    """Cuenta las pruebas en cada corrida: un número escrito a mano envejece."""
    def_test = re.compile(r"^\s*(async\s+)?def test_", re.MULTILINE)
    backend = sum(len(def_test.findall(p.read_text(encoding="utf-8")))
                  for p in (raiz / "backend").rglob("test_*.py"))
    ml = sum(len(def_test.findall(p.read_text(encoding="utf-8")))
             for p in (raiz / "ml" / "tests").rglob("test_*.py"))
    # Cada prueba SQL es una llamada a una ayuda test_*(…) de 00_ayudas.sql,
    # que define las ayudas y por eso no se cuenta.
    llamada = re.compile(r"\btest_[a-z_]+\(")
    sql = sum(len(llamada.findall(p.read_text(encoding="utf-8")))
              for p in sorted((raiz / "supabase" / "tests").glob("[0-9][0-9]_*.sql"))
              if p.name != "00_ayudas.sql")
    ejemplos = sum(1 for sub in ("validos", "invalidos")
                   for p in (raiz / "contracts" / "ejemplos" / sub).rglob("*.json"))
    app = (sum(1 for _ in (raiz / "mobile").rglob("*_test.dart"))
           + sum(1 for _ in (raiz / "mobile").rglob("*Test.kt")))
    return {"backend": backend, "ml": ml, "sql": sql, "ejemplos": ejemplos, "app": app}


def inicio_semana(nombre: str, fechas: str) -> dt.date:
    """El primer día de una fila de «Por semana»: «11–12/10», «27/10–02/11», «29/12 →».

    Una fila mal escrita termina en un aviso que la nombra, no en un error de Python: el 27/11
    una edición quitó las fechas de S8 a S12 y el PDF del CI se caía sin decir por qué.
    """
    m = re.match(r"(\d{1,2})(?:/(\d{1,2}))?\s*[–-]\s*\d{1,2}/(\d{1,2})", fechas)
    dia, mes = (m[1], m[2] or m[3]) if m else (None, None)
    if not m:
        m = re.match(r"(\d{1,2})/(\d{1,2})(?!\d)", fechas)
        dia, mes = (m[1], m[2]) if m else (None, None)
    try:
        return dt.date(2026, int(mes), int(dia))
    except (TypeError, ValueError):
        raise SystemExit(f"PENDIENTES.md: la fila {nombre} de «Por semana» no trae fechas que se "
                         f"puedan leer («{fechas}»; se esperan como «01–07/12»); revisar leer_avance().")


def leer_avance(raiz: Path, hoy: dt.date) -> dict:
    """Lee «Avance frente al plan» de docs/PENDIENTES.md (la fuente del equipo)."""
    texto = (raiz / "docs" / "PENDIENTES.md").read_text(encoding="utf-8")
    def nro(s: str) -> float:
        return float(s.replace(",", "."))

    m = re.search(r"Última actualización: \*\*(\d{2})/(\d{2})/(\d{4})", texto)
    if not m:
        raise SystemExit("PENDIENTES.md: no encontré «Última actualización» del avance.")
    revision = dt.date(int(m[3]), int(m[2]), int(m[1]))
    # La tabla entera, de su encabezado a la primera línea que no es tabla: cada fila tiene que
    # ser una semana bien escrita (o el total), así ninguna se pierde sin aviso.
    tabla = re.search(r"^\| Semana \|.*\n\|[-:| ]+\|[ \t]*\n((?:\|.*(?:\n|$))+)", texto, re.MULTILINE)
    if not tabla:
        raise SystemExit("PENDIENTES.md: no encontré la tabla «Por semana» (encabezado «| Semana |»); "
                         "revisar leer_avance().")
    semanas, pct, inicios = [], [], []
    for linea in tabla[1].splitlines():
        if linea.startswith("| **📊 Total** |"):
            continue
        fila = re.match(r"^\| \*\*(S\d+)\*\*([^|]*)\|(.*)\|\s*$", linea)
        if not fila:
            raise SystemExit(f"PENDIENTES.md: una fila de «Por semana» no tiene la forma «| **S8** 01–07/12 | … |» "
                             f"(«{linea[:30]}…»); revisar leer_avance().")
        nombre, fechas, resto = fila[1], fila[2].strip(), fila[3]
        ultima = resto.split("|")[-1]
        v = re.search(r"\*\*(\d+(?:,\d+)?) %\*\*", ultima)
        semanas.append(nombre)
        pct.append(nro(v[1]) if v else None)
        inicios.append(inicio_semana(nombre, fechas))
    # Una línea que no es de tabla (en blanco, un comentario) corta el bloque: lo que quedó
    # después tiene que avisar, no perderse.
    sueltas = len(re.findall(r"^\|\s*\*\*S\d+\*\*", texto, re.MULTILINE)) - len(semanas)
    if sueltas:
        raise SystemExit(f"PENDIENTES.md: {sueltas} fila(s) de semana quedaron fuera de la tabla «Por semana» "
                         "(¿una línea en blanco o un comentario en medio?); revisar leer_avance().")
    if len(semanas) < 10 or semanas != [f"S{i}" for i in range(len(semanas))]:
        raise SystemExit("PENDIENTES.md: la tabla «Por semana» cambió de forma (se esperan las filas "
                         f"S0, S1, S2… seguidas; están {', '.join(semanas)}); revisar leer_avance().")
    # Una fecha mal escrita que igual se lee («30–06/12» como el 30/12) desordena las semanas.
    for antes, despues, nombre in zip(inicios, inicios[1:], semanas[1:]):
        if despues <= antes:
            raise SystemExit(f"PENDIENTES.md: la fila {nombre} de «Por semana» empieza el {despues:%d/%m}, "
                             f"no después de la anterior ({antes:%d/%m}); revisar sus fechas.")
    actual = [s for s, i in zip(semanas, inicios) if i <= hoy][-1]
    total = re.search(r"^\| \*\*📊 Total\*\* \|(.*)\|\s*$", texto, re.MULTILINE)
    celdas = re.findall(r"(\d+(?:,\d+)?)/(\d+) · (\d+) %", total[1])
    integrantes = {}
    for nombre, (hechas, del_plan, _) in zip(("Elvis", "Steven", "Juan"), celdas):
        fila = re.search(rf"^\| \*\*{nombre}\*\* \| (\d+) \| (\d+) \(", texto, re.MULTILINE)
        integrantes[nombre] = {"hechas": nro(hechas), "plan": int(del_plan), "debian": int(fila[2])}
    h, t, p = celdas[3]
    return {"revision": revision, "semanas": semanas, "pct": pct, "actual": actual,
            "integrantes": integrantes, "total_hechas": nro(h), "total_plan": int(t), "total_pct": int(p)}


# ------------------------------------------------------------------ método
# Los grupos de variables de la ablación de H1 (ml/contextapp_ml/features.GRUPOS).
GRUPOS_VARIABLES = [
    ["Grupo", "Qué incluye", "Variables", "Pregunta que responde"],
    ["T: tiempo y aplicación", "Momento de la apertura (5) y la aplicación: su categoría, la de la anterior "
     "y cómo se usa en la sesión (34)", "39",
     "¿La hora, la app y la forma de usar el celular se parecen a las del dueño?"],
    ["LT: + lugar", "T más el lugar (5)", "44", "¿Y está donde suele estar el dueño a esa hora?"],
    ["LTM: + movimiento", "LT más el movimiento (5)", "49", "¿Y se mueve como él?"],
]
# Cómo se rotula cada grupo en las figuras: «T» a secas no dice que la app está ahí (profesor, 01/12).
ETIQUETAS_GRUPO = {"T": "T\ntiempo y app", "LT": "LT\n+ lugar", "LTM": "LTM\n+ movimiento"}
# Cada variable, en el orden de features.nombres("LTM"). «<categoría>» y «<actividad>»
# valen por una por cada valor de CATEGORIAS y ACTIVIDADES (test_reporte lo comprueba).
VARIABLES = [
    ("T · tiempo", "hora_sin, hora_cos", "Continua, de −1 a 1",
     "Hora del día en Lima como un punto en un círculo (seno y coseno): así las 23:59 quedan junto a las 00:00."),
    ("T · tiempo", "dia_sin, dia_cos", "Continua, de −1 a 1", "Día de la semana, también como círculo."),
    ("T · tiempo", "es_habil", "Binaria", "1 de lunes a viernes."),
    ("T · uso", "cat_<categoría> (14)", "Binaria, una activa",
     "Categoría de la app que se abre: banca, billetera, pagos, correo, autenticador, mensajería, redes, "
     "entretenimiento, productividad, navegador, compras, transporte, utilidades u otro. Nunca la app misma."),
    ("T · uso", "es_critica", "Binaria", "Si la app es crítica para el dueño."),
    ("T · uso", "posicion_en_sesion", "Entera", "Lugar de la apertura en la sesión (la 1.ª, la 2.ª…)."),
    ("T · uso", "log_segundos_desde_desbloqueo", "Continua, log(1 + s)", "Tiempo desde el desbloqueo."),
    ("T · uso", "ant_<categoría> (14)", "Binaria, una activa", "Categoría de la app anterior en la misma sesión."),
    ("T · uso", "ant_ninguna", "Binaria", "1 si es la primera app de la sesión."),
    ("T · uso", "criticas_en_sesion", "Entera", "Apps críticas abiertas en la sesión, contando esta."),
    ("T · uso", "log_duracion_anterior", "Continua, log(1 + s)",
     "Duración de la app anterior. La de la actual no se usa: al abrirla todavía no se conoce."),
    ("L · lugar", "tiene_ubicacion", "Binaria", "Si hay un punto de GPS en los 15 minutos previos."),
    ("L · lugar", "en_lugar_habitual", "Binaria", "Si está a 65 m o menos de uno de los lugares habituales del dueño."),
    ("L · lugar", "log_distancia_lugar", "Continua, log(1 + m)",
     "Distancia al lugar habitual más cercano, con tope de 50 km. Sin GPS, el tope."),
    ("L · lugar", "frecuencia_franja_lugar", "Proporción, de 0 a 1",
     "Cuánto está el dueño en ese lugar en esa franja del día (cuatro franjas de 6 h): su rutina."),
    ("L · lugar", "log_distancia_knn", "Continua, log(1 + m)",
     "Distancia media a los 5 puntos más cercanos de su historial de ubicaciones: qué tan conocida le es la zona."),
    ("M · movimiento", "mov_<actividad> (4)", "Binaria, una activa",
     "Quieto, a pie, en vehículo o desconocida: la del evento o la última de los 30 minutos previos."),
    ("M · movimiento", "velocidad_ms", "Continua, m/s", "Velocidad que informa Android, si la hay; si no, 0."),
]
ALGORITMOS_DETALLE = [
    ["Familia", "Algoritmo", "Cómo decide", "Entrena con y papel"],
    ["Supervisado", "Regresión logística",
     "Suma ponderada de las variables, convertida en la probabilidad de que sea otra persona",
     "Dueño frente a impostores cruzados. Línea base interpretable"],
    ["Supervisado", "Árbol de decisión",
     "Una cadena de preguntas sí o no sobre las variables («¿está lejos de su casa?», «¿es de madrugada?»)",
     "Igual. Muestra qué variables pesan"],
    ["Supervisado", "Bosque aleatorio",
     "Muchos árboles, cada uno con una muestra distinta, que votan",
     "Igual. Votar entre muchos árboles reduce el sobreajuste"],
    ["Supervisado", "Red neuronal MLP", "Capas de neuronas que combinan las variables de forma no lineal",
     "Igual. Comparación no lineal"],
    ["Una clase", "<i>k</i> vecinos (kNN)",
     "Distancia de la apertura a las <i>k</i> más parecidas del dueño: lejos es anómala",
     "Solo el dueño. Línea base de novedad"],
    ["Una clase", "Isolation Forest",
     "Árboles al azar que aíslan cada apertura: la que se aísla con pocos cortes es rara",
     "Solo el dueño. Detección de anomalías clásica"],
    ["Una clase", "Autoencoder",
     "Red que comprime y reconstruye el uso del dueño: si no logra reconstruir una apertura, es anómala",
     "Solo el dueño. Escenario realista de producto"],
]
METRICAS = [
    ["Métrica", "Qué mide", "Cómo se lee", "Para qué se usa"],
    ["AUC-ROC", "Probabilidad de que una apertura de otra persona reciba más riesgo que una del dueño, sin "
                "fijar un umbral", "0,5 es el azar; 1, perfecto. Meta: 0,75 o más",
     "Elegir el modelo (en validación) y comparar T, LT y LTM (H1)"],
    ["AUC-PR", "Área bajo la curva de precisión y exhaustividad, con «otra persona» como clase positiva",
     "Depende de cuántos impostores hay: aquí son mayoría, así que parte alta",
     "Complementa al AUC-ROC con clases desbalanceadas"],
    ["EER", "La tasa en que FAR y FRR se igualan al mover el umbral", "Menor es mejor",
     "Resume el equilibrio entre seguridad y comodidad"],
    ["FAR (medio, alto)", "Aperturas de otra persona bajo el umbral medio (pasan sin PIN) o bajo el alto "
                          "(no se ocultan)", "Menor es mejor: seguridad",
     "Medir la protección con los umbrales fijados"],
    ["FRR (medio, alto)", "Aperturas del dueño sobre el umbral medio (se le pide el PIN) o sobre el alto "
                          "(se le ocultan)", "Menor es mejor: comodidad",
     "Por diseño, cerca del 8 % y del 5 % de sus críticas"],
    ["Exactitud", "Aciertos sobre el total", "Engaña con clases desbalanceadas",
     "Se reporta porque la pide el curso; no elige el modelo"],
    ["Umbrales P92 y P95", "Percentiles 92 y 95 de los puntajes de las críticas del dueño en validación",
     "Sobre P92 se pide el PIN; sobre P95 se ocultan las críticas",
     "Fijan el FRR por diseño. Con menos de 50 críticas, P95 y P99 de todas"],
]


# Criterio de selección de las variables (Juan, 03/12, #224; ml/README → Decisiones de las
# variables): qué se descartó o se ajustó al prepararlas, y por qué. Pedido del profesor, 01/12.
CRITERIO_VARIABLES = [
    ["Decisión", "Por qué"],
    ["No se usa el nombre ni el paquete de la app, ni su <i>hash</i>; solo su categoría",
     "Un impostor se delataría por tener apps distintas: el modelo reconocería otro celular, no otra persona "
     "(Stragapede et al., 2022)"],
    ["No se usa la duración de la apertura que se evalúa; se usa la de la app anterior",
     "El launcher decide al abrir la app, cuando esa duración todavía no existe. Ninguna variable mira el futuro"],
    ["Las coordenadas no entran: se usan distancias a los lugares habituales del dueño",
     "Los lugares salen solo de sus días de entrenamiento; el impostor se mide contra los lugares del dueño"],
    ["Sin un GPS de los 15 minutos previos, la ubicación queda ausente y las distancias en su tope",
     "Android espacia las muestras (M15); usar una muestra posterior sería mirar el futuro"],
    ["Sin un estado de movimiento vigente, el movimiento queda «desconocido»",
     "Pasa en buena parte de las aperturas (M13). Cambiarlo obliga a cambiar el cálculo del celular y su "
     "paridad; en el ensayo apenas movió el AUC del modelo elegido, así que va como mejora futura"],
    ["Se conserva la categoría de la app anterior",
     "Podría filtrar una señal de apps que el dueño no usa (M6), pero el uso ajeno medido es de 1,6 % como máximo"],
    ["Se entrena con todas las aperturas y los umbrales se fijan con las críticas",
     "Las críticas son pocas para entrenar, y son las únicas que evalúa el launcher (M14)"],
    ["La edad, el estado civil y los ingresos no entran al modelo",
     "Solo describen a la muestra (H2, exploratoria)"],
    ["Qué bloques usar (T, LT o LTM) lo decide la validación de cada dueño",
     "La prueba nunca se usa para elegir; la ablación de H1 compara los tres"],
]

# Modelo de datos (pedido del 05/12): las tablas de datos de las dos bases, como el diagrama
# docs/arquitectura/modelo_datos.puml. test_reporte comprueba que cada una existe en
# supabase/migrations o en los create table de backend/, para que no queden desactualizadas.
TABLAS_DATOS = [
    ("Supabase", "participantes", "id (de Auth)", "Un participante por cuenta: código P01…, inicio de la "
     "recolección y retiro", "Todo el sistema; ml/ lee el código y el inicio"),
    ("", "consentimientos", "id", "Cada consentimiento otorgado o revocado, con la versión del texto",
     "Supabase: sin consentimiento no acepta el evento"),
    ("", "perfil_participante", "participante_id", "Rango de edad, ocupación, estado civil e ingresos",
     "Describir la muestra (H2)"),
    ("", "catalogo_apps", "paquete", "Categoría de cada app y si es crítica", "El celular, al clasificar cada "
     "apertura"),
    ("", "apps_criticas_participante", "participante_id, paquete", "Apps que el participante marca como "
     "críticas, además del catálogo", "El launcher"),
    ("", "eventos_entrada", "id del evento", "Bandeja de salida (<i>outbox</i>): el evento completo hasta "
     "que la PC tiene su copia", "El relay, que lo publica en RabbitMQ"),
    ("", "ubicaciones", "id", "Coordenadas a 4 decimales, hora y precisión", "ml/ (lugares habituales) y el "
     "servicio de paradas"),
    ("", "simulacros", "id", "Los periodos de simulacro A o B de cada participante", "ml/ (conjuntos de prueba A "
     "y B)"),
    ("", "modelos", "id", "Cada versión del modelo: ONNX, perfil, umbrales y si es la vigente", "El celular, "
     "que descarga la vigente"),
    ("", "eventos_riesgo", "id", "Cada decisión del launcher y la respuesta «Fui yo»", "Adaptación y la prueba "
     "de campo"),
    ("PC", "ingesta.eventos", "id del evento", "La copia de cada evento tal como llegó, para poder "
     "reprocesarlo", "Ingesta; autoriza a borrarlo del outbox"),
    ("", "ingesta.usos", "id", "Cada apertura de app: sesión, categoría, si es crítica y su contexto",
     "ml/: cada apertura es una fila del modelo"),
    ("", "ingesta.sesiones", "participante_id, sesion_id", "Cada sesión, del desbloqueo al bloqueo",
     "ml/ (variables de la sesión)"),
    ("", "ingesta.movimiento", "id", "Cada cambio de actividad (quieto, a pie, en vehículo) y la velocidad",
     "ml/ (bloque M)"),
    ("", "ingesta.celular", "id", "Batería, carga y tipo de red cada 15 minutos", "Calidad de la captura"),
    ("", "paradas.puntos", "evento_id", "Copia de las ubicaciones válidas, sin simulacros ni pruebas",
     "Servicio de paradas"),
    ("", "paradas.paradas", "participante_id, inicio", "Las paradas de cada día", "Reporte: desde dónde se "
     "abren las apps"),
    ("", "paradas.lugares", "participante_id, lugar_id", "Los lugares habituales: casa, trabajo u otro",
     "Reporte"),
    ("", "calidad.cobertura_diaria", "participante, dia", "Ventanas de 15 minutos con datos, por día",
     "Regla de validez de ml/ y alertas"),
    ("", "adaptacion.evaluaciones", "evento_riesgo_id", "Cada evaluación de riesgo, con PIN o sin él",
     "Recalibración de los umbrales"),
    ("", "adaptacion.juicios", "participante, dia", "El juicio diario: tasa de PIN, cambio de hábitos y "
     "umbrales propuestos", "Adaptación"),
]
# Las de control, que no guardan datos del estudio: se nombran en la nota de la tabla.
TABLAS_CONTROL = ["tipos_evento", "campos_con_consentimiento", "app_config", "apk_publicadas",
                  "calidad.alertas_enviadas", "calidad.ventanas_vistas", "adaptacion.respuestas_pendientes"]


def seccion_modelo_datos(doc, diagrama: Path) -> None:
    """Dónde vive cada dato: el diagrama relacional y una tabla por base (Método, tras la arquitectura)."""
    doc.h2("Modelo de datos")
    doc.p("Los datos viven en dos bases. <b>Supabase</b> es la fuente de verdad: identidad, consentimientos, "
          "ubicaciones, simulacros, modelos y la bandeja de salida de los eventos. <b>El PostgreSQL de la PC del "
          "equipo</b> guarda el histórico de uso, que es el grueso del dataset, y lo que calculan los servicios: "
          "paradas, cobertura y adaptación. Todo se une por el identificador del participante, un UUID sin datos "
          "personales; su código (P01…) solo vive en Supabase. Entre las dos bases no puede haber claves "
          "foráneas, así que esas relaciones son lógicas: la misma clave, que los servicios respetan al copiar. "
          "Ninguna tabla guarda el IMEI, y el paquete de la app, aunque se guarda, no entra al modelo.")
    doc.figura(diagrama, "Modelo relacional de los datos de ContextApp",
               "Línea continua: clave foránea declarada; punteada: relación lógica, sin clave foránea. Las patas "
               "indican la cardinalidad (una raya, uno; la pata, muchos; el círculo, opcional). Solo las "
               "tablas de datos; la fuente es docs/arquitectura/modelo_datos.puml.", alto_max=16 * cm)
    filas = [["Base", "Tabla", "Clave primaria", "Qué guarda", "Quién la usa"]]
    filas += [[base, nombre_variable(tabla, 16), clave, guarda, usa] for base, tabla, clave, guarda, usa in TABLAS_DATOS]
    # «Supabase» y «evento_riesgo_id» enteros: con 0,10 y 0,17 se partían en la última letra (05/12).
    doc.tabla("Las tablas de datos: qué guarda cada una y quién la usa", filas, [0.13, 0.22, 0.19, 0.26, 0.20],
              "En Supabase, esquema public. En la PC, un esquema por servicio. Hay además tablas de control, "
              "sin datos del estudio: " + ", ".join(TABLAS_CONTROL) + " y una eventos_procesados por servicio, "
              "para no procesar dos veces un mensaje de RabbitMQ. Las tablas usos, sesiones y movimiento de "
              "Supabase siguen creadas, pero desde el plan 2.2 ningún servicio escribe en ellas: el histórico va "
              "a la PC.")


def nombre_variable(nombre: str, ancho: int = 22) -> str:
    """El nombre para una celda: «<» y «>» escapados, y uno largo cortado tras un «_» o un «.».

    reportlab solo corta en los espacios: sin esto, «log_segundos_desde_desbloqueo»
    se partía a mitad de palabra, y «adaptacion.evaluaciones» también (05/12).
    """
    lineas = [""]
    for pieza in re.split(r"(?<=[_.])", nombre):
        # Un trozo hecho solo de separadores se pega a la línea: nunca abre una vacía (probador, 05/12).
        if lineas[-1] and pieza.rstrip("_.") and len(lineas[-1]) + len(pieza.rstrip("_.")) > ancho:
            lineas.append(pieza)
        else:
            lineas[-1] += pieza
    return "<br/>".join(x.replace("<", "&lt;").replace(">", "&gt;") for x in lineas)


# Los motivos que escribe ml/contextapp_ml/validez.py. Uno que no esté aquí sale sin guiones bajos.
MOTIVOS = {"cumple": "cumple", "cobertura_inferior_70": "cobertura bajo 70 %",
           "menos_de_20_dias": "menos de 20 días", "sin_inicio_oficial": "sin inicio oficial",
           "sin_cobertura_exportada": "sin cobertura exportada", "retirado": "se retiró"}
# El nombre de cada algoritmo dentro de una frase: las siglas y los nombres propios no bajan.
EN_FRASE = {"bosque": "bosque aleatorio", "mlp": "MLP", "regresion_logistica": "regresión logística",
            "arbol": "árbol de decisión", "isolation_forest": "Isolation Forest", "knn": "kNN",
            "autoencoder": "autoencoder"}


def _motivo(x: str) -> str:
    return MOTIVOS.get(x, x.replace("_", " "))


def en_frase(algoritmo: str) -> str:
    return EN_FRASE.get(algoritmo, algoritmo.replace("_", " "))


def cuenta(n: int, singular: str, plural: str) -> str:
    """«1 vez», «2 veces»: el número concuerda con el sustantivo."""
    return f"{n} {singular if n == 1 else plural}"


def mayuscula_inicial(texto: str) -> str:
    """Solo la primera letra: str.capitalize() pasaría «LTM» y «AUC-ROC» a minúsculas."""
    return texto[:1].upper() + texto[1:]


def motivos(v: dict) -> str:
    """«Menos de 20 días y cobertura bajo 70 %», del motivo de validez.csv (separado por «;»)."""
    partes = [_motivo(x) for x in str(v.get("motivo") or "").split(";") if x]
    return mayuscula_inicial(lista(partes)) if partes else "—"


def _n(v, dec: int = 3) -> str:
    return "—" if v is None else num(v, dec)


def tamano(n: float) -> str:
    """Bytes en kB, MB o GB, con un decimal por debajo de 10 de la unidad: «1836 kB» se leía mal (05/12).

    La unidad se elige con la cifra ya redondeada, como en `duracion`: 999 999 B es «1,0 MB», no
    «1000 kB» (probador, 05/12).
    """
    for unidad, escala in (("kB", 1e3), ("MB", 1e6), ("GB", 1e9)):
        valor = n / escala
        dec = 0 if valor >= 10 else 1
        if round(valor, dec) < 1000 or unidad == "GB":
            return f"{num(valor, dec)} {unidad}"


def _pct(x, dec: int = 1) -> str:
    return "—" if x is None or not math.isfinite(x) else pct(x, dec)


def _pm(par, dec: int = 3) -> str:
    """«0,948 ± 0,013», o solo la media si no hay dispersión (un dueño)."""
    media, desv = par
    if media is None:
        return "—"
    return num(media, dec) + ("" if desv is None else f" ± {num(desv, dec)}")


def texto_modelo(m: dict | None) -> str | None:
    """La línea del modelo en la ficha de un participante (Anexo A), o None."""
    if m is None:
        return None
    e, v = m["elegido"], m["validez"]
    if e is not None and e["prueba"]:
        return (f"modelo elegido: {en_frase(e['algoritmo'])} {e['grupo']}, "
                f"AUC-ROC {num(e['prueba']['auc_roc'], 3)} en la prueba")
    if v is not None and not v["valido"]:
        razones = [_motivo(x) for x in str(v["motivo"] or "").split(";") if x]
        return "sin modelo propio: " + (lista(razones) if razones else "no cumple la regla de validez")
    return None


def texto_h1(mejor: str, mg: dict, med: dict, duenos_oficial: int | None = None) -> str:
    """El párrafo de H1: la conclusión sigue a las cifras, no al revés.

    [duenos_oficial] es cuántos dueños tiene la corrida oficial (nulo en un ensayo o un
    control): con menos de [MIN_PARES_H1] no hay intervalo de confianza y H1 es descriptiva.
    """
    dif = mg["LT"] - mg["T"]
    signo = "+" if dif > 0 else ("−" if dif < 0 else "")
    if dif > 0:
        lectura = "Va en la dirección de H1"
    elif dif < 0:
        lectura = "No apoya H1: en este corte, sumar el lugar empeora la separación"
    else:
        lectura = "No muestra diferencia entre los dos grupos"
    return (f"<b>H1.</b> Se compara el mismo algoritmo en las mismas condiciones (los mismos dueños, días de "
            f"prueba e impostores); solo cambia el grupo de variables. "
            f"Con el mejor algoritmo, {en_frase(mejor)}, el AUC-ROC pasa de {_n(mg['T'])} con solo "
            f"tiempo y aplicación a {_n(mg['LT'])} al sumar el lugar ({signo}{num(abs(dif), 3)}). Sumar el "
            f"movimiento (LTM) da {_n(mg.get('LTM'))}. En la media de todos los algoritmos, de {_n(med['T'])} a "
            f"{_n(med['LT'])}. {lectura}" + _cierre_h1(duenos_oficial))


def texto_resultado_resumen(R: dict | None) -> str:
    """La última frase del resumen, después del congelamiento: el resultado del modelo, si es el oficial."""
    auc = _media_resumen(R, "auc_roc")
    # Una corrida exploratoria mide como dueños a quienes no cumplen la regla: su AUC no es el del estudio.
    if R is None or R["corrida"] != "oficial" or R["estado"] != "validez_plan" or auc is None:
        return "Los resultados del modelo con los datos congelados están en su sección."
    return (f"Con el corte oficial, {cuenta(len(R['validos']), 'participante cumple', 'participantes cumplen')} "
            f"la regla de validez, y el modelo de cada uno separa al dueño de las demás personas con un AUC-ROC "
            f"medio de {_n(auc)} en la prueba con impostores cruzados, frente a una meta de 0,75.")


# Como `ml/contextapp_ml/ablacion_h1.comparar(minimo=5)`: con menos pares no se emite el intervalo.
MIN_PARES_H1 = 5


def _cierre_h1(duenos_oficial: int | None) -> str:
    if duenos_oficial is None:
        return "; la prueba formal, con intervalos de confianza por participante, se hace con el corte oficial."
    if duenos_oficial < MIN_PARES_H1:
        return (f". Con {cuenta(duenos_oficial, 'dueño', 'dueños')} no hay pares suficientes para el intervalo "
                f"de confianza por participante (hacen falta {MIN_PARES_H1}), así que H1 se informa como "
                "descriptiva.")
    return ". El intervalo de confianza por participante está en el artículo."


# Mínimo de personas por grupo para comparar el error en H2 (por edad, estado civil o ingresos):
# con menos, la tasa de un grupo depende de una o dos personas y alguien podría reconocerse.
MIN_GRUPO_H2 = 5


def texto_h2(duenos_oficial: int) -> str:
    """El párrafo de H2 con el corte oficial: si los dueños no alcanzan para un grupo, no se responde."""
    if duenos_oficial < MIN_GRUPO_H2:
        return (f"<b>H2.</b> El error del modelo según la edad, el estado civil y el nivel de ingresos del dueño "
                f"<b>no se responde, ni a favor ni en contra</b>. Para comparar grupos hacen falta al menos "
                f"{MIN_GRUPO_H2} personas en cada uno: con menos, la tasa de un grupo depende de una o dos "
                f"personas y alguien podría reconocerse por su perfil. Con "
                f"{cuenta(duenos_oficial, 'dueño válido', 'dueños válidos')}, ningún grupo llega a ese mínimo, "
                "así que H2 queda como limitación del estudio. El perfil solo describe a la muestra (Figura 13).")
    return (f"<b>H2.</b> La comparación del error por edad, estado civil e ingresos, solo con los grupos de "
            f"{MIN_GRUPO_H2} dueños o más, está en el artículo.")


# Lo que no sale de datos.json. La batería la midió Steven con `dumpsys batterystats`
# (docs/entrega/MEDICIONES_CELULAR.md) y el estado del artículo lo lleva docs/PENDIENTES.md:
# se cambian aquí cuando cambian allá.
BATERIA = (dt.date(2026, 12, 4), "≈ 0,6 % (8 h medidas el 04/12)", "Cumple")
ARTICULO = (dt.date(2026, 12, 6), "Completo salvo la prueba de campo (§3.6 y §4.9)", "En curso")


def _media_resumen(R: dict | None, metrica: str) -> float | None:
    """La media entre dueños de [metrica] en la prueba, o nula si no hay modelos elegidos."""
    if R is None or not R["elegidos"]:
        return None
    media = R["resumen"][metrica][0]
    return media if media is not None and math.isfinite(media) else None


def filas_criterios(hoy: dt.date, validos: int, rangos_edad: int, cob_media: float, R: dict | None,
                    C: dict | None) -> list[list[str]]:
    """La tabla de criterios de éxito (PLAN §15): con las cifras de la corrida y de la prueba de campo.

    Una corrida que no es la oficial da cifras «Provisional»: no cumplen ni dejan de cumplir. Cada
    estado se decide con la cifra ya redondeada, la que se lee en la tabla: «5,0 %» no puede quedar
    «Por encima» de un 5 % (probador, 06/12). Los dueños son los evaluados (`R["duenos"]`), que en
    una corrida exploratoria no son los válidos.
    """
    oficial = R is not None and R["corrida"] == "oficial"

    def estado(cumple: bool, si_no: str) -> str:
        return ("Cumple" if cumple else si_no) if oficial else "Provisional"

    auc = _media_resumen(R, "auc_roc")
    fila_auc = (["AUC-ROC en impostores cruzados", "≥ 0,75", "Con el corte oficial", "Pendiente"] if auc is None
                else ["AUC-ROC en impostores cruzados", "≥ 0,75",
                      f"{_n(auc)} (media de {cuenta(len(R['elegidos']), 'dueño', 'dueños')})",
                      estado(round(auc, 3) >= 0.75, "Por debajo")])
    frr = _media_resumen(R, "frr_medio")
    fila_frr = (["FRR en el nivel medio", "≈ 5 %", "Con el corte oficial", "Pendiente"] if frr is None
                else ["FRR en el nivel medio", "≈ 5 %", f"{pct(frr, 1)} (media en la prueba)",
                      estado(round(frr * 100, 1) <= 5, "Por encima")])
    mg = R["mejor_grupo"] if R is not None else {}
    if mg.get("T") is None or mg.get("LT") is None:
        fila_h1 = ["H1: diferencia de AUC (LT − T)", "Reportada con IC 95 %", "Con el corte oficial", "Pendiente"]
    else:
        dif = round(mg["LT"] - mg["T"], 3)
        signo = "+" if dif > 0 else ("−" if dif < 0 else "")
        sin_ic = oficial and len(R["duenos"]) < MIN_PARES_H1
        fila_h1 = ["H1: diferencia de AUC (LT − T)", "Reportada con IC 95 %",
                   f"{signo}{num(abs(dif), 3)}" + (f", sin IC ({cuenta(len(R['duenos']), 'dueño', 'dueños')})"
                                                   if sin_ic else ""),
                   ("Descriptiva" if sin_ic else "IC en el artículo") if oficial else "Provisional"]
    lat = (C or {}).get("latencia") or {}
    fila_lat = (["Latencia de la inferencia", "< 100 ms", "Prueba de campo", "Pendiente"]
                if not lat.get("n") or lat.get("mediana") is None else
                ["Latencia de la inferencia", "< 100 ms",
                 f"{_n(lat['mediana'], 1)} ms de mediana (máx. {_n(lat.get('maximo'), 0)} ms)",
                 "Cumple" if round(lat["mediana"], 1) < 100 else "Por encima"])
    bateria = BATERIA[1:] if hoy >= BATERIA[0] else ("Sin medir", "Pendiente")
    articulo = ARTICULO[1:] if hoy >= ARTICULO[0] else ("Introducción y métodos", "En curso")
    return [
        ["Criterio", "Meta", f"Al {fecha(hoy)}", "Estado"],
        ["Participantes válidos", "≥ 18", str(validos), estado_validos(validos)],
        ["Diversidad de edades", "3 rangos con ≥ 2 personas", f"{rangos_edad} rangos", "En riesgo"],
        ["Cobertura media de captura", "≥ 70 %", pct(cob_media), "Cumple" if cob_media >= 0.7 else "Por debajo"],
        ["Batería atribuible a la app", "≤ 3 % al día", *bateria],
        fila_auc, fila_frr, fila_h1, fila_lat,
        ["Paridad Python–Kotlin", "< 0,0001", "Cumple en CI", "Cumple"],
        ["Borrador del artículo", "Completo al 06/12", *articulo],
    ]


def _partir(tasa, n) -> tuple[str, str]:
    """La tasa en aperturas, «262 de 2345» y debajo «(11,2 %)», y su complemento; «—» si falta algo.

    El complemento es n menos lo contado, no otro redondeo: así cada par suma exactamente n.
    """
    if tasa is None or not n:
        return "—", "—"
    k = round(tasa * n)
    return (f"{miles(k)} de {miles(n)}<br/>({pct(k / n, 1)})",
            f"{miles(n - k)} de {miles(n)}<br/>({pct((n - k) / n, 1)})")


def filas_errores(elegidos: list[dict]) -> list[list[str]]:
    """La matriz de confusión al umbral medio, que es el que usa la app, en aperturas y no solo en tasas.

    FRR: aperturas del dueño a las que se pediría el PIN o más. FAR: aperturas de otros que pasarían sin PIN.
    """
    filas = [["Dueño", "Al dueño se le pediría el PIN", "El dueño entra directo",
              "A otra persona se le pediría el PIN", "Otra persona entra sin PIN"]]
    for e in elegidos:
        p = e["prueba"] or {}
        pin_dueno, directo = _partir(p.get("frr_medio"), p.get("n_dueno"))
        pasa, frenado = _partir(p.get("far_medio"), p.get("n_otros"))
        filas.append([e["codigo"], pin_dueno, directo, frenado, pasa])
    return filas


def texto_importancia(I: dict) -> str:
    """El párrafo del aporte de cada variable: lo que dicen las cifras, con sus límites."""
    b = {k: m for k, m, _ in I["bloques"]}
    nombres = {"L": "las de lugar", "T": "las de tiempo y aplicación", "M": "las de movimiento"}
    orden = sorted(b, key=lambda k: -b[k])
    partes = [f"{nombres[k]}, {num(b[k], 3)}" for k in orden]
    texto = ("<b>Aporte de cada variable.</b> Se mide desordenando una variable, o un bloque entero, en la "
             "validación del modelo elegido de cada dueño, y viendo cuánto cae su AUC-ROC: si el modelo depende "
             "de ella, cae mucho. ")
    if partes:
        texto += f"La caída del AUC-ROC al desordenar a la vez todas las variables de un bloque es: {lista(partes)}. "
    if I["variables"]:
        top = I["variables"][0]
        texto += f"Una por una, la que más aporta es «{top['etiqueta'].lower()}» ({num(top['caida'], 3)}). "
    aportan = "casi no aporta" if I["sin_aporte"] == 1 else "casi no aportan"
    cuantas = "la única variable" if I["total"] == 1 else f"las {I['total']} variables"
    texto += (f"De {cuantas}, {I['sin_aporte']} {aportan} (menos de {num(pa.SIN_APORTE, 3)}). Las variables "
              "parecidas entre sí se reparten el aporte, así que la suma de las individuales no es la del "
              "bloque; y mide cuánto usa el modelo cada variable, no una causa.")
    return texto


def _celda(R: dict, metrica: str, algoritmo: str | None, grupo: str) -> float | None:
    """La media entre dueños de una métrica para un algoritmo y grupo, o None si no se midió."""
    return (R.get("por_metrica") or {}).get(metrica, {}).get((algoritmo, grupo), (None, None))[0]


def _nombre(algoritmo: str) -> str:
    """El nombre en medio de una frase: «el bosque aleatorio», pero «el MLP» y «el Isolation Forest»."""
    nombre = pa.ALGORITMOS.get(algoritmo, algoritmo)
    return nombre if any(c.isupper() for c in nombre[1:]) else nombre[:1].lower() + nombre[1:]


# Los nombres femeninos de pa.ALGORITMOS: «la regresión logística», no «el regresión logística».
FEMENINOS = {"regresion_logistica"}


def _el(algoritmo: str | None, mayuscula: bool = False) -> str:
    """«el bosque aleatorio» o «la regresión logística»."""
    art = "la" if algoritmo in FEMENINOS else "el"
    return f"{art.capitalize() if mayuscula else art} {_nombre(algoritmo)}"


def _del(algoritmo: str | None) -> str:
    """«del bosque aleatorio» o «de la regresión logística»."""
    return f"{'de la' if algoritmo in FEMENINOS else 'del'} {_nombre(algoritmo)}"


def _con_signo(v: float | None, dec: int = 3) -> str:
    if v is None:
        return "—"
    # Con el signo de la cifra ya redondeada: −0,0002 se escribe «0,000», no «−0,000».
    r = round(v, dec)
    return ("+" if r > 0 else "−" if r < 0 else "") + num(abs(r), dec)


def texto_auc_algoritmos(R: dict) -> str:
    """Cómo leer las barras de AUC-ROC por algoritmo, con las cifras de la corrida."""
    algs, n = R["algoritmos"], len(R["duenos"])
    con_lt = [a for a in algs if _celda(R, "auc_roc", a, "LT") is not None]
    # Con la cifra que se escribe: un 0,7496 sale «0,750» y tiene que contar como que llega.
    meta = [a for a in con_lt if round(_celda(R, "auc_roc", a, "LT"), 3) >= 0.75]
    dispersion = ("del único dueño (con uno solo no hay desviación, así que no hay raya)" if n == 1 else
                  f"y cuánto cambia el resultado entre los {cuenta(n, 'dueño', 'dueños')}: la raya es una "
                  "desviación estándar hacia cada lado")
    texto = (f"<b>Cada algoritmo, uno por uno.</b> La ablación de H1 compara el mejor algoritmo con la media "
             f"de todos; la figura siguiente muestra cada algoritmo con los tres grupos de variables{',' if n == 1 else ''} "
             f"{dispersion}. "
             f"Son las mismas cifras de las figuras de análisis de ml/.")
    if con_lt:
        texto += (f" Con el lugar (LT), {len(meta)} de {cuenta(len(con_lt), 'algoritmo', 'algoritmos')} "
                  f"{'llega' if len(meta) == 1 else 'llegan'} a la meta de 0,75"
                  + (f" ({lista([_nombre(a) for a in meta])})" if meta else "") + ".")
    # Con las cifras como se escriben: 0,7004 → 0,6996 es «de 0,700 a 0,700», no una pérdida.
    ganancia = [(round(_celda(R, "auc_roc", a, "LT"), 3) - round(_celda(R, "auc_roc", a, "T"), 3), a)
                for a in con_lt if _celda(R, "auc_roc", a, "T") is not None]
    if len(ganancia) > 1:
        d, a = min(ganancia)
        cual = "menos gana" if round(d, 3) >= 0 else "más pierde"
        texto += (f" El que {cual} con el lugar es {_el(a)}: de {_n(_celda(R, 'auc_roc', a, 'T'))} a "
                  f"{_n(_celda(R, 'auc_roc', a, 'LT'))}.")
    if 1 < n < 5:
        texto += " Con tan pocos dueños las rayas son anchas: un solo dueño mueve mucho la media."
    return texto


def _cambio(antes: float, despues: float) -> str:
    """«baja de a a b», «sube de a a b» o «no cambia (a)», según las cifras como se escriben."""
    a, b = round(antes, 3), round(despues, 3)
    if a == b:
        return f"no cambia ({_n(antes)})"
    return f"{'baja' if b < a else 'sube'} de {_n(antes)} a {_n(despues)}"


def texto_eer_algoritmos(R: dict) -> str:
    """Qué es el EER y qué dice en esta corrida."""
    texto = ("<b>El EER.</b> Es la tasa de error en el umbral en que los dos errores se igualan: pedirle el PIN al "
             "dueño y dejar pasar sin PIN a otra persona. Resume en una cifra cuánto se equivoca el modelo sin "
             "elegir todavía un umbral y, al revés que el AUC-ROC, <b>más bajo es mejor</b>: 0,5 es el azar.")
    mejor = R.get("mejor")
    t, lt, ltm = (_celda(R, "eer", mejor, g) for g in pa.GRUPOS)
    if t is not None and lt is not None:
        texto += f" Con el lugar, el EER {_del(mejor)} {_cambio(t, lt)}"
        texto += f"; sumar el movimiento lo deja en {_n(ltm)}." if ltm is not None else "."
    con_lt = [(_celda(R, "eer", a, "LT"), a) for a in R["algoritmos"] if _celda(R, "eer", a, "LT") is not None]
    if con_lt:
        v, a = min(con_lt)
        # Solo si se ve más bajo escrito: 0,2099 frente a 0,2101 son los dos «0,210».
        if a != mejor and (lt is None or round(v, 3) < round(lt, 3)):
            texto += f" El más bajo con LT es el {_del(a)} ({_n(v)})."
    return texto


def texto_errores_algoritmos(R: dict) -> str:
    """El FRR y el FAR al umbral de la app: uno bajo solo sirve si el otro también lo es."""
    texto = ("<b>Los dos errores al umbral de la app.</b> El AUC-ROC y el EER no fijan un umbral; la app sí: pide "
             "el PIN desde el umbral medio, el percentil 92 de las aperturas críticas del dueño en validación (o el "
             "95 de todas, si tiene menos de 50 críticas). La figura siguiente muestra, con ese umbral, las "
             "aperturas del dueño a las que se pediría el PIN (FRR, arriba) y las de otra persona que pasarían sin "
             "PIN (FAR, abajo). Los dos se mueven en sentido contrario, así que <b>un FRR bajo solo sirve si el FAR "
             "también lo es</b>.")
    con_lt = [(_celda(R, "frr_medio", a, "LT"), a) for a in R["algoritmos"]
              if _celda(R, "frr_medio", a, "LT") is not None and _celda(R, "far_medio", a, "LT") is not None]
    mejor = R.get("mejor")
    frr, far = _celda(R, "frr_medio", mejor, "LT"), _celda(R, "far_medio", mejor, "LT")
    if con_lt:
        v, a = min(con_lt)
        far_a = _celda(R, "far_medio", a, "LT")
        # Solo si de verdad deja pasar a casi todos: con un FAR bajo, su FRR bajo sería una virtud.
        if a != mejor and far_a >= 0.5 and (far is None or far_a > far):
            texto += (f" Con el lugar, {_el(a)} casi no le pide el PIN al dueño ({pct(v, 1)}), pero deja "
                      f"pasar sin PIN el {pct(_celda(R, 'far_medio', a, 'LT'), 1)} de las aperturas de otra persona: "
                      "es un modelo que casi no pide el PIN a nadie.")
    if frr is not None and far is not None:
        texto += (f" {_el(mejor, mayuscula=True)}, el de mejor AUC-ROC, se lo pide al dueño en el {pct(frr, 1)} de sus "
                  f"aperturas y deja pasar el {pct(far, 1)} de las de otra persona"
                  + (": el umbral está puesto para no molestar al dueño, y el precio es dejar pasar a una parte de "
                     "los demás." if round(far, 3) > round(frr, 3) else "."))
    return texto


def filas_h1_algoritmos(R: dict) -> list[list[str]]:
    """La tabla del cambio de AUC-ROC por algoritmo al sumar variables (analisis/h1.csv de ml/)."""
    n = len(R.get("duenos") or [])
    filas = [["Algoritmo", *[f"{b} → {m}" for b, m in pa.PARES_H1]]]
    for f in R.get("h1_algoritmos") or []:
        # Una celda con menos dueños que el resto lleva cuántos entre paréntesis (la nota lo dice).
        filas.append([pa.ALGORITMOS.get(f["algoritmo"], f["algoritmo"]),
                      *[_con_signo(f[par][0]) + (f" ({f[par][1]})" if 0 < f[par][1] != n else "")
                        for par in pa.PARES_H1]])
    return filas


def _h1_incompleta(R: dict) -> bool:
    n = len(R.get("duenos") or [])
    return any(0 < f[par][1] != n for f in R.get("h1_algoritmos") or [] for par in pa.PARES_H1)


def seccion_algoritmos(doc, R: dict, figs: Path, quienes: str, etiquetas: list[str]) -> None:
    """Cada algoritmo con cada grupo de variables: AUC-ROC, EER, los dos errores y el cambio de H1."""
    if not R["algoritmos"]:
        return
    doc.h2("Cada algoritmo con cada grupo de variables", reserva=12 * cm)
    nota = (f"Prueba con impostores cruzados; media de {quienes} y, en la raya, una desviación estándar hacia cada "
            "lado. T: tiempo y aplicación; L: lugar; M: movimiento.")
    doc.p(texto_auc_algoritmos(R))
    auc = pa.matriz_metrica(R, "auc_roc")
    doc.figura(g.barras_algoritmos(R["algoritmos"], etiquetas, [("AUC-ROC", *auc)], figs, "modelos_auc_algoritmos"),
               "AUC-ROC de cada algoritmo con cada grupo de variables", nota)
    doc.p(texto_eer_algoritmos(R))
    eer = pa.matriz_metrica(R, "eer")
    doc.figura(g.barras_algoritmos(R["algoritmos"], etiquetas, [("EER", *eer)], figs, "modelos_eer_algoritmos"),
               "EER de cada algoritmo con cada grupo de variables", nota)
    doc.p(texto_errores_algoritmos(R))
    frr, far = pa.matriz_metrica(R, "frr_medio"), pa.matriz_metrica(R, "far_medio")
    doc.figura(g.barras_algoritmos(R["algoritmos"], etiquetas, [("FRR: PIN al dueño", *frr),
                                                                 ("FAR: otra persona sin PIN", *far)],
                                   figs, "modelos_errores_algoritmos"),
               "Los dos errores de cada algoritmo al umbral que pide el PIN",
               nota + " Todas las aperturas de la prueba, no solo las críticas.")
    n = len(R["duenos"])
    doc.p("<b>H1, algoritmo por algoritmo.</b> La tabla siguiente es la prueba de H1 para cada algoritmo: cuánto "
          "cambia el AUC-ROC de cada dueño al sumar el lugar y el movimiento, comparado consigo mismo, y la media "
          "entre dueños. Un valor positivo dice que las variables sumadas mejoran la detección.")
    doc.tabla("Cambio del AUC-ROC al sumar variables, por algoritmo", filas_h1_algoritmos(R),
              [0.34, 0.22, 0.22, 0.22],
              f"Media de la diferencia de cada dueño en la prueba ({cuenta(n, 'dueño', 'dueños')}). "
              + ("Entre paréntesis, cuántos dueños tienen medidos los dos grupos, cuando no son todos. "
                 if _h1_incompleta(R) else "")
              + ("Sin intervalo de confianza: con menos de 5 dueños no hay pares suficientes, así que el "
                 "resultado es descriptivo." if n < 5 else
                 "El intervalo de confianza de cada diferencia está en analisis/h1.csv de la corrida de ml/."))


def seccion_importancia(doc, I: dict | None, figs: Path, quienes: str):
    if I is None or not I["bloques"]:
        return
    doc.p(texto_importancia(I))
    doc.figura(g.importancia(I["bloques"], I["variables"], figs), "Aporte de cada variable al modelo elegido",
               f"Caída media del AUC-ROC en validación al desordenar la variable o el bloque; media de {quienes}, "
               "cinco repeticiones. Las barras de la derecha son las variables que más aportan.")


# Hasta cuántos pares fuertes se listan: con 49 variables, las categorías excluyentes pueden ser muchos.
PARES_EN_TABLA = 15


def _rho(v) -> str:
    """Una correlación con dos decimales y el signo menos tipográfico."""
    return _n(v, 2).replace("-", "−")


def seccion_correlacion(doc, K: dict | None, figs: Path) -> None:
    """La correlación entre las variables («definan bien sus variables», profesor, 01/12), o nada sin ella."""
    if K is None:
        return
    fuertes = K["fuertes"]
    por_datos = [f for f in fuertes if f["construccion"] is None]
    quienes = cuenta(K["duenos"], "dueño", "dueños")
    doc.p("<b>Correlación entre las variables.</b> Dos variables muy correlacionadas le dicen casi lo mismo al "
          "modelo. Se mide con la correlación de Spearman, que dice si suben juntas sin suponer una recta, porque "
          "muchas variables son binarias, cíclicas o de colas largas: 1 es que suben juntas; −1, que una baja "
          "cuando la otra sube, y 0, que no tienen relación. Se calcula con las aperturas de entrenamiento de "
          "cada dueño, las suyas y las de sus impostores, que son las que ve su modelo, y se promedia entre "
          f"{quienes}.")
    doc.figura(g.calor_correlacion(K["etiquetas"], K["matriz"], figs),
               "Correlación entre las variables con nombre propio",
               f"Spearman media entre {quienes}, con las aperturas de entrenamiento. Faltan las 32 columnas "
               "binarias de la categoría de la app, la categoría anterior y el movimiento: están en la figura "
               "siguiente, con las 49 variables. Una raya: ningún dueño tuvo las dos variables cambiando a la vez.")
    # Los números de la nota salen de los grupos: si cambia el orden del modelo, cambian con él.
    tramos = [(k, (pa.GRUPOS_LTM + [(len(K["etiquetas_todas"]), "")])[i + 1][0], nombre)
              for i, (k, nombre) in enumerate(pa.GRUPOS_LTM)]
    doc.figura(g.calor_correlacion_todas(K["etiquetas_todas"], K["matriz_todas"], pa.GRUPOS_LTM, figs),
               "Correlación entre las 49 variables del modelo",
               f"Spearman media entre {quienes}, con las aperturas de entrenamiento, en el orden del modelo. "
               "Las líneas separan los grupos: "
               + ", ".join(f"{nombre.lower()} ({a + 1}–{b})" for a, b, nombre in tramos[:-1])
               + f" y {tramos[-1][2].lower()} ({tramos[-1][0] + 1}–{tramos[-1][1]}). "
               "Un recuadro marca los pares de 0,7 o más en valor absoluto; gris: el par no tiene valor, porque "
               "ningún dueño tuvo las dos variables cambiando a la vez.", alto_max=20 * cm)
    if not fuertes:
        doc.p(f"Ninguno de los {K['pares']} pares de las 49 variables llega a una correlación media de 0,7: "
              "ninguna variable repite a otra.")
    else:
        n_c = len(fuertes) - len(por_datos)
        doc.p(f"De los {K['pares']} pares de las 49 variables, "
              f"{'uno llega' if len(fuertes) == 1 else f'{len(fuertes)} llegan'} a una "
              f"correlación media de 0,7 o más, en valor absoluto: {n_c} por cómo se calculan y "
              f"{len(por_datos)} por los datos.")
        filas = [["Variable", "Variable", "ρ medio", "Entre dueños", "Por qué van juntas"]]
        for f in fuertes[:PARES_EN_TABLA]:
            filas.append([f["etiqueta_a"], f["etiqueta_b"], _rho(f["rho"]),
                          f"{_rho(f['minimo'])} a {_rho(f['maximo'])}",
                          "Por su cálculo: " + f["construccion"] if f["construccion"] else "Los datos"])
        doc.tabla("Los pares de variables más correlacionados", filas, [0.24, 0.24, 0.10, 0.14, 0.28],
                  f"Correlación de Spearman media entre {quienes}, de 0,7 o más en valor absoluto"
                  + (f"; los {PARES_EN_TABLA} más fuertes de {len(fuertes)}" if len(fuertes) > PARES_EN_TABLA
                     else "")
                  + ". «Por su cálculo»: van juntas por cómo se definen, no por la conducta de los participantes.")
    if K["constantes"]:
        nombres = [f"«{pa.etiqueta_variable(v)}»" for v in K["constantes"]]
        lista = nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]
        uno = len(nombres) == 1
        doc.p(f"De las 49 variables, {'una' if uno else len(nombres)} no {'cambió' if uno else 'cambiaron'} en las "
              f"aperturas de entrenamiento de ningún dueño, así que no le {'aporta' if uno else 'aportan'} nada "
              f"al modelo: {lista}. En la figura, todos {'sus pares' if uno else 'los pares de cada una'} van en gris.")
    doc.p("<b>Qué significa para la importancia.</b> Al desordenar una variable, el modelo todavía tiene a las "
          "que se le parecen, así que la importancia por permutación se reparte entre las variables "
          "correlacionadas: una puede parecer poco importante solo porque otra dice lo mismo. Por eso el aporte "
          "de un bloque (T, L o M) se mide desordenándolo entero, y no es la suma de sus variables."
          + (f" El par más correlacionado por los datos es «{por_datos[0]['etiqueta_a']}» con "
             f"«{por_datos[0]['etiqueta_b']}» (ρ = {_rho(por_datos[0]['rho'])}): lo que aporta una depende "
             "de que esté la otra." if por_datos else
             " Fuera de los pares que van juntos por su cálculo, ninguno llega a 0,7: las variables no se "
             "repiten entre sí." if fuertes else ""))


def seccion_regla(doc, G: dict | None) -> None:
    """¿Para qué un modelo? La comparación con una regla de solo ubicación (pedido del profesor, 01/12)."""
    if G is None:
        return
    f = G["filas"]
    n = G["participantes"]
    quienes = cuenta(n.get("todas") or n.get("criticas") or 0, "dueño", "dueños")
    if "todas" in n and "criticas" in n and n["criticas"] != n["todas"]:
        quienes += f" ({n['criticas']} en las críticas)"
    doc.h2("Comparación con una regla de solo ubicación", reserva=12 * cm)
    doc.p("Para saber si hace falta un modelo, se lo compara con la regla más simple que usa la misma idea que "
          "H1: <b>«fuera de un lugar habitual del dueño, pedir el PIN»</b>. Se mide sobre la misma prueba y con "
          "los mismos dueños que el modelo, al umbral que usa la app. Sin un GPS reciente la regla no sabe dónde "
          "está el celular, y se prueban sus dos salidas posibles: pedir el PIN o dejar pasar.")
    filas = [["Aperturas", "Decisión", "AUC-ROC", "PIN al dueño", "Impostor sin PIN",
              "Impostor sin PIN, con el PIN al dueño del modelo"]]
    for aperturas, rotulo in (("todas", "Todas"), ("criticas", "Críticas")):
        base = f.get((aperturas, "pin")) or f.get((aperturas, "acepta"))
        if base is None:
            continue
        filas.append([rotulo, "Modelo", _n(base["auc_modelo_mean"]), _pct(base["frr_modelo_mean"]),
                      _pct(base["far_modelo_mean"]), "—"])
        for variante, decision in (("pin", "Regla; sin GPS, pide el PIN"), ("acepta", "Regla; sin GPS, deja pasar")):
            r = f.get((aperturas, variante))
            if r is not None:
                filas.append(["", decision, _n(r["auc_regla_mean"]), _pct(r["frr_regla_mean"]),
                              _pct(r["far_regla_mean"]), _pct(r["far_regla_a_frr_modelo_mean"])])
    doc.tabla("El modelo frente a la regla de solo ubicación, en la prueba", filas,
              [0.12, 0.24, 0.13, 0.12, 0.14, 0.25],
              f"Media de {quienes}; prueba con impostores cruzados. La "
              "última columna mueve el umbral de la regla hasta que le pida el PIN al dueño tanto como el modelo, "
              "para comparar a igual molestia.")
    t, c = f.get(("todas", "pin")), f.get(("criticas", "pin"))
    if t is not None:
        frase = (f"La regla que pide el PIN sin GPS deja pasar al {_pct(t['far_regla_mean'])} de los impostores y "
                 f"le pide el PIN al dueño en el {_pct(t['frr_regla_mean'])} de sus aperturas"
                 + (f" y en el {_pct(c['frr_regla_mean'])} de sus críticas" if c is not None else "")
                 + f"; el modelo, al {_pct(t['far_modelo_mean'])} y en el {_pct(t['frr_modelo_mean'])}. Con el "
                 f"mismo PIN al dueño que el modelo, la regla deja pasar al {_pct(t['far_regla_a_frr_modelo_mean'])}"
                 f" de los impostores.")
        k, n = G["gana"]["todas"]
        if n:
            frase += f" El modelo tiene mayor AUC que la regla en {k} de {cuenta(n, 'dueño', 'dueños')}."
        dueno, otros = G["sin_gps"]
        if dueno is not None and otros is not None and otros > dueno:
            frase += (f" Una parte de la diferencia es del celular y no de la persona: las aperturas sin GPS reciente "
                      f"son el {_pct(dueno, 0)} en los dueños y el {_pct(otros, 0)} en los impostores cruzados (M15).")
        doc.p(frase)


def seccion_modelo(doc, D: dict, figs: Path) -> dict | None:
    """Los resultados del modelo (la última corrida de ml/: control, ensayo u oficial) y la prueba de campo.

    Sin corrida ni prueba de campo en datos.json no agrega nada.
    """
    R = pa.resumen_modelos(D)
    C = pa.resumen_campo(D)
    if R is None and C is None:
        return None
    doc.h1(pa.TITULO_MODELO[R["corrida"] if R is not None else "control"], nueva_pagina=True)
    if R is not None:
        validos = R["validos"]
        cumplen = ("ninguno cumple la regla de validez" if not validos else
                   f"{len(validos)} {'cumple' if len(validos) == 1 else 'cumplen'} la regla de validez "
                   f"({lista(validos)})")
        exploratoria = R["estado"] != "validez_plan"
        doc.p(f"Estos resultados salen {pa.NOMBRE_CORRIDA[R['corrida']]} sobre el corte del {fecha(R['corte'])}/"
              f"{R['corte'].year}, con los datos hasta el día anterior. De "
              f"{cuenta(len(R['validez']), 'candidato', 'candidatos')}, {cumplen}: 20 días con datos y el 70 % "
              "de las ventanas cubiertas. Los demás no tienen modelo propio, pero sí entran como impostores de "
              "los válidos. La prueba usa impostores cruzados: las aperturas de los otros participantes, medidas "
              "contra los lugares del dueño."
              + (" Con tan pocos dueños, son un indicio y no el resultado del estudio." if R["corrida"] != "oficial"
                 else "")
              + (" <b>Es una corrida exploratoria:</b> mide como dueños también a quienes no cumplen la regla, "
                 "así que sus cifras sirven para ensayar, no para el estudio." if exploratoria else ""))
        quienes = "los dueños evaluados" if exploratoria else "los dueños válidos"
        doc.tabla("Validez de cada candidato para entrenar su modelo", [
            ["Código", "Días con datos", "Cobertura", "¿Válido?", "Motivo"],
            *[[v["codigo"], str(v["dias_con_datos"] or 0), pct(v["cobertura"] or 0, 1),
               "Sí" if v["valido"] else "No", motivos(v)]
              for v in R["validez"]],
        ], [0.14, 0.17, 0.15, 0.14, 0.40], "Cobertura: ventanas de 15 minutos cubiertas entre el inicio y el "
           "último día del corte.")
        if R["algoritmos"]:
            etiquetas = [ETIQUETAS_GRUPO[x] for x in pa.GRUPOS]
            doc.p("<b>Cómo leer el AUC-ROC.</b> Es la probabilidad de que, tomando al azar una apertura de otra "
                  "persona y una del dueño, el modelo le dé más riesgo a la de la otra persona. 0,5 es el azar, 1 "
                  "es una separación perfecta y la meta del plan es 0,75. <b>No es un porcentaje de aciertos</b>: un "
                  "AUC de 0,94 no significa acertar el 94 % de las veces; cuántas veces se equivoca la app depende "
                  "del umbral, y se muestra más abajo. En la figura siguiente, cada fila es un algoritmo y cada "
                  "columna un grupo de variables; cuanto más oscura la celda, mejor separa al dueño de los demás. "
                  "Leída por filas, dice cuánto mejora un mismo algoritmo al sumar el lugar y el movimiento.")
            doc.figura(g.calor_modelos(R["algoritmos"], etiquetas, pa.matriz_calor(R), figs),
                       "AUC-ROC por algoritmo y grupo de variables",
                       f"Prueba con impostores cruzados; media de {quienes}. T: tiempo y aplicación; L: "
                       "lugar; M: movimiento. 0,5 es el azar y 1, una separación perfecta. Supervisados: bosque, "
                       "MLP, regresión logística y árbol; de una clase: Isolation Forest, kNN y autoencoder.")
            mg, med = R["mejor_grupo"], R["media_grupo"]
            if mg.get("T") is not None and mg.get("LT") is not None:
                doc.p(texto_h1(R["mejor"], mg, med, len(R["duenos"]) if R["corrida"] == "oficial" else None))
            doc.figura(g.h1_barras(etiquetas, [(f"{pa.ALGORITMOS.get(R['mejor'], R['mejor'])} (mejor)",
                                                [mg.get(x) for x in pa.GRUPOS]),
                                               ("Media de los algoritmos", [med[x] for x in pa.GRUPOS])],
                                   figs),
                       "Ablación de H1: AUC-ROC por grupo de variables",
                       f"Prueba con impostores cruzados; media de {quienes}.")
            if R["corrida"] == "oficial":
                doc.p(texto_h2(len(R["duenos"])))
            seccion_algoritmos(doc, R, figs, quienes, etiquetas)
        seccion_importancia(doc, pa.resumen_importancia(D, R), figs, quienes)
        seccion_correlacion(doc, pa.resumen_correlacion(D), figs)
        if R["elegidos"]:
            r = R["resumen"]
            doc.p(f"El modelo de cada dueño se elige solo con su validación. En la prueba, el promedio entre "
                  f"dueños es AUC-ROC {_pm(r['auc_roc'])}, AUC-PR {_pm(r['auc_pr'])} y EER {_pm(r['eer'])}. La "
                  "meta del plan es un AUC-ROC de al menos 0,75 con impostores cruzados.")
            filas = [["Dueño", "Modelo", "AUC-ROC", "AUC-PR", "EER", "PIN al dueño", "Impostor sin PIN",
                      "Umbrales medio / alto"]]
            for e in R["elegidos"]:
                p = e["prueba"] or {}
                filas.append([e["codigo"], f"{pa.ALGORITMOS.get(e['algoritmo'], e['algoritmo'])} {e['grupo']}",
                              _n(p.get("auc_roc")), _n(p.get("auc_pr")), _n(p.get("eer")),
                              "—" if p.get("frr_medio") is None else pct(p["frr_medio"], 1),
                              "—" if p.get("far_medio") is None else pct(p["far_medio"], 1),
                              f"{_n(p.get('umbral_medio'))} / {_n(p.get('umbral_alto'))}"])
            doc.tabla("Modelo elegido para cada dueño válido, en la prueba", filas,
                      [0.10, 0.21, 0.09, 0.09, 0.08, 0.11, 0.12, 0.20],
                      "PIN al dueño: sus aperturas en la prueba que pasarían el umbral medio (todas, no solo las "
                      "críticas). Impostor sin PIN: aperturas de otros que quedarían bajo el umbral medio. Los "
                      "umbrales son el percentil 92 y el 95 de las aperturas críticas del dueño en validación, o "
                      "el 95 y el 99 de todas si tiene menos de 50 críticas.")
            doc.p("<b>Qué errores comete en la práctica.</b> La tabla siguiente es la matriz de confusión de cada "
                  "dueño al umbral medio, que es el que usa la app para pedir el PIN, contada en aperturas de la "
                  "prueba. Sus dos errores son las dos situaciones de la introducción: pedirle el PIN al dueño "
                  "(por ejemplo, en un lugar nuevo) es una molestia que se resuelve con su PIN; dejar entrar sin "
                  "PIN a otra persona que ya desbloqueó el celular es el error de seguridad. Bajar el umbral "
                  "reduce el segundo a costa del primero, y el límite lo pone la activación: el dueño no puede "
                  "pasar del 10 % de PIN en sus aperturas críticas.")
            doc.tabla("Matriz de confusión al umbral de la app, en la prueba", filas_errores(R["elegidos"]),
                      [0.10, 0.225, 0.225, 0.225, 0.225],
                      "Todas las aperturas de la prueba, no solo las críticas. «Otra persona» son las aperturas de "
                      "los demás participantes medidas contra los lugares del dueño (impostores cruzados).")
        seccion_regla(doc, pa.resumen_regla(D))
    if C is not None:
        doc.h2("Prueba de campo del launcher")
        lat = C["latencia"] or {}
        doc.p(f"Los participantes aportaron los datos con la aplicación de recolección; el launcher lo probaron "
              f"solo los integrantes del equipo. Corre en las cuentas de prueba del proyecto de desarrollo, con el "
              f"modelo de cada integrante entrenado con sus datos reales. Sus códigos son los de esas cuentas, no "
              f"los de la recolección. Aprender el patrón exige semanas de historial, pero aplicarlo a una "
              f"apertura nueva es un cálculo local en el celular, sin red. Hubo {cuenta(C['total'], 'evaluación', 'evaluaciones')} de apps críticas. Con la "
              f"protección activa: {C['activas']}; en {C['pin_activas']} se pidió el PIN y en "
              f"{C['ocultas_activas']} se ocultaron las críticas. El dueño respondió «Fui yo» "
              f"{cuenta(C['fui_yo'], 'vez', 'veces')}"
              + (f". La evaluación tardó {_n(lat.get('mediana'), 1)} ms de mediana en el celular (P95 "
                 f"{_n(lat.get('p95'), 1)} ms, máximo {_n(lat.get('maximo'), 0)} ms)." if lat.get("n") else "."))
        if C["dias"]:
            doc.tabla("Evaluaciones por día y cuenta de prueba", [
                ["Cuenta", "Día", "Modo", "Evaluaciones", "Pedirían PIN", "Ocultarían"],
                *[[x["codigo"], f"{fecha(x['dia'])}", x["modo"].capitalize(), str(x["n"]), str(x["pin"]),
                   str(x["alto"])] for x in C["dias"]],
            ], [0.14, 0.14, 0.18, 0.18, 0.18, 0.18], "En sombra el launcher registra lo que habría hecho, "
               "sin actuar; se activa tras un día con 5 evaluaciones o más y 10 % de PIN o menos.")
        if C["modelos"]:
            doc.tabla("Modelos vigentes en las cuentas de prueba", [
                ["Cuenta", "Versión", "Umbral medio", "Umbral alto", "Publicado"],
                *[[m["codigo"], m["version"], _n(m["umbral_medio"], 4), _n(m["umbral_alto"], 4),
                   fecha(dt.date.fromisoformat(m["publicado"]))] for m in C["modelos"]],
            ], [0.12, 0.46, 0.14, 0.14, 0.14])
    return R


# «Se midió en …»: pa.NOMBRE_CORRIDA dice «del ensayo», que no sirve después de «en».
EN_CORRIDA = {"control": "en la corrida de control", "ensayo": "en el ensayo", "oficial": "en la corrida oficial"}


def seccion_escala(doc, E: dict | None, C: dict | None, corrida: str | None) -> None:
    """Cuánto costaría actualizar los modelos de 1000 usuarios (pedido del profesor, 01/12)."""
    if E is None:
        return
    N = miles(E["usuarios"])
    doc.h2(f"Escala a {N} usuarios", reserva=12 * cm)
    doc.p(f"Actualizar el modelo de un usuario es lo que hace el entrenamiento con cada dueño: preparar sus "
          f"variables, entrenar y calibrar sus 21 candidatos, medirlos y exportar el elegido. Se midió "
          f"{EN_CORRIDA.get(corrida, 'en la corrida')}, en la PC del equipo y en un solo proceso: "
          f"{duracion(E['segundos_dueno'])} por dueño de media ({duracion(E['segundos_max'])} el que más tardó), "
          f"con {miles(E['filas'])} aperturas de entrenamiento, de las que {miles(E['filas_otros'])} son de los "
          f"otros participantes, que hacen de impostores. La importancia por permutación y SHAP son análisis del "
          f"estudio y no forman parte de la actualización.")
    filas = [["Impostores de cada dueño", "Por dueño", f"{N} usuarios, en un proceso"],
             ["Una muestra fija, del tamaño de la medida", duracion(E["segundos_dueno"]),
              duracion(E["horas_fija"] * 3600)]]
    if E["segundos_todos"] is not None:
        filas.append(["Todas las aperturas de los demás", duracion(E["segundos_todos"]),
                      duracion(E["horas_todos"] * 3600)])
    doc.tabla(f"Tiempo de actualizar los modelos de {N} usuarios", filas, [0.42, 0.22, 0.36],
              f"Medido en {cuenta(E['duenos'], 'dueño', 'dueños')}; los impostores de cada uno eran las aperturas de "
              + (cuenta(E['impostores'][0], 'participante', 'participantes') if E['impostores'][0] == E['impostores'][1]
                 else f"entre {E['impostores'][0]} y {E['impostores'][1]} participantes")
              + f", y con {N} usuarios serían de {miles(E['usuarios'] - 1)}. "
              "La segunda fila supone que el tiempo crece en proporción a las aperturas de "
              "entrenamiento: es una cota inferior, porque algunos algoritmos crecen más rápido.")
    texto = ("Con todos los demás como impostores, cada dueño suma las aperturas de los otros, así que el costo "
             "total crece con el cuadrado de los usuarios. Con una muestra fija de impostores por dueño crece en "
             "línea recta, y cada modelo es independiente de los demás: se pueden entrenar en paralelo, uno por "
             "núcleo, y repartir el reentrenamiento a lo largo de la semana.")
    if E["bytes_modelo"]:
        texto += (f" Lo que descarga cada celular (el modelo, su perfil de lugares y su manifiesto) pesa "
                  f"{tamano(E['bytes_modelo'])}: {tamano(E['bytes_total'])} en total para "
                  f"{N} usuarios, y cada uno baja solo el suyo.")
    lat = (C or {}).get("latencia") or {}
    texto += (" La evaluación no le cuesta nada al servidor: corre en el celular"
              + (f", en {_n(lat.get('mediana'), 1)} ms de mediana" if lat.get("n") else "")
              + ", así que ese costo no crece con los usuarios.")
    doc.p(texto)


def seccion_implementacion(doc, E: dict | None = None, C: dict | None = None, corrida: str | None = None) -> None:
    """Qué pasa después de la instalación (pedido del profesor, 01/12). Sale de infra/README y mobile/README."""
    doc.h1("Implementación y mantenimiento", nueva_pagina=True)
    doc.p("Esta sección responde qué hace falta para poner ContextApp en marcha y qué hay que hacer después de "
          "la instalación para que siga funcionando. Resume los manuales del repositorio: la operación de la PC "
          "y sus fallas conocidas están en <i>infra/README</i>, la aplicación en <i>mobile/README</i> y la "
          "instalación en el celular en la guía de instalación por marca.")
    doc.h2("Puesta en marcha")
    doc.tabla("Pasos para poner el sistema en marcha, en orden", [
        ["Paso", "Qué se hace", "Responsable"],
        ["1. Servidor (Supabase)", "Se aplican las migraciones, primero en el proyecto de desarrollo y después en el "
         "real. Cada una da sus propios permisos y activa la seguridad por fila: cada participante solo ve lo suyo. "
         "Es la fuente de verdad: el celular nunca decide sobre el modelo, la privacidad ni la identidad", "Elvis"],
        ["2. PC del equipo", "Docker Desktop con RabbitMQ, PostgreSQL, Prometheus y Grafana. La configuración "
         "(<i>infra/.env</i>) solo la lee la cuenta del responsable. Se programa el respaldo diario en otro disco "
         "físico", "Elvis"],
        ["3. Aplicación", "La APK se compila y publica sola al integrar un cambio: la de desarrollo desde la rama "
         "principal y la de los participantes desde la rama de producción. Va siempre firmada con la misma clave, "
         "para instalarse encima de la anterior sin perder datos", "Steven"],
        ["4. Participante", "Descarga la APK con el código QR, sigue la guía de su marca (permisos, ahorro de "
         "batería, autoencendido), desactiva la pausa por desuso (sin ella, Android puede detener la app tras "
         "semanas sin abrirla), marca sus apps críticas, entra con su cuenta y acepta el consentimiento. El día 1 "
         "lo fija el servidor con el primer envío, y la captura se detiene sola a los 30 días o en la fecha tope",
         "Elvis y Steven"],
        ["5. Modelo", "Se congela un corte, se entrena el modelo de cada dueño y se publica: el registro sube el "
         "modelo ONNX y su perfil, comprueba sus huellas y lo marca vigente. El launcher, que solo trae la APK "
         "de desarrollo, se elige como pantalla de inicio y descarga el modelo. Sigue en sombra y se activa al día "
         "siguiente del primer día de Lima con 5 evaluaciones o más y 10 % de PIN o menos. ContextApp no aparece en el cajón de apps: "
         "el dueño entra manteniendo presionado el fondo y poniendo su PIN",
         "Juan entrena; Elvis publica"],
    ], [0.18, 0.64, 0.18])
    doc.h2("Mantenimiento de rutina", reserva=10 * cm)
    doc.tabla("Qué se hace y cada cuánto", [
        ["Cuándo", "Tarea", "Cómo"],
        ["Al prender la PC", "Vaciar lo acumulado y comprobar que Supabase y la PC tengan los mismos eventos, las "
         "colas de error vacías, quién quedó sin sesión y el último respaldo", "«prender proyecto», un comando; "
         "unos 2 minutos"],
        ["Antes de apagarla", "Respaldar si hace falta y detener los servicios sin perder nada", "«apagar "
         "proyecto». Los eventos esperan en Supabase: con 80 participantes hay unos 7 días de margen"],
        ["Cada día", "Respaldo del histórico (se guardan 14) y revisión del panel de cobertura", "Tarea programada "
         "de Windows y Grafana"],
        ["Cada semana", "Reiniciar Docker Desktop, que puede quedar abierto sin responder", "A mano"],
        ["Cuando cambian los hábitos", "El juicio diario detecta más del 10 % de PIN en 3 días seguidos con datos (un día con "
         "menos de 5 evaluaciones no cuenta ni corta la racha) y propone umbrales nuevos con 100 puntajes «Fui yo» o más de los últimos 30 días", "Una persona los revisa y los publica "
         "con el mismo comando que el modelo"],
        ["Con una versión de la app", "Como máximo una APK al mes para los participantes, avisada al grupo. Quien "
         "no actualiza sigue con la anterior hasta su corte", "Integrar en la rama de producción"],
    ], [0.2, 0.5, 0.3])
    doc.h2("Fallas conocidas y qué hacer", reserva=19 * cm)
    doc.tabla("Las fallas más frecuentes y su solución", [
        ["Falla", "Cómo se nota", "Qué hacer"],
        ["Docker Desktop colgado", "Abre, pero no responde; nada llega a la PC", "Reiniciar Docker Desktop. Los "
         "eventos esperan en Supabase"],
        ["Base de la PC en recuperación tras un apagado brusco", "El servicio de ingesta se reinicia en bucle",
         "Esperar unos 3 minutos: se recupera sola. Nunca borrar el volumen de datos"],
        ["Corte de internet", "Los servicios no encuentran a Supabase y se reinician", "Esperar: se levantan "
         "solos y no se pierde nada"],
        ["Sesión revocada en un celular", "El celular captura pero no envía; el aviso lo da «prender proyecto»",
         "Que el participante vuelva a entrar con su misma cuenta: lo capturado se envía entonces"],
        ["Un participante deja de enviar", "El panel de cobertura lo marca en «A quién llamar»", "Contactarlo y "
         "revisar permisos, ahorro de batería y autoencendido"],
        ["Eventos rechazados", "Una cola de error (DLQ) con mensajes: eran inválidos o no cumplían su contrato",
         "Leer el motivo. Si fue una falla ya resuelta, devolverlos a su cola; si el evento era inválido, no "
         "devolverlo: corregir la app"],
        ["La app no avisa de una versión nueva", "Solo la APK compilada por el CI revisa si hay versión nueva; "
         "una compilada en una laptop nunca avisa", "Instalar la del CI. Como las firmas difieren, hay que "
         "desinstalar la otra antes, y se pierde lo que no se había enviado"],
        ["El launcher se cierra por falta de memoria", "Una apertura crítica no muestra la decisión; Android "
         "reinicia el launcher", "Volver al inicio y repetir la apertura. Antes de una demo, cerrar los juegos y "
         "las apps pesadas"],
        ["Sin un punto de GPS reciente", "El modelo pide PIN u oculta al dueño con más frecuencia: no hay un "
         "punto de los 15 minutos previos con 100 m de error o menos", "Pasa aun con la ubicación activada. El "
         "dueño entra con su PIN y responde «Fui yo». Es una limitación declarada (M15)"],
    ], [0.27, 0.35, 0.38], "Resumen de las 16 fallas registradas, con su detección y prevención, en "
       "<i>infra/README</i> («Fallas conocidas y qué hacer»), junto con el registro de incidentes. Las tres "
       "últimas son del celular: salen de <i>mobile/README</i> y de la prueba de campo.")
    seccion_escala(doc, E, C, corrida)
    doc.h2("Al terminar el estudio")
    doc.p("Si un participante se retira, el servidor borra todos sus datos y sus modelos, y puede pedir antes una "
          "copia completa. El 31/12/2026 las coordenadas pasan de 4 a 3 decimales (de unos 11 m a unos 110 m) en "
          "las dos bases a la vez, como promete el consentimiento: el comando se niega antes de esa fecha, deshace "
          "todo si queda alguna coordenada con 4 decimales y, después, se hace un respaldo nuevo y se borran los "
          "anteriores. Los archivos de datos del entrenamiento se borran de cada máquina; quedan las variables "
          "calculadas y los resultados.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("datos")
    ap.add_argument("raiz", type=Path)
    ap.add_argument("salida")
    ap.add_argument("--docente", default="")
    args = ap.parse_args()
    diagrama = args.raiz / "docs" / "arquitectura" / "diagrama.png"
    diagrama_datos = args.raiz / "docs" / "arquitectura" / "modelo_datos.png"

    D = json.loads(Path(args.datos).read_text(encoding="utf-8"))
    salida = Path(args.salida)
    figs = salida.parent / "figuras"
    figs.mkdir(parents=True, exist_ok=True)

    # El instante de la extracción, no el de esta corrida: así el PDF y el
    # cuaderno, que leen el mismo datos.json, dan las mismas cifras.
    ahora = (dt.datetime.fromisoformat(D["extraido_en"]).astimezone(LIMA) if "extraido_en" in D
             else dt.datetime.now(LIMA))
    hoy = ahora.date()
    pruebas = contar_pruebas(args.raiz)
    total_pruebas = pruebas["backend"] + pruebas["ml"] + pruebas["sql"]
    av = leer_avance(args.raiz, hoy)
    CIERRE = dt.date(2026, 11, 16)
    CONGELA = dt.date(2026, 11, 25)

    # ---------------------------------------------------- participantes
    P = D["participantes"]
    cuentas = len(P)
    instalaron = [p for p in P if p["flavor"]]
    con_consent = [p for p in P if p["consentimiento"]]
    con_perfil = [p for p in P if p["tiene_perfil"]]
    activos = sorted([p for p in P if p["inicio"] and not p["retirado"]], key=lambda p: p["codigo"])
    for p in activos:
        p["inicio"] = d(p["inicio"])
    codigos = [p["codigo"] for p in activos]
    inicio = {p["codigo"]: p["inicio"] for p in activos}
    meta_part = 20

    # ---------------------------------------------------- cobertura
    # La misma cuenta que el cuaderno (participantes.py): días completos, sin el
    # día 1 ni hoy ni ayer.
    M = pa.calcular(D, ahora)
    C = M["cobertura"]
    cob, dia0, dias, matriz = C["cob"], C["dia0"], C["dias"], C["matriz"]
    resumen, ultimo_completo = C["resumen"], C["ultimo_completo"]
    con_cob = [c for c in codigos if resumen[c]["cobertura"] is not None]
    cob_media = float(np.mean([resumen[c]["cobertura"] for c in con_cob])) if con_cob else 0.0

    # ---------------------------------------------------- eventos
    por_tipo_dia = collections.defaultdict(lambda: collections.Counter())
    total_tipo = collections.Counter()
    for r in D["eventos_tipo_dia"]:
        tipo = r["tipo"].replace("pe.uni.contextapp.", "")
        nombre = next((n for pref, n in TIPOS if tipo.startswith(pref)), "Otros")
        dia = d(r["dia"])
        if dia < dia0 or dia > hoy:
            continue
        por_tipo_dia[nombre][dia] += r["n"]
        total_tipo[nombre] += r["n"]
    # «Otros» son los cambios de consentimiento: unos pocos, no se dibujan.
    total_tipo.pop("Otros", 0)
    nombres_series = [n for _, n in TIPOS]
    series = {n: [por_tipo_dia[n][x] for x in dias] for n in nombres_series}
    total_eventos = sum(total_tipo.values())
    eventos_real = next((e["n"] for e in D["eventos_origen"] if e["origen"] == "real"), 0)

    # ---------------------------------------------------- uso
    cats = collections.defaultdict(lambda: [0, 0])
    for r in D["usos_categoria"]:
        cats[r["categoria"]][1 if r["es_critica"] else 0] += r["n"]
    orden = sorted(cats, key=lambda k: -(cats[k][0] + cats[k][1]))
    aperturas = sum(a + b for a, b in cats.values())
    criticas = sum(b for _, b in cats.values())
    hora = np.zeros((7, 24))
    for r in D["usos_hora"]:
        hora[r["dow"] - 1, r["hora"]] += r["n"]
    # Cada día de la semana no aparece las mismas veces: se divide por los
    # días-participante con datos de ese día de la semana.
    dias_part = np.zeros(7)
    for c in codigos:
        for dia, r in cob[c].items():
            if r["eventos"] > 0 and dia < hoy:
                dias_part[dia.isoweekday() - 1] += 1
    hora_prom = hora / np.maximum(1, dias_part)[:, None]
    franja = hora.sum(axis=0)
    hora_pico = int(np.argmax(franja))
    madrugada = franja[0:6].sum() / max(1, franja.sum())
    prom_habil = hora_prom[0:5].sum(axis=1).mean()
    prom_finde = hora_prom[5:7].sum(axis=1).mean()
    sesiones = D["sesiones"]
    dur = np.array([s["duracion_s"] / 60 for s in sesiones])
    apps = np.array([s["apps_abiertas"] or 0 for s in sesiones])
    sin_apps = float((apps == 0).mean()) if len(apps) else 0
    crit_ses = float(np.mean([(s["apps_criticas_abiertas"] or 0) > 0 for s in sesiones])) if sesiones else 0

    # ---------------------------------------------------- contexto
    gps_ap = collections.defaultdict(lambda: {True: [0, 0], False: [0, 0]})
    for r in D["gps_en_aperturas"]:
        gps_ap[r["codigo"]][r["es_critica"]][0] += r["aperturas"]
        gps_ap[r["codigo"]][r["es_critica"]][1] += r["con_gps"]
    cod_ctx = [c for c in codigos if c in gps_ap]
    pct_todas, pct_crit = [], []
    for c in cod_ctx:
        t = gps_ap[c][True][0] + gps_ap[c][False][0]
        con = gps_ap[c][True][1] + gps_ap[c][False][1]
        pct_todas.append(con / t * 100 if t else 0)
        ct = gps_ap[c][True]
        pct_crit.append(ct[1] / ct[0] * 100 if ct[0] else None)
    crit_validos = [v for v in pct_crit if v is not None]
    sin_gps_crit = [100 - v for v in crit_validos]
    actividades = [(ACTIVIDADES.get(r["actividad"], r["actividad"]), r["n"]) for r in D["movimiento"]]
    total_mov = sum(n for _, n in actividades)

    gps_dia = collections.defaultdict(list)
    for r in D["ubicaciones_dia"]:
        c, dia = r["codigo"], d(r["dia"])
        if c in inicio and inicio[c] < dia < hoy:
            gps_dia[c].append(r["n"])
    cel_dia = collections.defaultdict(list)
    for r in D["celular"]:
        c, dia = r["codigo"], d(r["dia"])
        if c in inicio and inicio[c] < dia < hoy:
            cel_dia[c].append(r["muestras"])
    med_gps_c = {c: float(np.median(v)) for c, v in gps_dia.items() if v}
    med_cel_c = {c: float(np.median(v)) for c, v in cel_dia.items() if v}
    med_cel = list(med_cel_c.values())
    # Sin días completos todavía (todos en su día 1), no hay medianas que comparar.
    gps_min = min(med_gps_c, key=med_gps_c.get) if med_gps_c else None
    gps_max = max(med_gps_c, key=med_gps_c.get) if med_gps_c else None
    gps_bajo = sorted(c for c, v in med_gps_c.items() if v < 48)
    gps_alto = sorted(c for c, v in med_gps_c.items() if v >= 48)
    total_gps = sum(r["n"] for r in D["ubicaciones_dia"])
    lugares = collections.Counter(r["tipo"] for r in D["lugares"] for _ in range(r["n"]))
    con_casa = len({r["codigo"] for r in D["lugares"] if r["tipo"] == "casa"})

    # ---------------------------------------------------- perfil y equipos
    paneles = []
    for clave, (titulo, valores) in PERFIL.items():
        cuenta = {r["valor"]: r["n"] for r in D[clave]}
        paneles.append((titulo, [(ETIQ_PERFIL.get(v, v), cuenta.get(v, 0)) for v in valores]))
    n_perfil = sum(r["n"] for r in D["perfil_edad"])
    rangos_edad = sum(1 for r in D["perfil_edad"] if r["n"] >= 2 and r["valor"] != "prefiero_no_responder")
    marcas = collections.Counter(p["modelo_celular"].split()[0].capitalize() for p in instalaron if p["modelo_celular"])
    versiones = collections.Counter(f"Android {13 if p['version_android']==33 else 14 if p['version_android']==34 else 15 if p['version_android']==35 else 16 if p['version_android']==36 else p['version_android']}" for p in instalaron if p["version_android"])
    alertas = {r["codigo"]: r["n"] for r in D["alertas"]}
    simulacros = {r["escenario"]: r["n"] for r in D["simulacros"]}
    tam_pc = D["tamano"][0]["bytes"] / 1e6
    tam_sb = D["supabase_tamano"][0]["bytes"] / 1e6

    # ---------------------------------------------------- figuras
    hitos = [(dt.date(2026, 11, 16), "16/11\ncierre de\ninstalación"),
             (pa.SIMULACROS, "24/11\ninicio de\nsimulacros"),
             (pa.TOPE, "02/12\ntope")]
    f_embudo = g.embudo([("Cuentas creadas", cuentas), ("Instalaron la app", len(instalaron)),
                         ("Con consentimiento vigente", len(con_consent)),
                         ("Completaron el perfil", len(con_perfil)),
                         ("Envían datos reales", len(activos))], meta_part, figs)
    f_gantt = g.gantt(activos, hoy, hitos, figs)
    f_eventos = g.eventos_por_dia(dias, series, figs)
    f_mapa = g.mapa_cobertura(codigos, dias, matriz, inicio, figs)
    f_barras = g.barras_cobertura(codigos, [resumen[c]["cobertura_validez"] or 0 for c in codigos],
                                  [resumen[c]["dias_validez"] for c in codigos], figs)
    f_muestreo = g.muestreo(codigos, gps_dia, cel_dia, 96, figs)
    f_hora = g.mapa_horario(hora_prom, figs, "Aperturas por participante\ny día (promedio)")
    f_cat = g.categorias([CATEGORIAS.get(k, k) for k in orden], [cats[k][0] for k in orden],
                         [cats[k][1] for k in orden], figs)
    f_ses = g.sesiones(dur, apps, figs)
    f_ctx = g.contexto(cod_ctx, pct_todas, pct_crit, actividades, figs)
    f_perfil = g.perfil(paneles, figs)
    f_disp = g.dispositivos(marcas.most_common(), sorted(versiones.items()), figs)
    f_div = g.division_temporal(figs)
    f_sem = g.avance_semanas(av["semanas"], av["pct"], av["actual"], figs)
    integ = av["integrantes"]
    f_int = g.avance_integrantes(["Elvis (plataforma)", "Steven (celular)", "Juan (modelo)"],
                                 [integ[n]["hechas"] for n in ("Elvis", "Steven", "Juan")],
                                 [integ[n]["plan"] for n in ("Elvis", "Steven", "Juan")],
                                 [integ[n]["debian"] for n in ("Elvis", "Steven", "Juan")], figs)

    # ---------------------------------------------------- documento
    doc = Doc(figs)
    dia_txt = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"
    hora_txt = f"{ahora.hour:02d}:{ahora.minute:02d}"

    # Portada (APA 7, trabajo de estudiante)
    doc.story.append(Spacer(1, 5.2 * cm))
    doc.p("ContextApp: reporte de avance de la recolección de datos para un modelo "
          "predictivo de seguridad móvil", titulo_portada)
    doc.p("", centro)
    doc.p("Elvis Arboleda, Steven Cadillo y Juan Medina", centro)
    doc.p("Facultad de Ingeniería Industrial y de Sistemas, Universidad Nacional de Ingeniería", centro)
    doc.p("Desarrollo Adaptativo e Integración con Software", centro)
    if args.docente:
        doc.p(args.docente, centro)
    doc.p(f"{dia_txt}, {hora_txt} (hora de Lima)", centro)
    doc.story.append(PageBreak())

    # Resumen
    doc.p("Resumen", h1)
    doc.p(
        f"ContextApp busca detectar si el celular lo está usando su dueño u otra persona, a partir de "
        f"<i>dónde</i>, <i>cuándo</i> y <i>qué tipo de aplicación</i> se abre, para pedir un PIN u ocultar "
        f"las aplicaciones críticas cuando el riesgo es alto. Este reporte presenta el estado del estudio al "
        f"{dia_txt}. De {cuentas} cuentas creadas, {len(activos)} participantes "
        + ("envían datos reales; la meta es" if hoy <= pa.TOPE else "enviaron datos reales; la meta era")
        + f" {meta_part}. La plataforma ha recibido {miles(eventos_real)} eventos reales, entre ellos "
        f"{miles(aperturas)} aperturas de aplicaciones ({pct(criticas / aperturas, 1)} críticas), "
        f"{miles(len(sesiones))} sesiones de uso y {miles(total_gps)} puntos de ubicación. La cobertura media "
        f"de captura, medida en ventanas de 15 minutos de los días completos, es de {pct(cob_media)} frente a una "
        f"meta de 70 %. "
        + (f"El hallazgo principal de esta etapa es que la captura en segundo plano depende del celular: con la "
           f"misma aplicación, la mediana de puntos de GPS por día va de {med_gps_c[gps_min]:.0f} ({gps_min}) a "
           f"{med_gps_c[gps_max]:.0f} ({gps_max}), cuando el diseño esperaba 96, porque Android y algunos "
           f"fabricantes espacian el trabajo en segundo plano. En los celulares con menos muestras, buena parte de "
           f"las aperturas críticas queda sin ubicación reciente, lo que se declara como limitación para la "
           f"hipótesis H1. " if med_gps_c else
           "Todavía no hay un día completo de recolección, así que el muestreo de GPS no se puede comparar. ")
        + ("El modelo, con siete algoritmos ya implementados y validados con datos sintéticos, se entrenará "
           "con los cortes preliminares del 25/11 y del 27/11 y el definitivo del 06/12."
           if hoy < CONGELA else
           texto_resultado_resumen(pa.resumen_modelos(D))), cuerpo_sin)
    doc.p("<i>Palabras clave:</i> autenticación continua, detección de impostores, contexto móvil, "
          "ubicación, inferencia en el dispositivo", cuerpo)
    doc.story.append(Spacer(1, 12))
    doc.p("Resumen en cifras", h2)
    doc.cifras([
        (f"{len(activos)} / {meta_part}", "participantes enviando datos (meta)"),
        (miles(eventos_real), "eventos reales recibidos"),
        (miles(aperturas), "aperturas de apps registradas"),
        (miles(len(sesiones)), "sesiones de uso"),
        (miles(total_gps), "puntos de ubicación"),
        (pct(cob_media), "cobertura media (meta 70 %)"),
        (miles(total_pruebas), "pruebas automáticas en el CI"),
        ("13", "tipos de evento con contrato"),
    ])
    doc.p(f"<i>Nota.</i> Datos al {fecha(hoy)}/{hoy.year}, {hora_txt} (hora de Lima). Las pruebas "
          f"automáticas suman las unitarias y de integración del backend ({pruebas['backend']}), del modelo "
          f"({pruebas['ml']}) y las comprobaciones SQL de Supabase ({pruebas['sql']}). La cobertura se cuenta en "
          f"días completos, hasta el {fecha(ultimo_completo)}.", nota)

    doc.indice()

    # Introducción
    doc.h1("Introducción", nueva_pagina=True)
    doc.p("En los robos al paso y los secuestros express, el delincuente obliga a la víctima a "
          "desbloquear el celular y abrir sus aplicaciones bancarias, que están a la vista en la pantalla. "
          "El bloqueo de Android es binario: una vez desbloqueado, todo queda accesible (Mayrhofer et al., "
          "2024). No existe una segunda capa que considere dónde, cuándo y cómo se está usando el teléfono.")
    doc.p("El celular ya autentica a quien lo desbloquea; ContextApp interviene <b>después</b>, cuando se "
          "abre una aplicación crítica. El objetivo del proyecto es desarrollar y evaluar un modelo "
          "predictivo que estime si el contexto de uso de una aplicación crítica (<b>ubicación, tiempo y "
          "aplicación</b>) es consistente con el historial de su propietario y, según el riesgo estimado, "
          "permita el acceso, pida un PIN adicional u oculte las aplicaciones críticas. La aplicación de "
          "recolección no es el producto: es el instrumento con el que se construye el historial. El modelo "
          "es el núcleo, y se ejecuta en el propio celular.")
    doc.p("Dos situaciones muestran lo que hace el sistema. <b>Un tercero ya desbloqueó el celular</b> y abre "
          "el correo del dueño: al tocar el ícono, el launcher calcula el puntaje con el modelo del dueño, "
          "dentro del celular y sin consultar al servidor, y según el nivel abre la app, pide el PIN u oculta "
          "todas las críticas. <b>El dueño va por primera vez a otro supermercado</b>: el lugar es nuevo, pero "
          "la hora, la app y la forma de usar el celular siguen siendo las suyas, y el modelo pesa todas las "
          "señales a la vez. Si aun así pide el PIN, el dueño lo ingresa y responde «Fui yo»; si las críticas "
          "quedaron ocultas, el mismo PIN las muestra hasta que sale del launcher. Esas aperturas confirmadas "
          "pasan a su historial y alimentan la recalibración de sus umbrales.")
    doc.h2("Preguntas e hipótesis")
    doc.p("La pregunta principal es si un modelo que correlaciona ubicación, tiempo y aplicación puede "
          "distinguir el uso del dueño del uso de otra persona con tasas de error aceptables. Se plantean "
          "dos hipótesis. <b>H1:</b> la ubicación mejora la detección del uso ajeno: un modelo con tiempo, "
          "aplicación y ubicación tiene un AUC mayor que uno con solo tiempo y aplicación; se prueba por ablación (modelos T, LT y LTM) con intervalos de confianza "
          "por <i>bootstrap</i>. Su antecedente directo es Fridman et al. (2017), que con 200 personas "
          "durante 30 días encontraron que la ubicación era la señal que más ayudaba a identificar al dueño. "
          "<b>H2</b> (exploratoria): el error del modelo varía según la edad, el estado civil y el nivel de "
          "ingresos; con una muestra de alrededor de 20 personas se reporta solo de forma descriptiva.")
    doc.tabla("Variables y métricas de estudios previos", [
        ["Estudio", "Variables y datos", "Métrica y resultado"],
        ["Fridman et al. (2017)", "Texto, apps, navegación web y ubicación GPS; 200 personas, ≥ 30 días",
         "FAR y FRR: la ubicación fue la que más aportó; una coordenada dio FAR &lt; 0,1 y FRR &lt; 0,05"],
        ["Mahbub y Chellappa (2016)", "Solo trazas de ubicación; 45 usuarios", "EER de 20,73 %"],
        ["Kayacık et al. (2014)", "Sensores del celular; perfil por hora y lugar",
         "Detecta anomalías de lugar, pero familia y amigos comparten los lugares del dueño"],
        ["Khan et al. (2014)", "Seis esquemas de autenticación implícita; más de 300 personas",
         "El esquema basado en ubicación fue el peor: los participantes vivían en la misma zona"],
        ["Parate et al. (2013)", "Secuencia de apps, con y sin ubicación",
         "Acierto de 80,85 % sin contexto y 81,10 % con ubicación: aporte marginal"],
        ["Stragapede et al. (2022)", "Biometría de comportamiento en condiciones reales (competencia)",
         "AUC de 0,58 a 0,66 en los mejores sistemas"],
    ], [0.24, 0.38, 0.38], "La evidencia sobre la ubicación es mixta: por eso se mide con una ablación "
       "(T, LT y LTM) y se reporta la diferencia de AUC aunque sea nula o negativa. Como en estos estudios, "
       "ContextApp usa FAR, FRR, EER y AUC, y no la exactitud, para elegir el modelo.")
    doc.p("Se evalúan por separado dos escenarios de amenaza. En el escenario A, otra persona usa el "
          "celular en otro lugar u horario, y se espera una detección alta. En el escenario B, la coacción "
          "ocurre en la ruta y la hora habituales del dueño; solo la secuencia de uso puede delatarla, por "
          "lo que se espera una detección baja y se declara como limitación.")

    # Método
    doc.h1("Método")
    doc.h2("Diseño del estudio y muestra")
    doc.p("Es un estudio de campo con participantes voluntarios de Lima que instalan la aplicación de "
          "recolección en su propio celular Android (versión 10 o superior). Cada participante aporta "
          "hasta 30 días desde su primer envío. La instalación cierra el 16/11 y la recolección "
          "termina, a más tardar, el 02/12. Un participante es <b>válido</b> si reúne al menos 20 días con "
          "datos y al menos el 70 % de las ventanas de 15 minutos desde su día 1 hasta su último día "
          "autorizado. Como referencia, la regla original exige 28 días con datos y el 70 % de las "
          "2.880 ventanas de 30 días. Antes de instalar, cada persona "
          "firma un consentimiento informado y completa un perfil de control (edad, estado civil, ingresos "
          "y ocupación) que nunca entra al modelo.")
    doc.h2("Datos que se capturan y variables del modelo")
    doc.p("La aplicación registra cada apertura de una app con su contexto, las sesiones (de un "
          "desbloqueo al siguiente bloqueo), la ubicación, el estado de movimiento y el estado del "
          "celular. La decisión de riesgo se toma por sesión y no por evento aislado, porque la literatura "
          "muestra que agregar por sesión mejora el rendimiento (Hu et al., 2021; Wen et al., 2024). Una "
          "regla de diseño atraviesa todo el proyecto: <b>ninguna variable usa la identidad de la app</b>. "
          "Si se usara, un impostor se delataría solo por tener apps distintas, y el modelo aprendería a "
          "reconocer otro celular, no otra persona (Stragapede et al., 2022).")
    doc.p("Cada apertura de una app se describe con hasta 49 variables, agrupadas en tres conjuntos que se "
          "suman uno sobre otro. <b>T</b> (tiempo y aplicación) es la base: cuándo se abre la app, de qué "
          "categoría es y cómo se viene usando el celular en esa sesión. <b>LT</b> le agrega el <b>lugar</b>: si el dueño está donde suele "
          "estar a esa hora. <b>LTM</b> le agrega el <b>movimiento</b>: si está quieto, a pie o en vehículo. "
          "Entrenar los mismos algoritmos con T, con LT y con LTM, y comparar su AUC, es la ablación con la que "
          "se prueba H1: si LT supera a T, la ubicación ayuda a reconocer al dueño. Las variables se calculan "
          "igual en Python, donde se entrena, y en Kotlin, en el celular; una prueba con 200 vectores fijos "
          "exige que coincidan con un error menor a 0,0001. Ninguna mira el futuro: agregar eventos "
          "posteriores a una apertura no cambia sus variables, y también hay una prueba que lo vigila.")
    doc.p("<b>Dónde está la aplicación.</b> La aplicación está en los tres grupos, porque T ya la incluye: "
          "de cada apertura se registra qué app se abrió y el modelo recibe su <b>categoría</b> (banca, "
          "correo, redes sociales…), si es crítica, su posición en la sesión, los segundos desde el "
          "desbloqueo, la categoría de la app anterior y cuánto duró. El nombre o el paquete de la app se "
          "usan solo para clasificarla y para decidir cuáles se protegen, nunca como entrada del modelo. "
          "<b>Tiempo</b> es el momento de la apertura (hora del día, día de la semana y si es laborable), no "
          "la duración del uso. <b>Lugar</b> es dónde está el celular en ese momento, comparado con los lugares "
          "habituales del dueño, y <b>movimiento</b> es si está quieto, a pie o en vehículo, y a qué "
          "velocidad. La edad, el estado civil y los ingresos solo describen a los participantes (H2, "
          "exploratoria) y no entran al modelo.")
    doc.tabla("Grupos de variables de la ablación de H1", GRUPOS_VARIABLES, [0.18, 0.34, 0.11, 0.37])
    doc.tabla("Especificación de las variables del modelo", [
        ["Grupo", "Variable", "Tipo", "Descripción"],
        *[[grupo, nombre_variable(nombre), tipo, descripcion] for grupo, nombre, tipo, descripcion in VARIABLES],
    ], [0.18, 0.25, 0.15, 0.42],
        "Una variable con «&lt;categoría&gt;» o «&lt;actividad&gt;» es un grupo de binarias, una por cada valor; "
        "solo una vale 1. El logaritmo, log(1 + x), comprime las distancias y los tiempos largos. Los lugares "
        "habituales se obtienen filtrando puntos atípicos del GPS (Pereira y Sofia, 2022), detectando paradas de "
        "al menos 5 minutos en un radio de 65 m y agrupándolas con DBSCAN, solo con los días de entrenamiento "
        "del dueño.")
    doc.p("<b>Criterio de selección de las variables.</b> Se conservan solo señales que existen en el momento de "
          "abrir la app: el tiempo y el uso de la sesión (T), la ubicación (L) y el movimiento (M). Al prepararlas "
          "se descartó todo lo que dejaría al modelo reconocer el celular en vez de a la persona, y todo lo que "
          "todavía no se sabe cuando el launcher tiene que decidir. La tabla siguiente resume cada decisión; los "
          "códigos M6, M13, M14 y M15 son los hallazgos del registro del proyecto en que se midió cada una.")
    doc.tabla("Qué se descartó o se ajustó al preparar las variables, y por qué", CRITERIO_VARIABLES, [0.45, 0.55])

    doc.h2("Arquitectura del sistema")
    doc.p("El sistema sigue una arquitectura orientada a eventos. El celular envía cada evento a Supabase, "
          "que es la fuente de verdad y lo deja en una bandeja de salida (<i>outbox</i>). Un servicio de "
          "retransmisión lo publica en RabbitMQ, y desde allí lo consumen los servicios de ingesta, calidad "
          "y paradas, que guardan el histórico en PostgreSQL. El entrenamiento es por lotes; el modelo "
          "resultante se exporta a ONNX y vuelve al celular, donde se ejecuta sin consultar al servidor. "
          "Los 13 tipos de evento siguen el estándar CloudEvents 1.0 y tienen un contrato único "
          "(JSON Schema) que el CI valida con cada cambio.")
    # Sin el encabezado ni el pie del diagrama: el título ya lo da la figura.
    from PIL import Image as PILImage
    dg = PILImage.open(diagrama)
    ancho_dg, alto_dg = dg.size
    recorte = figs / "arquitectura.png"
    dg.crop((int(ancho_dg * 0.025), int(alto_dg * 0.148), int(ancho_dg * 0.975), int(alto_dg * 0.885))).save(recorte)
    doc.figura(recorte, "Arquitectura de ContextApp: del celular al modelo y de vuelta",
               "Las flechas azules son el flujo de datos. Supabase guarda identidad, consentimientos, "
               "ubicaciones y modelos; la PC del equipo guarda el histórico de uso y lo respalda a diario.")
    doc.tabla("Cobertura del pipeline del curso", [
        ["Etapa", "Cómo se cubre en ContextApp"],
        ["Contexto", "Captura nativa en Kotlin: uso de apps, sesiones, ubicación, movimiento y estado del celular"],
        ["Procesamiento", "Limpieza del GPS, paradas y lugares habituales; variables de la sesión con el mismo "
                          "cálculo en Python y en Kotlin"],
        ["Decisión", "Puntaje del modelo ONNX en el celular y nivel de riesgo según los percentiles del dueño"],
        ["Adaptación", "Launcher: uso normal, PIN u ocultar las apps críticas; confirmación «fui yo», detección "
                       "de cambio de hábitos y recalibración semanal"],
    ], [0.2, 0.8])
    seccion_modelo_datos(doc, diagrama_datos)

    doc.h2("Modelo y protocolo de evaluación")
    doc.p("Se comparan siete algoritmos en dos familias. Los supervisados, exigidos por el curso, aprenden a "
          "separar al dueño de otros participantes; los de una clase aprenden solo del dueño, que es el "
          "escenario realista de un producto, porque en la práctica no hay datos del impostor. La brecha "
          "entre ambas familias es en sí un resultado (Hu et al., 2021).")
    doc.tabla("Algoritmos que se comparan", ALGORITMOS_DETALLE, [0.14, 0.20, 0.38, 0.28],
              "Todos dan un puntaje que crece con la probabilidad de que no sea el dueño. Se entrena un modelo "
              "por participante, con cada algoritmo y cada grupo de variables (7 × 3), y se elige el de mayor "
              "AUC en validación.")
    doc.p("La división de los datos es temporal y por participante, nunca aleatoria, para no evaluar con "
          "días que el modelo ya vio. Las métricas principales son las de autenticación: FAR (impostores "
          "aceptados), FRR (dueño rechazado), EER, AUC-ROC y AUC-PR. La exactitud (<i>accuracy</i>) se "
          "reporta, pero no se usa para elegir el modelo, porque puede ser alta aunque el modelo falle "
          "(Cheng et al., 2026; Thivaios et al., 2026). Como referencia realista, los mejores sistemas de "
          "una competencia internacional en condiciones reales lograron un AUC de 0,58 a 0,66 (Stragapede "
          "et al., 2022); la meta del proyecto es un AUC de al menos 0,75 en impostores cruzados.")
    doc.tabla("Métricas de evaluación", METRICAS, [0.15, 0.35, 0.24, 0.26],
              "FAR: tasa de falsa aceptación; FRR: tasa de falso rechazo; EER: tasa de error igual. Todas se "
              "calculan por participante y por escenario (impostores cruzados, simulacro A y simulacro B), y se "
              "resumen con la media y la desviación entre participantes, nunca solo con el promedio global.")
    doc.figura(f_div, "División temporal por fechas de Lima",
               "Cada tramo se limita a los días autorizados. En validación se fijan los umbrales con las "
               "aperturas críticas del dueño, que son las que evalúa el launcher: bajo el percentil 92, uso "
               "normal; entre el 92 y el 95, se pide PIN; sobre el 95, se ocultan todas las apps críticas. Con "
               "menos de 50 críticas se usan el 95 y el 99 de todas sus aperturas. Así el PIN al dueño queda "
               "cerca del 8 % de sus críticas por diseño, bajo el 10 % que exige la activación.")

    doc.h2("Cómo se personaliza y se actualiza el modelo")
    doc.p("No hay un modelo común: <b>cada participante tiene el suyo</b>. Con sus propios días de "
          "entrenamiento se obtienen sus lugares habituales y se entrenan los 7 algoritmos con los 3 grupos de "
          "variables, usando como «otros» las aperturas de los demás participantes. Su validación elige uno de "
          "esos 21 modelos y fija sus umbrales. El modelo elegido se exporta a ONNX junto con su perfil de "
          "lugares y sus umbrales, y el registro de modelos comprueba la huella (sha256) de cada archivo antes "
          "de marcarlo como vigente. El launcher de ese participante descarga solo su fila, porque cada "
          "persona solo puede leer lo suyo, vuelve a comprobar la huella y desde entonces evalúa en el "
          "celular. La tabla de modelos vigentes en la prueba de campo muestra la versión instalada en cada "
          "cuenta.")
    doc.tabla("Qué pasa cuando cambian los hábitos del dueño", [
        ["Paso", "Lo que ya hace el prototipo", "Lo diseñado para la operación"],
        ["Datos nuevos", "Cada apertura crítica envía su puntaje y su nivel; tras un PIN, el dueño confirma «Fui "
         "yo»", "Lo mismo"],
        ["Detectar el cambio", "Cada hora, en la PC, un juicio revisa los días ya cerrados: más del 10 % de PIN en "
         "3 días con datos indica un cambio de hábitos", "Lo mismo, con un aviso al equipo"],
        ["Ajustar", "Propone umbrales nuevos con los puntajes confirmados con «Fui yo» de los últimos 30 días "
         "(al menos 100); una persona los revisa y los publica", "Publicación automática de los umbrales "
         "propuestos"],
        ["Reentrenar", "A mano, por lotes, en la PC del equipo, con los datos acumulados", "Periódico y por "
         "participante, en el servidor"],
        ["Llegar al celular", "El launcher consulta su fila vigente; si la versión cambió, la descarga, comprueba "
         "su huella y la usa. Un modelo nuevo no devuelve al dueño a la sombra", "Lo mismo"],
    ], [0.18, 0.47, 0.35], "El celular no aprende: solo evalúa. Todo el entrenamiento y el ajuste ocurren "
       "en el servidor, donde se pueden revisar y probar antes de llegar a la persona.")

    doc.h2("Privacidad y aspectos éticos")
    doc.p("El estudio se rige por la Ley N.° 29733 de Protección de Datos Personales y su reglamento "
          "(Decreto Supremo N.° 016-2024-JUS). No se usa el IMEI: cada participante se identifica con un "
          "código seudónimo (P01, P02…), y la hoja que vincula el código con la persona está fuera del "
          "sistema. Todas las tablas tienen seguridad por fila, de modo que cada participante solo ve lo "
          "suyo; las coordenadas se guardan con cuatro decimales y se reducen a tres el 31/12. Cada "
          "participante puede descargar una copia de sus datos o retirarse, y al retirarse se borran sus "
          "datos en todas las bases. <b>Este reporte muestra solo agregados</b>: no incluye coordenadas ni "
          "mapas, y el perfil se presenta sin vincularlo a ningún código.")

    # Resultados
    doc.h1("Resultados de la recolección", nueva_pagina=True)
    doc.h2("Participación")
    falta = max(0, meta_part - len(activos))
    pasos = [("crear la cuenta", cuentas), ("instalar la aplicación", len(instalaron)),
             ("aceptar el consentimiento", len(con_consent)), ("completar el perfil", len(con_perfil)),
             ("enviar datos reales", len(activos))]
    k = max(range(len(pasos) - 1), key=lambda i: pasos[i][1] - pasos[i + 1][1])
    nexo = "e" if pasos[k + 1][0].startswith("i") else "y"
    caida = (f"la mayor caída está entre {pasos[k][0]} {nexo} {pasos[k + 1][0]} "
             f"({pasos[k][1]} → {pasos[k + 1][1]})")
    if k == 0:
        caida += ", lo que apunta a la confianza al instalar más que a fallas técnicas"
    cierre = ("y la instalación cierra el 16/11: es el mayor riesgo del proyecto" if hoy <= CIERRE
              else "y la instalación cerró el 16/11")
    doc.p(f"Al {fecha(hoy)} hay {cuentas} cuentas creadas, de las cuales {len(instalaron)} instalaron la "
          f"aplicación, {len(con_consent)} tienen el consentimiento vigente y {len(activos)} envían datos "
          f"reales. Faltan {falta} participantes para la meta de {meta_part}, {cierre}. La Figura 3 muestra "
          f"dónde se pierden personas en el camino: {caida}.")
    doc.figura(f_embudo, "Embudo de participación: de la cuenta creada al envío de datos reales",
               "La línea roja marca la meta de participantes. «Envían datos reales» cuenta a quienes ya tienen "
               "fijado su día 1 de recolección.")
    fines = [pa.fin_de(x) for x in inicio.values()]
    if inicio:
        doc.p("La Figura 4 muestra hasta 30 días por participante, con tope el 02/12. "
              f"Como todos empezaron entre el {fecha(min(inicio.values()))} y el "
              f"{fecha(max(inicio.values()))}, termina{'n' if max(fines) >= hoy else 'ron'} entre el "
              f"{fecha(min(fines))} y el {fecha(max(fines))}. Del 24/11 al 02/12 se abre la "
              "ventana de simulacros: otra persona usa el celular bajo un protocolo controlado para "
              "obtener ejemplos reales de uso ajeno.")
    else:
        doc.p("Todavía nadie tiene fijado su día 1, así que la Figura 4 no tiene barras.")
    doc.figura(f_gantt, "Avance de cada participante en sus 30 días de recolección",
               "Cada barra va del día 1 al día 30 del participante, o hasta el 02/12 si llega antes. "
               "El tramo azul muestra los días transcurridos y el rayado naranja, la ventana de simulacros. "
               "La línea roja indica la fecha de este reporte.")

    doc.h2("Volumen de datos")
    reparto = lista(f"{n[0].lower() + n[1:]} ({pct(total_tipo[n] / total_eventos)})" for n in nombres_series
                    if total_tipo[n]).replace("(GPS)", "(GPS)")
    doc.p(f"Entre el {fecha(dia0)} y el {fecha(hoy)} llegaron {miles(total_eventos)} eventos reales con fecha "
          f"en ese periodo. Por tipo, se reparten así: {reparto}. El volumen diario crece a medida que se suman "
          f"participantes, y el último día aparece incompleto porque el celular envía en tandas y algunos "
          f"eventos llegan horas después.")
    doc.figura(f_eventos, "Eventos reales recibidos por día, según su tipo",
               "Los eventos se cuentan por la hora en que ocurrieron en el celular (hora de Lima), no por la de "
               "llegada. Se excluyen los de prueba del equipo y los de simulacros.")

    doc.h2("Calidad de la captura")
    bajo = [c for c in con_cob if resumen[c]["cobertura"] < 0.7]
    doc.p(f"La cobertura mide qué parte de las ventanas de 15 minutos de cada día tiene al menos un evento. "
          f"La media en días completos es de {pct(cob_media)}: sin el día 1 de cada participante, que empieza "
          f"a medio día, ni los dos últimos, que todavía se están llenando porque el celular envía en tandas. "
          f"Con esa cuenta, "
          f"{len(bajo)} de {len(codigos)} participantes están por debajo de la meta del 70 % "
          f"({lista(bajo) if bajo else 'ninguno'}). El sistema envió {alertas.get('cobertura_baja', 0)} "
          f"alertas de cobertura baja y {alertas.get('sin_datos', 0)} de días sin datos, que el equipo usa "
          f"para contactar al participante en menos de 48 horas."
          + (" Ningún participante llega aún a los 20 días porque la recolección comenzó hace poco: lo que "
             "importa en esta etapa es que no se acumulen días vacíos."
             if codigos and max(resumen[c]["dias_validez"] for c in codigos) < 20
             and not any(resumen[c]["terminado"] for c in codigos) else ""))
    doc.figura(f_mapa, "Cobertura diaria de captura por participante",
               "Cada celda es un día. Las celdas en blanco son días anteriores al día 1 del participante (o sin "
               "datos durante la prueba piloto); una celda clara después del día 1 indica un día con poca "
               "captura. El día de hoy se compara solo con las ventanas ya transcurridas.")
    doc.figura(f_barras, "Cobertura acumulada y días con datos frente a las metas de validez",
               "La regla vigente exige 20 días con datos y el 70 % de las ventanas desde el día 1 hasta el "
               "último día autorizado. Si la recolección sigue abierta, se cuenta hasta ayer. Los días "
               "sin datos también entran en el denominador.")
    cob_bajo = lista(f"{c} ({pct(resumen[c]['cobertura'])})" for c in gps_bajo)
    peores = set(sorted(con_cob, key=lambda c: resumen[c]["cobertura"])[:len(gps_bajo)])
    coincide = (f", y son también los de menor cobertura: {cob_bajo}" if peores == set(gps_bajo)
                else f" (sus coberturas: {cob_bajo})")
    doc.p("La Figura 8 explica buena parte de esas diferencias. El plan suponía una muestra de ubicación "
          "y otra del estado del celular cada 15 minutos (96 al día). "
          + (f"En {lista(gps_alto)} los puntos de GPS se acercan a lo esperado. " if gps_alto else "")
          + (f"En {lista(gps_bajo)} la mediana queda por debajo de la mitad{coincide}. La causa es que Android "
             "agrupa y espacia el trabajo en segundo plano para ahorrar batería, y cada fabricante lo aplica con "
             "distinta intensidad. " if gps_bajo else "")
          + (f"Las muestras del estado del celular van de {min(med_cel):.0f} a {max(med_cel):.0f} al día. "
             if med_cel else "Todavía no hay días completos con muestras del estado del celular. ")
          + ("Es una restricción del sistema operativo, no un error de la aplicación, y se registró como el "
             "hallazgo M15; para los participantes afectados se refuerzan los pasos de la guía por marca (ahorro "
             "de batería y autoinicio)." if gps_bajo else ""))
    doc.figura(f_muestreo, "Muestras diarias de ubicación y del estado del celular frente a las esperadas",
               "Cada punto es un día completo de un participante; la marca negra es su mediana. La línea roja "
               "son las 96 muestras diarias que se obtendrían con una muestra cada 15 minutos.")
    doc.p("El estado de cada participante, con estas y otras métricas, está en la sección «Resultados por "
          "participante», y su detalle, en las fichas del Anexo A.")

    doc.h2("Patrones de uso del celular")
    doc.p(f"Las {miles(aperturas)} aperturas registradas muestran un patrón diario claro (Figura 9): el uso se "
          f"concentra entre la mañana y la noche, con su pico alrededor de las {hora_pico:02d}:00, mientras que "
          f"entre las 00:00 y las 06:00 ocurre solo el {pct(madrugada)} de las aperturas. En promedio, un "
          f"participante abre {prom_habil:.0f} apps en un día hábil y {prom_finde:.0f} en un día de fin de semana. "
          f"Este patrón es la base de las variables de tiempo: una apertura de la app del banco a una hora en la "
          f"que el dueño nunca usa el celular es una señal de riesgo.")
    doc.figura(f_hora, "Aperturas de apps por día de la semana y hora",
               "Cada celda es el promedio de aperturas en esa hora por participante y por día con datos, para "
               "que los días de la semana con más participantes no pesen más. Con "
               f"{(hoy - min(inicio.values(), default=hoy)).days} días de recolección, cada celda reúne pocos días y se lee "
               "como un patrón general.")
    dos = [CATEGORIAS.get(k, k).lower() for k in orden[:2]]
    doc.p(f"Por categoría (Figura 10), dominan {dos[0]} y {dos[1]}, con el "
          f"{pct(sum(cats[orden[0]] + cats[orden[1]]) / aperturas)} de las aperturas. Las aperturas críticas son el "
          f"{pct(criticas / aperturas, 1)} del total, y el {pct(crit_ses)} de las sesiones incluye al menos una. "
          f"Que sean pocas es lo esperado y es justamente lo que se quiere proteger: el launcher solo evalúa el "
          f"riesgo al abrir una app crítica, así que el dueño casi nunca verá un PIN en su uso diario.")
    doc.figura(f_cat, "Aperturas de apps por categoría y criticidad",
               "La criticidad la define cada participante al elegir sus apps críticas, por lo que una misma "
               "categoría (por ejemplo, redes sociales) puede tener aperturas críticas y no críticas. El "
               "porcentaje es sobre el total de aperturas.")
    if len(sesiones):
        m_apps = int(np.median(apps))
        doc.p(f"Las sesiones son cortas (Figura 11): la mediana dura {num(float(np.median(dur)))} minutos y abre "
              f"{m_apps} app{'s' if m_apps != 1 else ''}. El {pct(sin_apps)} de las sesiones no abre ninguna app, "
              "lo que corresponde a desbloqueos para mirar la hora o una notificación. Como la decisión se toma por "
              "sesión, este dato fija cuánta información tiene el modelo en cada decisión.")
    else:
        doc.p("Todavía no hay sesiones terminadas con duración registrada (Figura 11).")
    doc.figura(f_ses, "Duración de las sesiones y número de apps abiertas en cada una",
               f"Se incluyen las {miles(len(sesiones))} sesiones terminadas con duración registrada.")

    doc.h2("Contexto: ubicación y movimiento")
    rango_sin = (f"entre el {min(sin_gps_crit):.0f} % y el {max(sin_gps_crit):.0f} %" if sin_gps_crit else "—")
    doc.p(f"La ubicación solo sirve al modelo si hay un punto de GPS reciente al abrir la app. Con la regla de "
          f"15 minutos, {rango_sin} de las aperturas críticas de cada participante quedan sin ubicación "
          f"(Figura 12, panel izquierdo). Para esos casos el modelo recibe el indicador «sin ubicación», que ya "
          f"vio durante el entrenamiento, en lugar de usar un modelo aparte. Esto reduce la potencia de la "
          f"prueba de H1, y se reportará como limitación. El servicio de paradas ya identificó la casa de "
          f"{con_casa} de {len(codigos)} participantes y {lugares.get('trabajo', 0)} lugares de trabajo o "
          f"estudio, que alimentan la variable «está en un lugar habitual». En movimiento (panel derecho) se "
          f"registraron {miles(total_mov)} cambios de actividad.")
    doc.figura(f_ctx, "Ubicación disponible al abrir una app y actividad detectada",
               "Izquierda: porcentaje de aperturas con al menos un punto de GPS en los 15 minutos previos. "
               "Derecha: reparto de las entradas a cada actividad según la API de reconocimiento de actividad "
               "de Google.")

    doc.h2("Características de la muestra")
    edad_top = max(D["perfil_edad"], key=lambda r: r["n"])
    civil_top = max(D["perfil_civil"], key=lambda r: r["n"])
    quien_civil = "todos son" if civil_top["n"] == n_perfil else f"{civil_top['n']} son"
    plural_civil = {"soltero": "solteros", "casado_o_conviviente": "casados o convivientes",
                    "divorciado_o_separado": "divorciados o separados", "viudo": "viudos",
                    "prefiero_no_responder": "de estado civil no declarado"}
    recluta = " y se buscará reclutar personas mayores hasta el 16/11" if hoy <= CIERRE else ""
    doc.p(f"De las {n_perfil} personas que completaron el perfil (se cuentan todas las cuentas, también las que no "
          f"llegaron a enviar datos), {edad_top['n']} tienen entre "
          f"{ETIQ_PERFIL[edad_top['valor']].replace(' a ', ' y ')} años y {quien_civil} "
          f"{plural_civil[civil_top['valor']]} (Figura 13). El plan pide al menos tres rangos de edad con "
          f"dos personas o más, y hoy se cumple{'n' if rangos_edad != 1 else ''} {rangos_edad}."
          + (f" Con esta composición, H2 no podrá comparar grupos de edad; se reportará de forma descriptiva"
             f"{recluta}." if rangos_edad < 3 else "")
          + " En cuanto a los equipos (Figura 14), la muestra incluye varias marcas, lo que importa porque cada "
          "fabricante restringe de forma distinta el trabajo en segundo plano.")
    doc.figura(f_perfil, "Perfil de control de los participantes",
               "Se muestran todas las categorías del formulario, incluidas las que no tienen a nadie, para "
               "que se vea la falta de diversidad. El perfil no se vincula con ningún código de participante.")
    doc.figura(f_disp, "Marca del celular y versión de Android de quienes instalaron la app",
               "Incluye a todos los que instalaron la app, envíen o no datos todavía.")

    # ------------------------------------------------ resultados por participante
    # Pedido del docente el 10/11: las gráficas por participante y el nombre de
    # las apps. Las mismas cifras salen en el cuaderno participantes.ipynb.
    Fp = M["filas"]
    desde_cat = M["catalogo_desde"]
    h_atencion, h_sin_envio = f"{M['parametros']['horas_atencion']:g}", f"{M['parametros']['horas_sin_envio']:g}"
    doc.h1("Resultados por participante", nueva_pagina=True)
    nuevos = [c for c in codigos if (hoy - inicio[c]).days <= 3]
    sin_env = [c for c in codigos if Fp[c]["estado"] == "sin enviar"]
    atencion = [c for c in codigos if Fp[c]["estado"] == "atención"]
    terminaron = [c for c in codigos if Fp[c]["estado"] == "terminó"]
    sin_datos = [c for c in codigos if Fp[c]["estado"] == "sin datos"]
    sin_ini = M["sin_inicio"]
    doc.p(f"Esta sección compara a los {len(codigos)} participantes que envían datos reales, y el Anexo A trae "
          f"una ficha de cada uno. Las cifras son las mismas que las del cuaderno <i>participantes.ipynb</i>, "
          f"que se ejecuta con los mismos datos en cada corrida."
          + (f" {lista(nuevos)} se suma{'n' if len(nuevos) > 1 else ''} desde el "
             f"{fecha(min(inicio[c] for c in nuevos))}, así que sus promedios todavía descansan en pocos días."
             if nuevos else "")
          + (f" {lista(sin_ini)} aceptó el consentimiento pero aún no tiene día 1, por lo que no se cuenta."
             if sin_ini else ""))

    doc.h2("Estado de la captura")
    def horas_txt(h):
        if h is None:
            return "—"
        if h < 1:
            return "&lt; 1 h"
        return f"hace {h:.0f} h" if h < 48 else f"hace {h / 24:.0f} días"
    def o(v, f, vacio="—"):
        return vacio if v is None else f(v)
    filas_cap = [["Código", "Día", "Días con datos", "Días vacíos", "Cober­tura", "GPS por día",
                  "Celular por día", "Último envío", "Estado"]]
    for c in codigos:
        r = Fp[c]
        filas_cap.append([c, f"{r['dia']} de {r['dias_total']}", str(r["dias_con"]), str(r["dias_vacios"]),
                          o(r["cobertura"], pct), o(r["gps_dia"], lambda v: f"{v:.0f}"),
                          o(r["celular_dia"], lambda v: f"{v:.0f}"), horas_txt(r["horas_sin_envio"]),
                          f"<b>{r['estado']}</b>" if r["estado"] != "al día" else r["estado"]])
    doc.p(f"La Tabla {doc.ntab + 1} resume la captura. "
          + (f"{lista(sin_env)} lleva{'n' if len(sin_env) > 1 else ''} más de {h_sin_envio} horas sin enviar "
             f"datos, lo que pide contactarlo{'s' if len(sin_env) > 1 else ''} hoy mismo: puede ser el ahorro de "
             f"batería o que se cerró la aplicación. " if sin_env
             else f"Todos los que siguen recolectando enviaron datos en las últimas {h_sin_envio} horas. "
             if len(terminaron) + len(sin_datos) < len(codigos) else "")
          + (f"De {lista(sin_datos)} todavía no se registra ningún envío. " if sin_datos else "")
          + (f"{lista(atencion)} no envía{'n' if len(atencion) > 1 else ''} hace más de {h_atencion} horas, "
             f"algo normal de noche porque el celular manda en tandas. " if atencion else "")
          + (f"{lista(terminaron)} ya termin{'aron' if len(terminaron) > 1 else 'ó'} su recolección (el día 30, o el "
             "02/12 si llegó antes): el servidor deja de aceptar sus datos y no hace falta contactarl"
             + ("os. " if len(terminaron) > 1 else "o. ") if terminaron else "")
          + "Los días vacíos son días ya cerrados, dentro del plazo autorizado, sin ningún evento.")
    doc.tabla(f"Estado de la captura de cada participante al {fecha(hoy)}, {hora_txt}", filas_cap,
              [0.09, 0.11, 0.1, 0.1, 0.1, 0.1, 0.11, 0.14, 0.15],
              "La cobertura cuenta los días completos (sin el día 1 ni los dos últimos). GPS y celular son la mediana "
              "de muestras por día completo; se esperan 96. «Último envío» es la llegada del último evento a la "
              f"plataforma: «atención» desde {h_atencion} h, «sin enviar» desde {h_sin_envio} h y «terminó» "
              "pasado su día 30 (o el 02/12).")

    doc.h2("Uso del celular")
    filas_uso = [["Código", "Aper\u00adturas por día", "Minu\u00adtos por día", "Críti\u00adcas",
                  "Apps dis\u00adtintas", "Apps más usadas", "Sesio\u00adnes por día", "Sesión mediana",
                  "Hora pico"]]
    for c in codigos:
        r = Fp[c]
        filas_uso.append([c, o(r["aperturas_dia"], lambda v: f"{v:.0f}"), o(r["minutos_dia"], lambda v: f"{v:.0f}"),
                          o(r["pct_criticas"], lambda v: pct(v, 1)), str(r["apps_distintas"]), r["apps_top"],
                          o(r["sesiones_dia"], lambda v: f"{v:.0f}"),
                          o(r["sesion_mediana_min"], lambda v: f"{num(v)} min"),
                          o(r["hora_pico"], lambda v: f"{v:02d}:00")])
    con_ap = [c for c in codigos if Fp[c]["aperturas_dia"] is not None]
    if con_ap:
        a_min = min(con_ap, key=lambda c: Fp[c]["aperturas_dia"])
        a_max = max(con_ap, key=lambda c: Fp[c]["aperturas_dia"])
        doc.p(f"Los participantes usan el celular de forma muy distinta (Tabla {doc.ntab + 1}): en un día completo, "
              f"{a_min} abre {Fp[a_min]['aperturas_dia']:.0f} apps y {a_max}, {Fp[a_max]['aperturas_dia']:.0f}. "
              "Esa diferencia es la razón de que el modelo se entrene por participante: lo que es normal para uno "
              "sería raro para otro.")
    doc.tabla("Uso del celular de cada participante", filas_uso,
              [0.08, 0.1, 0.1, 0.1, 0.1, 0.22, 0.1, 0.11, 0.09],
              "Los promedios por día usan los días completos (sin el día 1 ni hoy). «Apps distintas» cuenta también "
              "las que no están en el catálogo, que llegan sin nombre. «Apps más usadas» son las dos del catálogo con "
              f"más aperturas desde el {fecha(desde_cat)}. «Minutos por día» suma el tiempo con una app en "
              "primer plano. La sesión va del desbloqueo al bloqueo de la pantalla.")

    doc.h2("Contexto")
    filas_ctx = [["Código", "Con GPS", "Críticas con GPS", "Casa", "Otros lugares", "Paradas por día",
                  "Actividad frecuente", "Batería media", "Simula\u00adcros A/B"]]
    for c in codigos:
        r = Fp[c]
        filas_ctx.append([c, o(r["pct_gps"], pct), o(r["pct_gps_criticas"], pct, "sin críticas"),
                          "sí" if r["casa"] else "no", str(r["trabajo"] + r["otros_lugares"]),
                          o(r["paradas_dia"], lambda v: f"{v:.0f}"),
                          ACTIVIDADES.get(r["actividad_top"], r["actividad_top"] or "—"),
                          o(r["bateria"], lambda v: f"{v:.0f} %"), f"{r['simulacros_a']} / {r['simulacros_b']}"])
    sin_casa = [c for c in codigos if not Fp[c]["casa"]]
    doc.p(f"La Tabla {doc.ntab + 1} muestra con qué contexto cuenta el modelo en cada caso. "
          + (f"Todavía no se identificó la casa de {lista(sin_casa)}, porque hacen falta varias noches de datos "
             "en el mismo lugar. " if sin_casa else "Ya se identificó la casa de todos. ")
          + "Los simulacros del estudio van del 24/11 al 02/12.")
    doc.tabla("Contexto disponible para el modelo en cada participante", filas_ctx,
              [0.09, 0.09, 0.12, 0.07, 0.1, 0.1, 0.15, 0.1, 0.18],
              "«Con GPS»: aperturas con un punto de ubicación en los 15 minutos previos. «Otros lugares»: lugares "
              "frecuentes además de la casa (trabajo, estudio u otros), sin coordenadas. La actividad es la entrada "
              "más frecuente según el reconocimiento de actividad de Google.")

    # Movilidad (pedido del 12/11): sin coordenadas, ver extraer.GEOMETRICAS.
    doc.h2("Movilidad")
    con_mov = [c for c in codigos if Fp[c]["dias_movilidad"]]
    sin_mov = [c for c in codigos if not Fp[c]["dias_movilidad"]]
    filas_mov = [["Código", "Días con GPS sufi­ciente", "Km por día", "Radio de giro", "Lugares por día",
                  "Entro­pía (bits)", "En casa", "En trán­sito", "Críticas en lugar habitual"]]
    for c in codigos:
        r = Fp[c]
        filas_mov.append([c, str(r["dias_movilidad"]), o(r["km_dia"], num), o(r["radio_km"], lambda v: f"{num(v)} km"),
                          o(r["lugares_dia"], num), o(r["entropia"], lambda v: num(v, 2)), o(r["pct_casa"], pct),
                          o(r["pct_transito"], pct),
                          o(r["pct_habitual_criticas"], pct,
                            f"pocas ({r['criticas_ubicadas']})" if r["criticas_ubicadas"] else "—")])
    texto_mov = (f"La Tabla {doc.ntab + 1} describe cómo se mueve cada participante sin mostrar ningún lugar: los "
                 "cálculos con coordenadas se hacen dentro de la base de datos, y de ella salen solo distancias, "
                 f"conteos y categorías. Se usan los días completos con GPS en al menos {pa.MIN_HORAS_GPS} horas "
                 "distintas, porque con menos los kilómetros miden los huecos del muestreo y no a la persona"
                 + sin_movilidad(sin_mov) + ". ")
    if con_mov:
        bajo, alto, quienes = rango({c: Fp[c]["km_dia"] for c in con_mov}, lambda v: f"{num(v)} km")
        texto_mov += ("En un día típico, la distancia recorrida "
                      + (f"es de {bajo} ({quienes})" if alto is None else f"va de {bajo} a {alto}"))
        casa = {c: Fp[c]["pct_casa"] for c in con_mov if Fp[c]["pct_casa"] is not None}
        if casa:
            c_bajo, c_alto, c_quienes = rango(casa, pct)
            texto_mov += (f", y el tiempo en casa es del {c_bajo} ({c_quienes})" if c_alto is None
                          else f", y el tiempo en casa, del {c_bajo} al {c_alto}")
        texto_mov += (". Esa diferencia, como la del uso, es otra razón para entrenar un modelo por participante."
                      if alto is not None else ".")
    else:
        texto_mov += "Todavía nadie tiene un día con GPS suficiente."
    doc.p(texto_mov)
    doc.tabla("Movilidad de cada participante, sin coordenadas", filas_mov,
              [0.09, 0.11, 0.08, 0.11, 0.1, 0.1, 0.09, 0.1, 0.22],
              "Medianas por día completo con GPS en al menos "
              f"{pa.MIN_HORAS_GPS} horas. Los kilómetros son un mínimo: dentro de una parada el punto cuenta en el "
              "centro de la parada (el ruido del GPS no suma) y un hueco sin GPS cuenta como línea recta. Radio de "
              "giro: qué tan lejos de su centro del día se mueve la persona (González et al., 2008). Entropía: qué "
              "tan repartido está el tiempo entre sus lugares habituales, 0 si es uno solo (Saeb et al., 2015). En "
              "casa y en tránsito: parte de los puntos de GPS. Un punto está en un lugar habitual si queda a 65 m o "
              "menos, la misma regla de la variable del modelo. «Críticas en lugar habitual»: de las aperturas "
              "críticas con ubicación (un punto en los 15 minutos previos), la parte en casa, el trabajo u otro lugar "
              f"habitual; con menos de {pa.MIN_APERTURAS_UBICADAS} de esas aperturas se indica «pocas» y cuántas son, "
              "porque una sola movería la cifra 5 puntos o más.")
    if con_mov:
        f_estados = g.estados_hora(con_mov, [pa.matriz_estados(M, c) for c in con_mov], figs)
        doc.p(f"La Figura {doc.nfig + 1} muestra dónde está cada participante a cada hora. Es la rutina que el modelo "
              "aprende: abrir una app crítica en un lugar o a una hora que no son los de siempre es la señal del "
              "escenario A.")
        doc.figura(f_estados, "Dónde está cada participante según la hora del día",
                   f"Parte de los puntos de GPS de cada hora en cada estado, en los días con GPS en al menos "
                   f"{pa.MIN_HORAS_GPS} horas. «Otra parada»: cinco minutos o más en un sitio que no se repite. "
                   "«En tránsito»: fuera de toda parada y de todo lugar habitual. No se muestra ninguna ubicación.")
    con_ap_lugar = [c for c in codigos if M["aperturas_lugar"][c][True].sum() + M["aperturas_lugar"][c][False].sum()]
    if con_ap_lugar:
        f_ap_lugar = g.aperturas_lugar(codigos, pa.reparto_aperturas(M, False), pa.reparto_aperturas(M, True), figs)
        hab = {c: Fp[c]["pct_habitual_criticas"] for c in codigos if Fp[c]["pct_habitual_criticas"] is not None}
        if hab:
            h_bajo, h_alto, h_quienes = rango(hab, pct)
            parte_hab = (f": de las que tienen ubicación, el {h_bajo} ocurre en un lugar habitual del dueño ({h_quienes})"
                         if h_alto is None else
                         f": de las que tienen ubicación, entre el {h_bajo} y el {h_alto} ocurren en un lugar "
                         "habitual del dueño")
        else:
            parte_hab = (f", aunque todavía nadie tiene {pa.MIN_APERTURAS_UBICADAS} aperturas críticas con ubicación "
                         "para dar una cifra")
        doc.p(f"Para H1 importa dónde se abren las apps críticas (Figura {doc.nfig + 1}){parte_hab}"
              + ". Cuanto más alta es esa parte, más puede delatar la ubicación a otra persona que abra esas apps en "
              "otro sitio. Las aperturas del dueño fuera de sus lugares habituales son las que más se parecen a un "
              "uso ajeno, y son las que imita el escenario B, en su ruta habitual.")
        doc.figura(f_ap_lugar, "Dónde abre las apps cada participante",
                   "Lugar del último punto de GPS en los 15 minutos previos a cada apertura, la misma regla con que "
                   "se entrena el modelo, con los puntos ya sin saltos; sin ese punto, «sin ubicación». Todas las "
                   "aperturas del día 1 al último autorizado (o hasta hoy). Cada "
                   "barra suma 100 %.")

    doc.h2("Uso por app")
    apps_top = pa.apps_globales(M, 12)
    if apps_top:
        ap_dia, min_dia = pa.uso_apps_global(M, apps_top)
        orden_ap = sorted(range(len(apps_top)), key=lambda i: -ap_dia[i])
        apps_top = [apps_top[i] for i in orden_ap]
        ap_dia, min_dia = [ap_dia[i] for i in orden_ap], [min_dia[i] for i in orden_ap]
        f_uso_apps = g.uso_apps(apps_top, ap_dia, min_dia, figs)
        f_apps_part = g.apps_participantes(codigos, apps_top, pa.matriz_apps(M, apps_top), figs)
        m_apps = pa.matriz_apps(M, apps_top)
        fuera = [float(v) for v in m_apps[:, -1] if np.isfinite(v)]
        lider = {c: apps_top[int(np.nanargmax(m_apps[i, :-1]))] for i, c in enumerate(codigos)
                 if np.isfinite(m_apps[i, :-1]).any() and np.nanmax(m_apps[i, :-1]) > 0}
        cuenta_lider = collections.Counter(lider.values()).most_common(1)
        n1, n2 = doc.nfig + 1, doc.nfig + 2
        doc.p(f"Desde el {fecha(desde_cat)}, el catálogo de apps comunes permite nombrar las apps más usadas "
              f"(Figura {n1}). {apps_top[0]} es la más abierta, con {num(ap_dia[0])} aperturas y "
              f"{min_dia[0]:.0f} minutos por día en promedio. La Figura {n2} muestra cuánto pesa cada app en cada "
              "participante"
              + (f": {cuenta_lider[0][0]} es la primera en {cuenta_lider[0][1]} de {len(lider)}" if cuenta_lider
                 else "")
              + (f", y lo que queda fuera del catálogo va del {min(fuera) * 100:.0f} % al {max(fuera) * 100:.0f} % "
                 "de sus aperturas" if fuera else "")
              + ". El modelo no usa el nombre "
              "de la app, solo su categoría y si es crítica, para no aprender a reconocer <i>otro celular</i> en "
              "lugar de <i>otra persona</i>; los nombres sirven para describir el uso.")
        doc.figura(f_uso_apps, "Uso por app: aperturas y minutos de uso por día",
                   f"Las 12 apps del catálogo con más aperturas desde el {fecha(desde_cat)}, promediadas entre los "
                   f"{len(codigos)} participantes (un participante que no usa la app cuenta como cero). Antes de esa "
                   "fecha estas apps llegaban sin nombre.")
        doc.figura(f_apps_part, "Parte de las aperturas de cada participante que va a cada app",
                   "Cada fila suma 100 %. La última columna son las apps fuera del catálogo: viajan como un código "
                   "cifrado distinto para cada participante, para no revelar apps de salud, religión o citas, y por "
                   "eso no se pueden nombrar.")

    doc.h2("Uso por hora")
    m_h = pa.matriz_horas(M)
    picos = [Fp[c]["hora_pico"] for c in codigos]
    f_horas = g.horas_participantes(codigos, m_h, picos, figs)
    con_pico = [c for c in codigos if Fp[c]["hora_pico"] is not None]
    noche = sorted((c for c in codigos if Fp[c]["pct_noche"] is not None), key=lambda c: -Fp[c]["pct_noche"])
    n1 = doc.nfig + 1
    if con_pico:
        doc.p(f"Cada participante tiene su propio horario (Figura {n1}): la hora pico va de las "
              f"{min(Fp[c]['hora_pico'] for c in con_pico):02d}:00 a las "
              f"{max(Fp[c]['hora_pico'] for c in con_pico):02d}:00"
              + (f", y {noche[0]} es quien más usa el celular de madrugada ({pct(Fp[noche[0]]['pct_noche'])} de sus "
                 f"aperturas entre las 00:00 y las 06:00)" if noche else "")
              + ". Por eso las variables de tiempo se comparan con el horario de cada dueño y no con un horario "
              "común.")
    else:
        doc.p(f"Todavía nadie tiene un día de uso cerrado, así que la Figura {n1} queda vacía: el uso por hora no "
              "cuenta el día de hoy.")
    doc.figura(f_horas, "Uso por hora del día de cada participante",
               "Cada fila suma 100 %: es la parte de las aperturas del participante en cada hora, sin contar hoy. "
               "El recuadro naranja marca su hora pico. La escala se corta en el percentil 98 para que quienes "
               "tienen un solo día de datos, que concentran sus aperturas en pocas horas, no apaguen al resto.")
    if apps_top:
        apps_h = apps_top[:10]
        f_apps_h = g.apps_hora(apps_h, pa.apps_por_hora(M, apps_h), figs)
        mh = pa.apps_por_hora(M, apps_h)
        pico_app = {a: int(np.nanargmax(mh[i])) for i, a in enumerate(apps_h) if np.isfinite(mh[i]).any()}
        # Para ordenar, la madrugada (antes de las 05:00) es el final del día, no el comienzo.
        def orden_dia(a):
            return pico_app[a] + (24 if pico_app[a] < 5 else 0)
        if pico_app:
            tarde = max(pico_app, key=orden_dia)
            temprano = min(pico_app, key=orden_dia)
            doc.p(f"El cruce de app y hora (Figura {doc.nfig + 1}) muestra que no todas las apps se usan a la misma "
              f"hora: el pico más temprano es el de {temprano}, a las {pico_app[temprano]:02d}:00, y el más "
              f"tardío, el de {tarde}, a las {pico_app[tarde]:02d}:00. Para el modelo, abrir una app crítica a una hora en la que el dueño no "
              "suele usarla es una señal de riesgo.")
        doc.figura(f_apps_h, "Uso por hora de cada app",
                   f"Las 10 apps del catálogo con más aperturas desde el {fecha(desde_cat)}, de todos los "
                   "participantes juntos. Cada fila suma 100 %.")

    doc.h2("Uso por categoría")
    tot_cat = collections.Counter()
    for c in codigos:
        tot_cat.update(M["categorias"][c])
    cats_top = [k for k, _ in tot_cat.most_common() if k != "otro"][:7]
    nombres_cat = [CATEGORIAS.get(k, k) for k in cats_top] + ["Otras"]
    m_cat = np.full((len(codigos), len(cats_top) + 1), np.nan)
    for i, c in enumerate(codigos):
        t = sum(M["categorias"][c].values())
        if t:
            for j, k in enumerate(cats_top):
                m_cat[i, j] = M["categorias"][c].get(k, 0) / t
            m_cat[i, -1] = 1 - np.nansum(m_cat[i, :-1])
    f_cat_p = g.categorias_participantes(codigos, nombres_cat, m_cat, figs)
    doc.p(f"La categoría es lo que el modelo sí usa de la app. La Figura {doc.nfig + 1} muestra que el reparto "
          "cambia de un participante a otro, lo que ayuda a distinguir al dueño de otra persona en el mismo "
          "celular.")
    doc.figura(f_cat_p, "Reparto de las aperturas de cada participante por categoría de app",
               "Todas las aperturas desde el día 1, también las anteriores al catálogo de apps comunes: antes de esa "
               "fecha la categoría era la que declara Android para cada app. «Otras» reúne las categorías menos "
               "frecuentes.")

    # Validación técnica
    R_modelo = seccion_modelo(doc, D, figs)

    doc.h1("Validación técnica del sistema", nueva_pagina=True)
    doc.p("Cada cambio en el repositorio pasa por integración continua (CI) antes de llegar a los "
          "participantes. Además, cada prueba nueva se comprueba rompiendo a propósito el código que vigila "
          "(prueba de mutación): si la prueba no falla, no vale.")
    doc.tabla("Pruebas automáticas que se ejecutan con cada cambio", [
        ["Nivel", "Qué se verifica", "Cantidad"],
        ["Contratos", "Los 13 eventos y el manifiesto del modelo, con ejemplos válidos e inválidos", f"{pruebas['ejemplos']} ejemplos"],
        ["Base de datos", "Migraciones, seguridad por fila, controles del servidor (simulacros, retiro, corte a "
                          "los 30 días) sobre una base desechable", f"{pruebas['sql']} comprobaciones"],
        ["Backend", "Servicios de ingesta, calidad, paradas, registro de modelos y política, con integración "
                    "real contra RabbitMQ y dos PostgreSQL", f"{pruebas['backend']} pruebas"],
        ["Modelo", "Limpieza, variables, conjuntos, evaluación y exportación ONNX", f"{pruebas['ml']} pruebas"],
        ["Paridad", "El mismo puntaje en Python y en Kotlin/Android para 200 vectores fijos", "diferencia < 0,0001"],
        ["Aplicación", "Pruebas de Flutter y de Kotlin; el manifiesto de permisos está congelado", f"{pruebas['app']} archivos"],
    ], [0.17, 0.6, 0.23])
    doc.p("Dos validaciones del modelo merecen mención. Primero, un <b>control nulo</b>: si el dueño y el "
          "impostor se comportan igual, el AUC debe rondar 0,5; con datos inventados dio entre 0,50 y 0,52 "
          "en los siete algoritmos, lo que descarta fugas de información en el pipeline. Segundo, la "
          "<b>paridad</b> entre Python y el celular asegura que el modelo entrenado en la PC puntúe igual "
          "en el teléfono.")
    doc.p(f"En capacidad, la base de Supabase ocupa {tam_sb:.0f} MB de los 500 MB del plan gratuito, porque el "
          f"histórico se traslada a la PC del equipo ({tam_pc:.0f} MB, con respaldo diario) y la bandeja de "
          f"salida conserva solo los últimos tres días. El diseño admite hasta 80 participantes sin pagar. "
          + (f"Se ensayaron {sum(simulacros.values())} simulacros de prueba ({simulacros.get('A', 0)} del "
             f"escenario A y {simulacros.get('B', 0)} del B) para comprobar el protocolo antes de la ventana real."
             if hoy < pa.SIMULACROS else
             f"Hay {sum(simulacros.values())} simulacros registrados ({simulacros.get('A', 0)} del escenario A "
             f"y {simulacros.get('B', 0)} del B)."))

    seccion_implementacion(doc, pa.resumen_escala(D), pa.resumen_campo(D),
                           R_modelo["corrida"] if R_modelo is not None else None)

    # Avance
    doc.h1("Avance frente al plan")
    i_act = av["semanas"].index(av["actual"])
    pasadas = [s for s, v in zip(av["semanas"][:i_act], av["pct"][:i_act]) if v is not None and v < 100]
    adelantadas = [s for s, v in zip(av["semanas"][i_act + 1:], av["pct"][i_act + 1:]) if v]
    doc.p(f"El plan tiene {av['total_plan']} tareas repartidas en {len(av['semanas'])} semanas. A la revisión del "
          f"{fecha(av['revision'])} se cumplieron {num(av['total_hechas'], 1).replace(',0', '')} "
          f"({av['total_pct']} %), y la semana en curso es {av['actual']}."
          + (f" Hay tareas adelantadas de {lista(adelantadas)}." if adelantadas else "")
          + (f" {lista(pasadas)} no llegaron al 100 %; lo que falta está en la lista de pendientes del "
             f"repositorio." if pasadas else ""))
    doc.figura(f_sem, "Avance del plan por semana",
               "Una semana sin barra no tiene tareas propias. Una tarea a medias cuenta la mitad. Fuente: "
               f"«Avance frente al plan» de la lista de pendientes del repositorio, revisión del "
               f"{fecha(av['revision'])}.")
    doc.figura(f_int, "Tareas del plan cumplidas por integrante",
               "La marca roja indica cuántas tareas debían estar terminadas a la fecha según el cronograma; "
               "pasarla significa que el integrante va adelantado.")
    validos = sum(r["cumple"] for r in resumen.values())
    originales = sum(r["cumple_original"] for r in resumen.values())
    doc.p(texto_validez(validos, originales))
    doc.tabla("Criterios de éxito medibles y su estado actual",
              filas_criterios(hoy, validos, rangos_edad, cob_media, pa.resumen_modelos(D), pa.resumen_campo(D)),
              [0.34, 0.24, 0.24, 0.18])

    # Riesgos
    doc.h1("Riesgos, limitaciones y próximos pasos")
    doc.tabla("Riesgos principales y cómo se atienden", [
        ["Riesgo o limitación", "Efecto", "Qué se hace"],
        [f"Pocos participantes ({len(activos)} de {meta_part})", "Menos potencia estadística y menos impostores "
         "cruzados", "Reclutamiento hasta el 16/11, carta del profesor, hoja informativa y copia de datos en la app"
         if hoy <= pa.TOPE else "Recolección cerrada el 02/12: se declara como limitación en el artículo"],
        ["Android espacia la captura (M15)", "Aperturas críticas sin ubicación reciente; H1 pierde potencia",
         "Indicador «sin ubicación» en el modelo; se declara como limitación"],
        ["Muestra joven y homogénea", "H2 no podrá comparar grupos",
         "Reclutar personas mayores; H2 solo descriptiva" if hoy <= pa.TOPE
         else "Se declara como limitación: H2 no compara grupos"],
        ["Coacción en la ruta habitual (escenario B)", "Detección baja esperada",
         "Se reporta por separado y se declara como limitación"],
        ["Un participante deja de enviar", "Días perdidos que no se recuperan",
         "Alertas automáticas y contacto en 48 h; guía por marca de celular"],
        ["Falla de la PC del equipo", "Retraso del histórico", "Los eventos esperan en Supabase y RabbitMQ; "
         "respaldo diario"],
    ], [0.3, 0.32, 0.38])
    doc.tabla("Próximos hitos", [
        ["Fecha", "Hito"],
        ["16/11", "Cierre de la instalación"],
        ["17/11", "Demostración de la arquitectura de eventos y modelos preliminares"],
        ["24/11", "Comienza la ventana de simulacros para todos"],
        ["25/11 al 26/11", "Congelamiento preliminar de la tanda 1 y preliminares al profesor"],
        ["27/11 al 28/11", "Congelamiento preliminar de la tanda 2 y launcher v2 para el equipo"],
        ["29/11 al 05/12", "Prueba de campo con el equipo"],
        ["01/12", "Preliminares al profesor"],
        ["02/12", "Fin de la recolección y de los simulacros"],
        ["03/12", "Ensayo del corte con todos: cifras provisionales"],
        ["06/12", "Corte oficial tras la gracia de 3 días, evaluación definitiva de H1 y H2, informe técnico, "
                  "resultados de la prueba de campo y borrador del artículo"],
        ["07/12", "Cifras definitivas"],
        ["08/12", "Ensayo general y presentación final"],
    ], [0.2, 0.8])
    doc.p("En síntesis, la plataforma de recolección está completa y validada, y los datos "
          + ("que llegan ya muestran" if hoy <= pa.TOPE else "recogidos muestran")
          + " patrones de uso diferenciados por hora, categoría y lugar, que son la materia prima del modelo."
          + (" El cuello de botella no es técnico sino de reclutamiento: sumar participantes, sobre todo "
             "de mayor edad, antes del 16/11 es la prioridad de la semana." if hoy <= CIERRE else ""))

    # Referencias
    doc.h1("Referencias", nueva_pagina=True)
    refs = [
        "Cheng, C.-S., Chang, K.-C., Chen, H.-C., y Chou, C.-L. (2026). Continuous smartphone authentication "
        "via multimodal biometrics and optimized ensemble learning. <i>Mathematics, 14</i>(2), 311. "
        "https://doi.org/10.3390/math14020311",
        "Decreto Supremo N.° 016-2024-JUS. (2024). <i>Reglamento de la Ley N.° 29733, Ley de Protección de "
        "Datos Personales</i>. https://www.gob.pe/institucion/smv/normas-legales/6426760-016-2024-jus",
        "Fridman, L., Weber, S., Greenstadt, R., y Kam, M. (2017). Active authentication on mobile devices via "
        "stylometry, application usage, web browsing, and GPS location. <i>IEEE Systems Journal, 11</i>(2), "
        "513–521. https://doi.org/10.1109/JSYST.2015.2472579",
        "González, M. C., Hidalgo, C. A., y Barabási, A.-L. (2008). Understanding individual human mobility "
        "patterns. <i>Nature, 453</i>(7196), 779–782. https://doi.org/10.1038/nature06958",
        "Hu, G., He, Z., y Lee, R. B. (2021). <i>Smartphone impostor detection with behavioral data privacy and "
        "minimalist hardware support</i> [Preprint]. arXiv. https://arxiv.org/abs/2103.06453",
        "Kayacık, H. G., Just, M., Baillie, L., Aspinall, D., y Micallef, N. (2014). <i>Data driven "
        "authentication: On the effectiveness of user behaviour modelling with mobile device sensors</i> "
        "[Ponencia]. Third Workshop on Mobile Security Technologies (MoST). https://arxiv.org/abs/1410.7743",
        "Khan, H., Atwater, A., y Hengartner, U. (2014). A comparative evaluation of implicit authentication "
        "schemes. En <i>Research in Attacks, Intrusions and Defenses</i> (Lecture Notes in Computer Science, "
        "Vol. 8688, pp. 255–275). Springer. https://doi.org/10.1007/978-3-319-11379-1_13",
        "Ley N.° 29733. (2011). <i>Ley de Protección de Datos Personales</i>. Congreso de la República del Perú. "
        "https://www.gob.pe/institucion/congreso-de-la-republica/normas-legales/243470",
        "Mahbub, U., y Chellappa, R. (2016). <i>PATH: Person authentication using trace histories</i> "
        "[Preprint]. arXiv. https://arxiv.org/abs/1610.07935",
        "Mayrhofer, R., Vander Stoep, J., Brubaker, C., Hackborn, D., Bonné, B., Tuncay, G. S., Jover, R. P., y "
        "Specter, M. A. (2024). <i>The Android platform security model (2023)</i> [Preprint]. arXiv. "
        "https://arxiv.org/abs/1904.05572v3",
        "Parate, A., Böhmer, M., Chu, D., Ganesan, D., y Marlin, B. M. (2013). Practical prediction and prefetch "
        "for faster access to applications on mobile phones. En <i>Proceedings of the 2013 ACM International "
        "Joint Conference on Pervasive and Ubiquitous Computing</i> (pp. 275–284). ACM. "
        "https://doi.org/10.1145/2493432.2493490",
        "Pereira, F. M., y Sofia, R. C. (2022). An analysis of ML-based outlier detection from mobile phone "
        "trajectories. <i>Future Internet, 15</i>(1), 4. https://doi.org/10.3390/fi15010004",
        "Saeb, S., Zhang, M., Karr, C. J., Schueller, S. M., Corden, M. E., Kording, K. P., y Mohr, D. C. (2015). "
        "Mobile phone sensor correlates of depressive symptom severity in daily-life behavior: An exploratory "
        "study. <i>Journal of Medical Internet Research, 17</i>(7), e175. https://doi.org/10.2196/jmir.4273",
        "Stragapede, G., Vera-Rodriguez, R., Tolosana, R., Morales, A., Fierrez, J., Ortega-Garcia, J., "
        "Rasnayaka, S., Seneviratne, S., Dissanayake, V., Liebers, J., Islam, A., Belhaouari, S. B., Ahmad, S., "
        "y Jabin, S. (2022). <i>IJCB 2022 Mobile Behavioral Biometrics Competition (MobileB2C)</i> [Preprint]. "
        "arXiv. https://arxiv.org/abs/2210.03072",
        "Thivaios, S., Kostopoulos, G., Stefani, A., y Kotsiantis, S. (2026). A survey of machine learning and "
        "deep learning for financial fraud detection: Architectures, data modalities, and real-world "
        "deployment challenges. <i>Algorithms, 19</i>(5), 354. https://doi.org/10.3390/a19050354",
        "Wen, H., Cao, S., Rasheed, Z., Shafique, K. H., y Akoglu, L. (2024). <i>Uncertainty-aware human "
        "mobility modeling and anomaly detection</i> [Preprint]. arXiv. https://arxiv.org/abs/2410.01281",
    ]
    for r in refs:
        doc.p(r, referencia)

    # Anexo A: una ficha por participante (APA: los anexos van después de las referencias).
    doc.h1("Anexo A. Ficha de cada participante", nueva_pagina=True)
    doc.p("Cada ficha reúne, para un participante, sus aperturas por día (a), su uso por hora (b), su uso por "
          "app (c) y a qué hora abre cada app (d). El naranja marca las apps críticas que él mismo eligió. El uso "
          f"por app cuenta desde el {fecha(desde_cat)}, cuando el catálogo de apps comunes empezó a dar nombre a "
          "las apps de uso general.")
    doc.anexo = "A"
    for c in codigos:
        r = Fp[c]
        f_ficha = g.ficha(carpeta=figs, **pa.datos_ficha(M, c))
        partes = [f"día {r['dia']} de {r['dias_total']} (del {fecha(r['inicio'])} al {fecha(r['fin'])})",
                  f"{r['dias_con']} días con datos y {r['dias_vacios']} vacíos",
                  f"cobertura {o(r['cobertura'], pct)}",
                  f"{o(r['aperturas_dia'], lambda v: f'{v:.0f}')} aperturas y "
                  f"{o(r['minutos_dia'], lambda v: f'{v:.0f}')} minutos de uso por día",
                  f"{o(r['pct_criticas'], lambda v: pct(v, 1))} de aperturas críticas",
                  f"último envío {horas_txt(r['horas_sin_envio'])} ({r['estado']})"]
        linea_modelo = texto_modelo(pa.modelo_de(R_modelo, c))
        if linea_modelo:
            partes.append(linea_modelo)
        doc.story.append(CondPageBreak(20 * cm))
        doc.figura(f_ficha, f"Ficha de {c}", mayuscula_inicial("; ".join(partes)) + ".", alto_max=19.5 * cm)
    doc.anexo = ""

    pdf = Documento(str(salida), pagesize=A4, leftMargin=MARGEN, rightMargin=MARGEN,
                    topMargin=MARGEN, bottomMargin=MARGEN,
                    title=f"ContextApp: reporte de avance al {fecha(hoy)}/{hoy.year} {hora_txt}",
                    author="Elvis Arboleda, Steven Cadillo, Juan Medina",
                    subject="Reporte de avance de la recolección de datos")
    pdf.multiBuild(doc.story, onFirstPage=numero_pagina, onLaterPages=numero_pagina)
    print("ok", salida, "figuras:", doc.nfig, "tablas:", doc.ntab)


if __name__ == "__main__":
    main()
