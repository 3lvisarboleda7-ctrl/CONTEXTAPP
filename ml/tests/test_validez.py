"""Bordes de M3 y paso de la cobertura SQL al filtro del evaluador."""

import sqlite3
from datetime import date, timedelta

import pandas as pd
import pytest

from contextapp_ml import evaluar, extraccion, limpieza, validez

INICIO = date(2026, 11, 3)


def tablas(dias=28, ventanas=72):
    return {
        "participantes": pd.DataFrame({
            "participante_id": ["ficticio"], "codigo": ["F01"],
            "inicio_recoleccion": [pd.Timestamp("2026-11-04 00:55Z")],
        }),
        # Una sola apertura no mide la cobertura; la miden todos los eventos de calidad.
        "usos": pd.DataFrame({
            "participante_id": ["ficticio"], "codigo": ["F01"], "origen": ["real"],
        }),
        "cobertura": pd.DataFrame({
            "participante_id": ["ficticio"] * dias,
            "dia": [INICIO + timedelta(days=i) for i in range(dias)],
            "ventanas": [ventanas] * dias, "eventos": [ventanas] * dias,
        }),
    }


@pytest.mark.parametrize("dias,ventanas,ajuste,esperado", [
    (28, 72, 0, True), (21, 96, 0, True), (19, 96, 0, False), (28, 72, -1, False), (30, 96, 0, True),
])
def test_dias_y_porcentaje_son_dos_condiciones_y_el_limite_es_inclusivo(
    dias, ventanas, ajuste, esperado
):
    datos = tablas(dias, ventanas)
    datos["cobertura"].loc[0, "ventanas"] += ajuste
    r = validez.participantes(datos).iloc[0]
    assert bool(r.valido) is esperado
    assert r.dias_con_datos == dias
    assert r.ventanas_esperadas == 2880
    assert r.cobertura == pytest.approx((dias * ventanas + ajuste) / 2880)


def test_la_ventana_son_treinta_dias_locales_desde_el_inicio_oficial():
    datos = tablas(28, 72)
    datos["cobertura"].loc[0, "ventanas"] -= 1  # 2015 de 2880
    extra = datos["cobertura"].iloc[[0]].copy()
    # Estos tres días no pueden rescatar a quien no llega dentro del periodo.
    extras = pd.concat([extra.assign(dia=INICIO + timedelta(days=i))
                        for i in (-1, 30, 31)], ignore_index=True)
    datos["cobertura"] = pd.concat([datos["cobertura"], extras], ignore_index=True)
    r = validez.participantes(datos).iloc[0]
    assert r.inicio_ventana == pd.Timestamp("2026-11-03", tz="America/Lima")
    assert r.fin_ventana_exclusivo == pd.Timestamp("2026-12-03", tz="America/Lima")
    assert r.dias_con_datos == 28
    assert not r.valido
    datos["cobertura"] = pd.concat([
        datos["cobertura"], extra.assign(dia=INICIO + timedelta(days=29))
    ], ignore_index=True)
    assert validez.participantes(datos).iloc[0].valido


@pytest.mark.parametrize("faltante", ["participantes", "columna_inicio", "inicio_nulo", "cobertura"])
def test_sin_evidencia_no_se_infiere_la_validez_de_los_usos(faltante):
    datos = tablas()
    if faltante in ("participantes", "cobertura"):
        del datos[faltante]
    elif faltante == "columna_inicio":
        datos["participantes"] = datos["participantes"].drop(columns="inicio_recoleccion")
    else:
        datos["participantes"]["inicio_recoleccion"] = pd.NaT
    r = validez.participantes(datos).iloc[0]
    assert not r.valido
    assert ("sin_cobertura_exportada" if faltante == "cobertura" else "sin_inicio_oficial") in r.motivo
    assert pd.isna(r.cobertura)


@pytest.mark.parametrize("valor", [-1, 97, 1.5, None])
def test_un_conteo_diario_invalido_se_rechaza(valor):
    datos = tablas()
    datos["cobertura"]["ventanas"] = datos["cobertura"]["ventanas"].astype(object)
    datos["cobertura"].loc[0, "ventanas"] = valor
    with pytest.raises(ValueError, match="entero entre 0 y 96"):
        validez.participantes(datos)


def test_los_dias_duplicados_no_inflan_el_conteo():
    datos = tablas()
    datos["cobertura"] = pd.concat([datos["cobertura"], datos["cobertura"].iloc[[0]]])
    with pytest.raises(ValueError, match="duplicadas"):
        validez.participantes(datos)


