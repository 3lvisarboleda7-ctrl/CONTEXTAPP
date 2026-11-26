"""La simulación de la decisión L: qué días cuenta y que cada regla se compare bien."""

from __future__ import annotations

import contextlib
import io
import sys
from datetime import UTC, date, datetime, timedelta

import pytest
from adaptacion_svc import juicio
from adaptacion_svc import simulacion_pausa as sim
from adaptacion_svc.simulacion_pausa import Simulacion, dias_completos, fin_de

# --- Los días: los mismos que el reporte ---------------------------------------


def test_el_ultimo_dia_es_el_30_o_el_tope():
    assert fin_de(date(2026, 11, 1)) == date(2026, 11, 30)
    assert fin_de(date(2026, 11, 20)) == date(2026, 12, 15)


def test_cuenta_solo_los_dias_completos_del_2_al_30():
    aperturas = [
        ("a", date(2026, 11, 9), 50),  # antes del primer envío
        ("a", date(2026, 11, 10), 2),  # el día 1, a medias
        ("a", date(2026, 11, 11), 10),
        ("a", date(2026, 11, 12), 0),  # con aperturas, ninguna crítica
        ("a", date(2026, 12, 9), 6),  # el día 30
        ("a", date(2026, 12, 10), 5),  # el 31
        ("b", date(2026, 11, 11), 99),  # sin día 1
        ("d", date(2026, 12, 15), 8),  # el tope
        ("d", date(2026, 12, 16), 9),  # su día 22, pero después del tope
    ]
    inicios = {"a": date(2026, 11, 10), "d": date(2026, 11, 25)}
    assert dias_completos(aperturas, inicios, date(2026, 12, 20)) == [10, 0, 6, 8]


def test_hoy_no_es_un_dia_completo():
    aperturas = [("e", date(2026, 12, 2), 4), ("e", date(2026, 12, 3), 3)]
    assert dias_completos(aperturas, {"e": date(2026, 12, 1)}, date(2026, 12, 3)) == [4]


def test_sin_las_urls_avisa(monkeypatch):
    monkeypatch.delenv("SERVICIOS_DB_URL", raising=False)
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    with pytest.raises(SystemExit, match="SERVICIOS_DB_URL"):
        sim.conteos_de_las_bases()
    monkeypatch.setenv("SERVICIOS_DB_URL", "postgresql://pc")
    with pytest.raises(SystemExit, match="SUPABASE_DB_URL"):
        sim.conteos_de_las_bases()


def test_hoy_es_el_de_lima(monkeypatch):
    """A las 21:00 del 13/12 en Lima ya es el 14 en UTC: el 13 todavía no está completo."""
    import psycopg

    instante = datetime(2026, 12, 14, 2, 0, tzinfo=UTC)

    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return instante.astimezone(tz) if tz else instante.replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return instante.replace(tzinfo=None)

    leidas = []

    @contextlib.contextmanager
    def conectar(url):
        leidas.append(url)
        yield url

    monkeypatch.setattr(sim, "datetime", Reloj)
    monkeypatch.setattr(psycopg, "connect", conectar)
    monkeypatch.setenv("SERVICIOS_DB_URL", "postgresql://pc")
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://supabase")
    monkeypatch.setattr(sim, "leer_inicios", lambda con: {"a": date(2026, 11, 20)}
                        if con == "postgresql://supabase" else pytest.fail("inicios de la PC"))
    monkeypatch.setattr(sim, "leer_aperturas",
                        lambda con: [("a", date(2026, 12, 12), 7), ("a", date(2026, 12, 13), 3)]
                        if con == "postgresql://pc" else pytest.fail("aperturas de Supabase"))
    assert sim.conteos_de_las_bases() == [7]
    assert sorted(leidas) == ["postgresql://pc", "postgresql://supabase"]


# --- Las reglas -----------------------------------------------------------------


def test_sin_conteos_no_hay_simulacion():
    with pytest.raises(ValueError):
        Simulacion([])


def test_el_dia_del_prestamo_es_mitad_de_la_otra_persona(monkeypatch):
    monkeypatch.setattr(sim, "P_IMPOSTOR", 1.0)
    dia = Simulacion([10], n=1)._prestado(10, 0.0)
    assert len(dia) == 10
    assert dia.count("medio") == 5
    assert [sim.ajenas(n) for n in (1, 3, 7, 10)] == [0, 2, 4, 5]


def test_el_prestamo_cuenta_en_la_regla_a_y_no_en_la_b(monkeypatch):
    # El dueño nunca pide PIN; a la otra persona, siempre: los días 2 a 5
    # prestados quedan en 50 %.
    monkeypatch.setattr(sim, "P_IMPOSTOR", 1.0)
    r = Simulacion([10], n=200).prestamo(0.0, 4)
    assert r == {"sin_prestar": 0.0, "cuenta": 100.0, "no_cuenta": 0.0}


