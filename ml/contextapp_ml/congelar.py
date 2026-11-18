"""Congela un corte del dataset: extracción + huellas + registro (protocolo de congelamiento).

Uso, desde `ml/`, con las cadenas de conexión de `infra/.env`:

    uv run --locked --env-file ../infra/.env python -m contextapp_ml.congelar \\
        --corte 2026-12-03 --codigos P02 P04 P11
    uv run --locked python -m contextapp_ml.congelar --verificar datos/corte_2026-12-03

Deja `ml/datos/corte_<fecha>/` (fuera de git) con:

- un parquet por participante y tabla, como `extraccion`, con **todos** los
  participantes: los que no son del grupo son los impostores cruzados;
- `huellas_sha256.csv`: la huella de cada parquet;
- `registro.json`: corte, hora de extracción, grupo y su último día, commit del
  código, versiones, huella de `uv.lock`, filas por tabla y la huella del CSV.

Antes de escribir nada comprueba el grupo: cada código existe, no se retiró,
tiene día 1 y su último día (día 1 + 29 o el tope del 15/12, en hora de Lima,
igual que `fn_fin_recoleccion` de la `0019`) es anterior al corte. Una persona
todavía en recolección no entra al grupo. Nunca pisa un corte existente, y
escribe primero en una carpeta `.parcial` que solo al final toma el nombre
definitivo: un corte a medias no queda con apariencia de completo.
"""

import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
from datetime import date, datetime, timedelta
from importlib import metadata
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from contextapp_ml import extraccion

LIMA = ZoneInfo("America/Lima")
DIAS_RECOLECCION = 30
# fn_tope_recoleccion() de la 0019: último día de recolección para todos.
TOPE_RECOLECCION = date(2026, 12, 15)
HUELLAS = "huellas_sha256.csv"
REGISTRO = "registro.json"
PAQUETES = ("pandas", "numpy", "pyarrow", "scikit-learn", "onnx", "onnxruntime",
            "skl2onnx", "torch", "psycopg")
RAIZ = Path(__file__).resolve().parents[2]


class GrupoInvalido(ValueError):
    """El grupo no se puede congelar todavía. El mensaje dice por qué, código por código."""


def ultimo_dia(inicio: pd.Timestamp) -> date:
    """Último día de recolección en Lima: día 1 + 29, o el tope si llega antes."""
    dia_1 = pd.Timestamp(inicio).tz_convert(LIMA).date()
    return min(dia_1 + timedelta(days=DIAS_RECOLECCION - 1), TOPE_RECOLECCION)


def revisar_grupo(participantes: pd.DataFrame, codigos: list[str], corte: date,
                  hoy: date) -> dict[str, date]:
    """El último día de cada código del grupo; GrupoInvalido con todos los problemas."""
    if corte > hoy:
        raise GrupoInvalido(f"el corte {corte} todavía no llegó (hoy es {hoy} en Lima)")
    if not codigos:
        raise GrupoInvalido("el grupo está vacío")
    repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
    if repetidos:
        raise GrupoInvalido(f"códigos repetidos: {', '.join(repetidos)}")
    por_codigo = participantes.set_index(participantes["codigo"].astype(str))
    if por_codigo.index.duplicated().any():
        raise GrupoInvalido("hay códigos repetidos en participantes")
    problemas, ultimos = [], {}
    for codigo in codigos:
        if codigo not in por_codigo.index:
            problemas.append(f"{codigo}: no existe")
            continue
        fila = por_codigo.loc[codigo]
        if pd.notna(fila.get("retirado_en")):
            problemas.append(f"{codigo}: se retiró")
            continue
        if pd.isna(fila.get("inicio_recoleccion")):
            problemas.append(f"{codigo}: no tiene día 1")
            continue
        ultimo = ultimo_dia(fila["inicio_recoleccion"])
        if ultimo >= corte:
            problemas.append(f"{codigo}: sigue en recolección hasta el {ultimo}")
            continue
        ultimos[codigo] = ultimo
    if problemas:
        raise GrupoInvalido("; ".join(problemas))
    return ultimos


def sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _parquets(carpeta: Path) -> list[Path]:
    return sorted(carpeta.glob("*/*.parquet"))


