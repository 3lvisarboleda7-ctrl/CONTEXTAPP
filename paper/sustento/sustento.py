"""Informe APA 7 que sustenta con la literatura cada decisión del modelo.

Uso: python sustento.py <salida.pdf> [--docente "Nombre"]

Se corre con paper/sustento/generar.sh. No lee datos de participantes: todo
el texto está aquí, y las cifras de los artículos se tomaron de su texto
completo (los PDF están en paper/fuentes/articulos/, fuera de git). Mismo
estilo que infra/reporte/reporte.py: Times New Roman 12, doble espacio,
tablas solo con líneas horizontales.
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ------------------------------------------------------------------ estilo APA 7
F = "C:/Windows/Fonts/"
if not Path(F + "times.ttf").exists():
    raise SystemExit(f"No está Times New Roman en {F}: el informe se genera en Windows.")
pdfmetrics.registerFont(TTFont("TNR", F + "times.ttf"))
pdfmetrics.registerFont(TTFont("TNR-B", F + "timesbd.ttf"))
pdfmetrics.registerFont(TTFont("TNR-I", F + "timesi.ttf"))
pdfmetrics.registerFont(TTFont("TNR-BI", F + "timesbi.ttf"))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")

NEGRO = colors.black
DOBLE = 24
SANGRIA = 1.27 * cm
MARGEN = 2.54 * cm
ANCHO = A4[0] - 2 * MARGEN
ALTO_UTIL = A4[1] - 2 * MARGEN


def fijo(texto: str) -> str:
    """Espacio duro antes de «%» y entre miles: que la línea no los separe."""
    return texto.replace(" %", " %").replace("10 000", "10 000")

cuerpo = ParagraphStyle("cuerpo", fontName="TNR", fontSize=12, leading=DOBLE,
                        firstLineIndent=SANGRIA, alignment=TA_LEFT, textColor=NEGRO)
vineta = ParagraphStyle("vineta", parent=cuerpo, firstLineIndent=0, leftIndent=SANGRIA,
                        bulletIndent=SANGRIA * 0.45)
h1 = ParagraphStyle("h1", fontName="TNR-B", fontSize=12, leading=DOBLE, alignment=TA_CENTER,
                    textColor=NEGRO)
h2 = ParagraphStyle("h2", fontName="TNR-B", fontSize=12, leading=DOBLE, alignment=TA_LEFT,
                    textColor=NEGRO)
centro = ParagraphStyle("centro", parent=cuerpo, firstLineIndent=0, alignment=TA_CENTER)
titulo_portada = ParagraphStyle("tp", parent=centro, fontName="TNR-B")
tab_num = ParagraphStyle("tn", fontName="TNR-B", fontSize=12, leading=DOBLE, textColor=NEGRO)
tab_tit = ParagraphStyle("tt", fontName="TNR-I", fontSize=12, leading=DOBLE, textColor=NEGRO,
                         spaceAfter=4)
nota = ParagraphStyle("nota", fontName="TNR", fontSize=10.5, leading=14, textColor=NEGRO,
                      spaceBefore=4)
celda = ParagraphStyle("celda", fontName="TNR", fontSize=10.5, leading=13, textColor=NEGRO)
celda_b = ParagraphStyle("celda_b", parent=celda, fontName="TNR-B")
referencia = ParagraphStyle("ref", parent=cuerpo, firstLineIndent=-SANGRIA, leftIndent=SANGRIA)

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


class Doc:
    def __init__(self):
        self.story: list = []
        self.ntab = 0

    def p(self, texto: str, estilo=cuerpo):
        self.story.append(Paragraph(fijo(texto), estilo))

    def vinetas(self, items: list[str]):
        for t in items:
            self.story.append(Paragraph(fijo(t), vineta, bulletText="•"))

    def h1(self, t: str, nueva_pagina: bool = False):
        # Una página nueva solo si no se está ya al principio de una: con PageBreak,
        # una tabla que llenaba la página dejaba la siguiente en blanco.
        self.story.append(CondPageBreak(ALTO_UTIL - 1 * cm) if nueva_pagina else CondPageBreak(4 * cm))
        self.story.append(Paragraph(t, h1))

    def h2(self, t: str):
        self.story.append(CondPageBreak(3.5 * cm))
        self.story.append(Paragraph(t, h2))

    def tabla(self, titulo: str, filas: list[list[str]], anchos: list[float],
              nota_txt: str | None = None) -> int:
        self.ntab += 1
        datos = [[Paragraph(fijo(c), celda_b if i == 0 else celda) for c in fila]
                 for i, fila in enumerate(filas)]
        t = Table(datos, colWidths=[a * ANCHO for a in anchos], repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("LINEABOVE", (0, 0), (-1, 0), 1.0, NEGRO),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, NEGRO),
            ("LINEBELOW", (0, -1), (-1, -1), 1.0, NEGRO),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        cabeza = [Paragraph(f"Tabla {self.ntab}", tab_num), Paragraph(titulo, tab_tit)]
        pie = [Paragraph(f"<i>Nota.</i> {nota_txt}", nota)] if nota_txt else []
        if len(filas) <= 9:
            self.story.append(KeepTogether(cabeza + [t] + pie + [Spacer(1, 10)]))
        else:
            self.story.append(KeepTogether(cabeza + [t]))
            self.story.extend(pie + [Spacer(1, 10)])
        return self.ntab


def numero_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("TNR", 12)
    canvas.drawRightString(A4[0] - MARGEN, A4[1] - 1.5 * cm, str(doc.page))
    canvas.restoreState()


# ------------------------------------------------------------------ referencias
REFERENCIAS = [
    "Alotaibi, S., Alruban, A., Furnell, S., y Clarke, N. (2019). A novel behaviour profiling approach to "
    "continuous authentication for mobile applications. En <i>Proceedings of the 5th International Conference "
    "on Information Systems Security and Privacy</i> (pp. 246–251). SciTePress. "
    "https://doi.org/10.5220/0007313302460251",
    "Chen, T., y Guestrin, C. (2016). XGBoost: A scalable tree boosting system. En <i>Proceedings of the 22nd "
    "ACM SIGKDD International Conference on Knowledge Discovery and Data Mining</i> (pp. 785–794). ACM. "
    "https://doi.org/10.1145/2939672.2939785",
    "Christodoulou, E., Ma, J., Collins, G. S., Steyerberg, E. W., Verbakel, J. Y., y Van Calster, B. (2019). "
    "A systematic review shows no performance benefit of machine learning over logistic regression for "
    "clinical prediction models. <i>Journal of Clinical Epidemiology, 110</i>, 12–22. "
    "https://doi.org/10.1016/j.jclinepi.2019.02.004",
    "Decreto Supremo N.° 016-2024-JUS. (2024). <i>Reglamento de la Ley N.° 29733, Ley de Protección de "
    "Datos Personales</i>. https://www.gob.pe/institucion/smv/normas-legales/6426760-016-2024-jus",
    "Eberz, S., Rasmussen, K. B., Lenders, V., y Martinovic, I. (2017). Evaluating behavioral biometrics for "
    "continuous authentication: Challenges and metrics. En <i>Proceedings of the 2017 ACM Asia Conference on "
    "Computer and Communications Security</i> (pp. 386–399). ACM. https://doi.org/10.1145/3052973.3053032",
    "Fisher, A., Rudin, C., y Dominici, F. (2019). All models are wrong, but many are useful: Learning a "
    "variable's importance by studying an entire class of prediction models simultaneously. <i>Journal of "
    "Machine Learning Research, 20</i>(177), 1–81. https://jmlr.org/papers/v20/18-760.html",
    "Fridman, L., Weber, S., Greenstadt, R., y Kam, M. (2017). Active authentication on mobile devices via "
    "stylometry, application usage, web browsing, and GPS location. <i>IEEE Systems Journal, 11</i>(2), "
    "513–521. https://doi.org/10.1109/JSYST.2015.2472579",
    "Grinsztajn, L., Oyallon, E., y Varoquaux, G. (2022). Why do tree-based models still outperform deep "
    "learning on typical tabular data? En <i>Advances in Neural Information Processing Systems 35</i>. "
    "https://arxiv.org/abs/2207.08815",
    "Hayashi, E., Das, S., Amini, S., Hong, J., y Oakley, I. (2013). CASA: Context-aware scalable "
    "authentication. En <i>Proceedings of the Ninth Symposium on Usable Privacy and Security</i> "
    "(Artículo 3). ACM. https://doi.org/10.1145/2501604.2501607",
    "Hu, G., He, Z., y Lee, R. B. (2021). <i>Smartphone impostor detection with behavioral data privacy and "
    "minimalist hardware support</i> [Preprint]. arXiv. https://arxiv.org/abs/2103.06453",
    "Hu, M., Wang, D., Li, C., Xu, Y., y Tu, B. (2025). Behavioral biometrics-based continuous authentication "
    "using a lightweight latent representation masked one-class autoencoder. <i>IEEE Transactions on "
    "Dependable and Secure Computing, 22</i>(3), 1908–1923. https://doi.org/10.1109/TDSC.2024.3472631",
    "Kayacık, H. G., Just, M., Baillie, L., Aspinall, D., y Micallef, N. (2014). <i>Data driven "
    "authentication: On the effectiveness of user behaviour modelling with mobile device sensors</i> "
    "[Ponencia]. Third Workshop on Mobile Security Technologies (MoST). https://arxiv.org/abs/1410.7743",
    "Khan, H., Atwater, A., y Hengartner, U. (2014). A comparative evaluation of implicit authentication "
    "schemes. En <i>Research in Attacks, Intrusions and Defenses</i> (Lecture Notes in Computer Science, "
    "Vol. 8688, pp. 255–275). Springer. https://doi.org/10.1007/978-3-319-11379-1_13",
    "Lee, W.-H., y Lee, R. B. (2017). <i>Implicit smartphone user authentication with sensors and contextual "
    "machine learning</i> [Preprint]. arXiv. https://arxiv.org/abs/1708.09754",
    "Liao, Z.-X., Li, S.-C., Peng, W.-C., y Yu, P. S. (2013). <i>On the feature discovery for app usage "
    "prediction in smartphones</i> [Preprint]. arXiv. https://arxiv.org/abs/1309.7982",
    "Liu, F. T., Ting, K. M., y Zhou, Z.-H. (2008). Isolation forest. En <i>2008 Eighth IEEE International "
    "Conference on Data Mining</i> (pp. 413–422). IEEE. https://doi.org/10.1109/ICDM.2008.17",
    "Lundberg, S. M., y Lee, S.-I. (2017). A unified approach to interpreting model predictions. En "
    "<i>Advances in Neural Information Processing Systems 30</i> (pp. 4765–4774). "
    "https://arxiv.org/abs/1705.07874",
    "Mahbub, U., y Chellappa, R. (2016). <i>PATH: Person authentication using trace histories</i> "
    "[Preprint]. arXiv. https://arxiv.org/abs/1610.07935",
    "Oza, P., y Patel, V. M. (2019). <i>Active authentication using an autoencoder regularized CNN-based "
    "one-class classifier</i> [Preprint]. arXiv. https://arxiv.org/abs/1903.01031",
    "Parate, A., Böhmer, M., Chu, D., Ganesan, D., y Marlin, B. M. (2013). Practical prediction and prefetch "
    "for faster access to applications on mobile phones. En <i>Proceedings of the 2013 ACM International "
    "Joint Conference on Pervasive and Ubiquitous Computing</i> (pp. 275–284). ACM. "
    "https://doi.org/10.1145/2493432.2493490",
    "Podapati, V. H., Nigam, D., y Das, S. (2025). <i>SoK: A systematic review of context- and "
    "behavior-aware adaptive authentication in mobile environments</i> [Preprint]. arXiv. "
    "https://arxiv.org/abs/2507.21101",
    "Riva, O., Qin, C., Strauss, K., y Lymberopoulos, D. (2012). Progressive authentication: Deciding when "
    "to authenticate on mobile phones. En <i>Proceedings of the 21st USENIX Security Symposium</i> "
    "(pp. 301–316). USENIX Association.",
    "Rule, A., Birmingham, A., Zuniga, C., Altintas, I., Huang, S.-C., Knight, R., Moshiri, N., Nguyen, M. H., "
    "Rosenthal, S. B., Pérez, F., y Rose, P. W. (2019). Ten simple rules for writing and sharing "
    "computational analyses in Jupyter Notebooks. <i>PLOS Computational Biology, 15</i>(7), e1007007. "
    "https://doi.org/10.1371/journal.pcbi.1007007",
    "Stragapede, G., Vera-Rodriguez, R., Tolosana, R., Morales, A., Fierrez, J., Ortega-Garcia, J., "
    "Rasnayaka, S., Seneviratne, S., Dissanayake, V., Liebers, J., Islam, A., Belhaouari, S. B., Ahmad, S., "
    "y Jabin, S. (2022). <i>IJCB 2022 Mobile Behavioral Biometrics Competition (MobileB2C)</i> [Preprint]. "
    "arXiv. https://arxiv.org/abs/2210.03072",
    "Strobl, C., Boulesteix, A.-L., Zeileis, A., y Hothorn, T. (2007). Bias in random forest variable "
    "importance measures: Illustrations, sources and a solution. <i>BMC Bioinformatics, 8</i>, 25. "
    "https://doi.org/10.1186/1471-2105-8-25",
]


# ------------------------------------------------------------------ contenido
def armar(doc: Doc, docente: str, hoy: dt.date) -> None:
    dia = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"

    # Portada (trabajo de estudiante, APA 7)
    doc.story.append(Spacer(1, 5.2 * cm))
    doc.p("Sustento de las decisiones del modelo predictivo de ContextApp: qué dice la literatura",
          titulo_portada)
    doc.p("", centro)
    doc.p("Elvis Arboleda, Steven Cadillo y Juan Medina", centro)
    doc.p("Facultad de Ingeniería Industrial y de Sistemas, Universidad Nacional de Ingeniería", centro)
    doc.p("Desarrollo Adaptativo e Integración con Software", centro)
    if docente:
        doc.p(docente, centro)
    doc.p(dia, centro)
    doc.story.append(PageBreak())

    # Introducción (APA: el título se repite y la introducción no lleva encabezado)
    doc.p("Sustento de las decisiones del modelo predictivo de ContextApp: qué dice la literatura", h1)
    doc.p(
        "ContextApp nació como un recomendador de la aplicación siguiente y, desde el 11 de octubre de 2026, es "
        "un modelo predictivo de seguridad: estima si el uso del celular corresponde a su dueño o a otra "
        "persona a partir de <i>cuándo</i>, <i>dónde</i> y <i>qué tipo de aplicación</i> se abre, y un "
        "<i>launcher</i> pide un PIN u oculta las aplicaciones críticas cuando el riesgo es alto. Este informe "
        "responde a las consultas del docente sobre la hipótesis, los algoritmos, XGBoost, las variables más "
        "influyentes, la presentación de resultados y el efecto de cambiar modelos en la APK. Cada decisión se "
        "sustenta con artículos leídos en su texto completo; las cifras citadas se tomaron de ellos. Dos "
        "fuentes de la etapa de recomendación, Parate et al. (2013) y Liao et al. (2013), se conservan "
        "porque ofrecen un contrapunto útil.")
    doc.p(
        "El enfoque es el de la autenticación continua o implícita: en la revisión sistemática de "
        "Podapati et al. (2025), sobre 41 estudios, el 64,3 % usa aprendizaje automático, el 61,9 % "
        "autenticación continua, el 57,1 % detección de anomalías y el 52,4 % análisis espacio-temporal. "
        "ContextApp combina esas cuatro líneas.")

    # --------------------------------------------------------------- hipótesis
    doc.h1("Hipótesis")
    doc.p(
        "Una hipótesis debe ser una afirmación que el estudio pueda confirmar o rechazar, no una acción. Por "
        "eso la H1, que antes empezaba con «Añadir la ubicación…», queda así:")
    doc.vinetas([
        "<b>H1.</b> La ubicación mejora la detección del uso ajeno del celular: un modelo con tiempo, "
        "aplicación y ubicación (LT) distingue al dueño de otra persona con un AUC mayor que un modelo con "
        "solo tiempo y aplicación (T).",
        "<b>H0.</b> No hay diferencia de AUC entre LT y T.",
    ])
    doc.p(
        "Se prueba por participante: la diferencia de AUC (LT − T, y también LTM − LT para el movimiento) "
        "con un intervalo de confianza del 95 % por <i>bootstrap</i> pareado por personas, con 10 000 "
        "remuestreos. La H2, exploratoria, se mantiene: el error varía según edad, estado civil e ingresos, "
        "solo de forma descriptiva.")
    doc.p(
        "La literatura no da la respuesta por adelantado, y eso es lo que justifica medirla (Tabla 1). A "
        "favor, Fridman et al. (2017) siguieron a 200 personas durante al menos 30 días con cuatro tipos de "
        "datos y la ubicación fue la que más aportó en las ventanas de 1, 10 y 30 minutos: una sola "
        "coordenada bastó para verificar al dueño con FAR menor a 0,1 y FRR menor a 0,05, aunque llegaba "
        "solo 3,5 veces por hora. En contra, Parate et al. (2013) encontraron que la ubicación casi no "
        "mejora la predicción de la aplicación siguiente, porque la secuencia de aplicaciones ya refleja el "
        "lugar; nuestro modelo usa la categoría anterior y la posición en la sesión, que pueden cumplir el "
        "mismo papel.")
    doc.tabla(
        "Evidencia a favor y en contra de la H1",
        [["Estudio", "Datos", "Resultado sobre la ubicación"],
         ["Fridman et al. (2017)", "200 personas, ≥ 30 días; texto, apps, web y ubicación",
          "La modalidad que más aporta; una coordenada da FAR < 0,1 y FRR < 0,05"],
         ["Mahbub y Chellappa (2016)", "45 usuarios (UMDAA-02), solo ubicación",
          "EER de 20,73 %; el error baja al pasar de 1 a 4 semanas de entrenamiento"],
         ["Kayacık et al. (2014)", "Tres conjuntos públicos; perfil por hora y lugar",
          "Detecta anomalías de lugar; advierte que familia y amigos comparten el lugar"],
         ["Parate et al. (2013)", "Predicción de la app siguiente",
          "Acierto de 80,85 % sin contexto y 81,10 % con ubicación: aporte marginal"],
         ["Khan et al. (2014)", "6 esquemas, 4 conjuntos, más de 300 personas",
          "El esquema basado en ubicación fue el peor; los participantes vivían en la misma zona"],
         ["Liao et al. (2013)", "Predicción de apps con selección por usuario",
          "La ubicación sirve menos en quien se mueve poco"]],
        [0.25, 0.33, 0.42],
        "Las tres primeras filas apoyan la H1 y las tres últimas la ponen en duda. Por eso se reporta "
        "la diferencia de AUC aunque sea nula o negativa.")

    # --------------------------------------------------------------- escenarios
    doc.h1("Escenarios de amenaza")
    doc.p(
        "Khan et al. (2014) citan dos estudios de la industria que obligan a ampliar el modelo de amenaza: "
        "el 68 % de quienes acceden a un celular ajeno lo hacen en el mismo lugar donde lo encuentran, y el "
        "44 % de los usuarios teme más que lo usen su familia o sus amigos que un extraño. Kayacık et al. "
        "(2014) hacen la misma advertencia. Por eso, a los dos escenarios del plan se suma un tercero (Tabla 2), "
        "que se declara como limitación.")
    doc.tabla(
        "Escenarios de amenaza que se reportan por separado",
        [["Escenario", "Situación", "Señales disponibles", "Expectativa"],
         ["A. Otra persona en otro contexto", "Robo con uso posterior, en otro lugar u horario",
          "Lugar no habitual, hora atípica, secuencia distinta", "Detección alta"],
         ["B. Coacción en la ruta habitual", "Asalto en el trayecto diario, a la hora de siempre",
          "Solo la secuencia: banca justo tras desbloquear, varias críticas seguidas",
          "Detección baja; limitación"],
         ["C. Persona cercana en el mismo lugar", "Familiar o amigo que toma el celular en casa",
          "Hora y secuencia; la ubicación no ayuda", "Detección baja; limitación"]],
        [0.22, 0.27, 0.31, 0.20],
        "El escenario C es nuevo (10/11/2026). Los simulacros A y B no lo cubren; se discute como "
        "limitación con base en Khan et al. (2014) y Kayacık et al. (2014).")

    # --------------------------------------------------------------- variables
    doc.h1("Variables del modelo")
    doc.p(
        "El modelo usa 49 variables en cuatro grupos: tiempo (hora en seno y coseno, día de la semana, día "
        "hábil), aplicación (categoría, criticidad, posición en la sesión, segundos desde el desbloqueo, "
        "categoría anterior, duración), ubicación (lugar habitual, distancia y frecuencia del lugar) y "
        "movimiento (quieto, a pie o en vehículo). La posición en la sesión tiene respaldo directo: Fridman "
        "et al. (2017) explican el aporte de las aplicaciones en ventanas cortas porque «la primera "
        "aplicación abierta en una sesión es un indicador fuerte y frecuente de la identidad». El "
        "movimiento también: en Lee y Lee (2017), separar los modelos según el contexto subió la exactitud "
        "del celular de 83,6 % a 93,3 %.")
    doc.p(
        "<b>No se usa la identidad de la aplicación como variable.</b> En la competencia MobileB2C, los "
        "mejores sistemas alcanzaron un AUC de 57,6 % a 66,4 %, y los autores concluyen que el modelo "
        "aprende un sesgo del aparato que no es despreciable (Stragapede et al., 2022). Con impostores "
        "cruzados pasaría lo mismo: cada participante tiene apps distintas, y el modelo aprendería a "
        "reconocer <i>otro celular</i>, no <i>otra persona</i>. Por eso solo se usan la categoría y la "
        "criticidad. El nombre de la aplicación sí se muestra para describir los datos, solo cuando la app "
        "está en el catálogo (53 % de las aperturas al 10/11/2026); las demás llegan con un <i>hash</i> que "
        "no se puede revertir, como acepta el consentimiento. El modelo elabora un perfil de hábitos y "
        "ubicación, que el reglamento de la Ley 29733 define expresamente (Decreto Supremo N.° 016-2024-JUS, "
        "2024, art. III.11), y el consentimiento lo informa.")

    # --------------------------------------------------------------- modelos
    doc.h1("Algoritmos")
    doc.p(
        "Se comparan dos familias. Los modelos <b>supervisados</b> aprenden con ejemplos etiquetados del "
        "dueño y de otras personas; es el diseño de Fridman et al. (2017), que entrenaron cada clasificador "
        "con el dueño frente a los otros 199 participantes, y es lo que pidió el curso. Los modelos <b>de una "
        "clase</b> aprenden solo del dueño, que es el caso realista: un celular nunca tiene datos del ladrón "
        "de antemano (Hu et al., 2021). Hu et al. (2021) evalúan ambos escenarios por separado, y la "
        "distancia entre ellos es en sí un resultado. La Tabla 3 resume por qué está cada algoritmo.")
    doc.tabla(
        "Algoritmos evaluados y su sustento",
        [["Algoritmo", "Familia", "Por qué está", "Sustento"],
         ["Regresión logística", "Supervisado",
          "Línea base interpretable. Si un modelo lineal ya distingue, no se justifica uno complejo",
          "Christodoulou et al. (2019)"],
         ["Árbol de decisión", "Supervisado", "Reglas legibles para explicar una decisión",
          "Alotaibi et al. (2019)"],
         ["Random Forest", "Supervisado", "Relaciones no lineales con poco sobreajuste; importancia de variables",
          "Alotaibi et al. (2019); Grinsztajn et al. (2022)"],
         ["XGBoost (propuesto)", "Supervisado", "El mejor clasificador con datos de uso de apps",
          "Chen y Guestrin (2016); Alotaibi et al. (2019)"],
         ["Red MLP", "Supervisado", "Interacciones entre variables; supera a métodos clásicos con datos de otros",
          "Hu et al. (2021)"],
         ["<i>k</i> vecinos", "Una clase", "Novedad simple: distancia del uso actual a los usos del dueño",
          "Liao et al. (2013); Alotaibi et al. (2019)"],
         ["Isolation Forest", "Una clase", "Anomalías clásicas; tiempo lineal y poca memoria para el celular",
          "Liu et al. (2008); Hu et al. (2025)"],
         ["Autoencoder", "Una clase", "Red que reconstruye el uso normal; error alto = uso ajeno",
          "Hu et al. (2025); Oza y Patel (2019)"]],
        [0.18, 0.15, 0.38, 0.29],
        "Hoy hay siete algoritmos programados en <i>ml/</i>; XGBoost sería el octavo. Cada uno se entrena "
        "por participante.")
    doc.p(
        "Tres resultados ordenan las expectativas. Christodoulou et al. (2019) revisaron 282 comparaciones "
        "entre regresión logística y aprendizaje automático: en las de bajo riesgo de sesgo la diferencia "
        "de AUC fue nula (logit de 0,00; IC 95 % de −0,18 a 0,18), y la ventaja aparente del aprendizaje "
        "automático venía de evaluaciones débiles. Grinsztajn et al. (2022), con 45 conjuntos de datos en "
        "tabla de tamaño medio (unas 10 000 muestras, como las aperturas de un participante), encontraron "
        "que los modelos de árboles, XGBoost y Random Forest, siguen superando a las redes neuronales. Y Hu "
        "et al. (2021) muestran que, con datos de otros usuarios, un MLP llega a cerca de 97 % frente a "
        "85,8 % del mejor método anterior. Se espera, entonces, que los árboles encabecen a los supervisados "
        "y que la regresión logística no quede lejos.")

    doc.h2("XGBoost")
    doc.p(
        "Se recomienda incluirlo. Es el estudio más parecido al nuestro: Alotaibi et al. (2019) siguieron a "
        "76 personas durante al menos un mes con el uso de aplicaciones, la hora y el día de la semana, y el "
        "<i>gradient boosting</i>, la familia de XGBoost (Chen y Guestrin, 2016), tuvo el menor error: EER "
        "de 26,98 %, frente a 28,70 % de Random Forest y 30,53 % de <i>k</i> vecinos. La mejora esperada es "
        "modesta, de un par de puntos, y así se presentará. Incluirlo no exige otra APK: se agrega en "
        "<i>modelos.py</i>, se exporta a ONNX como el Random Forest, y se suma <i>xgboost</i> a la lista de "
        "familias del contrato del manifiesto, de la tabla <i>modelos</i> y del registro.")

    # --------------------------------------------------------------- evaluación
    doc.h1("Protocolo de evaluación")
    doc.p(
        "<b>División temporal por calendario.</b> El plan 2.4 (#169) usa las mismas fechas de Lima para "
        "todos. Se entrena hasta el 16/11, se valida y se fijan los umbrales del 17 al 23/11, y se prueba "
        "desde el 24/11 hasta el último día autorizado de cada participante (día 30 o tope del 02/12). "
        "Las fechas comunes conservan días de prueba para quienes empezaron tarde. Fridman et al. (2017) "
        "también separan entrenamiento, caracterización y prueba en orden temporal. Los perfiles pueden "
        "necesitar entre 1 y 14 días para estabilizarse (Kayacık et al., 2014), así que se informa por "
        "separado a quienes entrenan con 6 o 7 días.")
    doc.p(
        "<b>Participantes válidos.</b> La regla vigente exige al menos 20 días con datos y cobertura de "
        "al menos 70 % de las ventanas de 15 minutos entre el día 1 y el último día autorizado. En "
        "un corte preliminar se cuentan las ventanas hasta el día anterior al corte. Se informa aparte "
        "cuántos cumplen la regla original: al menos 28 días con datos y 70 % de las ventanas de 30 días "
        "(PLAN §6.1 y §9.5).")
    doc.p(
        "<b>Umbrales del dueño.</b> Se fijan con sus propios puntajes de validación: debajo del percentil 95, "
        "uso normal; entre 95 y 99, PIN; sobre 99, apps críticas ocultas. Así se acepta al dueño en cerca del "
        "95 % de las aperturas por diseño, en línea con Hu et al. (2025), que fijan aceptar al dueño en 97 % "
        "o más.")
    doc.p(
        "<b>Métricas.</b> FAR, FRR, EER y AUC, porque son las que importan para la seguridad y la "
        "usabilidad. La <i>accuracy</i> se reporta pero no elige el modelo, porque puede ser alta aunque el "
        "modelo falle con clases desbalanceadas. Hay que ser realistas: en MobileB2C, en condiciones reales, "
        "el mejor AUC fue de 57,6 % a 66,4 % (Stragapede et al., 2022). El 0,68 % de EER de Hu et al. (2025) "
        "usa sensores táctiles y de movimiento, no contexto, así que no es comparable.")
    doc.p(
        "<b>Resultados por participante.</b> Eberz et al. (2017) analizaron 16 conjuntos de datos y "
        "mostraron que reportar solo el promedio de FAR y FRR oculta errores sistemáticos en ciertos "
        "usuarios. Por eso cada métrica y cada gráfica se presentan por participante, además del "
        "promedio con su desviación, como pidió el docente.")

    # --------------------------------------------------------------- importancia
    doc.h1("Variables más influyentes")
    doc.p(
        "La importancia que trae Random Forest por defecto está sesgada a favor de las variables continuas y "
        "de muchas categorías (Strobl et al., 2007), y aquí se mezclan continuas, como las distancias, con "
        "binarias, como la criticidad. Por eso se usan dos "
        "métodos:")
    doc.vinetas([
        "<b>Importancia por permutación</b> sobre el AUC de prueba, para los ocho algoritmos, incluidos los de "
        "una clase. Se calcula en cada modelo, porque dos modelos igual de buenos pueden apoyarse en "
        "variables distintas (Fisher et al., 2019).",
        "<b>SHAP</b> para los modelos de árboles, que explica cada decisión por separado (Lundberg y Lee, "
        "2017). Sirve para mostrar por qué el <i>launcher</i> pidió un PIN en un caso concreto.",
    ])
    doc.p(
        "La importancia se suma también por grupo (tiempo, aplicación, ubicación y movimiento), como hicieron "
        "Fridman et al. (2017) al medir el aporte de cada modalidad quitándola: C = (E sin ella − E con "
        "todas) / E sin ella. Esa medida es la ablación de la H1. Y se presenta por participante, porque las "
        "variables útiles cambian de una persona a otra (Liao et al., 2013): en Alotaibi et al. (2019), para "
        "su mejor usuario, la aplicación y la acción pesaron 41 % cada una y el día de la semana 13 %.")

    # --------------------------------------------------------------- notebooks
    doc.h1("Presentación de resultados en notebooks")
    doc.p(
        "Cada algoritmo tendrá su notebook de Jupyter, como pidió el docente. Siguiendo a Rule et al. (2019), "
        "cada notebook cuenta un recorrido de principio a fin (datos, división, entrenamiento, umbrales, "
        "curvas ROC por participante, FAR y FRR, y variables influyentes), fija las versiones de sus "
        "dependencias, se ejecuta completo desde cero antes de entregarse y separa los datos del código. Los "
        "notebooks importan el código de <i>contextapp_ml</i> en vez de copiarlo, para mostrar exactamente lo "
        "que se evalúa. Los datos siguen fuera de git y las salidas guardadas son agregados por código "
        "<i>Pxx</i>. El plan 2.4 prevé dos cortes preliminares, el 25 y el 27 de noviembre, y un corte "
        "definitivo para todos el 3 de diciembre de 2026, tras el cierre de la recolección el 02/12.")

    # --------------------------------------------------------------- launcher y APK
    doc.h1("Decisión en el celular y efecto en la APK")
    doc.p(
        "El <i>launcher</i> no bloquea el celular: decide cuánta autenticación pedir según el riesgo. Es la "
        "idea de la autenticación progresiva, que combina señales para estimar la confianza en el usuario y "
        "evitar pedir la clave cada vez (Riva et al., 2012). Hayashi et al. (2013) la probaron con la "
        "ubicación como factor pasivo: los usuarios podrían evitar hasta el 68 % de las autenticaciones, y la "
        "seguridad mejoró en los lugares poco visitados sin afectar la casa ni el trabajo. Khan et al. (2014) "
        "recomiendan usar la autenticación implícita como segunda capa sobre una principal, que aquí es el "
        "PIN. Cambiar de modelo no siempre exige otra APK (Tabla 4).")
    doc.tabla(
        "Qué cambios obligan a publicar una nueva APK",
        [["Cambio", "¿Nueva APK?", "Por qué"],
         ["Volver a entrenar, cambiar umbrales o elegir otro de los algoritmos", "No",
          "El modelo ONNX y sus umbrales llegan por Supabase Storage con su manifiesto"],
         ["Agregar XGBoost u otro algoritmo", "No",
          "La app solo recibe 49 variables y devuelve un puntaje; cambian <i>ml/</i>, el contrato y el backend"],
         ["Agregar o quitar variables", "Sí",
          "Las variables se calculan en el celular (<i>Features.kt</i>) y deben coincidir con Python"]],
        [0.36, 0.14, 0.50],
        "Hoy ONNX Runtime solo está en la APK de desarrollo; llevar el <i>launcher</i> a los participantes ya "
        "requiere la actualización planificada, y las variables definitivas deben ir en esa misma.")

    # --------------------------------------------------------------- limitaciones
    doc.h1("Limitaciones")
    doc.vinetas([
        "<b>Escenarios B y C:</b> cuando el impostor está en el lugar y la hora del dueño, la ubicación no "
        "ayuda (Khan et al., 2014; Kayacık et al., 2014).",
        "<b>Ubicación espaciada:</b> Android espacia el trabajo periódico y tres participantes reciben pocos "
        "puntos de GPS al día, lo que resta potencia a la H1. Fridman et al. (2017) muestran que con 3,5 "
        "puntos por hora la ubicación ya aporta, pero el efecto puede variar por persona (Liao et al., 2013).",
        "<b>Impostores cruzados:</b> tienden a inflar el resultado frente a un intruso real, por el sesgo del "
        "aparato (Stragapede et al., 2022); los simulacros son la prueba que valida el sistema.",
        "<b>Muestra pequeña:</b> con unos 20 participantes no se generaliza ni se afirman causas.",
    ])

    # --------------------------------------------------------------- preguntas
    doc.h1("Respuestas breves para la sustentación")
    doc.tabla(
        "Preguntas probables y respuesta corta",
        [["Pregunta", "Respuesta", "Cita"],
         ["¿Por qué esos modelos?", "Dos familias: supervisados (techo de lo posible) y de una clase (caso "
          "real sin datos del ladrón)", "Fridman et al. (2017); Hu et al. (2021)"],
         ["¿Por qué la regresión logística?", "Línea base: con buena metodología el ML no la supera",
          "Christodoulou et al. (2019)"],
         ["¿Se puede usar XGBoost?", "Sí; fue el mejor con datos de uso de apps y no exige otra APK",
          "Alotaibi et al. (2019)"],
         ["¿Qué variables influyen más?", "Permutación y SHAP, por grupo y por participante",
          "Strobl et al. (2007); Lundberg y Lee (2017)"],
         ["¿La ubicación de verdad ayuda?", "Es la H1: hay evidencia a favor y en contra, por eso se mide",
          "Fridman et al. (2017); Parate et al. (2013)"],
         ["¿Por qué no usan el nombre de la app?", "El modelo reconocería el celular, no a la persona",
          "Stragapede et al. (2022)"],
         ["¿Por qué no dividen al azar?", "El orden temporal evita usar el futuro para predecir el pasado",
          "Fridman et al. (2017)"],
         ["¿Por qué fechas comunes?", "Con el cierre del 02/12 conservan un tramo de prueba para quienes "
          "empezaron tarde. Se informa por separado el entrenamiento corto", "PLAN §6.2 y §9.5 (#169)"],
         ["¿Qué AUC es bueno?", "En condiciones reales, de 0,58 a 0,66 es el estado del arte",
          "Stragapede et al. (2022)"],
         ["¿Por qué gráficas por participante?", "El promedio oculta errores sistemáticos",
          "Eberz et al. (2017)"]],
        [0.29, 0.44, 0.27])

    doc.h1("Referencias", nueva_pagina=True)
    for r in REFERENCIAS:
        doc.p(r, referencia)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("salida", type=Path)
    ap.add_argument("--docente", default="")
    args = ap.parse_args()
    doc = Doc()
    armar(doc, args.docente, dt.date.today())
    pdf = SimpleDocTemplate(str(args.salida), pagesize=A4, leftMargin=MARGEN, rightMargin=MARGEN,
                            topMargin=MARGEN, bottomMargin=MARGEN,
                            title="Sustento de las decisiones del modelo de ContextApp",
                            author="Elvis Arboleda, Steven Cadillo, Juan Medina",
                            subject="Revisión de la literatura que sustenta cada decisión del modelo")
    pdf.build(doc.story, onFirstPage=numero_pagina, onLaterPages=numero_pagina)
    print("ok", args.salida, "tablas:", doc.ntab, "referencias:", len(REFERENCIAS))


if __name__ == "__main__":
    main()