def test_sin_prestamo_las_reglas_dan_lo_mismo():
    r = Simulacion([10, 3, 20], n=500).prestamo(0.15, 0)
    assert r["sin_prestar"] == r["cuenta"] == r["no_cuenta"] > 0


def test_un_cambio_real_desde_el_dia_2():
    s = Simulacion([10], n=100)
    assert s.molestia(0.0, 1.0, 0.0) == {"cuenta": 100.0, "no_cuenta": 100.0}
    assert s.molestia(1.0, 0.0, 0.0) == {"cuenta": 0.0, "no_cuenta": 0.0}
    # En 3 días, el primero es de antes del cambio: quedan dos, no alcanza.
    assert s.molestia(0.0, 1.0, 0.0, total=3) == {"cuenta": 0.0, "no_cuenta": 0.0}


def test_si_siempre_pausa_la_regla_b_no_ve_el_cambio():
    assert Simulacion([10], n=300).molestia(0.0, 1.0, 1.0) == {"cuenta": 100.0, "no_cuenta": 0.0}


def test_sin_pausas_las_dos_reglas_ven_lo_mismo():
    r = Simulacion([10, 3, 20], n=500).molestia(0.05, 0.3, 0.0)
    assert r["cuenta"] == r["no_cuenta"] > 0


def test_el_primer_dia_nunca_se_pausa():
    # Tres días al 100 %: la regla B ve el cambio solo si no pausó ni el 2 ni el 3.
    r = Simulacion([10], n=4000).molestia(1.0, 1.0, 0.5, total=3)
    assert r["cuenta"] == 100.0
    assert 20 < r["no_cuenta"] < 30


def test_sin_prestamo_la_deteccion_es_la_del_supuesto():
    r = Simulacion([10], n=1).contaminacion(0, total=30, veces=300)
    assert r["cuenta"] == r["no_cuenta"]
    assert abs(r["cuenta"] - 100 * sim.P_IMPOSTOR) < 2
    assert r["recalibran"] == 100.0


def test_con_todo_prestado_lo_ajeno_baja_la_deteccion():
    r = Simulacion([10], n=1).contaminacion(30, total=30, veces=100)
    assert r["cuenta"] < r["no_cuenta"]
    assert abs(r["no_cuenta"] - 100 * sim.P_IMPOSTOR) < 3


def test_el_prestamo_puede_caer_en_cualquier_dia():
    r = Simulacion([200], n=1).contaminacion(1, total=1, veces=20)
    assert r["cuenta"] < r["no_cuenta"]


def test_con_pocas_aperturas_no_alcanza_para_recalibrar():
    # 30 días de a lo más 3: nunca los 100 puntajes de `recalibrar`.
    r = Simulacion([3, 2, 1], n=1).contaminacion(2, total=30, veces=50)
    assert r == {"cuenta": None, "no_cuenta": None, "recalibran": 0.0}


def test_recalibra_solo_si_lo_del_dueno_junta_los_100():
    """84 propios y 28 ajenos: con lo ajeno serían 112, pero la decisión L lo deja fuera."""
    r = Simulacion([28], n=1).contaminacion(2, total=4, veces=50)
    assert r == {"cuenta": None, "no_cuenta": None, "recalibran": 0.0}


def test_por_defecto_la_ventana_es_la_del_juicio():
    """30 días: 4 por día juntan 120 puntajes, 3 por día solo 90 (y el juicio tampoco)."""
    assert Simulacion([4], n=1).contaminacion(0, veces=20)["recalibran"] == 100.0
    assert Simulacion([3], n=1).contaminacion(0, veces=20) == {
        "cuenta": None, "no_cuenta": None, "recalibran": 0.0}
    corte = date(2026, 12, 20)
    for por_dia, recalibra in ((3, False), (4, True)):
        mes = [juicio.Evaluacion(corte - timedelta(days=d), False, "activo", 0.5)
               for d in range(1, 31) for _ in range(por_dia)]
        assert (juicio.juzgar(mes, corte).umbrales is not None) is recalibra


def test_cuenta_que_parte_de_las_ventanas_recalibra():
    r = Simulacion([2, 4, 4], n=1).contaminacion(0, veces=400)
    assert 30 < r["recalibran"] < 70  # 30 días: en promedio suman justo 100


# --- El informe y la línea de comandos -------------------------------------------


def test_el_informe_dice_cuando_no_alcanza():
    lineas = sim.informe([3, 2, 1], n=20, veces=5)
    assert lineas[0] == "3 días completos; mediana 2 aperturas críticas; 0 % con 5 o más"
    assert sum("no alcanza" in linea for linea in lineas) == 4