def _relativa(ruta: Path, carpeta: Path) -> str:
    return ruta.relative_to(carpeta).as_posix()


def escribir_huellas(carpeta: Path) -> Path:
    ruta = carpeta / HUELLAS
    with ruta.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f, lineterminator="\n")
        escritor.writerow(["ruta", "sha256"])
        for parquet in _parquets(carpeta):
            escritor.writerow([_relativa(parquet, carpeta), sha256_de(parquet)])
    return ruta


def congelar(tablas: dict[str, pd.DataFrame], destino: Path, corte: date, codigos: list[str],
             *, ahora: datetime, trazabilidad: dict) -> dict:
    """Escribe el corte en [destino] a partir de las tablas tal como salen de las bases."""
    destino = Path(destino)
    parcial = destino.with_name(destino.name + ".parcial")
    for carpeta in (destino, parcial):
        if carpeta.exists():
            raise FileExistsError(
                f"{carpeta} ya existe: un corte no se pisa. Si es un intento fallido "
                "o hay que rehacerlo, muévelo a mano y deja constancia de por qué."
            )
    ahora = ahora.astimezone(LIMA)
    participantes = tablas["participantes"]
    ultimos = revisar_grupo(participantes, codigos, corte, ahora.date())

    normalizadas = extraccion.normalizar(tablas)
    retirados = participantes.loc[participantes["retirado_en"].notna()]
    limpias, huerfanas = _sin_huerfanas(extraccion._sin_retirados(normalizadas, retirados))
    parcial.mkdir(parents=True)
    try:
        registro = _escribir(parcial, limpias, corte, codigos, ultimos, ahora,
                             len(retirados), huerfanas, trazabilidad)
    except BaseException:
        shutil.rmtree(parcial, ignore_errors=True)  # la creó esta llamada: nada ajeno
        raise
    parcial.rename(destino)
    return registro


def _sin_huerfanas(tablas: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], dict]:
    """Quita las filas sin código de participante y las cuenta por tabla.

    Pasa cuando se borró la cuenta en Supabase (participantes cae en cascada) y
    sus filas siguen en la PC: `guardar` las juntaría en `sin_codigo/`, mezclando
    personas que ya nadie puede identificar ni atender si piden su retiro.
    """
    limpias, huerfanas = {}, {}
    for nombre, df in tablas.items():
        sin_codigo = df["codigo"].isna() if "codigo" in df else pd.Series(False, index=df.index)
        if sin_codigo.any():
            huerfanas[nombre] = int(sin_codigo.sum())
        limpias[nombre] = df[~sin_codigo]
    return limpias, huerfanas


