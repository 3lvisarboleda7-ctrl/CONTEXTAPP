"""El relay deja modelo.publicado en `modelos` (0022, #96 y decisión H).

Parte del ejemplo válido del contrato, así que prueba juntos el contrato, el
relay y la tabla: umbrales fuera de 0–1, el sha256 y la ruta en la carpeta del
participante.
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

import psycopg
import pytest
from conftest import SIN_ENTORNO
from contextapp_comun.sobre import leer
from relay_svc import vuelta

pytestmark = [pytest.mark.asyncio, SIN_ENTORNO]

LOG = logging.getLogger("test")
EJEMPLO = (
    Path(__file__).resolve().parents[2]
    / "contracts/ejemplos/validos/modelo.publicado.v1.autoencoder.json"
)


def _modelo(participante: str, version: str, **cambios) -> dict:
    crudo = json.loads(EJEMPLO.read_text(encoding="utf-8"))
    crudo["id"] = str(uuid.uuid4())
    crudo["subject"] = participante
    crudo["data"].update(
        modeloId=str(uuid.uuid4()),
        version=version,
        rutaOnnx=f"{participante}/{version}.onnx",
        rutaPerfil=f"{participante}/{version}.perfil.json",
    )
    crudo["data"].update(cambios)
    return crudo


async def _vigentes(datos, participante: str) -> list[tuple]:
    async with datos.cursor() as cur:
        await cur.execute(
            "select version, sha256, umbral_medio, umbral_alto from public.modelos"
            " where participante_id = %s and vigente",
            (participante,),
        )
        return await cur.fetchall()


async def test_publica_con_sha256_y_umbrales_en_su_escala(datos, alta):
    p = alta
    crudo = _modelo(p, "v3")
    await vuelta.aplicar_resultado(datos, leer(crudo), LOG)

    assert await _vigentes(datos, p) == [
        ("v3", crudo["data"]["sha256"], 1.8412, 3.2075)
    ], "el umbral del autoencoder pasa de 1 y se guarda sin redondear"


async def test_una_version_nueva_reemplaza_a_la_vigente(datos, alta):
    p = alta
    await vuelta.aplicar_resultado(datos, leer(_modelo(p, "v3")), LOG)
    await vuelta.aplicar_resultado(datos, leer(_modelo(p, "v4", sha256="b" * 64)), LOG)

    assert [v[:2] for v in await _vigentes(datos, p)] == [("v4", "b" * 64)]


async def test_una_ruta_ajena_no_deja_al_participante_sin_modelo(datos, alta):
    p = alta
    await vuelta.aplicar_resultado(datos, leer(_modelo(p, "v3")), LOG)

    otro = str(uuid.uuid4())
    malo = _modelo(p, "v4", rutaOnnx=f"{otro}/v4.onnx")
    with pytest.raises(psycopg.errors.CheckViolation):
        await vuelta.aplicar_resultado(datos, leer(malo), LOG)

    assert [v[0] for v in await _vigentes(datos, p)] == ["v3"], (
        "el insert rechazado deshace también el apagado de la versión anterior"
    )


# --- El perfil del dueño (#172) -------------------------------------------------


async def _perfil_de(datos, participante: str, version: str) -> tuple:
    async with datos.cursor() as cur:
        await cur.execute(
            "select ruta_perfil, sha256_perfil from public.modelos"
            " where participante_id = %s and version = %s", (participante, version))
        return await cur.fetchone()


async def test_guarda_la_ruta_y_el_sha256_del_perfil(datos, alta):
    crudo = _modelo(alta, "v3")
    await vuelta.aplicar_resultado(datos, leer(crudo), LOG)
    assert await _perfil_de(datos, alta, "v3") == (
        f"{alta}/v3.perfil.json", crudo["data"]["sha256Perfil"])


async def test_volver_a_publicar_la_version_cambia_el_perfil(datos, alta):
    await vuelta.aplicar_resultado(datos, leer(_modelo(alta, "v3")), LOG)
    await vuelta.aplicar_resultado(datos, leer(_modelo(alta, "v3", sha256Perfil="c" * 64)), LOG)
    assert (await _perfil_de(datos, alta, "v3"))[1] == "c" * 64


async def test_un_perfil_en_la_carpeta_de_otro_se_rechaza(datos, alta):
    await vuelta.aplicar_resultado(datos, leer(_modelo(alta, "v3")), LOG)
    malo = _modelo(alta, "v4", rutaPerfil=f"{uuid.uuid4()}/v4.perfil.json")
    with pytest.raises(psycopg.errors.CheckViolation):
        await vuelta.aplicar_resultado(datos, leer(malo), LOG)
    assert [v[0] for v in await _vigentes(datos, alta)] == ["v3"]


async def test_un_modelo_t_queda_sin_perfil(datos, alta):
    crudo = _modelo(alta, "v5", grupoVariables="T")
    del crudo["data"]["rutaPerfil"], crudo["data"]["sha256Perfil"]
    await vuelta.aplicar_resultado(datos, leer(crudo), LOG)
    assert await _perfil_de(datos, alta, "v5") == (None, None)


async def test_pasar_de_t_a_ltm_y_de_vuelta_deja_el_perfil_correcto(datos, alta):
    """La misma versión publicada otra vez con otro grupo: la fila sigue al último evento."""
    t = _modelo(alta, "v6", grupoVariables="T")
    del t["data"]["rutaPerfil"], t["data"]["sha256Perfil"]
    ltm = _modelo(alta, "v6")
    await vuelta.aplicar_resultado(datos, leer(t), LOG)
    await vuelta.aplicar_resultado(datos, leer(ltm), LOG)
    assert await _perfil_de(datos, alta, "v6") == (
        f"{alta}/v6.perfil.json", ltm["data"]["sha256Perfil"])
    await vuelta.aplicar_resultado(datos, leer(t), LOG)
    assert await _perfil_de(datos, alta, "v6") == (None, None)
