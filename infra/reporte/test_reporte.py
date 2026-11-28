"""Pruebas de unidad de los textos de reporte.py que no dependen de armar el PDF.

El PDF completo lo arma el CI en ocho escenarios (reporte.yml) y revisar_pdf.py
revisa su texto; aquí van las piezas del texto que conviene fijar sin ese paso.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import reporte as rp  # noqa: E402
from test_participantes import escenario  # noqa: E402


def test_texto_validez_informa_las_dos_cuentas():
    texto = rp.texto_validez(3, 1)
    assert "regla vigente: 3." in texto
    assert "regla original: 1." in texto


def test_estado_validos_en_el_borde():
    # Mutación: subir o bajar la meta de 18 válidos en uno.
    assert rp.estado_validos(18) == "Cumple"
    assert rp.estado_validos(17) == "En riesgo"


def test_main_pasa_dias_de_validez_e_hitos(tmp_path, monkeypatch):
    # Mutación: pasar dias_con ([26, 2]) a las barras u omitir un hito del Gantt.
    # El día 1 de P01 a medias: entra en la validez (48 de 2400 menos) y no en la cobertura
    # general, que empieza el día 2. Mutación: pasar la cobertura general a las barras.
    D = escenario("difieren")
    dia1 = next(r for r in D["cobertura"] if r["codigo"] == "P01" and r["dia"] == "2026-11-02")
    dia1["ventanas"] = 48
    datos = tmp_path / "datos.json"
    datos.write_text(json.dumps(D), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["reporte", str(datos), str(tmp_path),
                                     str(tmp_path / "reporte.pdf")])
    monkeypatch.setattr(rp, "contar_pruebas", lambda raiz: dict(backend=0, ml=0, sql=0))
    monkeypatch.setattr(rp, "leer_avance", lambda raiz, hoy: {})
    for nombre in ("embudo", "eventos_por_dia", "mapa_cobertura"):
        monkeypatch.setattr(rp.g, nombre, Mock())
    gantt = Mock()
    barras = Mock()
    monkeypatch.setattr(rp.g, "gantt", gantt)
    monkeypatch.setattr(rp.g, "barras_cobertura", barras)

    class FigurasCapturadas(Exception):
        pass

    monkeypatch.setattr(rp.g, "muestreo", Mock(side_effect=FigurasCapturadas))
    with pytest.raises(FigurasCapturadas):
        rp.main()
    codigos, cobertura, dias, _ = barras.call_args.args
    assert cobertura == [pytest.approx(1 - 48 / 2400), 1.0]
    assert codigos == ["P01", "P02"]
    assert dias == [25, 1]
    hitos = {fecha for fecha, _ in gantt.call_args.args[2]}
    assert {rp.pa.TOPE, rp.pa.SIMULACROS} <= hitos


def test_la_meta_del_reporte_usa_la_regla_vigente(tmp_path, monkeypatch):
    D = escenario("difieren")
    valido = next(q for q in D["participantes"] if q["codigo"] == "P01")
    cobertura = [r for r in D["cobertura"] if r["codigo"] == "P01"]
    # Cada copia cumple la regla vigente y queda por debajo de los 28 días de la original.
    for numero in range(4, 21):
        codigo = f"P{numero:02d}"
        D["participantes"].append(dict(valido, codigo=codigo))
        D["cobertura"].extend(dict(r, codigo=codigo) for r in cobertura)

    datos = tmp_path / "datos.json"
    datos.write_text(json.dumps(D), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["reporte", str(datos), str(RAIZ),
                                     str(tmp_path / "reporte.pdf")])
    monkeypatch.setattr(rp, "g", Mock())
    doc = Mock(ntab=0, nfig=0)
    monkeypatch.setattr(rp, "Doc", Mock(return_value=doc))

    class CriteriosCapturados(Exception):
        pass

    def capturar_criterios(titulo, filas, *args):
        if titulo == "Criterios de éxito medibles y su estado actual":
            fila = next(fila for fila in filas if fila[0] == "Participantes válidos")
            assert fila == ["Participantes válidos", "≥ 18", "18", "Cumple"]
            raise CriteriosCapturados

    doc.tabla.side_effect = capturar_criterios
    with pytest.raises(CriteriosCapturados):
        rp.main()
    doc.p.assert_any_call(rp.texto_validez(18, 0))


def km(v: float) -> str:
    return f"{rp.num(v)} km"


RAIZ = Path(__file__).resolve().parents[2]


def test_el_avance_se_lee_del_pendientes_real():
    # El 27/11 una edición quitó las fechas de S8 a S12 y el PDF se caía en el CI: las demás
    # pruebas reemplazan leer_avance.
    avance = rp.leer_avance(RAIZ, dt.date(2026, 11, 27))
    assert avance["semanas"] == [f"S{i}" for i in range(13)]
    assert avance["actual"] == "S7"
    # La semana empieza el mismo día de su fecha.
    assert rp.leer_avance(RAIZ, dt.date(2026, 11, 24))["actual"] == "S7"
    assert rp.leer_avance(RAIZ, dt.date(2026, 11, 23))["actual"] == "S6"
    # El avance de cada semana sale de su última celda (S2 no tuvo tareas del plan).
    assert avance["pct"][:3] == [100.0, 75.0, None]


@pytest.mark.parametrize("fechas, inicio", [
    ("11–12/10", (10, 11)), ("27/10–02/11", (10, 27)), ("10–16/11 ⏳", (11, 10)), ("29/12 →", (12, 29)),
    ("29/12–04/01", (12, 29)), ("01-07/12", (12, 1)), ("11 – 12/10", (10, 11)),
])
def test_inicio_de_cada_forma_de_semana(fechas, inicio):
    assert rp.inicio_semana("S8", fechas) == dt.date(2026, *inicio)


@pytest.mark.parametrize("fechas", ["", "01–07", "01–07/13", "31/02 →", "semana 8", "31/123 →"])
def test_una_semana_con_fechas_ilegibles_se_nombra(fechas):
    with pytest.raises(SystemExit, match=r"S8 .*no trae fechas"):
        rp.inicio_semana("S8", fechas)


def _pendientes_con(tmp_path, viejo, nuevo):
    texto = (RAIZ / "docs" / "PENDIENTES.md").read_text(encoding="utf-8")
    assert texto.count(viejo) == 1
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "PENDIENTES.md").write_text(texto.replace(viejo, nuevo), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("viejo, nuevo, aviso", [
    ("| **S8** 01–07/12 |", "| **S8**|", "S8 .*no trae fechas"),
    ("| **S8** 01–07/12 |", "| S8 01–07/12 |", "no tiene la forma.*S8 01–07/12"),
    # La última también: antes una fila final mal escrita desaparecía del gráfico.
    ("| **S12** 29/12 → |", "| S12 29/12 → |", "no tiene la forma.*S12"),
    ("| **S8** 01–07/12 |", "| **S9** 01–07/12 |", "cambió de forma.*S7, S9, S9"),
    # Se leen, pero quedan fuera de orden: «30–06/12» sería el 30/12, después de S9.
    ("| **S8** 01–07/12 |", "| **S8** 30–06/12 |", "S9 .*no después"),
    ("| **S8** 01–07/12 |", "| **S8** 20–26/11 |", "S8 .*no después"),
    ("| **S8** 01–07/12 |", "| **S8** 24–30/11 |", "S8 .*no después"),
    # Algo que no es tabla en medio corta el bloque: lo de después no se pierde.
    ("| **S12** 29/12 → |", "\n| **S12** 29/12 → |", "1 fila.*fuera de la tabla"),
    ("| **S10** 15–21/12 |", "<!-- x -->\n| **S10** 15–21/12 |", "3 fila.*fuera de la tabla"),
])
def test_una_semana_que_no_se_reconoce_no_se_salta_en_silencio(tmp_path, viejo, nuevo, aviso):
    raiz = _pendientes_con(tmp_path, viejo, nuevo)
    with pytest.raises(SystemExit, match=aviso):
        rp.leer_avance(raiz, dt.date(2026, 11, 27))


def test_una_semana_despues_del_total_no_se_pierde(tmp_path):
    texto = (RAIZ / "docs" / "PENDIENTES.md").read_text(encoding="utf-8")
    fila = next(linea for linea in texto.splitlines() if linea.startswith("| **S12** "))
    total = next(linea for linea in texto.splitlines() if linea.startswith("| **📊 Total** |"))
    raiz = _pendientes_con(tmp_path, fila + "\n" + total, total + "\n" + fila)
    assert rp.leer_avance(raiz, dt.date(2026, 11, 27))["semanas"] == [f"S{i}" for i in range(13)]


def test_sin_la_tabla_por_semana_se_avisa(tmp_path):
    raiz = _pendientes_con(tmp_path, "| Semana | 👤 Elvis |", "| Sem | 👤 Elvis |")
    with pytest.raises(SystemExit, match="no encontré la tabla"):
        rp.leer_avance(raiz, dt.date(2026, 11, 27))


def test_una_semana_sin_fechas_se_avisa_con_claridad(tmp_path):
    raiz = _pendientes_con(tmp_path, "| **S8** 01–07/12 |", "| **S8** |")
    with pytest.raises(SystemExit, match="S8"):
        rp.leer_avance(raiz, dt.date(2026, 11, 27))


def test_rango_con_cifras_distintas():
    assert rp.rango({"P01": 6.0, "P02": 30.0}, km) == ("6,0 km (P01)", "30,0 km (P02)", None)


def test_rango_ordena_por_la_cifra_y_no_por_el_codigo():
    assert rp.rango({"P01": 30.0, "P02": 6.0}, km) == ("6,0 km (P02)", "30,0 km (P01)", None)


def test_rango_con_un_empate_al_redondear_no_arma_un_rango():
    # 6,0 y 6,04 se ven iguales en el PDF: no hay una diferencia que contar.
    assert rp.rango({"P01": 6.0, "P02": 6.04}, km) == ("6,0 km", None, "P01 y P02")


def test_rango_nombra_a_todos_los_de_cada_extremo():
    valores = {"P01": 6.0, "P02": 6.04, "P03": 30.0}
    assert rp.rango(valores, km) == ("6,0 km (P01 y P02)", "30,0 km (P03)", None)


def test_rango_de_uno_solo():
    assert rp.rango({"P05": 2.5}, km) == ("2,5 km", None, "P05")


def test_sin_movilidad_concuerda_en_numero():
    assert rp.sin_movilidad([]) == ""
    assert rp.sin_movilidad(["P02"]) == "; P02 no tiene ninguno todavía"
    assert rp.sin_movilidad(["P02", "P04"]) == "; P02 y P04 no tienen ninguno todavía"