def test_dias_sin_ventanas_no_son_dias_con_datos_y_una_tabla_vacia_no_es_validez():
    datos = tablas(30, 96)
    datos["cobertura"].loc[:10, "ventanas"] = 0  # quedan 19
    assert not validez.participantes(datos).iloc[0].valido
    datos["cobertura"] = datos["cobertura"].iloc[:0]
    r = validez.participantes(datos).iloc[0]
    assert not r.valido
    assert (r.dias_con_datos, r.ventanas_cubiertas, r.cobertura) == (0, 0, 0)


def test_una_persona_retirada_no_se_evalua_aunque_tenga_cobertura():
    datos = tablas()
    datos["participantes"]["retirado_en"] = pd.Timestamp("2026-12-04T00:00Z")
    r = validez.participantes(datos).iloc[0]
    assert not r.valido and r.motivo == "retirado"


def test_el_evaluador_filtra_duenos_y_conserva_los_impostores_del_plan(monkeypatch):
    datos = tablas()
    otra = tablas(19, 96)
    for n in datos:
        datos[n] = pd.concat([datos[n], otra[n].assign(participante_id="insuficiente")],
                             ignore_index=True)
    # La cobertura de una tercera cuenta de prueba no la convierte en dueño real.
    datos["usos"] = pd.concat([
        datos["usos"], datos["usos"].iloc[[0]].assign(participante_id="prueba", origen="prueba")
    ])
    llamados = []

    def evaluar_falso(recibidas, pid, grupo, **kw):
        assert recibidas is datos, "los impostores no se quitan del conjunto de entrada"
        llamados.append(pid)
        return pd.DataFrame({"codigo": ["F01"], "grupo": [grupo], "error": ["ensayo"]})

    monkeypatch.setattr(evaluar, "evaluar_dueno", evaluar_falso)
    resultado = evaluar.evaluar_todos(datos)
    assert llamados == ["ficticio"]
    assert resultado["estado_muestra"].tolist() == ["validez_plan"]


def test_exploratorio_es_explicito_y_no_certifica_validez(monkeypatch):
    datos = tablas()
    del datos["cobertura"]
    monkeypatch.setattr(evaluar, "evaluar_dueno", lambda *a, **kw: pd.DataFrame({"codigo": ["F01"]}))
    assert evaluar.evaluar_todos(datos).empty
    r = evaluar.evaluar_todos(datos, exploratorio=True)
    assert r["estado_muestra"].tolist() == ["exploratorio"]
    assert evaluar.resumen(evaluar.evaluar_todos(datos)).empty


def test_seleccion_del_grupo_no_evaluar_a_quien_sigue_recolectando(monkeypatch):
    datos = tablas()
    otra = tablas()
    for nombre in datos:
        agregado = otra[nombre].assign(participante_id="grupo_posterior")
        if "codigo" in agregado:
            agregado["codigo"] = "F02"
        datos[nombre] = pd.concat([datos[nombre], agregado], ignore_index=True)
    llamados = []

    def evaluar_falso(recibidas, pid, *a, **kw):
        assert set(recibidas["usos"]["participante_id"]) == {"ficticio", "grupo_posterior"}
        llamados.append(pid)
        return pd.DataFrame({"codigo": ["F01"]})

    monkeypatch.setattr(evaluar, "evaluar_dueno", evaluar_falso)
    evaluar.evaluar_todos(datos, codigos=["F01"])
    assert llamados == ["ficticio"]


@pytest.mark.parametrize("codigos", [[], ["NO_EXISTE"]])
def test_un_codigo_erroneo_o_una_lista_vacia_se_rechaza(codigos):
    with pytest.raises(ValueError, match="códigos|Códigos"):
        validez.seleccionar(validez.participantes(tablas()), codigos)


def test_cobertura_de_sql_a_parquet_y_filtro(tmp_path):
    datos = tablas()
    # Ejecuta la consulta real (SELECT portable) contra tablas sintéticas locales.
    # No utiliza ni modifica la PC del equipo ni un proyecto de Supabase.
    with sqlite3.connect(":memory:") as con:
        con.execute("attach database ':memory:' as calidad")
        con.execute("create table calidad.cobertura_diaria "
                    "(participante text, dia date, ventanas integer, eventos integer)")
        con.executemany("insert into calidad.cobertura_diaria values (?, ?, ?, ?)", [
            ("ficticio", str(INICIO + timedelta(days=i)), 72, 72) for i in range(28)
        ])
        datos["cobertura"] = pd.read_sql_query(extraccion.CONSULTAS_PC["cobertura"], con)
    # Aquí se ensaya la ruta de persistencia; las aperturas del caso son deliberadamente mínimas.
    del datos["usos"]
    extraccion.guardar(extraccion.normalizar(datos), tmp_path)
    leidas = extraccion.leer(tmp_path)
    leidas["usos"] = tablas()["usos"]
    r = validez.participantes(leidas).iloc[0]
    assert r.valido
    assert (r.codigo, r.dias_con_datos, r.ventanas_cubiertas) == ("F01", 28, 2016)


