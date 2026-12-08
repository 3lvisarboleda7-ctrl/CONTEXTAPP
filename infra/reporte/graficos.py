"""Gráficos del reporte. Texto en negro (APA); las marcas, en color.

Cada función recibe los datos agregados y guarda un PNG grande (ancho
completo de la página) en la carpeta de figuras. Devuelve la ruta.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import participantes as pa
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch

# Paleta categórica validada (orden fijo, nunca ciclado) y rampa azul.
S = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
AZUL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#2a78d6", "#1c5cab", "#104281", "#0d366b"]
GRIS = "#8a8984"
GRIS_CLARO = "#e4e3df"
TINTA = "#000000"
TINTA_2 = "#333333"

ANCHO = 6.5  # pulgadas: ancho útil de A4 con márgenes de 2,54 cm
DPI = 220

plt.rcParams.update({
    "font.family": "Times New Roman",
    "font.size": 12,
    "axes.titlesize": 12,
    "axes.labelsize": 12,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
    "text.color": TINTA,
    "axes.labelcolor": TINTA,
    "xtick.color": TINTA_2,
    "ytick.color": TINTA_2,
    "axes.edgecolor": "#b9b8b3",
    "axes.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": False,
    "grid.color": GRIS_CLARO,
    "grid.linewidth": 0.6,
    "legend.frameon": False,
    "figure.dpi": DPI,
    "savefig.dpi": DPI,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.08,
})

MAPA_AZUL = LinearSegmentedColormap.from_list("azul", AZUL)
# De -1 a 1 con el blanco en 0: azul, una baja cuando la otra sube; rojo, suben juntas.
MAPA_DIVERGENTE = LinearSegmentedColormap.from_list(
    "divergente", [AZUL[6], AZUL[2], "#ffffff", "#f4b4a8", "#b8322a"])
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def fecha_corta(d: dt.date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


# Cada figura lleva dentro qué muestra y cómo se lee, para que se entienda sola, también
# fuera del PDF (en la presentación o en el cuaderno), sin el pie de figura (pedido del
# profesor, 01/12). Una figura nueva sin su entrada aquí hace fallar test_graficos.
LEYENDAS: dict[str, tuple[str, str]] = {
    "embudo": ("Cuántas personas llegaron a cada paso del estudio",
               "Cada barra cuenta cuentas de participantes en ese paso; la línea roja es la meta del plan."),
    "gantt": ("En qué día de sus 30 días va cada participante",
              "Cada barra es un participante: en azul, los días ya recolectados; rayados, los días de simulacros; "
              "la línea roja es hoy."),
    "eventos_dia": ("Cuántos datos llegan cada día y de qué tipo",
                    "Cada barra apilada es un día en hora de Lima; cada color, un tipo de evento."),
    "mapa_cobertura": ("Qué parte de cada día quedó con datos, por participante",
                       "Cada celda es un día de un participante; más oscura, más ventanas de 15 minutos con datos."),
    "barras_cobertura": ("Quién cumple la regla de validez: 70 % de cobertura y 20 días con datos",
                         "Izquierda: cobertura; derecha: días con datos. Las líneas rojas son las metas: quien "
                         "las pasa en ambos paneles es válido para entrenar su modelo."),
    "mapa_horario": ("A qué hora y qué día se usa más el celular",
                     "Cada celda es una hora de un día de la semana; más oscura, más aperturas de apps."),
    "categorias": ("Qué tipo de apps se abre más",
                   "Cada barra es una categoría; en naranja, la parte que son apps críticas. El porcentaje es su "
                   "parte del total de aperturas."),
    "sesiones": ("Cuánto dura una sesión y cuántas apps se abren en ella",
                 "Una sesión va del desbloqueo al bloqueo. Cada barra es la parte de las sesiones en ese rango."),
    "contexto": ("Cuánto contexto hay cuando se abre una app",
                 "Izquierda: aperturas con un punto de GPS en los 15 minutos previos (azul, todas; naranja, críticas). "
                 "Derecha: cómo se reparten los estados de movimiento detectados."),
    "muestreo": ("Cuántas muestras de GPS y del celular llegan por día",
                 "Cada punto es un día de un participante y la raya, su mediana; la línea roja es lo esperado con "
                 "una muestra cada 15 minutos."),
    "perfil": ("Quiénes participan", "Edad, estado civil, ingresos y ocupación: solo totales, sin vincularlos a "
                                     "ningún código de participante."),
    "dispositivos": ("En qué celulares corre el estudio",
                     "Izquierda: marcas; derecha: versiones de Android. Cada barra cuenta participantes."),
    "avance_semanas": ("Cuánto del plan se cumplió cada semana",
                       "Cada barra es una semana del cronograma: en azul, las tareas hechas; en gris, lo que falta."),
    "avance_integrantes": ("Cuánto avanzó cada integrante del equipo",
                           "En azul, tareas hechas; en gris, su plan completo; la línea roja, las que debían estar "
                           "hechas a la fecha."),
    "division": ("Cómo se dividen los datos para entrenar y para medir",
                 "Por fechas, nunca al azar: se entrena con lo primero, en validación se fijan los umbrales y la "
                 "prueba mide al final, sin tocar nada."),
    "apps_participantes": ("Qué apps usa cada participante",
                           "Cada fila es un participante; cada celda, la parte de sus aperturas que va a esa app. "
                           "Más oscura, más uso."),
    "uso_apps": ("Las apps más usadas: cuántas veces y cuántos minutos por día",
                 "Izquierda: aperturas por día; derecha: minutos por día; promedio por participante."),
    "apps_hora": ("A qué hora se abre cada app",
                  "Cada fila suma 100 % de las aperturas de esa app; más oscura, más uso a esa hora."),
    "horas_participantes": ("A qué hora usa el celular cada participante",
                            "Cada fila suma 100 % de sus aperturas; el recuadro naranja es su hora pico."),
    "categorias_participantes": ("Qué tipo de apps usa cada participante",
                                 "Cada barra suma 100 % de sus aperturas, repartidas por categoría."),
    "estados_hora": ("Dónde está cada participante a cada hora del día",
                     "Un panel por participante; cada barra es una hora repartida entre casa, trabajo, otro lugar "
                     "habitual, otra parada y en tránsito."),
    "aperturas_lugar": ("Desde dónde se abren las apps",
                        "Izquierda: todas las aperturas; derecha: solo las críticas. Cada barra suma 100 % de las de "
                        "ese participante."),
    "modelos_calor": ("Qué algoritmo y qué variables separan mejor al dueño de otra persona",
                      "AUC-ROC en la prueba: 0,5 es el azar y 1, perfecto; más oscura, mejor. T: tiempo y "
                      "aplicación; L: lugar; M: movimiento."),
    "modelos_h1": ("Cuánto mejora la detección al sumar el lugar y el movimiento (H1)",
                   "AUC-ROC con cada grupo de variables: más alto, mejor; 0,5 es el azar."),
    "modelos_auc_algoritmos": ("Cada algoritmo con cada grupo de variables: AUC-ROC",
                               "Media entre dueños y su desviación (la raya): más alto, mejor; 0,5 es el azar."),
    "modelos_eer_algoritmos": ("Cada algoritmo con cada grupo de variables: EER",
                               "Error cuando los dos errores se igualan, media entre dueños y su desviación: más "
                               "bajo, mejor; 0,5 es el azar."),
    "modelos_errores_algoritmos": ("Los dos errores al umbral que pide el PIN",
                                   "Arriba, aperturas del dueño a las que se pediría el PIN (FRR); abajo, aperturas "
                                   "de otra persona que pasarían sin PIN (FAR). En los dos, más bajo es mejor."),
    "modelos_correlacion": ("Qué variables del modelo dicen casi lo mismo",
                            "Correlación de Spearman media entre dueños: rojo, suben juntas; azul, una baja cuando "
                            "la otra sube; blanco, sin relación. Se escribe el valor desde 0,3."),
    "modelos_correlacion_todas": ("Las 49 variables del modelo: cuáles dicen casi lo mismo",
                                  ("Correlación de Spearman media entre dueños: rojo, suben juntas; azul, una baja "
                                   "cuando la otra sube; gris, sin valor. Recuadro: 0,7 o más en valor absoluto.")),
    "modelos_importancia": ("Cuánto aporta cada variable al modelo",
                            "Cuánto cae el AUC-ROC si se desordena la variable (o el bloque entero): más larga la "
                            "barra, más depende el modelo de ella."),
}
LEYENDA_FICHA = ("Ficha de {codigo}",
                 "a) aperturas por día en sus 30 días; b) uso por hora; c) uso por app; d) a qué hora abre cada "
                 "app. En naranja, sus apps críticas.")


def leyenda(nombre: str) -> tuple[str, str]:
    """(título, cómo leerla) de una figura; KeyError si no tiene, a propósito."""
    if nombre.startswith("ficha_"):
        titulo, leer = LEYENDA_FICHA
        return titulo.format(codigo=nombre.removeprefix("ficha_")), leer
    return LEYENDAS[nombre]


def _rotular(fig, titulo: str, leer: str):
    """Título en negrita y la línea de cómo leerla, arriba de la figura (fuera de los ejes)."""
    import textwrap

    # Unos 15 caracteres por pulgada en cursiva de 10,5 pt.
    lineas = textwrap.wrap(leer, width=int(fig.get_figwidth() * 15.5))
    fig.text(0.01, 1.0, "\n".join(lineas), ha="left", va="bottom", fontsize=10.5, style="italic",
             color=TINTA_2, transform=fig.transFigure)
    desplazado = matplotlib.transforms.offset_copy(fig.transFigure, fig=fig, y=14.5 * len(lineas) + 4,
                                                   units="points")
    fig.text(0.01, 1.0, titulo, ha="left", va="bottom", fontsize=12.5, fontweight="bold", color=TINTA,
             transform=desplazado)


def _guardar(fig, carpeta: Path, nombre: str) -> Path:
    _rotular(fig, *leyenda(nombre))
    ruta = carpeta / f"{nombre}.png"
    fig.savefig(ruta, facecolor="white")
    plt.close(fig)
    return ruta


def _grid_y(ax):
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)


def _grid_x(ax):
    ax.xaxis.grid(True)
    ax.set_axisbelow(True)


# --------------------------------------------------------------- participación
def embudo(etapas: list[tuple[str, int]], meta: int, carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, 3.9))
    nombres = [e[0] for e in etapas][::-1]
    valores = [e[1] for e in etapas][::-1]
    y = np.arange(len(etapas))
    ax.barh(y, valores, color=S[0], height=0.6, zorder=3)
    for yi, v in zip(y, valores):
        ax.text(v + 0.3, yi, f"{v}", va="center", fontsize=12, fontweight="bold")
    ax.axvline(meta, color=S[7], linewidth=1.6, zorder=4)
    ax.text(meta + 0.3, 0, f"meta: {meta}", color=TINTA, fontsize=11, va="center",
            bbox=dict(facecolor="white", edgecolor="none", pad=1.5), zorder=5)
    ax.set_yticks(y, nombres)
    ax.set_xlabel("Número de cuentas")
    ax.set_xlim(0, max(max(valores), meta) + 4)
    _grid_x(ax)
    return _guardar(fig, carpeta, "embudo")


def gantt(participantes: list[dict], hoy: dt.date, hitos: list[tuple[dt.date, str]],
          carpeta: Path) -> Path:
    ps = sorted(participantes, key=lambda p: (p["inicio"], p["codigo"]), reverse=True)
    alto = max(3.2, 0.42 * len(ps) + 1.6)
    fig, ax = plt.subplots(figsize=(ANCHO, alto))
    for i, p in enumerate(ps):
        ini = p["inicio"]
        b = pa.barra_gantt(ini, hoy)  # el día 30, o el 02/12 si llega antes
        ax.barh(i, b["total"], left=mdates.date2num(ini), color=GRIS_CLARO, height=0.62, zorder=2)
        ax.barh(i, b["hecho"], left=mdates.date2num(ini), color=S[0], height=0.62, zorder=3)
        # Ventana común de simulacros, dentro del plazo de cada participante.
        if b["simulacro"]:
            ax.barh(i, b["simulacro"], left=mdates.date2num(max(ini, pa.SIMULACROS)), height=0.62,
                    facecolor="none", edgecolor=S[1], hatch="////", linewidth=0, zorder=4)
        ax.text(mdates.date2num(b["fin"]) + 1.2, i, b["etiqueta"], va="center", fontsize=11)
    for fecha, nombre in hitos:
        x = mdates.date2num(fecha)
        ax.plot([x, x], [-0.6, len(ps) - 0.4], color=TINTA_2, linewidth=0.8, zorder=1)
        ax.text(x, len(ps) - 0.3, nombre, rotation=0, ha="center", va="bottom", fontsize=10,
                bbox=dict(facecolor="white", edgecolor="none", pad=1))
    xh = mdates.date2num(hoy) + 1  # el día de hoy cuenta entero en la barra
    ax.plot([xh, xh], [-0.6, len(ps) - 0.4], color=S[7], linewidth=1.6, zorder=5)
    ax.set_yticks(range(len(ps)), [p["codigo"] for p in ps])
    ax.set_ylim(-0.7, len(ps) + 1.4)
    x0 = min([p["inicio"] for p in ps] + [hoy]) - dt.timedelta(days=2)
    x1 = max([pa.fin_de(p["inicio"]) for p in ps] + [hitos[-1][0], hoy]) + dt.timedelta(days=9)
    ax.set_xlim(mdates.date2num(x0), mdates.date2num(x1))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    leyenda = [Patch(color=S[0], label="Días transcurridos"),
               Patch(color=GRIS_CLARO, label="Días por recolectar"),
               Patch(facecolor="white", edgecolor=S[1], hatch="////", label="Simulacros (24/11–02/12)"),
               matplotlib.lines.Line2D([], [], color=S[7], linewidth=1.6, label=f"Hoy ({fecha_corta(hoy)})")]
    ax.legend(handles=leyenda, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=10)
    return _guardar(fig, carpeta, "gantt")


# --------------------------------------------------------------- volumen
def eventos_por_dia(dias: list[dt.date], series: dict[str, list[int]], carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, 4.2))
    x = mdates.date2num(dias)
    base = np.zeros(len(dias))
    for i, (nombre, vals) in enumerate(series.items()):
        v = np.array(vals, dtype=float)
        ax.bar(x, v, bottom=base, width=0.82, color=S[i], label=nombre,
               edgecolor="white", linewidth=0.6, zorder=3)
        base += v
    pico = int(np.argmax(base))
    ax.text(x[pico], base[pico] * 1.02, f"{int(base[pico]):,}".replace(",", " "),
            ha="center", va="bottom", fontsize=11)
    # Una fecha cada 3 días entra hasta ~3 semanas; con más días las etiquetas
    # se pisaban (08/12: 44 días). Entonces una por semana, el lunes.
    if len(dias) > 21:
        ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
        ax.xaxis.set_minor_locator(mdates.DayLocator())
    else:
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.set_ylabel("Eventos por día")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}".replace(",", " ")))
    _grid_y(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    return _guardar(fig, carpeta, "eventos_dia")


# --------------------------------------------------------------- calidad
def mapa_cobertura(codigos: list[str], dias: list[dt.date], matriz: np.ndarray,
                   inicios: dict[str, dt.date], carpeta: Path) -> Path:
    alto = max(3.4, 0.36 * len(codigos) + 1.8)
    fig, ax = plt.subplots(figsize=(ANCHO, alto))
    m = np.ma.masked_invalid(matriz)
    cmap = MAPA_AZUL.copy()
    cmap.set_bad("white")
    im = ax.imshow(m, aspect="auto", cmap=cmap, vmin=0, vmax=1, interpolation="nearest")
    # Separación de 2 px entre celdas.
    ax.set_xticks(np.arange(-0.5, len(dias), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(codigos), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.4)
    ax.tick_params(which="minor", length=0)
    for i, c in enumerate(codigos):
        if c in inicios and inicios[c] in dias:
            j = dias.index(inicios[c])
            ax.plot(j - 0.5, i, marker=">", color=S[1], markersize=7, clip_on=False, zorder=5)
    paso = 3
    ax.set_xticks(range(0, len(dias), paso), [fecha_corta(d) for d in dias[::paso]])
    ax.set_yticks(range(len(codigos)), codigos)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02, ticks=[0, 0.25, 0.5, 0.7, 1])
    cb.ax.set_yticklabels(["0 %", "25 %", "50 %", "70 %\n(meta)", "100 %"])
    cb.outline.set_visible(False)
    cb.set_label("Ventanas de 15 min con datos")
    ax.plot([], [], marker=">", color=S[1], linestyle="none", label="Día 1 de su recolección")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=1)
    return _guardar(fig, carpeta, "mapa_cobertura")


def barras_cobertura(codigos: list[str], cobertura: list[float], dias: list[int],
                     carpeta: Path) -> Path:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(ANCHO, max(3.2, 0.36 * len(codigos) + 1.3)),
                                 sharey=True, gridspec_kw={"wspace": 0.12})
    y = np.arange(len(codigos))[::-1]
    caja = dict(facecolor="white", edgecolor="none", pad=0.8)
    a1.barh(y, [c * 100 for c in cobertura], color=S[0], height=0.6, zorder=3)
    a1.axvline(70, color=S[7], linewidth=1.6, zorder=4)
    a1.text(72, len(codigos) - 0.4, "meta 70 %", fontsize=10.5, va="bottom", ha="left")
    for yi, c in zip(y, cobertura):
        a1.text(c * 100 + 1.5, yi, f"{c*100:.0f} %", va="center", fontsize=10.5, bbox=caja, zorder=5)
    a1.set_xlim(0, 112)
    a1.set_xlabel("Cobertura para la validez (%)")
    a1.set_yticks(y, codigos)
    _grid_x(a1)
    a2.barh(y, dias, color=S[2], height=0.6, zorder=3)
    a2.axvline(20, color=S[7], linewidth=1.6, zorder=4)
    a2.text(19, len(codigos) - 0.4, "meta 20 días", fontsize=10.5, va="bottom", ha="right")
    for yi, d in zip(y, dias):
        a2.text(d + 0.5, yi, f"{d}", va="center", fontsize=10.5)
    a2.set_xlim(0, 31)
    a2.set_xlabel("Días con datos")
    a2.tick_params(axis="y", length=0)
    _grid_x(a2)
    a1.set_ylim(-0.6, len(codigos) + 0.3)
    return _guardar(fig, carpeta, "barras_cobertura")


# --------------------------------------------------------------- uso
def mapa_horario(matriz: np.ndarray, carpeta: Path, etiqueta: str) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, 4.4))
    cmap = MAPA_AZUL
    im = ax.imshow(matriz, aspect="auto", cmap=cmap, interpolation="nearest", vmin=0)
    ax.set_xticks(np.arange(-0.5, 24, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, 7, 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.4)
    ax.tick_params(which="both", length=0)
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}:00" for h in range(0, 24, 2)], rotation=0, fontsize=10)
    ax.set_yticks(range(7), ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"])
    ax.set_xlabel("Hora del día (Lima)")
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.outline.set_visible(False)
    cb.set_label(etiqueta)
    return _guardar(fig, carpeta, "mapa_horario")


def categorias(nombres: list[str], no_criticas: list[int], criticas: list[int],
               carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, max(3.4, 0.34 * len(nombres) + 1.0)))
    y = np.arange(len(nombres))[::-1]
    ax.barh(y, no_criticas, color=S[0], height=0.62, label="App no crítica", zorder=3,
            edgecolor="white", linewidth=0.8)
    ax.barh(y, criticas, left=no_criticas, color=S[1], height=0.62, label="App crítica (la elige el participante)",
            zorder=3, edgecolor="white", linewidth=0.8)
    total = sum(no_criticas) + sum(criticas)
    for yi, a, b in zip(y, no_criticas, criticas):
        ax.text(a + b + total * 0.004, yi, f"{(a+b)/total*100:.1f} %", va="center", fontsize=10.5)
    ax.set_yticks(y, nombres)
    ax.set_xlabel("Aperturas de apps")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}".replace(",", " ")))
    ax.set_xlim(0, max(a + b for a, b in zip(no_criticas, criticas)) * 1.13)
    _grid_x(ax)
    ax.legend(loc="lower right")
    return _guardar(fig, carpeta, "categorias")


def sesiones(duraciones_min: np.ndarray, apps: np.ndarray, carpeta: Path) -> Path:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(ANCHO, 3.5), gridspec_kw={"wspace": 0.3})
    bordes = [0, 0.5, 1, 2, 5, 10, 20, 30, 60, 1e9]
    etiquetas = ["<½", "½–1", "1–2", "2–5", "5–10", "10–20", "20–30", "30–60", ">60"]
    cuenta, _ = np.histogram(duraciones_min, bins=bordes)
    pct = cuenta / max(1, cuenta.sum()) * 100
    a1.bar(range(len(etiquetas)), pct, color=S[0], width=0.75, zorder=3)
    a1.set_xticks(range(len(etiquetas)), etiquetas, rotation=45, fontsize=10)
    a1.set_xlabel("Duración de la sesión (min)")
    a1.set_ylabel("Sesiones (%)")
    _grid_y(a1)
    med = float(np.median(duraciones_min)) if len(duraciones_min) else 0
    a1.set_title(f"Mediana: {med:.1f} min", fontsize=11)
    tope = 8
    a = np.clip(apps, 0, tope)
    valores = [int((a == k).sum()) for k in range(tope + 1)]
    pct2 = np.array(valores) / max(1, sum(valores)) * 100
    a2.bar(range(tope + 1), pct2, color=S[2], width=0.75, zorder=3)
    a2.set_xticks(range(tope + 1), [str(k) for k in range(tope)] + [f"{tope}+"])
    a2.set_xlabel("Apps abiertas en la sesión")
    a2.set_ylabel("Sesiones (%)")
    _grid_y(a2)
    m = int(np.median(apps)) if len(apps) else 0
    a2.set_title(f"Mediana: {m} app{'s' if m != 1 else ''}" if len(apps) else "Sin sesiones todavía", fontsize=11)
    return _guardar(fig, carpeta, "sesiones")


def contexto(codigos: list[str], pct_todas: list[float], pct_criticas: list[float | None],
             actividades: list[tuple[str, int]], carpeta: Path) -> Path:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(ANCHO, max(3.8, 0.48 * len(codigos) + 1.5)),
                                 gridspec_kw={"wspace": 0.42, "width_ratios": [1.25, 1]})
    y = np.arange(len(codigos))[::-1]
    h = 0.36
    a1.barh(y + h / 2, pct_todas, color=S[0], height=h, zorder=3, label="Todas las aperturas")
    crit = [v if v is not None else 0 for v in pct_criticas]
    a1.barh(y - h / 2, crit, color=S[1], height=h, zorder=3, label="Aperturas críticas")
    for yi, v in zip(y, pct_todas):
        a1.text(v + 1.5, yi + h / 2, f"{v:.0f} %", va="center", fontsize=9.5)
    for yi, v in zip(y, pct_criticas):
        a1.text((v or 0) + 1.5, yi - h / 2, "sin críticas" if v is None else f"{v:.0f} %",
                va="center", fontsize=9.5)
    a1.set_yticks(y, codigos)
    a1.set_xlim(0, 118)
    a1.set_xlabel("Con GPS en los 15 min previos (%)")
    a1.set_title("Ubicación disponible al abrir una app", fontsize=11.5)
    a1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=1, fontsize=10)
    _grid_x(a1)
    nombres = [a[0] for a in actividades]
    v = np.array([a[1] for a in actividades], dtype=float)
    pct = v / max(1, v.sum()) * 100
    yy = np.arange(len(nombres))[::-1]
    a2.barh(yy, pct, color=S[2], height=0.45, zorder=3)
    for yi, p in zip(yy, pct):
        a2.text(p + 1.5, yi, f"{p:.0f} %", va="center", fontsize=10.5)
    a2.set_yticks(yy, nombres)
    a2.set_ylim(-1.2, len(nombres) + 0.2)
    a2.set_xlim(0, max(pct) * 1.3 if len(pct) else 1)
    a2.set_xlabel("Cambios de actividad (%)")
    a2.set_title("Movimiento detectado", fontsize=11.5)
    _grid_x(a2)
    return _guardar(fig, carpeta, "contexto")


def muestreo(codigos: list[str], gps: dict[str, list[int]], celular: dict[str, list[int]],
             esperado: int, carpeta: Path) -> Path:
    fig, ejes = plt.subplots(1, 2, figsize=(ANCHO, max(3.4, 0.36 * len(codigos) + 1.5)),
                             sharey=True, gridspec_kw={"wspace": 0.1})
    y = np.arange(len(codigos))[::-1]
    rng = np.random.default_rng(7)
    for ax, datos, color, titulo in ((ejes[0], gps, S[0], "Puntos GPS por día"),
                                     (ejes[1], celular, S[2], "Muestras del celular por día")):
        for yi, c in zip(y, codigos):
            v = np.array(datos.get(c, []), dtype=float)
            if len(v) == 0:
                continue
            ax.scatter(v, yi + rng.uniform(-0.16, 0.16, len(v)), s=26, color=color, alpha=0.75,
                       edgecolor="white", linewidth=0.6, zorder=3)
            med = float(np.median(v))
            ax.plot([med, med], [yi - 0.32, yi + 0.32], color=TINTA, linewidth=1.8, zorder=4)
        ax.axvline(esperado, color=S[7], linewidth=1.6, zorder=2)
        ax.text(esperado - 2, len(codigos) - 0.35, f"esperado: {esperado}", ha="right", fontsize=10)
        tope = max([esperado] + [max(v) for v in datos.values() if v])
        ax.set_xlim(0, tope * 1.08)
        ax.set_title(titulo, fontsize=11.5)
        ax.set_xlabel("Por día completo")
        _grid_x(ax)
    ejes[0].set_yticks(y, codigos)
    ejes[0].set_ylim(-0.7, len(codigos) - 0.1)
    ejes[1].tick_params(axis="y", length=0)
    ejes[0].plot([], [], color=TINTA, linewidth=1.8, label="Mediana del participante")
    ejes[0].scatter([], [], color=GRIS, s=26, label="Un día")
    ejes[0].legend(loc="upper center", bbox_to_anchor=(1.05, -0.16), ncol=2, fontsize=10)
    return _guardar(fig, carpeta, "muestreo")


def perfil(paneles: list[tuple[str, list[tuple[str, int]]]], carpeta: Path) -> Path:
    n = len(paneles)
    fig, ejes = plt.subplots(2, 2, figsize=(ANCHO, 5.4), gridspec_kw={"wspace": 0.55, "hspace": 0.55})
    for ax, (titulo, valores), color in zip(ejes.flat, paneles, [S[0], S[2], S[6], S[1]]):
        nombres = [v[0] for v in valores][::-1]
        cuentas = [v[1] for v in valores][::-1]
        ax.barh(range(len(nombres)), cuentas, color=color, height=0.6, zorder=3)
        for i, c in enumerate(cuentas):
            ax.text(c + 0.1, i, str(c), va="center", fontsize=10.5)
        ax.set_yticks(range(len(nombres)), nombres, fontsize=10.5)
        ax.set_title(titulo, fontsize=11.5)
        ax.set_xlim(0, max(cuentas) + 1.2)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        _grid_x(ax)
    for ax in list(ejes.flat)[n:]:
        ax.set_visible(False)
    return _guardar(fig, carpeta, "perfil")


def dispositivos(marcas: list[tuple[str, int]], versiones: list[tuple[str, int]], carpeta: Path) -> Path:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(ANCHO, 3.0), gridspec_kw={"wspace": 0.4})
    for ax, datos, color, titulo in ((a1, marcas, S[0], "Marca del celular"),
                                     (a2, versiones, S[6], "Versión de Android")):
        nombres = [d[0] for d in datos][::-1]
        v = [d[1] for d in datos][::-1]
        ax.barh(range(len(v)), v, color=color, height=0.5, zorder=3)
        ax.set_ylim(-0.8, len(v) - 0.2)
        for i, c in enumerate(v):
            ax.text(c + 0.08, i, str(c), va="center", fontsize=10.5)
        ax.set_yticks(range(len(v)), nombres)
        ax.set_xlim(0, max(v) + 1)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax.set_title(titulo, fontsize=11.5)
        ax.set_xlabel("Participantes")
        _grid_x(ax)
    return _guardar(fig, carpeta, "dispositivos")


# --------------------------------------------------------------- avance
def avance_semanas(semanas: list[str], pct: list[float | None], actual: str, carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, 3.6))
    x = np.arange(len(semanas))
    for xi, s, p in zip(x, semanas, pct):
        if p is None:
            ax.bar(xi, 100, color="white", edgecolor=GRIS_CLARO, width=0.7, zorder=2)
            ax.text(xi, 2, "—", ha="center", va="bottom", fontsize=10)
            continue
        ax.bar(xi, 100, color=GRIS_CLARO, width=0.7, zorder=2)
        ax.bar(xi, p, color=S[0] if s != actual else S[1], width=0.7, zorder=3)
        if p > 0:
            ax.text(xi, p + 2, f"{p:.0f} %", ha="center", va="bottom", fontsize=10.5)
    ax.set_xticks(x, semanas)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Tareas del plan cumplidas (%)")
    _grid_y(ax)
    ax.legend(handles=[Patch(color=S[0], label="Semana pasada o adelantada"),
                       Patch(color=S[1], label=f"Semana en curso ({actual})"),
                       Patch(color=GRIS_CLARO, label="Lo que falta")],
              loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=10)
    return _guardar(fig, carpeta, "avance_semanas")


def avance_integrantes(nombres: list[str], hechas: list[float], total: list[int],
                       debian: list[int], carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, 2.7))
    y = np.arange(len(nombres))[::-1]
    for yi, h, t, d in zip(y, hechas, total, debian):
        ax.barh(yi, t, color=GRIS_CLARO, height=0.55, zorder=2)
        ax.barh(yi, h, color=S[0], height=0.55, zorder=3)
        ax.plot([d, d], [yi - 0.36, yi + 0.36], color=S[7], linewidth=2.2, zorder=4)
        ax.text(t + 0.3, yi, f"{h:g} de {t} ({h/t*100:.0f} %)".replace(".", ","), va="center", fontsize=11)
    ax.set_yticks(y, nombres)
    ax.set_xlim(0, max(total) + 7)
    ax.set_xlabel("Tareas del plan")
    _grid_x(ax)
    ax.legend(handles=[Patch(color=S[0], label="Hechas"), Patch(color=GRIS_CLARO, label="Del plan completo"),
                       matplotlib.lines.Line2D([], [], color=S[7], linewidth=2.2, label="Las que debían estar a la fecha")],
              loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=3, fontsize=10)
    return _guardar(fig, carpeta, "avance_integrantes")


def division_temporal(carpeta: Path) -> Path:
    fig, ax = plt.subplots(figsize=(ANCHO, 2.3))
    tramos = [(3, 14, "Entrenamiento\nhasta el 16/11", S[0]),
              (17, 7, "Validación\ny umbrales\n7 días", S[2]),
              (24, 9, "Prueba\nhasta el fin autorizado", S[1])]
    for ini, largo, nombre, color in tramos:
        ax.barh(0, largo, left=ini - 0.5, color=color, height=0.62, edgecolor="white", linewidth=2, zorder=3)
        ax.text(ini - 0.5 + largo / 2, 0, nombre, ha="center", va="center", color="white",
                fontsize=11, fontweight="bold", linespacing=1.05)
    ax.barh(-0.62, 9, left=23.5, height=0.22, facecolor="none", edgecolor=S[7],
            hatch="////", linewidth=0, zorder=3)
    ax.text(23.2, -0.62, "Simulacros A y B (24/11 al 02/12) →", ha="right", va="center", fontsize=10.5)
    ax.set_xlim(2.5, 32.5)
    ax.set_ylim(-0.9, 0.45)
    ax.set_xticks([3, 16, 23, 32], ["03/11", "16/11", "23/11", "02/12"])
    ax.set_xlabel("Fecha de Lima")
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    return _guardar(fig, carpeta, "division")


# --------------------------------------------------------------- por participante
def _texto_celda(ax, m: np.ndarray, vmax: float, minimo: float = 0.005, tam: float = 8.5):
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m[i, j]
            if np.isnan(v) or v < minimo:
                continue
            ax.text(j, i, f"{v * 100:.0f}", ha="center", va="center", fontsize=tam,
                    color="white" if v > vmax * 0.55 else TINTA)


def _mapa(ax, m: np.ndarray, vmax: float):
    cmap = MAPA_AZUL.copy()
    cmap.set_bad("white")
    im = ax.imshow(np.ma.masked_invalid(m), aspect="auto", cmap=cmap, vmin=0, vmax=vmax,
                   interpolation="nearest")
    ax.set_xticks(np.arange(-0.5, m.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-0.5, m.shape[0], 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.4)
    ax.tick_params(which="both", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    return im


def _barra_pct(fig, im, ax, etiqueta: str, extender: bool = False):
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02, extend="max" if extender else "neither")
    cb.outline.set_visible(False)
    cb.ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:.0f} %"))
    cb.set_label(etiqueta)


def apps_participantes(codigos: list[str], apps: list[str], m: np.ndarray, carpeta: Path) -> Path:
    """Participante × app: qué parte de sus aperturas va a cada app (la última columna, fuera del catálogo)."""
    fig, ax = plt.subplots(figsize=(ANCHO, max(3.4, 0.34 * len(codigos) + 2.3)))
    solo_apps = m.copy()
    solo_apps[:, -1] = np.nan
    vmax = float(np.nanmax(solo_apps)) if np.isfinite(solo_apps).any() else 1.0
    im = _mapa(ax, solo_apps, vmax)
    # «Fuera del catálogo» va en gris: no es una app, es lo que no se puede nombrar.
    for i in range(m.shape[0]):
        v = m[i, -1]
        if np.isfinite(v):
            ax.add_patch(plt.Rectangle((m.shape[1] - 1.5, i - 0.5), 1, 1, color=GRIS_CLARO, zorder=1))
            ax.text(m.shape[1] - 1, i, f"{v * 100:.0f}", ha="center", va="center", fontsize=8.5, zorder=2)
    _texto_celda(ax, solo_apps, vmax)
    ax.set_xticks(range(len(apps) + 1), apps + ["Fuera del catálogo"], rotation=55, ha="right",
                  rotation_mode="anchor", fontsize=10)
    ax.set_yticks(range(len(codigos)), codigos)
    _barra_pct(fig, im, ax, "Parte de sus aperturas")
    return _guardar(fig, carpeta, "apps_participantes")


def uso_apps(apps: list[str], aperturas: list[float], minutos: list[float], carpeta: Path) -> Path:
    """Uso por app: aperturas y minutos por participante y día, en dos paneles con el mismo orden."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(ANCHO, max(3.4, 0.36 * len(apps) + 1.2)),
                                 sharey=True, gridspec_kw={"wspace": 0.08})
    y = np.arange(len(apps))[::-1]
    for ax, v, color, titulo, dec in ((a1, aperturas, S[0], "Aperturas por día", 1),
                                      (a2, minutos, S[2], "Minutos de uso por día", 0)):
        ax.barh(y, v, color=color, height=0.62, zorder=3)
        tope = max(v) if v else 1
        for yi, x in zip(y, v):
            ax.text(x + tope * 0.02, yi, f"{x:.{dec}f}".replace(".", ","), va="center", fontsize=10)
        ax.set_xlim(0, tope * 1.22)
        ax.set_title(titulo, fontsize=11.5)
        ax.set_xlabel("Promedio por participante")
        _grid_x(ax)
    a1.set_yticks(y, apps)
    a2.tick_params(axis="y", length=0)
    return _guardar(fig, carpeta, "uso_apps")


