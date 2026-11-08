"""La reducción de coordenadas del 31/12 (`ingesta_svc.reduccion`).

Reduce en toda la base, no solo en lo de una prueba: por eso este archivo va
último (orden alfabético) y cada prueba siembra lo suyo.
"""

from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal

import psycopg
import pytest
from conftest import SIN_ENTORNO
from contextapp_comun import idempotencia
from ingesta_svc import almacen_local, reduccion
from ingesta_svc.normalizador import ESQUEMA as ING
from paradas_svc import almacen as paradas

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

DIA = date(2026, 12, 31)
LAT, LON = Decimal("-12.0465"), Decimal("-77.0424")  # 0,5 en el 4.º decimal: prueba el redondeo
LAT3, LON3 = Decimal("-12.047"), Decimal("-77.042")


@pytest.fixture
async def pc(servicios):
    async with servicios.cursor() as cur:
        for esquema, preparar in (
            (ING, almacen_local.preparar),
            (paradas.ESQUEMA, paradas.preparar),
        ):
            await idempotencia.preparar(cur, esquema)
            await preparar(cur)
    return os.environ["SERVICIOS_DB_URL"]


def _sembrar_pc(url: str, p: str) -> None:
    sobre = {
        "data": {"latitud": float(LAT), "longitud": float(LON), "fuente": "gps"},
        "otros": [{"latitud": 1.23456, "nombre": "anidado"}],
        "id": p,
    }
    with psycopg.connect(url) as con, con.cursor() as cur:
        cur.execute(
            f"insert into {ING}.usos (participante_id, evento_id, sesion_id, paquete_hash,"
            " categoria,"
            " es_critica, abierta_en, duracion_s, posicion_en_sesion, segundos_desde_desbloqueo,"
            " latitud, longitud) values (%s, gen_random_uuid(), gen_random_uuid(), 'h', 'redes',"
            " false, now(), 5, 1, 1, %s, %s)",
            (p, LAT, LON),
        )
        cur.execute(
            f"insert into {ING}.eventos (id, participante_id, tipo, sobre) values"
            " (gen_random_uuid(), %s, 'pe.uni.contextapp.ubicacion.muestreada.v1', %s)",
            (p, json.dumps(sobre)),
        )
        cur.execute(
            "insert into paradas.puntos values"
            " (gen_random_uuid(), %s, current_date, now(), %s, %s)",
            (p, LAT, LON),
        )
        # Una tabla que ninguna lista conoce: tiene que entrar igual.
        cur.execute(
            "create schema if not exists prueba_reduccion;"
            "create table if not exists prueba_reduccion.zonas (p uuid, latitud numeric(6,4),"
            " longitud numeric(7,4), detalle jsonb)"
        )
        cur.execute(
            "insert into prueba_reduccion.zonas values (%s, %s, %s, %s)",
            (
                p,
                LAT,
                LON,
                json.dumps({"lugares": [{"latitud": float(LAT), "longitud": float(LON)}]}),
            ),
        )


def _sembrar_supabase(url: str, p: str) -> None:
    with psycopg.connect(url) as con, con.cursor() as cur:
        cur.execute(
            "insert into public.ubicaciones"
            " (participante_id, evento_id, capturado_en, latitud, longitud)"
            " values (%s, gen_random_uuid(), now(), %s, %s)",
            (p, LAT, LON),
        )
        cur.execute(
            "insert into public.usos (participante_id, evento_id, sesion_id, paquete_hash,"
            " categoria,"
            " es_critica, abierta_en, duracion_s, posicion_en_sesion, segundos_desde_desbloqueo,"
            " latitud, longitud) values (%s, gen_random_uuid(), gen_random_uuid(), repeat('a', 64),"
            " 'redes', false, now(), 5, 1, 1, %s, %s)",
            (p, LAT, LON),
        )
        cur.execute(
            "insert into public.eventos_entrada (id, participante_id, tipo, sobre) values"
            " (gen_random_uuid(), %s, 'pe.uni.contextapp.ubicacion.muestreada.v1', %s)",
            (
                p,
                json.dumps(
                    {
                        "source": "/contextapp/supabase",
                        "data": {"latitud": float(LAT), "longitud": float(LON)},
                    }
                ),
            ),
        )


def _coordenadas(pc_url: str, sb_url: str, p: str) -> dict[str, tuple]:
    """Lo que quedó de ese participante, leído aparte del comando."""
    out = {}
    with psycopg.connect(pc_url) as con, con.cursor() as cur:
        for tabla in (f"{ING}.usos", "paradas.puntos", "prueba_reduccion.zonas"):
            cur.execute(
                f"select latitud, longitud from {tabla} where participante_id = %s"
                if tabla != "prueba_reduccion.zonas"
                else f"select latitud, longitud from {tabla} where p = %s",
                (p,),
            )
            out[tabla] = cur.fetchone()
        cur.execute(f"select sobre from {ING}.eventos where participante_id = %s", (p,))
        out["sobre"] = cur.fetchone()[0]
        cur.execute("select detalle from prueba_reduccion.zonas where p = %s", (p,))
        out["detalle"] = cur.fetchone()[0]
    with psycopg.connect(sb_url) as con, con.cursor() as cur:
        for tabla in ("public.ubicaciones", "public.usos"):
            cur.execute(f"select latitud, longitud from {tabla} where participante_id = %s", (p,))
            out[tabla] = cur.fetchone()
        cur.execute("select sobre from public.eventos_entrada where participante_id = %s", (p,))
        out["outbox"] = cur.fetchone()[0]
    return out


