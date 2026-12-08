"""Comprueba el texto de los PDF sintéticos que arma el CI (reporte.yml).

    python revisar_pdf.py <carpeta con sint_<escenario>.pdf>

Cada escenario tiene frases que deben estar y frases que no: así un cambio que
deja el PDF armado pero con un texto falso (por ejemplo, «sin enviar» para
quien ya terminó) también hace fallar el CI.
"""

from __future__ import annotations

import sys
from pathlib import Path

ESPERADO = {
    "normal": (["P01", "P02", "WhatsApp es la primera en", "P02 no tiene ninguno todavía",
                "la distancia recorrida es de 6,0 km (P01)", "el 80 % ocurre en un lugar habitual",
                "Dónde está cada participante según la hora del día", "Dónde abre las apps cada participante",
                "Comparación con una regla de solo ubicación", "la regla deja pasar al 66,0 %",
                "Qué se descartó o se ajustó al preparar las variables", "Tiempo de actualizar los modelos de",
                "90 s por dueño de media", "Modelo relacional de los datos de ContextApp",
                "Las tablas de datos: qué guarda cada una y quién la usa",
                "Correlación entre las variables con nombre propio", "Correlación entre las 49 variables del modelo",
                "Los pares de variables más correlacionados",
                "3 por cómo se calculan y 2 por los datos"],
               ["ya terminó", "Todavía nadie", "Todavía no hay un día completo"]),
    "dia1": (["Todavía nadie tiene un día de uso cerrado", "Todavía nadie tiene un día con GPS suficiente"],
             ["En ninguno", "ya terminó", "la distancia recorrida"]),
    "termino": (["P04 ya terminó su recolección", "P02 y P04 no tienen ninguno todavía", "pocas (4)",
                 "Según la regla original: 1."],
                ["P04 lleva"]),
    "nadie": (["Todavía nadie tiene fijado su día 1", "Todavía nadie tiene un día con GPS suficiente"],
              ["ya terminó", "se reparten así: ."]),
    "tope": (["P01 y P02 ya terminaron su recolección", "terminaron entre el 01/12 y el 02/12", "13 de 13"],
             ["Todos los que siguen recolectando", "Ningún participante llega aún"]),
    "varios": (["va de 6,0 km (P01) a 30,0 km (P02)", "del 0 % (P02) al 67 % (P01)",
                "entre el 0 % (P02) y el 80 % (P01)", "Esa diferencia, como la del uso"],
               ["es de 6,0 km"]),
    "empate": (["es de 6,0 km (P01 y P02)", "el tiempo en casa es del 67 % (P01)",
                "el 80 % ocurre en un lugar habitual del dueño (P01 y P02)"],
               ["Esa diferencia, como la del uso", "a 6,0 km", "al 67 %", "y el 80 %"]),
    # Mutación: intercambiar las cuentas o anunciar que nadie alcanza la validez.
    "difieren": (["Participantes válidos al corte según la regla vigente: 1.",
                  "Según la regla original: 0."], ["Ningún participante llega aún"]),
}


def texto(pdf: Path) -> str:
    from pypdf import (
        PdfReader,  # aquí y no arriba: las pruebas de este archivo no necesitan pypdf
    )

    return " ".join(" ".join((p.extract_text() or "").split()) for p in PdfReader(pdf).pages)


def main() -> None:
    carpeta = Path(sys.argv[1])
    errores = []
    for escenario, (si, no) in ESPERADO.items():
        t = texto(carpeta / f"sint_{escenario}.pdf")
        errores += [f"{escenario}: falta «{f}»" for f in si if f not in t]
        errores += [f"{escenario}: no debería decir «{f}»" for f in no if f in t]
    if errores:
        raise SystemExit("\n".join(errores))
    print("ok", len(ESPERADO), "escenarios")


if __name__ == "__main__":
    main()