def apps_hora(apps: list[str], m: np.ndarray, carpeta: Path | None = None, ax=None) -> Path | None:
    """App × hora: en qué horas se abre cada app (cada fila suma 100 %)."""
    propio = ax is None
    if propio:
        fig, ax = plt.subplots(figsize=(ANCHO, max(3.0, 0.34 * len(apps) + 1.4)))
    vmax = float(np.nanmax(m)) if np.isfinite(m).any() else 1.0
    im = _mapa(ax, m, vmax)
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)], fontsize=10)
    ax.set_yticks(range(len(apps)), apps, fontsize=10)
    ax.set_xlabel("Hora del día (Lima)")
    if propio:
        _barra_pct(fig, im, ax, "Parte de las aperturas\nde esa app")
        return _guardar(fig, carpeta, "apps_hora")
    return None


def horas_participantes(codigos: list[str], m: np.ndarray, picos: list[int | None], carpeta: Path) -> Path:
    """Participante × hora: a qué hora usa el celular cada uno (cada fila suma 100 %)."""
    fig, ax = plt.subplots(figsize=(ANCHO, max(3.2, 0.34 * len(codigos) + 1.6)))
    # Percentil 98: quien tiene un solo día concentra sus aperturas en pocas horas y apagaría al resto.
    vmax = float(np.nanpercentile(m, 98)) if np.isfinite(m).any() else 1.0
    im = _mapa(ax, m, vmax)
    for i, h in enumerate(picos):
        if h is not None:
            ax.add_patch(plt.Rectangle((h - 0.5, i - 0.5), 1, 1, fill=False, edgecolor=S[1],
                                       linewidth=1.8, zorder=4))
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}:00" for h in range(0, 24, 2)], fontsize=10)
    ax.set_yticks(range(len(codigos)), codigos)
    ax.set_xlabel("Hora del día (Lima)")
    _barra_pct(fig, im, ax, "Parte de sus aperturas", extender=True)
    ax.legend(handles=[Patch(facecolor="none", edgecolor=S[1], linewidth=1.8, label="Hora pico del participante")],
              loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=1)
    return _guardar(fig, carpeta, "horas_participantes")