def test_el_informe_con_datos_suficientes_para_30_dias_y_no_para_7():
    lineas = sim.informe([10, 12, 4, 6], n=50, veces=20)
    assert lineas[0] == "4 días completos; mediana 8.0 aperturas críticas; 75 % con 5 o más"
    assert sum("falsa alarma" in linea for linea in lineas) == 4
    siete = lineas.index("\nRecalibración con 7 días (la de antes del 25/11); sin préstamo, 52 %:")
    treinta = lineas.index("\nRecalibración con 30 días (la del juicio); sin préstamo, 52 %:")
    assert all("no alcanza" in linea for linea in lineas[siete + 1:treinta])
    assert not any("no alcanza" in linea for linea in lineas[treinta + 1:])
    assert len(lineas) == treinta + 3


def test_el_informe_mide_los_casos_que_cita_hallazgos():
    """M16 y la decisión L citan estos: 5 % y 15 % de PIN; 1 y 2 días prestados
    en una semana; 2 y 5 en los 30 días del juicio."""
    lineas = sim.informe([30], n=10, veces=2)
    assert "\nDueño con PIN en el 5% de sus aperturas, 5 días:" in lineas
    assert "\nDueño con PIN en el 15% de sus aperturas, 5 días:" in lineas
    siete = lineas.index("\nRecalibración con 7 días (la de antes del 25/11); sin préstamo, 52 %:")
    treinta = lineas.index("\nRecalibración con 30 días (la del juicio); sin préstamo, 52 %:")
    prestados = [linea.split(" prestado")[0].strip() for linea in lineas[siete + 1:]
                 if linea != lineas[treinta]]
    assert prestados == ["1", "2", "2", "5"]
    assert treinta == siete + 3


def test_el_impostor_pasa_el_52_por_ciento():
    """1 - el FAR medio de 48 % del piloto del 02/11, como dice el informe."""
    assert sim.P_IMPOSTOR == pytest.approx(1 - 0.48)


def test_el_informe_cuenta_los_dias_con_5_o_mas():
    assert sim.informe([5, 5, 4, 4], n=10, veces=2)[0] == (
        "4 días completos; mediana 4.5 aperturas críticas; 50 % con 5 o más")


def test_main_lee_los_conteos_de_un_archivo(tmp_path, monkeypatch, capsys):
    archivo = tmp_path / "conteos.txt"
    archivo.write_text("3\n\n2\n1\n", encoding="utf-8")
    monkeypatch.setattr(sim, "informe", lambda conteos: [f"leídos {conteos}"])
    sim.main(["--conteos", str(archivo)])
    assert capsys.readouterr().out == "leídos [3, 2, 1]\n"


def test_main_sin_archivo_lee_las_bases(monkeypatch, capsys):
    monkeypatch.setattr(sim, "conteos_de_las_bases", lambda: [7])
    monkeypatch.setattr(sim, "informe", lambda conteos: [f"leídos {conteos}"])
    sim.main([])
    assert capsys.readouterr().out == "leídos [7]\n"


def test_main_sin_dias_completos(tmp_path):
    archivo = tmp_path / "conteos.txt"
    archivo.write_text("\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="ningún día completo"):
        sim.main(["--conteos", str(archivo)])


def test_main_lee_el_utf8_con_bom_de_powershell(tmp_path, monkeypatch, capsys):
    archivo = tmp_path / "conteos.txt"
    archivo.write_bytes("﻿6\r\n7\r\n12\r\n".encode())
    monkeypatch.setattr(sim, "informe", lambda conteos: [f"leídos {conteos}"])
    sim.main(["--conteos", str(archivo)])
    assert capsys.readouterr().out == "leídos [6, 7, 12]\n"


@pytest.mark.parametrize("contenido", ["6\n7\n".encode("utf-16"), b"6\nseis\n", b"-6\n-7\n",
                                       b"6\n-1\n"])
def test_main_con_un_archivo_que_no_sirve_lo_dice(tmp_path, contenido):
    archivo = tmp_path / "conteos.txt"
    archivo.write_bytes(contenido)
    with pytest.raises(SystemExit, match="un entero no negativo por línea, en UTF-8"):
        sim.main(["--conteos", str(archivo)])


@pytest.mark.parametrize("cual", ["no_existe.txt", "."])
def test_main_con_un_archivo_que_no_se_puede_leer_lo_dice(tmp_path, cual):
    with pytest.raises(SystemExit, match="no se puede leer"):
        sim.main(["--conteos", str(tmp_path / cual)])


def test_main_con_una_ruta_vacia_no_lee_las_bases(monkeypatch):
    monkeypatch.setattr(sim, "conteos_de_las_bases", lambda: pytest.fail("leyó las bases"))
    with pytest.raises(SystemExit, match="no se puede leer"):
        sim.main(["--conteos", ""])


def test_la_ayuda_se_puede_redirigir_a_un_archivo_en_windows(monkeypatch):
    """Con la salida redirigida, Windows escribe en cp1252: el «−» de antes la tumbaba."""
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252"))
    with pytest.raises(SystemExit) as e:
        sim.main(["--help"])
    assert e.value.code == 0


def test_el_informe_se_puede_redirigir_a_un_archivo_en_windows():
    "\n".join(sim.informe([10, 12, 4, 6], n=10, veces=2)).encode("cp1252")
