"""El motor de política: la especificación de PoliticaProteccion.kt (PLAN §10)."""

from __future__ import annotations

import json
import math

import pytest
from adaptacion_svc import vectores
from adaptacion_svc.cambio_habitos import cambio_de_habitos, tasa_pin
from adaptacion_svc.modo import modo_del_dia
from adaptacion_svc.recalibracion import percentil, recalibrar
from adaptacion_svc.umbrales import accion, nivel

# --- Nivel ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("puntaje", "esperado"),
    [(0.5, "bajo"), (0.73, "bajo"), (0.8, "medio"), (0.915, "medio"), (0.95, "alto")],
)
def test_nivel_en_los_bordes_es_estricto_como_en_kotlin(puntaje, esperado):
    assert nivel(puntaje, 0.73, 0.915, critica=True) == esperado


def test_la_escala_no_importa_solo_los_umbrales_del_mismo_modelo():
    assert nivel(4.87, 2.71, 5.6, critica=True) == "medio", "kNN: 4,87 está entre P95 y P99"


@pytest.mark.parametrize("roto", [None, math.nan, math.inf, -math.inf])
def test_un_puntaje_que_no_es_un_numero_es_riesgo_alto(roto):
    assert nivel(roto, 0.73, 0.915, critica=True) == "alto"


def test_una_app_que_no_es_critica_se_abre_siempre():
    assert nivel(math.nan, 0.73, 0.915, critica=False) == "bajo"
    assert nivel(99.0, 0.73, 0.915, critica=False) == "bajo"


@pytest.mark.parametrize(("medio", "alto"), [(0.9, 0.7), (math.nan, 0.9), (0.7, math.inf)])
def test_umbrales_invalidos_no_se_usan(medio, alto):
    with pytest.raises(ValueError):
        nivel(0.5, medio, alto, critica=True)


# --- Acción --------------------------------------------------------------------


def test_en_activo_cada_nivel_tiene_su_accion():
    assert [accion(n, "activo") for n in ("bajo", "medio", "alto")] == [
        "permitio", "pidio_pin", "oculto"]


@pytest.mark.parametrize("modo", ["sombra", "pausado"])
def test_fuera_de_activo_siempre_deja_pasar(modo):
    assert {accion(n, modo) for n in ("bajo", "medio", "alto")} == {"permitio"}


def test_un_modo_inventado_no_pasa():
    with pytest.raises(ValueError):
        accion("bajo", "apagado")


# --- Tasa de PIN y cambio de hábitos -------------------------------------------


def test_la_tasa_cuenta_medio_y_alto():
    assert tasa_pin(["bajo"] * 8 + ["medio", "alto"]) == 0.2


def test_con_menos_de_5_evaluaciones_el_dia_no_se_juzga():
    assert tasa_pin(["medio"] * 4) is None
    assert tasa_pin(["bajo"] * 5) == 0.0


def test_cambio_de_habitos_pide_3_dias_seguidos_con_datos():
    assert not cambio_de_habitos([0.2, 0.2])
    assert cambio_de_habitos([0.05, 0.2, 0.2, 0.2])
    assert not cambio_de_habitos([0.2, 0.2, 0.05]), "el último día volvió a lo normal"
    assert not cambio_de_habitos([0.2, 0.2, 0.10]), "10 % justo no pasa del límite"


def test_los_dias_sin_datos_no_cortan_ni_alargan_la_racha():
    assert cambio_de_habitos([0.2, None, 0.2, None, 0.2])
    assert not cambio_de_habitos([0.2, None, None, 0.2])


# --- Modo del día (prueba de campo) ----------------------------------------------


def test_el_dia_1_va_en_sombra():
    assert modo_del_dia(1, [], pausado=False) == "sombra"


def test_se_activa_despues_de_un_dia_que_no_pasa_del_10():
    assert modo_del_dia(2, [0.08], pausado=False) == "activo"
    assert modo_del_dia(2, [0.10], pausado=False) == "activo", "10 % justo sí activa"


def test_sigue_en_sombra_si_paso_del_10_o_si_no_hubo_datos():
    assert modo_del_dia(2, [0.15], pausado=False) == "sombra"
    assert modo_del_dia(3, [None, None], pausado=False) == "sombra"
    assert modo_del_dia(3, [0.15, 0.06], pausado=False) == "activo"


def test_una_vez_activo_un_dia_malo_no_lo_apaga():
    assert modo_del_dia(4, [0.06, 0.30, 0.25], pausado=False) == "activo"


def test_la_pausa_manda_sobre_todo():
    assert modo_del_dia(1, [], pausado=True) == "pausado"
    assert modo_del_dia(4, [0.06, 0.05, 0.04], pausado=True) == "pausado"


def test_un_historial_que_no_corresponde_al_dia_no_se_usa():
    with pytest.raises(ValueError, match="necesita 2"):
        modo_del_dia(3, [0.05], pausado=False)
    with pytest.raises(ValueError, match="necesita 0"):
        modo_del_dia(1, [0.05], pausado=False)


def test_no_hay_dia_0():
    with pytest.raises(ValueError):
        modo_del_dia(0, [], pausado=False)


# --- Recalibración ---------------------------------------------------------------


def test_el_percentil_es_el_de_numpy():
    # Valores calculados con numpy.percentile (método 'linear') el 08/11.
    x = [((i * 37) % 101) / 7.0 for i in range(150)]
    assert percentil(x, 95) == pytest.approx(13.507142857142854, abs=1e-12)
    assert percentil(x, 99) == pytest.approx(14.215714285714284, abs=1e-12)
    y = [0.1, 0.5, 0.2, 0.9, 0.3]
    assert (percentil(y, 95), percentil(y, 99), percentil(y, 50)) == pytest.approx(
        (0.82, 0.884, 0.3))


def test_no_recalibra_con_pocos_puntajes():
    assert recalibrar([0.1] * 99) is None
    assert recalibrar([0.1] * 99 + [None, math.nan]) is None, "los no finitos no cuentan"


def test_recalibra_con_100_o_mas():
    x = [((i * 37) % 101) / 7.0 for i in range(150)]
    # numpy.percentile(x, 92) y (x, 98), calculados el 01/12.
    assert recalibrar(x) == pytest.approx((13.154285714285715, 14.002857142857144), abs=1e-12)


# --- Casos compartidos con Kotlin ------------------------------------------------


def test_el_archivo_de_casos_esta_al_dia():
    """Si falla: `uv run python -m adaptacion_svc.vectores` y avisar a Steven."""
    assert vectores.ARCHIVO.read_text(encoding="utf-8") == vectores.contenido()


def test_los_casos_cubren_los_bordes():
    casos = json.loads(vectores.contenido())["casos"]
    niveles = {c["nivel"] for c in casos if c["critica"]}
    assert niveles == {"bajo", "medio", "alto"}
    assert any(c["puntaje"] is None for c in casos), "el NaN tiene que estar"
