"""Las reglas de la copia que no necesitan una base."""

from __future__ import annotations

import pytest
from ingesta_svc.copia import CopiaInvalida, armar, comprobar_destino, limpiar_fila, resumir


def test_las_coordenadas_salen_a_tres_decimales():
    fila = limpiar_fila({"latitud": -12.0464, "longitud": -77.0428, "duracion_s": 7})
    assert fila == {"latitud": -12.046, "longitud": -77.043, "duracion_s": 7}


def test_una_coordenada_nula_sigue_nula():
    assert limpiar_fila({"latitud": None, "longitud": None}) == {"latitud": None, "longitud": None}


@pytest.mark.parametrize("columna", ["participante_id", "participante"])
def test_no_repite_el_uuid_interno(columna):
    assert limpiar_fila({columna: "uuid", "dia": "2026-11-04"}) == {"dia": "2026-11-04"}


def test_no_escribe_dentro_del_repositorio(tmp_path):
    raiz = tmp_path / "repo"
    (raiz / "ml").mkdir(parents=True)
    with pytest.raises(CopiaInvalida, match="dentro del repositorio"):
        comprobar_destino(raiz / "ml" / "P02.json", raiz)


def test_no_sobrescribe_otra_copia(tmp_path):
    raiz = tmp_path / "repo"
    raiz.mkdir()
    existente = tmp_path / "P02.json"
    existente.write_text("{}", encoding="utf-8")
    with pytest.raises(CopiaInvalida, match="ya existe"):
        comprobar_destino(existente, raiz)


def test_acepta_un_destino_fuera_del_repositorio(tmp_path):
    raiz = tmp_path / "repo"
    raiz.mkdir()
    comprobar_destino(tmp_path / "P02.json", raiz)


@pytest.mark.parametrize("codigo", ["P1", "x", "P02; drop table", ""])
def test_rechaza_lo_que_no_es_un_codigo(codigo):
    with pytest.raises(CopiaInvalida, match="no es un código"):
        armar("sin-usar", "sin-usar", codigo)


def test_el_resumen_solo_lleva_conteos():
    copia = {
        "enLaNube": {
            "aviso": "texto",
            "perfil": {"rango_ingresos": "dato"},
            "ubicaciones": [{"latitud": -12.046}],
        },
        "enLaPC": {"ingesta.usos": [{"duracion_s": 7}, {"duracion_s": 8}]},
    }
    assert resumir(copia) == {"nube.ubicaciones": 1, "nube.perfil": 1, "pc.ingesta.usos": 2}
