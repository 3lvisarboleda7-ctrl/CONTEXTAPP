"""Genera los íconos de Android a partir de los originales de esta carpeta.

    python mobile/icono/generar.py      # necesita Pillow (pip install pillow)

El ícono es adaptable (Android 8+, y la app pide Android 10): fondo de color
y figura por separado, más una versión monocromática para los íconos
temáticos de Android 13. La figura de 1024 px ocupa toda la capa de 108 dp,
así que el escudo, que cabe en el círculo central de 660 px, queda dentro de
la zona segura de 66 dp. Dev usa la misma figura sobre fondo naranja
(`src/dev/res/values/ic_launcher_colores.xml`): así se distinguen a 48 px.

Los `ic_launcher.png` sueltos son el ícono completo, por si algún launcher no
lee los adaptables.
"""

from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).parent
RES = AQUI.parent / "android" / "app" / "src" / "main" / "res"

# Densidad → lado en px de la capa adaptable (108 dp) y del ícono suelto (48 dp).
DENSIDADES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}


def reducir(imagen: Image.Image, lado: int) -> Image.Image:
    return imagen.resize((lado, lado), Image.LANCZOS)


def main() -> None:
    fondo = Image.open(AQUI / "contextapp_fondo.png").convert("RGBA")
    figura = Image.open(AQUI / "contextapp_figura.png").convert("RGBA")
    monocromo = Image.open(AQUI / "contextapp_monocromo.png").convert("RGBA")

    # El suelto: lo que se ve dentro de la máscara (72 de los 108 dp), con
    # las esquinas redondeadas de un ícono de Android.
    completo = Image.alpha_composite(fondo, figura)
    margen = round(1024 * 18 / 108)
    completo = completo.crop((margen, margen, 1024 - margen, 1024 - margen))
    mascara = Image.new("L", completo.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle(
        (0, 0, completo.width - 1, completo.height - 1), radius=completo.width // 5, fill=255
    )
    completo.putalpha(mascara)

    for nombre, escala in DENSIDADES.items():
        carpeta = RES / f"mipmap-{nombre}"
        carpeta.mkdir(exist_ok=True)
        capa = round(108 * escala)
        reducir(figura, capa).save(carpeta / "ic_launcher_figura.png", optimize=True)
        reducir(monocromo, capa).save(carpeta / "ic_launcher_monocromo.png", optimize=True)
        reducir(completo, round(48 * escala)).save(carpeta / "ic_launcher.png", optimize=True)


if __name__ == "__main__":
    main()