def categorias_participantes(codigos: list[str], nombres: list[str], m: np.ndarray, carpeta: Path) -> Path:
    """Barras 100 % por participante: reparto de sus aperturas por categoría (colores en orden fijo)."""
    fig, ax = plt.subplots(figsize=(ANCHO, max(3.4, 0.36 * len(codigos) + 1.9)))
    y = np.arange(len(codigos))[::-1]
    izq = np.zeros(len(codigos))
    colores = S[:len(nombres) - 1] + [GRIS]
    for j, (nom, col) in enumerate(zip(nombres, colores)):
        v = np.nan_to_num(m[:, j]) * 100
        ax.barh(y, v, left=izq, color=col, height=0.62, label=nom, zorder=3, edgecolor="white", linewidth=1)
        for yi, x0, w in zip(y, izq, v):
            if w >= 9:
                ax.text(x0 + w / 2, yi, f"{w:.0f}", ha="center", va="center", fontsize=9,
                        color=TINTA if col == S[3] else "white")
        izq += v
    ax.set_yticks(y, codigos)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Parte de sus aperturas (%)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4, fontsize=10)
    return _guardar(fig, carpeta, "categorias_participantes")


# --------------------------------------------------------------- movilidad
# Un color por estado, en el orden de pa.ESTADOS; en las aperturas, el gris es «sin ubicación».
COLOR_ESTADO = [S[0], S[2], S[6], S[3], S[1]]
COLOR_APERTURA = [S[0], S[2], S[1], GRIS]