@pytest.mark.parametrize("exploratorio", [False, True])
def test_cli_separa_reportes_y_no_escribe_uuid(tmp_path, monkeypatch, capsys, exploratorio):
    datos = tablas()
    monkeypatch.setattr(extraccion, "leer", lambda *a: datos)
    monkeypatch.setattr(limpieza, "limpiar", lambda t: t)
    monkeypatch.setattr(evaluar, "evaluar_dueno", lambda *a, **kw: pd.DataFrame({"codigo": ["F01"]}))
    argumentos = ["evaluar", "--salida", str(tmp_path), "--codigos", "F01"]
    argumentos += ["--exploratorio"] if exploratorio else []
    monkeypatch.setattr("sys.argv", argumentos)
    evaluar.main()
    prefijo = "exploratorio_" if exploratorio else ""
    assert {p.name for p in tmp_path.iterdir()} == {
        f"{prefijo}{n}_LTM.csv" for n in ("validez", "metricas", "resumen")
    }
    informe = (tmp_path / f"{prefijo}validez_LTM.csv").read_text(encoding="utf8")
    assert "ficticio" not in informe and "participante_id" not in informe
    assert "F01" in informe
    assert ("EXPLORATORIO" in capsys.readouterr().out) is exploratorio


def test_sin_duenos_reales_el_informe_y_la_evaluacion_quedan_vacios():
    datos = tablas()
    datos["usos"]["origen"] = "prueba"
    assert validez.participantes(datos).empty
    assert evaluar.evaluar_todos(datos).empty


# --- Regla del #169 (25/11): 20 días, y el 70 % de los días que cada uno tuvo.


def desde(inicio, dias, ventanas=96):
    datos = tablas(0)
    datos["participantes"]["inicio_recoleccion"] = [pd.Timestamp(f"{inicio} 10:00", tz="America/Lima")]
    datos["cobertura"] = pd.DataFrame({
        "participante_id": ["ficticio"] * dias,
        "dia": [date.fromisoformat(inicio) + timedelta(days=i) for i in range(dias)],
        "ventanas": [ventanas] * dias})
    return datos


def test_veinte_dias_bastan_y_diecinueve_no():
    """Del 13/11 al 02/12 hay justo 20 días: el máximo de quien empezó ahí."""
    r = validez.participantes(desde("2026-11-13", 20)).iloc[0]
    assert r.valido and r.motivo == "cumple"
    assert r.ventanas_esperadas == 20 * 96 and r.cobertura == 1
    assert r.fin_ventana_exclusivo == pd.Timestamp("2026-12-03", tz="America/Lima")
    r = validez.participantes(desde("2026-11-14", 25)).iloc[0]
    assert not r.valido and r.dias_con_datos == 19
    assert r.motivo == "menos_de_20_dias"


def test_el_70_por_ciento_es_sobre_los_dias_que_tuvo():
    # Del 10/11 al 02/12: 23 días, 2208 ventanas. 68 por día son el 70,8 %.
    assert validez.participantes(desde("2026-11-10", 23, 68)).iloc[0].valido
    r = validez.participantes(desde("2026-11-10", 23, 67)).iloc[0]  # 69,8 %
    assert not r.valido and r.motivo == "cobertura_inferior_70"


def test_quien_termino_su_dia_30_antes_del_tope_no_suma_dias():
    r = validez.participantes(desde("2026-10-30", 34)).iloc[0]
    assert r.dias_con_datos == 30
    assert r.fin_ventana_exclusivo == pd.Timestamp("2026-11-29", tz="America/Lima")


def test_un_corte_preliminar_no_cuenta_los_dias_que_faltan():
    datos = desde("2026-11-03", 22)
    assert validez.participantes(datos).iloc[0].cobertura == pytest.approx(22 / 30)
    r = validez.participantes(datos, corte=date(2026, 11, 25)).iloc[0]
    assert r.valido and r.cobertura == 1 and r.ventanas_esperadas == 22 * 96
    # El día del corte no cuenta, aunque la tabla lo traiga.
    r = validez.participantes(desde("2026-11-03", 25), corte=date(2026, 11, 25)).iloc[0]
    assert r.dias_con_datos == 22 and r.cobertura == 1
    # Un corte posterior al tope no agrega días.
    r = validez.participantes(datos, corte=date(2026, 12, 20)).iloc[0]
    assert r.fin_ventana_exclusivo == pd.Timestamp("2026-12-03", tz="America/Lima")


