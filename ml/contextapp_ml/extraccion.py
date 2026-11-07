"""Supabase y la PC → parquet en `ml/datos/<código>/<tabla>.parquet` (PLAN §9).

Desde la versión 2.2 del plan (§8.5) el dataset está repartido en dos bases:

- **Supabase:** `participantes`, `ubicaciones` y `simulacros`.
- **El Postgres de la PC** (esquema `ingesta`): `usos`, `sesiones` y
  `movimiento`, el grueso del histórico.

Las horas que importan son las del celular (`abierta_en`, `capturado_en`,
`cambiado_en`, `iniciada_en`): ingesta las toma del `time` del sobre. `recibido_en`
solo viaja para que `limpieza.py` detecte relojes mal puestos (issue #17). Todo
se convierte a America/Lima antes de guardar: un `.hour` sobre UTC corre la hora
del día 5 horas.

Uso, con las dos cadenas de conexión en el entorno (nunca en un archivo
versionado; son las de `infra/.env`):

    cd ml
    uv run --env-file ../infra/.env python -m contextapp_ml.extraccion
"""

import argparse
import os
import shutil
from pathlib import Path

import pandas as pd

ZONA = "America/Lima"
DATOS = Path(__file__).resolve().parents[1] / "datos"

# La identidad de la app (paquete, hash) no se extrae: no es variable del
# modelo (PLAN §9.2), y lo que no sale de la base no se puede filtrar.
CONSULTAS_PC: dict[str, str] = {
    "usos": """
        select u.participante_id, u.evento_id, u.sesion_id, u.categoria, u.es_critica,
               u.abierta_en, u.duracion_s, u.posicion_en_sesion,
               u.segundos_desde_desbloqueo, u.categoria_anterior,
               u.latitud::float8 as latitud, u.longitud::float8 as longitud,
               u.actividad, u.origen, u.recibido_en
        from ingesta.usos u
        where u.origen <> 'prueba'
    """,
    "sesiones": """
        select participante_id, sesion_id, iniciada_en, terminada_en, duracion_s,
               apps_abiertas, apps_criticas_abiertas, origen, recibido_en
        from ingesta.sesiones
        where origen <> 'prueba'
    """,
    "movimiento": """
        select participante_id, evento_id, cambiado_en, actividad, transicion,
               velocidad_ms::float8 as velocidad_ms, origen, recibido_en
        from ingesta.movimiento
        where origen <> 'prueba'
    """,
    "cobertura": """
        select participante as participante_id, dia, ventanas, eventos
        from calidad.cobertura_diaria
    """,
}

CONSULTAS_SUPABASE: dict[str, str] = {
    "participantes": """
        select id as participante_id, codigo, inicio_recoleccion, retirado_en
        from public.participantes
    """,
    "ubicaciones": """
        select participante_id, evento_id, capturado_en,
               latitud::float8 as latitud, longitud::float8 as longitud,
               precision_m::float8 as precision_m, fuente, origen, recibido_en
        from public.ubicaciones
        where origen <> 'prueba'
    """,
    "simulacros": """
        select id as simulacro_id, participante_id, escenario, iniciado_en, terminado_en
        from public.simulacros
    """,
}

COLUMNAS_HORA = {
    "usos": ["abierta_en", "recibido_en"],
    "sesiones": ["iniciada_en", "terminada_en", "recibido_en"],
    "ubicaciones": ["capturado_en", "recibido_en"],
    "movimiento": ["cambiado_en", "recibido_en"],
    "simulacros": ["iniciado_en", "terminado_en"],
}