# Margen inferior fijo, en pulgadas, para las marcas y el rótulo del eje x: la
# leyenda va debajo de la figura y no los tapa, tenga la figura una fila o varias
# (con una fila, el margen proporcional de matplotlib no alcanzaba, 12/11).
MARGEN_INFERIOR = 0.7


def estados_hora(codigos: list[str], matrices: list[np.ndarray], carpeta: Path) -> Path:
    """Un panel por participante: en cada hora, la parte de sus puntos de GPS en cada estado."""
    return _guardar(estados_hora_fig(codigos, matrices), carpeta, "estados_hora")


def estados_hora_fig(codigos: list[str], matrices: list[np.ndarray]):
    n = len(codigos)
    if n == 0:
        fig, ax = plt.subplots(figsize=(ANCHO, 1.6))
        ax.set_axis_off()
        ax.text(0.5, 0.5, "Todavía nadie tiene un día con GPS suficiente", ha="center", va="center")
        return fig
    cols = min(3, n)
    filas = -(-n // cols)
    alto = 1.5 * filas + 0.9
    fig, ejes = plt.subplots(filas, cols, figsize=(ANCHO, alto), sharex=True, sharey=True,
                             squeeze=False, gridspec_kw={"hspace": 0.55, "wspace": 0.12})
    fig.subplots_adjust(bottom=MARGEN_INFERIOR / alto, top=1 - 0.35 / alto)
    hs = np.arange(24)
    for k, ax in enumerate(ejes.flat):
        if k >= n:
            ax.set_axis_off()
            continue
        m = np.nan_to_num(matrices[k]) * 100
        abajo = np.zeros(24)
        for j, color in enumerate(COLOR_ESTADO):
            ax.bar(hs, m[:, j], bottom=abajo, color=color, width=0.9, zorder=3, linewidth=0)
            abajo += m[:, j]
        if not abajo.any():
            ax.text(11.5, 50, "sin días con\nGPS suficiente", ha="center", va="center", fontsize=9, color=TINTA_2)
        ax.set_title(codigos[k], fontsize=10.5, loc="left")
        ax.set_xlim(-0.6, 23.6)
        ax.set_ylim(0, 100)
        ax.set_xticks([0, 6, 12, 18], ["00", "06", "12", "18"], fontsize=9)
        ax.set_yticks([0, 50, 100], ["0", "50", "100"], fontsize=9)
    for ax in ejes[:, 0]:
        ax.set_ylabel("%", fontsize=10)
    # La hora va en el último panel de cada columna, aunque la última fila no esté completa.
    for k in range(max(0, n - cols), n):
        ax = ejes.flat[k]
        ax.tick_params(labelbottom=True)
        ax.set_xlabel("Hora (Lima)", fontsize=10)
    fig.legend(handles=[Patch(facecolor=col, label=pa.NOMBRE_ESTADO[e]) for e, col in zip(pa.ESTADOS, COLOR_ESTADO)],
               loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, fontsize=10)
    return fig


def aperturas_lugar(codigos: list[str], todas: np.ndarray, criticas: np.ndarray, carpeta: Path) -> Path:
    """Barras 100 % por participante: dónde abre las apps (todas y solo las críticas)."""
    return _guardar(aperturas_lugar_fig(codigos, todas, criticas), carpeta, "aperturas_lugar")


def aperturas_lugar_fig(codigos: list[str], todas: np.ndarray, criticas: np.ndarray):
    alto = max(3.2, 0.36 * len(codigos) + 1.9)
    fig, ejes = plt.subplots(1, 2, figsize=(ANCHO, alto), sharey=True, gridspec_kw={"wspace": 0.08})
    fig.subplots_adjust(bottom=MARGEN_INFERIOR / alto)
    y = np.arange(len(codigos))[::-1]
    for ax, m, titulo in ((ejes[0], todas, "Todas las aperturas"), (ejes[1], criticas, "Aperturas críticas")):
        izq = np.zeros(len(codigos))
        for j, color in enumerate(COLOR_APERTURA):
            v = np.nan_to_num(m[:, j]) * 100 if len(codigos) else np.zeros(0)
            ax.barh(y, v, left=izq, color=color, height=0.62, zorder=3, edgecolor="white", linewidth=1)
            for yi, x0, w in zip(y, izq, v):
                if w >= 12:
                    ax.text(x0 + w / 2, yi, f"{w:.0f}", ha="center", va="center", fontsize=9,
                            color=TINTA if color in (S[3], GRIS) else "white")
            izq += v
        for yi, fila in zip(y, m):
            if not np.isfinite(fila).any():
                ax.text(2, yi, "sin aperturas", va="center", fontsize=9, color=TINTA_2)
        ax.set_xlim(0, 100)
        ax.set_title(titulo, fontsize=11.5)
        ax.set_xlabel("Parte de las aperturas (%)")
    ejes[0].set_yticks(y, codigos)
    ejes[1].tick_params(axis="y", length=0)
    fig.legend(handles=[Patch(facecolor=col, label=nom) for nom, col in zip(pa.LUGAR_APERTURA, COLOR_APERTURA)],
               loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=10)
    return fig


def ficha(codigo: str, dias: list[dt.date], aperturas: list[int], criticas: list[int], dia1: dt.date,
          hora: np.ndarray, hora_crit: np.ndarray, apps: list[tuple[str, float, float]],
          apps_h: tuple[list[str], np.ndarray], carpeta: Path) -> Path:
    """Ficha de un participante: aperturas por día, uso por hora, uso por app y app × hora."""
    fig = plt.figure(figsize=(ANCHO, 8.4))
    gs = fig.add_gridspec(3, 2, height_ratios=[1, 1.15, 1.05], hspace=0.62, wspace=0.42)
    # a) aperturas por día: hasta el último día autorizado, incluidos los que faltan.
    a = fig.add_subplot(gs[0, :])
    total = (pa.fin_de(dia1) - dia1).days + 1
    dias = [dia1 + dt.timedelta(days=i) for i in range(total)]
    aperturas = (list(aperturas) + [0] * total)[:total]
    criticas = (list(criticas) + [0] * total)[:total]
    x = np.arange(total)
    no_crit = np.array(aperturas) - np.array(criticas)
    primero = max(0, (pa.SIMULACROS - dia1).days)
    if primero < total:
        a.axvspan(primero - 0.5, total - 0.5, color=GRIS_CLARO, alpha=0.6, zorder=1, linewidth=0)
        a.text((primero + total - 1) / 2, 0.96, "simulacros", ha="center", va="top", fontsize=9,
               color=TINTA_2, transform=a.get_xaxis_transform())
    a.bar(x, no_crit, color=S[0], width=0.75, zorder=3, label="App no crítica")
    a.bar(x, criticas, bottom=no_crit, color=S[1], width=0.75, zorder=3, label="App crítica")
    a.set_xticks(x[::3], [f"{fecha_corta(d)}\nd{i + 1}" for i, d in zip(x[::3], dias[::3])], fontsize=9)
    a.set_xlim(-0.6, total - 0.4)
    a.set_ylabel("Aperturas")
    a.set_title("a) Aperturas por día (naranja: apps críticas; hoy va incompleto)", fontsize=11, loc="left")
    _grid_y(a)
    # b) uso por hora
    b = fig.add_subplot(gs[1, 0])
    hs = np.arange(24)
    b.bar(hs, hora - hora_crit, color=S[0], width=0.8, zorder=3)
    b.bar(hs, hora_crit, bottom=hora - hora_crit, color=S[1], width=0.8, zorder=3)
    b.set_xticks(range(0, 24, 4), [f"{h:02d}" for h in range(0, 24, 4)], fontsize=10)
    b.set_xlabel("Hora del día (Lima)")
    b.set_ylabel("Aperturas por día")
    b.set_title("b) Uso por hora", fontsize=11, loc="left")
    _grid_y(b)
    # c) uso por app
    c = fig.add_subplot(gs[1, 1])
    nombres = [n for n, _, _ in apps][::-1]
    v = [k for _, k, _ in apps][::-1]
    mins = [m for _, _, m in apps][::-1]
    yy = np.arange(len(nombres))
    c.barh(yy, v, color=[GRIS if n == "Fuera del catálogo" else S[2] for n in nombres], height=0.62, zorder=3)
    tope = max(v) if v else 1
    for yi, k, m in zip(yy, v, mins):
        c.text(k + tope * 0.03, yi, f"{m:.0f} min", va="center", fontsize=9)
    c.set_yticks(yy, nombres, fontsize=9.5)
    c.set_xlim(0, tope * 1.5)
    c.set_xlabel("Aperturas por día")
    c.set_title("c) Uso por app (y minutos por día)", fontsize=11, loc="left")
    _grid_x(c)
    # d) app × hora
    dd = fig.add_subplot(gs[2, :])
    nom_h, m_h = apps_h
    if len(nom_h):
        apps_hora(nom_h, m_h, ax=dd)
    else:
        dd.set_axis_off()
        dd.text(0.5, 0.5, "Sin aperturas de apps del catálogo todavía", ha="center", va="center")
    dd.set_title("d) A qué hora abre cada app (cada fila suma 100 %)", fontsize=11, loc="left")
    return _guardar(fig, carpeta, f"ficha_{codigo}")


# --------------------------------------------------------------- modelo
def _coma(v: float, dec: int = 3) -> str:
    return f"{v:.{dec}f}".replace(".", ",")


def calor_modelos(algoritmos: list[str], grupos: list[str], m: np.ndarray, carpeta: Path) -> Path:
    """AUC-ROC por algoritmo y grupo de variables, con el valor escrito en cada celda.

    La escala va de 0,5 (azar) a 1; una celda sin dato queda en blanco.
    """
    fig, ax = plt.subplots(figsize=(ANCHO, 0.42 * max(1, len(algoritmos)) + 1.1))
    datos = np.ma.masked_invalid(m) if m.size else np.ma.masked_invalid(np.full((1, len(grupos)), np.nan))
    ax.imshow(datos, cmap=MAPA_AZUL, vmin=0.5, vmax=1.0, aspect="auto")
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m[i, j]
            if np.isfinite(v):
                ax.text(j, i, _coma(v), ha="center", va="center", fontsize=11,
                        color="white" if v >= 0.85 else TINTA)
    ax.set_xticks(range(len(grupos)), grupos)
    ax.set_yticks(range(len(algoritmos)), [pa.ALGORITMOS.get(a, a) for a in algoritmos])
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    # Los rótulos de arriba no pueden salir de la figura: ahí empieza la línea de cómo leerla
    # (_rotular). Con 1 o 2 algoritmos la figura es baja y los rótulos de dos líneas
    # («T\ntiempo y app») se montaban sobre ella (probador, 02/12): se bajan los ejes lo que sobresalgan.
    fig.canvas.draw()
    alto_fig = fig.bbox.height
    arriba = max((t.get_window_extent().y1 for t in ax.get_xticklabels() if t.get_text()), default=0) / alto_fig
    if arriba > 0.99:
        fig.subplots_adjust(top=fig.subplotpars.top - (arriba - 0.99))
    return _guardar(fig, carpeta, "modelos_calor")


def calor_correlacion(etiquetas: list[str], m: list[list[float | None]], carpeta: Path) -> Path:
    """La correlación entre cada par de variables, solo bajo la diagonal (arriba se repite).

    Las filas llevan el nombre con su número y las columnas solo el número, para que
    17 nombres largos quepan en el ancho de la página. Un par sin valor (constante en
    todos los dueños) lleva una raya.
    """
    n = len(etiquetas)
    datos = np.array([[np.nan if v is None else v for v in fila] for fila in m], dtype=float).reshape(n, n)
    sub = datos[1:, :-1]  # la primera fila y la última columna quedan vacías bajo la diagonal
    arriba = np.triu(np.ones_like(sub, dtype=bool), 1)
    fig, ax = plt.subplots(figsize=(ANCHO, 0.33 * max(1, n - 1) + 1.0))
    ax.imshow(np.ma.masked_array(sub, arriba | ~np.isfinite(sub)), cmap=MAPA_DIVERGENTE, vmin=-1, vmax=1,
              aspect="auto")
    for i in range(sub.shape[0]):
        for j in range(i + 1):
            v = sub[i, j]
            if not np.isfinite(v):
                ax.text(j, i, "–", ha="center", va="center", fontsize=8, color=GRIS)
            elif abs(v) >= 0.3:
                ax.text(j, i, _coma(v, 2).replace("-", "−"), ha="center", va="center", fontsize=7,
                        color="white" if abs(v) >= 0.7 else TINTA)
    ax.set_yticks(range(n - 1), [f"{k}. {e}" for k, e in enumerate(etiquetas[1:], start=2)], fontsize=8.5)
    ax.set_xticks(range(n - 1), [str(k) for k in range(1, n)], fontsize=8.5)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    # La variable 1 no tiene fila (no hay nada a su izquierda): se nombra en la esquina libre.
    if n > 1:
        ax.text(n - 2, 0, f"1. {etiquetas[0]}", ha="right", va="center", fontsize=8.5, color=TINTA_2)
    return _guardar(fig, carpeta, "modelos_correlacion")


def calor_correlacion_todas(etiquetas: list[str], m: list[list[float | None]],
                            grupos: list[tuple[int, str]], carpeta: Path) -> Path:
    """Las 49 variables del modelo, solo bajo la diagonal, separadas por grupo.

    No caben los valores: el color da el signo y la fuerza, un recuadro marca los pares de
    0,7 o más (los de la tabla) y el gris, los pares sin valor (ningún dueño tuvo las dos
    variables cambiando a la vez). `grupos` dice dónde empieza cada grupo, como pa.GRUPOS_LTM.
    """
    n = len(etiquetas)
    datos = np.array([[np.nan if v is None else v for v in fila] for fila in m], dtype=float).reshape(n, n)
    sub = datos[1:, :-1]  # fila r = variable r + 2; columna j = variable j + 1
    abajo = np.tril(np.ones_like(sub, dtype=bool))
    fig, ax = plt.subplots(figsize=(ANCHO, 7.2))
    ax.imshow(np.ma.masked_array(np.ones_like(sub), ~(abajo & ~np.isfinite(sub))),
              cmap=LinearSegmentedColormap.from_list("sin_valor", [GRIS_CLARO, GRIS_CLARO]), aspect="auto")
    img = ax.imshow(np.ma.masked_array(sub, ~abajo | ~np.isfinite(sub)), cmap=MAPA_DIVERGENTE, vmin=-1, vmax=1,
                    aspect="auto")
    for i, j in zip(*np.nonzero(abajo & np.isfinite(sub) & (np.abs(np.nan_to_num(sub)) >= pa.CORRELACION_FUERTE))):
        ax.add_patch(matplotlib.patches.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, edgecolor=TINTA,
                                                  linewidth=0.8))
    # Un grupo que empieza en la variable k (índice k): línea bajo la fila k−1 y a la izquierda de la columna k.
    for k, nombre in grupos:
        if k > 0:
            ax.plot([-0.5, k - 0.5], [k - 1.5, k - 1.5], color=TINTA_2, linewidth=0.6)
            ax.plot([k - 0.5, k - 0.5], [k - 1.5, n - 1.5], color=TINTA_2, linewidth=0.6)
        # En el blanco sobre la diagonal: la fila k solo llega hasta la columna k.
        ax.text(k + 0.8, k - 0.5, nombre, ha="left", va="top", fontsize=6.5, color=TINTA_2)
    ax.set_yticks(range(n - 1), [f"{k}. {e}" for k, e in enumerate(etiquetas[1:], start=2)], fontsize=5.5)
    ax.set_xticks([j for j in range(n - 1) if j == 0 or (j + 1) % 5 == 0],
                  [str(j + 1) for j in range(n - 1) if j == 0 or (j + 1) % 5 == 0], fontsize=6)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    escala = ax.inset_axes([0.62, 0.88, 0.34, 0.02])
    fig.colorbar(img, cax=escala, orientation="horizontal", ticks=[-1, 0, 1])
    escala.set_xticklabels(["−1", "0", "1"], fontsize=6)
    escala.tick_params(length=0)
    escala.set_title("ρ de Spearman", fontsize=6.5, color=TINTA_2)
    return _guardar(fig, carpeta, "modelos_correlacion_todas")