async def test_antes_del_31_no_aplica_nada(pc, datos, alta, capsys):
    sb = os.environ["SUPABASE_DB_URL"]
    _sembrar_pc(pc, alta)
    _sembrar_supabase(sb, alta)
    assert reduccion.main(["--aplicar"], hoy=date(2026, 12, 30)) == 2
    assert "No se cambió nada" in capsys.readouterr().err
    c = _coordenadas(pc, sb, alta)
    assert c[f"{ING}.usos"] == (LAT, LON)
    assert c["public.ubicaciones"] == (LAT, LON)


async def test_sin_aplicar_solo_cuenta(pc, datos, alta, capsys):
    sb = os.environ["SUPABASE_DB_URL"]
    _sembrar_pc(pc, alta)
    _sembrar_supabase(sb, alta)
    assert reduccion.main([], hoy=DIA) == 0
    salida = capsys.readouterr().out
    assert "Solo cuenta" in salida and "public.ubicaciones.latitud" in salida
    c = _coordenadas(pc, sb, alta)
    assert c[f"{ING}.usos"] == (LAT, LON) and c["public.usos"] == (LAT, LON)
    assert c["sobre"]["data"]["latitud"] == float(LAT)


async def test_si_queda_algo_sin_reducir_se_deshace_todo(pc, datos, participante):
    """Una columna `json` (no `jsonb`) con coordenadas: el comando no la toca,
    el verificador la ve, y nada de esa base queda a medias."""
    with psycopg.connect(pc) as con, con.cursor() as cur:
        cur.execute(
            "create schema if not exists prueba_reduccion;"
            "create table prueba_reduccion.crudo (p uuid, detalle json);"
            "create table if not exists prueba_reduccion.zonas (p uuid, latitud numeric(6,4),"
            " longitud numeric(7,4), detalle jsonb)"
        )
        cur.execute(
            "insert into prueba_reduccion.crudo values (%s, %s)",
            (participante, json.dumps({"latitud": float(LAT)})),
        )
        cur.execute(
            "insert into prueba_reduccion.zonas (p, latitud, longitud) values (%s, %s, %s)",
            (participante, LAT, LON),
        )
    try:
        with pytest.raises(reduccion.ReduccionIncompleta, match="prueba_reduccion.crudo"):
            reduccion.aplicar_en(pc, None)
        with psycopg.connect(pc) as con, con.cursor() as cur:
            cur.execute("select latitud from prueba_reduccion.zonas where p = %s", (participante,))
            assert cur.fetchone()[0] == LAT, "la base quedó a medias"
    finally:
        with psycopg.connect(pc) as con, con.cursor() as cur:
            cur.execute("drop table prueba_reduccion.crudo")


async def test_reduce_todo_en_las_dos_bases_sin_tocar_nada_mas(pc, datos, alta, capsys):
    sb = os.environ["SUPABASE_DB_URL"]
    _sembrar_pc(pc, alta)
    _sembrar_supabase(sb, alta)

    assert reduccion.main(["--aplicar"], hoy=DIA) == 0
    assert "no quedó ninguna coordenada" in capsys.readouterr().out

    c = _coordenadas(pc, sb, alta)
    for tabla in (
        f"{ING}.usos",
        "paradas.puntos",
        "prueba_reduccion.zonas",
        "public.ubicaciones",
        "public.usos",
    ):
        assert c[tabla] == (LAT3, LON3), tabla
    # Dentro de los JSON, a cualquier profundidad, y sin tocar el resto del sobre.
    assert c["sobre"]["data"] == {"latitud": float(LAT3), "longitud": float(LON3), "fuente": "gps"}
    assert c["sobre"]["otros"] == [{"latitud": 1.235, "nombre": "anidado"}]
    assert c["sobre"]["id"] == alta
    assert c["detalle"] == {"lugares": [{"latitud": float(LAT3), "longitud": float(LON3)}]}
    assert c["outbox"]["data"] == {"latitud": float(LAT3), "longitud": float(LON3)}
    assert c["outbox"]["source"] == "/contextapp/supabase"

    # Nada pendiente en ninguna de las dos bases, y repetirlo no cambia nada.
    assert reduccion.contar_en(pc, None) == {}
    assert reduccion.contar_en(sb, ["public"]) == {}
    assert reduccion.aplicar_en(pc, None) == {}
    assert reduccion.aplicar_en(sb, ["public"]) == {}
