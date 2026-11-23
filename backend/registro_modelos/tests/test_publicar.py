"""El comando: el evento que arma, el orden y lo que hace sin --aplicar.

El participante y la fila vigente se prueban contra una base de verdad en
tests_integracion/test_registro.py.
"""

from __future__ import annotations

import logging
import os

import pytest
from ayudas_registro import P, escribir
from registro_svc import publicar
from registro_svc.almacen import AlmacenMemoria
from registro_svc.manifiesto import leer_carpeta
from registro_svc.publicador import armar_sobre

LOG = logging.getLogger("prueba")


def test_el_evento_cumple_el_contrato_y_apunta_a_la_carpeta_del_dueno(tmp_path):
    m = escribir(tmp_path)
    s = armar_sobre(leer_carpeta(tmp_path))  # leer() lo valida contra contracts/
    assert s.routing_key == "modelo.publicado"
    assert s.participante == P
    assert s.campo("rutaOnnx") == f"{P}/2026-12-03-ltm.onnx"
    assert s.campo("sha256") == m["sha256"]
    assert (s.campo("umbralMedio"), s.campo("umbralAlto")) == (2.71, 5.6)


def test_sin_aplicar_solo_valida(tmp_path, capsys, monkeypatch):
    escribir(tmp_path)
    for v in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_DB_URL"):
        monkeypatch.delenv(v, raising=False)
    assert publicar.main([str(tmp_path)]) == 0
    salida = capsys.readouterr().out
    assert "No se subió ni publicó nada" in salida


def test_un_lote_con_un_modelo_roto_no_publica_ninguno(tmp_path, capsys):
    bueno, roto = tmp_path / "a", tmp_path / "b"
    bueno.mkdir(), roto.mkdir()
    escribir(bueno)
    escribir(roto, version="otra", umbralMedio=9, umbralAlto=1)
    assert publicar.main([str(bueno), str(roto), "--aplicar"]) == 1
    assert "NO SE PUBLICÓ" in capsys.readouterr().err


def test_un_lote_que_repite_version(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    escribir(a, os.urandom(10))
    escribir(b, os.urandom(10))
    with pytest.raises(publicar.NoPublicable, match="repite"):
        publicar._validar_todas([str(a), str(b)])


@pytest.fixture
def sin_base(monkeypatch):
    async def nada(*a, **k):
        return None

    monkeypatch.setattr(publicar, "comprobar_participante", nada)
    monkeypatch.setattr(publicar, "esperar_fila", nada)


async def test_primero_el_archivo_y_despues_el_evento(tmp_path, sin_base):
    escribir(tmp_path)
    modelo = leer_carpeta(tmp_path)
    almacen, orden = AlmacenMemoria(), []

    async def emitir(s):
        orden.append(("evento", modelo.ruta_en_bucket in almacen.archivos))

    await publicar.publicar_uno(modelo, almacen=almacen, emitir=emitir, datos=None,
                                origen="real", espera_s=1, log=LOG)
    assert orden == [("evento", True)], "el launcher no puede ver la fila antes que el archivo"


async def test_si_el_bucket_guardo_otra_cosa_no_se_emite(tmp_path, sin_base):
    escribir(tmp_path)
    modelo = leer_carpeta(tmp_path)

    class Corrupto(AlmacenMemoria):
        def descargar(self, ruta):
            return b"otra cosa"

    emitidos = []

    async def emitir(s):
        emitidos.append(s)

    with pytest.raises(publicar.NoPublicable, match="sha256"):
        await publicar.publicar_uno(modelo, almacen=Corrupto(), emitir=emitir, datos=None,
                                    origen="real", espera_s=1, log=LOG)
    assert emitidos == []


# --- El perfil del dueño (#172) -------------------------------------------------


def test_el_evento_trae_el_perfil_en_la_carpeta_del_dueno(tmp_path):
    m = escribir(tmp_path)
    s = armar_sobre(leer_carpeta(tmp_path))
    assert s.campo("rutaPerfil") == f"{P}/2026-12-03-ltm.perfil.json"
    assert s.campo("sha256Perfil") == m["perfil"]["sha256"]


def test_un_modelo_t_sale_sin_perfil(tmp_path):
    escribir(tmp_path, perfil=None, grupoVariables="T")
    s = armar_sobre(leer_carpeta(tmp_path))
    assert s.campo("rutaPerfil") is None
    assert s.campo("sha256Perfil") is None


async def test_el_perfil_sube_junto_al_onnx_antes_del_evento(tmp_path, sin_base):
    escribir(tmp_path)
    modelo = leer_carpeta(tmp_path)
    almacen, vistos = AlmacenMemoria(), []

    async def emitir(s):
        vistos.append(almacen.archivos.get(s.campo("rutaPerfil")))

    await publicar.publicar_uno(modelo, almacen=almacen, emitir=emitir, datos=None,
                                origen="real", espera_s=1, log=LOG)
    assert vistos == [modelo.perfil], "el launcher no puede ver la fila antes que el perfil"
    assert sorted(almacen.archivos) == [modelo.ruta_en_bucket, modelo.ruta_perfil_en_bucket]


async def test_si_el_bucket_guardo_otro_perfil_no_se_emite(tmp_path, sin_base):
    escribir(tmp_path)
    modelo = leer_carpeta(tmp_path)

    class PerfilCorrupto(AlmacenMemoria):
        def descargar(self, ruta):
            return b"otro perfil" if ruta.endswith(".perfil.json") else super().descargar(ruta)

    emitidos = []

    async def emitir(s):
        emitidos.append(s)

    with pytest.raises(publicar.NoPublicable, match="perfil.json"):
        await publicar.publicar_uno(modelo, almacen=PerfilCorrupto(), emitir=emitir, datos=None,
                                    origen="real", espera_s=1, log=LOG)
    assert emitidos == []