def h1_barras(grupos: list[str], series: list[tuple[str, list[float | None]]], carpeta: Path) -> Path:
    """H1: AUC-ROC por grupo de variables (T, LT, LTM) para cada serie, en escala de 0 a 1."""
    fig, ax = plt.subplots(figsize=(ANCHO, 3.0))
    x = np.arange(len(grupos))
    ancho = 0.8 / max(1, len(series))
    colores = [S[0], GRIS]
    for k, (nombre, valores) in enumerate(series):
        pos = x - 0.4 + ancho * (k + 0.5)
        alturas = [v if v is not None else 0 for v in valores]
        ax.bar(pos, alturas, width=ancho - 0.04, color=colores[k % len(colores)], label=nombre, zorder=3)
        for p, v in zip(pos, valores):
            if v is not None:
                ax.text(p, v + 0.015, _coma(v), ha="center", va="bottom", fontsize=10.5)
    ax.set_xticks(x, grupos)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("AUC-ROC")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _coma(v, 1)))
    # Debajo del eje: arriba taparía las cifras de las barras altas. Más abajo si los rótulos
    # de los grupos ocupan dos líneas («T\ntiempo y app»): si no, la leyenda los tapa.
    lineas = max((str(g).count("\n") + 1 for g in grupos), default=1)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12 - 0.1 * (lineas - 1)), ncols=max(1, len(series)))
    _grid_y(ax)
    return _guardar(fig, carpeta, "modelos_h1")


