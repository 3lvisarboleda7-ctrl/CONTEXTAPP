"""Publica los modelos que dejó `ml/` (decisión H, PLAN §9.8).

    cd backend
    uv run --env-file ../infra/.env python -m registro_svc.publicar <carpeta> [<carpeta>…]
    uv run --env-file ../infra/.env python -m registro_svc.publicar <carpeta> --aplicar

Sin `--aplicar` solo valida y cuenta lo que haría: no sube ni publica nada.
Con `--aplicar`, por cada carpeta y en este orden:

1. Sube el ONNX a `modelos/<participante>/<version>.onnx` y, si es LT o LTM,
   el perfil del dueño a `<version>.perfil.json` en la misma carpeta (#172).
   Vuelve a bajar cada uno y compara el sha256. Los archivos tienen que estar
   antes de que el launcher vea la fila: al revés, bajaría algo que no existe.
2. Emite `modelo.publicado.v1` al bus. El relay lo deja en la tabla `modelos`,
   que es la única vía por la que se escribe esa tabla.
3. Espera a ver la fila vigente en Supabase con ese sha256. «Publicado en el
   bus» no prueba que llegue (el 03/11 la ingesta estaba *healthy* y no
   escribía): solo la fila lo prueba.

Se validan todas las carpetas antes de subir la primera: un lote con un modelo
roto no se publica a medias.

`--directo` escribe la fila con la misma función que usa el relay
(`contextapp_comun.modelos`), sin bus. Es para dev,
donde no hay un relay escuchando: el de la PC escribe en el proyecto real.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import logging
import os
import sys
import time
from collections.abc import Awaitable, Callable

import psycopg
from contextapp_comun import Sobre, bucle, bus
from contextapp_comun import observabilidad as obs
from contextapp_comun.modelos import publicar_modelo

from .almacen import Almacen, AlmacenSupabase
from .manifiesto import Modelo, leer_carpeta
from .publicador import armar_sobre

Emitir = Callable[[Sobre], Awaitable[None]]


class NoPublicable(RuntimeError):
    """El modelo no se puede o no se debe publicar. El mensaje dice por qué."""


async def comprobar_participante(datos: psycopg.AsyncConnection, participante: str) -> None:
    async with datos.cursor() as cur:
        await cur.execute(
            "select retirado_en from public.participantes where id = %s", (participante,)
        )
        fila = await cur.fetchone()
    if fila is None:
        raise NoPublicable(f"{participante[:8]} no existe en este proyecto de Supabase")
    if fila[0] is not None:
        raise NoPublicable(f"{participante[:8]} se retiró del estudio: no se le publica nada")


async def esperar_fila(
    datos: psycopg.AsyncConnection, modelo: Modelo, espera_s: float, cada_s: float = 1.0
) -> None:
    limite = time.monotonic() + espera_s
    while True:
        async with datos.cursor() as cur:
            await cur.execute(
                # También el perfil: volver a exportar la versión puede cambiar solo
                # el perfil, y la fila vieja, con el sha256 del perfil anterior,
                # no puede darse por publicada (el launcher lo rechazaría).
                "select sha256, vigente, sha256_perfil from public.modelos"
                " where participante_id = %s and version = %s",
                (modelo.participante, modelo.version),
            )
            fila = await cur.fetchone()
        if fila == (modelo.sha256, True, modelo.sha256_perfil):
            return
        if time.monotonic() >= limite:
            raise NoPublicable(
                f"el evento salió, pero en {espera_s:.0f} s la fila de {modelo.version} no quedó"
                f" vigente con ese sha256 (se vio {fila!r}). Revisar el relay y relay.salida.q"
            )
        await asyncio.sleep(cada_s)


async def publicar_uno(
    modelo: Modelo,
    *,
    almacen: Almacen,
    emitir: Emitir,
    datos: psycopg.AsyncConnection,
    origen: str,
    espera_s: float,
    log: logging.Logger,
) -> Sobre:
    await comprobar_participante(datos, modelo.participante)
    sobre = armar_sobre(modelo, origen)

    archivos = [(modelo.ruta_en_bucket, modelo.contenido, modelo.sha256)]
    if modelo.perfil is not None:
        archivos.append((modelo.ruta_perfil_en_bucket, modelo.perfil, modelo.sha256_perfil))
    for ruta, contenido, sha256 in archivos:
        await asyncio.to_thread(almacen.subir, ruta, contenido)
        bajado = await asyncio.to_thread(almacen.descargar, ruta)
        if hashlib.sha256(bajado).hexdigest() != sha256:
            raise NoPublicable(
                f"lo que quedó en el bucket en {ruta} no tiene el sha256 declarado:"
                " no se emite el evento"
            )
        log.info("subido %s (%d bytes, sha256 comprobado)", ruta, len(bajado))

    await emitir(sobre)
    await esperar_fila(datos, modelo, espera_s)
    log.info("vigente %s para %s", modelo.version, obs.corto(modelo.participante))
    return sobre


def _validar_todas(carpetas: list[str]) -> list[Modelo]:
    modelos = [leer_carpeta(c) for c in carpetas]
    claves = [(m.participante, m.version) for m in modelos]
    if len(set(claves)) != len(claves):
        raise NoPublicable("el lote repite participante y versión")
    return modelos


async def _main(args: argparse.Namespace) -> int:
    log = obs.configurar_log("registro")
    modelos = _validar_todas(args.carpetas)
    for m in modelos:
        print(f"OK  {m.participante[:8]}  {m.version:<24} {m.manifiesto['familia']:<20}"
              f" {m.manifiesto['grupoVariables']:<4} {len(m.contenido):>8} bytes"
              f"  {'con perfil' if m.perfil is not None else 'sin perfil'}"
              f"  umbrales {m.manifiesto['umbralMedio']:.4f} / {m.manifiesto['umbralAlto']:.4f}")
    if not args.aplicar:
        print(f"\n{len(modelos)} modelo(s) válidos. No se subió ni publicó nada:"
              " para hacerlo, repetir con --aplicar.")
        return 0

    almacen = AlmacenSupabase.desde_entorno()
    datos = await psycopg.AsyncConnection.connect(os.environ["SUPABASE_DB_URL"], autocommit=True)
    try:
        if args.directo:
            async def emitir(s: Sobre) -> None:
                await publicar_modelo(datos, s, log)

            for m in modelos:
                await publicar_uno(m, almacen=almacen, emitir=emitir, datos=datos,
                                   origen=args.origen, espera_s=args.espera, log=log)
        else:
            async with bus.conectar("registro-publicar") as conexion:
                canal = await conexion.channel(publisher_confirms=True)
                publicador = bus.Publicador(canal)
                await publicador.preparar()
                for m in modelos:
                    await publicar_uno(m, almacen=almacen, emitir=publicador.publicar,
                                       datos=datos, origen=args.origen, espera_s=args.espera,
                                       log=log)
    finally:
        await datos.close()
    print(f"\n{len(modelos)} modelo(s) publicados y vigentes,"
          " con el sha256 comprobado en el bucket.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="registro_svc.publicar", description=__doc__.split("\n")[0])
    p.add_argument("carpetas", nargs="+", type=str,
                   help="carpetas con modelo.onnx y manifiesto.json")
    p.add_argument("--aplicar", action="store_true", help="subir y publicar (sin esto solo valida)")
    p.add_argument("--directo", action="store_true",
                   help="escribir la fila sin bus, con la función del relay (para dev)")
    p.add_argument("--origen", choices=("real", "prueba"), default="real")
    p.add_argument("--espera", type=float, default=60, help="segundos para ver la fila vigente")
    args = p.parse_args(argv)
    try:
        return bucle.ejecutar(_main(args))
    except (NoPublicable, ValueError) as e:
        print(f"NO SE PUBLICÓ: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