@pytest.mark.parametrize("corte", ["2026-11-20", "2026-11-18"])
def test_quien_empieza_el_dia_del_corte_o_despues_no_es_valido(corte):
    r = validez.participantes(desde("2026-11-20", 5), corte=date.fromisoformat(corte)).iloc[0]
    assert not r.valido and "menos_de_20_dias" in r.motivo
    assert r.dias_con_datos == 0 and r.ventanas_esperadas == 0 and pd.isna(r.cobertura)


@pytest.mark.parametrize("dias,ventanas,esperado", [
    (28, 72, True), (27, 96, False), (28, 71, False), (30, 96, True)])
def test_el_informe_dice_quien_cumple_la_regla_original(dias, ventanas, esperado):
    datos = tablas(dias, ventanas)
    assert bool(validez.participantes(datos).iloc[0].cumple_original) is esperado
    datos["participantes"]["retirado_en"] = pd.Timestamp("2026-12-04T00:00Z")
    assert not validez.participantes(datos).iloc[0].cumple_original


def test_la_original_es_sobre_30_dias_aunque_el_periodo_sea_mas_corto():
    # 28 días llenos de los que tuvo, con 66 ventanas: 70 % de 28, no de 30.
    r = validez.participantes(desde("2026-11-05", 28, 68)).iloc[0]
    assert r.valido and not r.cumple_original
    assert validez.participantes(desde("2026-11-05", 28, 72)).iloc[0].cumple_original


def test_sin_evidencia_tampoco_cumple_la_original():
    datos = tablas(30, 96)
    del datos["cobertura"]
    assert not validez.participantes(datos).iloc[0].cumple_original


def test_el_evaluador_usa_el_corte(monkeypatch):
    monkeypatch.setattr(evaluar, "evaluar_dueno", lambda *a, **kw: pd.DataFrame({"codigo": ["F01"]}))
    datos = desde("2026-11-03", 22, 68)  # 70,8 % de 22 días; 51,9 % de 30
    assert evaluar.evaluar_todos(datos).empty
    assert len(evaluar.evaluar_todos(datos, corte=date(2026, 11, 25))) == 1


def test_un_corte_posterior_al_tope_no_agrega_dias():
    """Quien empezó el 13/11 llegaría a su día 30 el 12/12: el tope es el 02/12."""
    r = validez.participantes(desde("2026-11-13", 30), corte=date(2026, 12, 20)).iloc[0]
    assert r.dias_con_datos == 20
    assert r.fin_ventana_exclusivo == pd.Timestamp("2026-12-03", tz="America/Lima")


@pytest.mark.parametrize("corte,esperadas,valido,dueno", [
    ("2026-11-25", 23 * 96, True, 1), ("2026-12-03", 30 * 96, False, 0), (None, 30 * 96, False, 0)])
def test_la_cli_de_evaluar_aplica_el_corte_como_el_pipeline(
    tmp_path, monkeypatch, corte, esperadas, valido, dueno
):
    from test_pipeline import tablas as sinteticas

    t = sinteticas(dias=30)  # hay datos después del corte: no deben entrar
    t["cobertura"] = t["cobertura"].groupby("participante_id").head(23).assign(ventanas=68)
    monkeypatch.setattr(extraccion, "leer", lambda *a: t)
    salida = tmp_path / "r"
    monkeypatch.setattr("sys.argv", ["evaluar", "--salida", str(salida), "--codigos", "P01",
                                     "--grupo", "T"] + (["--corte", corte] if corte else []))
    vistos = []
    original = evaluar.evaluar_dueno

    def observar(tablas_, pid, grupo, **kw):
        vistos.append(tablas_["usos"]["abierta_en"].max())
        return original(tablas_, pid, grupo, algoritmos=("knn",))

    monkeypatch.setattr(evaluar, "evaluar_dueno", observar)
    evaluar.main()
    r = pd.read_csv(salida / "validez_T.csv").iloc[0]
    assert r.ventanas_esperadas == esperadas and bool(r.valido) is valido
    assert len(vistos) == dueno
    assert all(v < pd.Timestamp("2026-11-25", tz="America/Lima") for v in vistos)