def barras_algoritmos(algoritmos: list[str], grupos: list[str],
                      paneles: list[tuple[str, np.ndarray, np.ndarray]], carpeta: Path, nombre: str) -> Path:
    """Una métrica por panel: barras por algoritmo y grupo (T, LT, LTM), con la desviación entre dueños.

    Cada panel es (rótulo del eje, medias, desviaciones), con una fila por algoritmo y una
    columna por grupo. Una celda sin dato no se dibuja; sin desviación (un solo dueño), sin raya.
    Escala fija de 0 a 1 para que dos figuras se puedan comparar a simple vista.
    """
    import textwrap

    n = max(1, len(algoritmos))
    # Con dos paneles, más bajos: a 2,6 pulgadas cada uno la figura no cabía bajo su párrafo (08/12).
    alto_panel = 2.6 if len(paneles) == 1 else 2.0
    fig, ejes = plt.subplots(len(paneles), 1, figsize=(ANCHO, alto_panel * len(paneles) + 0.6), sharex=True,
                             squeeze=False, gridspec_kw={"hspace": 0.18})
    x = np.arange(n)
    ancho = 0.8 / max(1, len(grupos))
    for ax, (eje, medias, desv) in zip(ejes[:, 0], paneles):
        for k, grupo in enumerate(grupos):
            pos = x - 0.4 + ancho * (k + 0.5)
            m = medias[:, k] if medias.size else np.full(n, np.nan)
            s = desv[:, k] if desv.size else np.full(n, np.nan)
            ok = np.isfinite(m)
            ax.bar(pos[ok], m[ok], width=ancho - 0.03, color=S[k % len(S)], zorder=3,
                   label=grupo.replace("\n", ": "))
            con_s = ok & np.isfinite(s)
            if con_s.any():
                # Una tasa no baja de 0 ni pasa de 1: la raya se corta ahí, no fuera del eje.
                yerr = [np.minimum(s[con_s], m[con_s]), np.minimum(s[con_s], 1 - m[con_s])]
                ax.errorbar(pos[con_s], m[con_s], yerr=yerr, fmt="none", ecolor=TINTA_2, elinewidth=0.9,
                            capsize=2.5, zorder=4)
        ax.set_ylim(0, 1.0)
        ax.tick_params(axis="x", length=0)
        ax.set_ylabel(eje)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _coma(v, 1)))
        _grid_y(ax)
    fig.subplots_adjust(top=0.97)
    abajo = ejes[-1, 0]
    abajo.set_xticks(x, [textwrap.fill(pa.ALGORITMOS.get(a, a), 11) for a in algoritmos] if algoritmos else [""])
    lineas = max((len(textwrap.wrap(pa.ALGORITMOS.get(a, a), 11)) for a in algoritmos), default=1)
    abajo.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16 - 0.1 * (lineas - 1)),
                 ncols=max(1, len(grupos)))
    return _guardar(fig, carpeta, nombre)