def _escribir(parcial, limpias, corte, codigos, ultimos, ahora, n_retirados, huerfanas,
              trazabilidad):
    extraccion.guardar(limpias, parcial)
    huellas = escribir_huellas(parcial)
    registro = {
        "corte": corte.isoformat(),
        "extraido_en": ahora.isoformat(timespec="seconds"),
        "grupo": {codigo: ultimos[codigo].isoformat() for codigo in codigos},
        "participantes_en_datos": sorted({p.parent.name for p in _parquets(parcial)}),
        "retirados_excluidos": int(n_retirados),
        "filas_sin_participante_excluidas": huerfanas,
        "filas": {nombre: len(df) for nombre, df in sorted(limpias.items())},
        "huellas_sha256": sha256_de(huellas),
        **trazabilidad,
    }
    (parcial / REGISTRO).write_text(
        json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return registro


def verificar(carpeta: Path) -> list[str]:
    """Lo que cambió desde que se congeló; vacío si el corte está intacto."""
    carpeta = Path(carpeta)
    ruta_huellas, ruta_registro = carpeta / HUELLAS, carpeta / REGISTRO
    faltan = [r.name for r in (ruta_huellas, ruta_registro) if not r.is_file()]
    if faltan:
        return [f"falta {nombre}" for nombre in faltan]
    problemas = []
    try:
        registro = json.loads(ruta_registro.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return [f"{REGISTRO} ilegible"]
    if not isinstance(registro, dict):
        return [f"{REGISTRO} ilegible"]
    if sha256_de(ruta_huellas) != registro.get("huellas_sha256"):
        problemas.append(f"{HUELLAS} no es el que se registró")
    try:
        with ruta_huellas.open(encoding="utf-8", newline="") as f:
            esperadas = {fila["ruta"]: fila["sha256"] for fila in csv.DictReader(f)}
    except (KeyError, UnicodeDecodeError, csv.Error):
        return [*problemas, f"{HUELLAS} ilegible"]
    actuales = {_relativa(p, carpeta): p for p in _parquets(carpeta)}
    for ruta in sorted(esperadas.keys() - actuales.keys()):
        problemas.append(f"falta {ruta}")
    for ruta in sorted(actuales.keys() - esperadas.keys()):
        problemas.append(f"sobra {ruta}")
    for ruta in sorted(esperadas.keys() & actuales.keys()):
        if sha256_de(actuales[ruta]) != esperadas[ruta]:
            problemas.append(f"cambió {ruta}")
    return problemas


def trazabilidad(raiz: Path = RAIZ) -> dict:
    """Commit, si el árbol estaba limpio, versiones y la huella de uv.lock."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=raiz, capture_output=True, text=True,
                              check=True).stdout.strip()

    versiones = {"python": platform.python_version()}
    for paquete in PAQUETES:
        try:
            versiones[paquete] = metadata.version(paquete)
        except metadata.PackageNotFoundError:
            versiones[paquete] = None
    return {
        "commit": git("rev-parse", "HEAD"),
        "arbol_limpio": git("status", "--porcelain") == "",
        "versiones": versiones,
        "uv_lock_sha256": sha256_de(raiz / "ml" / "uv.lock"),
    }


def _fecha(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"fecha inválida: {texto} (formato AAAA-MM-DD)") from e


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corte", type=_fecha, help="Fecha del corte, AAAA-MM-DD")
    parser.add_argument("--codigos", nargs="+", help="El grupo autorizado (p. ej. P02 P04 P11)")
    parser.add_argument("--destino", type=Path,
                        help="Por defecto ml/datos/corte_<fecha>")
    parser.add_argument("--permitir-cambios", action="store_true",
                        help="Congelar aunque haya cambios sin commitear (solo ensayos)")
    parser.add_argument("--verificar", type=Path, metavar="CARPETA",
                        help="Solo comprobar que un corte sigue intacto")
    args = parser.parse_args(argv)

    if args.verificar:
        problemas = verificar(args.verificar)
        for problema in problemas:
            print(f"FALLA {problema}")
        print("Corte intacto" if not problemas else f"{len(problemas)} diferencia(s)")
        return 1 if problemas else 0

    if not args.corte or not args.codigos:
        parser.error("hace falta --corte y --codigos (o --verificar CARPETA)")
    faltan = [v for v in ("SUPABASE_DB_URL", "SERVICIOS_DB_URL") if not os.environ.get(v)]
    if faltan:
        parser.error(f"falta {' y '.join(faltan)} en el entorno: usa --env-file ../infra/.env")
    traza = trazabilidad()
    if not traza["arbol_limpio"] and not args.permitir_cambios:
        parser.error("hay cambios sin commitear: el commit del registro no reproduciría "
                     "el corte. Commitea, o usa --permitir-cambios en un ensayo.")
    destino = args.destino or extraccion.DATOS / f"corte_{args.corte.isoformat()}"
    tablas = extraccion.consultar(os.environ["SUPABASE_DB_URL"], os.environ["SERVICIOS_DB_URL"])
    try:
        registro = congelar(tablas, destino, args.corte, args.codigos,
                            ahora=datetime.now(LIMA), trazabilidad=traza)
    except (GrupoInvalido, FileExistsError) as e:
        print(f"No se congeló nada: {e}")
        return 1
    print(f"Corte {registro['corte']} en {destino}: grupo {', '.join(registro['grupo'])}; "
          f"{len(registro['participantes_en_datos'])} participantes en los datos")
    if registro["filas_sin_participante_excluidas"]:
        print(f"Aviso: filas sin participante excluidas {registro['filas_sin_participante_excluidas']}")
    # registro.json no puede guardar su propia huella: anótala fuera de la carpeta
    # (en el acta del corte) para detectar si alguien edita el grupo o la fecha.
    print(f"Huella de {REGISTRO}: {sha256_de(destino / REGISTRO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
