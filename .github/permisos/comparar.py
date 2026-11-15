"""Compara los permisos que declara un manifiesto de Android con una lista congelada.

Lo usa .github/workflows/permisos.yml, y se puede correr a mano:

    python3 .github/permisos/comparar.py <AndroidManifest.xml> <lista.txt>

La lista tiene un permiso por línea; las líneas que empiezan con # y las
vacías se ignoran. Sale con 1 si sobra o falta alguno, o si aparece
QUERY_ALL_PACKAGES.

El manifiesto se lee con un lector de XML y no con grep (15/11/2026): grep
leía línea por línea y no veía un `<uses-permission` con el `android:name` en
la línea siguiente, que es como Gradle escribe en el manifiesto fusionado un
permiso con más de un atributo (`maxSdkVersion`, por ejemplo), y contaba los
permisos que están dentro de un comentario.
"""

import os
import sys
import xml.etree.ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
TOOLS = "{http://schemas.android.com/tools}"
ETIQUETAS = ("uses-permission", "uses-permission-sdk-23")
QUERY_ALL = "android.permission.QUERY_ALL_PACKAGES"


def declarados(manifiesto: str) -> set[str]:
    """Los permisos que el manifiesto pide. Uno marcado `tools:node="remove"`
    no cuenta: es la forma de quitar el que trae una biblioteca, y Gradle lo
    saca al fusionar."""
    raiz = ET.parse(manifiesto).getroot()
    permisos = set()
    for etiqueta in ETIQUETAS:
        for nodo in raiz.iter(etiqueta):
            nombre = nodo.get(ANDROID + "name")
            if nombre and nodo.get(TOOLS + "node") != "remove":
                permisos.add(nombre.strip())
    return permisos


def congelados(lista: str) -> set[str]:
    with open(lista, encoding="utf-8") as f:
        lineas = (linea.strip() for linea in f)
        return {linea for linea in lineas if linea and not linea.startswith("#")}


def comparar(manifiesto: str, lista: str, resumen=None) -> int:
    def anotar(texto):
        if resumen:
            with open(resumen, "a", encoding="utf-8") as f:
                f.write(texto + "\n")

    if not os.path.isfile(manifiesto):
        print(f"::error::No encontré el manifiesto: {manifiesto}")
        return 1
    try:
        actuales = declarados(manifiesto)
    except ET.ParseError as e:
        print(f"::error file={manifiesto}::El manifiesto no es XML válido: {e}")
        return 1
    esperados = congelados(lista)
    anotar(f"## Permisos de {manifiesto}")

    estado = 0
    nuevos = sorted(actuales - esperados)
    if nuevos:
        estado = 1
        anotar("### Permisos NUEVOS (no consentidos)")
        for p in nuevos:
            print(f"::error file={manifiesto}::Permiso nuevo sin consentimiento: {p}. Si es inevitable, "
                  f"actualizar {lista} Y docs/CONSENTIMIENTO.md con una versión nueva, en este mismo PR. "
                  "Si lo trajo un plugin, mirar su android/src/main/AndroidManifest.xml.")
            anotar(f"- `{p}`")

    # Quitar un permiso no invalida el consentimiento, pero sí rompe la captura
    # en silencio: el worker deja de recibir ese dato y el hueco recién se ve en
    # el panel de cobertura, días después.
    quitados = sorted(esperados - actuales)
    if quitados:
        estado = 1
        anotar("### Permisos QUITADOS (romperían la captura)")
        for p in quitados:
            print(f"::error file={manifiesto}::Falta un permiso congelado: {p}. Sin él se pierde ese tipo "
                  "de dato y el hueco recién aparece en el panel de cobertura.")
            anotar(f"- `{p}`")

    # QUERY_ALL_PACKAGES nunca, aunque alguien lo agregue a la lista: Google lo
    # trata como sensible y no hace falta, porque se usa <queries> con el
    # intent LAUNCHER (PLAN §11.2).
    if QUERY_ALL in actuales:
        print(f"::error file={manifiesto}::QUERY_ALL_PACKAGES no se usa en este proyecto: va <queries> "
              "con el intent LAUNCHER.")
        estado = 1

    if estado == 0:
        anotar(f"Coinciden con la lista congelada ({lista}):")
        for p in sorted(actuales):
            anotar(f"- `{p}`")
        print(f"ok: {len(actuales)} permisos, los de {lista}")
    return estado


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: python3 comparar.py <AndroidManifest.xml> <lista.txt>", file=sys.stderr)
        sys.exit(2)
    sys.exit(comparar(sys.argv[1], sys.argv[2], os.environ.get("GITHUB_STEP_SUMMARY")))