def importancia(bloques: list[tuple[str, float, int]], variables: list[dict], carpeta: Path) -> Path:
    """El aporte de cada bloque (izquierda) y de las variables que más aportan (derecha).

    La caída de AUC-ROC al desordenar cada una en validación, media de los dueños.
    """
    color = {"T": S[0], "L": S[1], "M": S[2]}
    # Uno sobre otro: lado a lado, la etiqueta más larga de la derecha invadía el panel izquierdo.
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(ANCHO, 0.32 * (len(bloques) + len(variables)) + 2.4),
                                 gridspec_kw={"height_ratios": [max(1, len(bloques)), max(1, len(variables))],
                                              "hspace": 0.55})
    yb = np.arange(len(bloques))[::-1]
    a1.barh(yb, [m for _, m, _ in bloques], color=[color[b] for b, _, _ in bloques], height=0.6, zorder=3)
    tope1 = max([m for _, m, _ in bloques] + [0.05]) * 1.45
    for y, (_, m, _) in zip(yb, bloques):
        a1.text(max(m, 0) + tope1 * 0.03, y, _coma(m), va="center", fontsize=10.5)
    a1.set_yticks(yb, [pa.BLOQUES[b] for b, _, _ in bloques])
    a1.set_xlabel("Caída del AUC-ROC")
    a1.set_title("Por bloque", fontsize=11.5)
    a1.set_xlim(0, tope1)
    _grid_x(a1)
    yv = np.arange(len(variables))[::-1]
    a2.barh(yv, [v["caida"] for v in variables], color=[color[v["bloque"]] for v in variables], height=0.6,
            zorder=3)
    tope2 = max([v["caida"] for v in variables] + [0.02]) * 1.3
    for y, v in zip(yv, variables):
        a2.text(max(v["caida"], 0) + tope2 * 0.02, y, _coma(v["caida"]), va="center", fontsize=10)
    a2.set_yticks(yv, [v["etiqueta"] for v in variables], fontsize=10)
    a2.set_xlabel("Caída del AUC-ROC")
    a2.set_title("Las variables que más aportan, una por una", fontsize=11.5)
    a2.set_xlim(0, tope2)
    for ax, marcas in ((a1, 4), (a2, 4)):
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(marcas))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _coma(v, 2)))
    _grid_x(a2)
    # Dentro del panel de abajo, donde las barras son cortas: debajo tapaba los títulos de los ejes.
    a2.legend(handles=[Patch(color=color[b], label=pa.BLOQUES[b]) for b in ("T", "L", "M")], loc="lower right")
    return _guardar(fig, carpeta, "modelos_importancia")