def a_lima(df: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """Convierte columnas de instantes a America/Lima. Rechaza horas sin zona."""
    df = df.copy()
    for col in columnas:
        serie = pd.to_datetime(df[col], utc=df[col].empty)
        if serie.dt.tz is None:
            raise ValueError(f"{col} no tiene zona horaria: no se puede saber qué hora era en Lima")
        df[col] = serie.dt.tz_convert(ZONA)
    return df


def normalizar(tablas: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Horas a Lima y el código de participante en cada tabla."""
    codigos = tablas["participantes"][["participante_id", "codigo"]]
    participantes = tablas["participantes"].copy()
    participantes["participante_id"] = participantes["participante_id"].astype(str)
    for columna in ("inicio_recoleccion", "retirado_en"):
        if columna in participantes:
            # Puede ser nula en todas las filas: sin utc=True no tendría zona y
            # a_lima la rechazaría.
            participantes[columna] = pd.to_datetime(
                participantes[columna], utc=True
            ).dt.tz_convert(ZONA)
    salida = {"participantes": participantes}
    for nombre, df in tablas.items():
        if nombre == "participantes":
            continue
        df = a_lima(df, COLUMNAS_HORA.get(nombre, []))
        df["participante_id"] = df["participante_id"].astype(str)
        salida[nombre] = df.merge(
            codigos.assign(participante_id=codigos["participante_id"].astype(str)),
            on="participante_id",
            how="left",
        )
    return salida


def guardar(tablas: dict[str, pd.DataFrame], destino: Path = DATOS) -> list[Path]:
    """Un parquet por participante y tabla. Los identificadores quedan como texto."""
    escritos = []
    for nombre, df in tablas.items():
        if df.empty:
            continue
        for col in ("evento_id", "sesion_id", "simulacro_id"):
            if col in df:
                df[col] = df[col].astype(str)
        for codigo, grupo in df.groupby("codigo", dropna=False):
            carpeta = destino / (str(codigo) if pd.notna(codigo) else "sin_codigo")
            carpeta.mkdir(parents=True, exist_ok=True)
            ruta = carpeta / f"{nombre}.parquet"
            grupo.reset_index(drop=True).to_parquet(ruta, index=False)
            escritos.append(ruta)
    return escritos


def _sin_retirados(
    tablas: dict[str, pd.DataFrame], retirados: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Lo de quien se retiró no se escribe, aunque la ingesta aún no lo haya borrado."""
    codigos = set(retirados["codigo"])
    return {
        nombre: df if "codigo" not in df else df[~df["codigo"].isin(codigos)]
        for nombre, df in tablas.items()
    }


def borrar_retirados(participantes: pd.DataFrame, destino: Path = DATOS) -> list[str]:
    """Quita de `destino` a quien se retiró (cada extracción, en cada máquina).

    La coreografía de `participante.retirado` borra las dos bases, pero no llega a
    los parquet que ya se extrajeron: sin datos nuevos, `guardar` ni los toca.
    """
    if "retirado_en" not in participantes:
        return []
    borrados = []
    for codigo in participantes.loc[participantes["retirado_en"].notna(), "codigo"]:
        carpeta = destino / str(codigo)
        if carpeta.is_dir():
            shutil.rmtree(carpeta)
            borrados.append(str(codigo))
    return borrados


def leer(destino: Path = DATOS) -> dict[str, pd.DataFrame]:
    """Vuelve a juntar los parquet de todos los participantes, tabla por tabla."""
    tablas: dict[str, list[pd.DataFrame]] = {}
    for ruta in sorted(destino.glob("*/*.parquet")):
        tablas.setdefault(ruta.stem, []).append(pd.read_parquet(ruta))
    return {nombre: pd.concat(partes, ignore_index=True) for nombre, partes in tablas.items()}


def _consultar(url: str, consultas: dict[str, str]) -> dict[str, pd.DataFrame]:
    import psycopg

    with psycopg.connect(url) as conexion, conexion.cursor() as cur:
        tablas = {}
        for nombre, sql in consultas.items():
            cur.execute(sql)
            columnas = [c.name for c in cur.description]
            tablas[nombre] = pd.DataFrame(cur.fetchall(), columns=columnas)
    return tablas


def consultar(url_supabase: str, url_pc: str) -> dict[str, pd.DataFrame]:
    """Las tablas del dataset y su cobertura, cada una de la base donde vive."""
    return _consultar(url_supabase, CONSULTAS_SUPABASE) | _consultar(url_pc, CONSULTAS_PC)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", type=Path, default=DATOS)
    args = parser.parse_args()
    faltan = [v for v in ("SUPABASE_DB_URL", "SERVICIOS_DB_URL") if not os.environ.get(v)]
    if faltan:
        raise SystemExit(
            f"Falta {' y '.join(faltan)} en el entorno: "
            "uv run --env-file ../infra/.env python -m contextapp_ml.extraccion"
        )
    tablas = consultar(os.environ["SUPABASE_DB_URL"], os.environ["SERVICIOS_DB_URL"])
    normalizadas = normalizar(tablas)
    # Sin filas de un retirado: guardar no debe volver a escribir su carpeta.
    retirados = tablas["participantes"].loc[tablas["participantes"]["retirado_en"].notna()]
    escritos = guardar(_sin_retirados(normalizadas, retirados), args.destino)
    borrados = borrar_retirados(tablas["participantes"], args.destino)
    print(f"{len(escritos)} archivos en {args.destino}; {len(borrados)} retirado(s) borrado(s)")


if __name__ == "__main__":
    main()
