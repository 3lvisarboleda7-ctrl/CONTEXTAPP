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


def test_texto_modelo_de_la_ficha():
    from test_participantes import con_modelo
    R = rp.pa.resumen_modelos(con_modelo({}))
    assert rp.texto_modelo(rp.pa.modelo_de(R, "P01")) == "modelo elegido: bosque aleatorio LTM, AUC-ROC 0,950 en la prueba"
    assert rp.texto_modelo(rp.pa.modelo_de(R, "P02")) == "sin modelo propio: menos de 20 días y cobertura bajo 70 %"
    assert rp.texto_modelo(rp.pa.modelo_de(R, "P09")) is None
    assert rp.texto_modelo(None) is None


def test_media_y_desviacion_en_el_texto():
    assert rp._pm((0.948, 0.013)) == "0,948 ± 0,013"
    assert rp._pm((0.95, None)) == "0,950"
    assert rp._pm((None, None)) == "—"


def test_motivos_con_mayuscula_solo_al_inicio():
    # str.capitalize() bajaba «LTM» y «AUC-ROC» en la ficha, y la tabla decía «… y Cobertura …».
    assert rp.motivos({"motivo": "menos_de_20_dias;cobertura_inferior_70"}) == \
        "Menos de 20 días y cobertura bajo 70 %"
    assert rp.motivos({"motivo": None}) == "—"
    assert rp.mayuscula_inicial("modelo elegido: bosque aleatorio LTM, AUC-ROC 0,950") == \
        "Modelo elegido: bosque aleatorio LTM, AUC-ROC 0,950"
    assert rp.mayuscula_inicial("") == ""


# ------------------------------------------------- sección del modelo (probador, 01/12)

class _Doc:
    """Guarda lo que seccion_modelo() escribiría en el PDF."""

    def __init__(self):
        self.textos, self.tablas, self.figuras, self.titulos = [], {}, [], []

    def h1(self, t, nueva_pagina=False):
        self.titulos.append(t)

    def h2(self, t, reserva=None):
        self.titulos.append(t)
        self.reservas = getattr(self, "reservas", {}) | {t: reserva}

    def p(self, t, *a, **k):
        self.textos.append(t)

    def tabla(self, titulo, filas, *a, **k):
        self.tablas[titulo] = filas

    def figura(self, ruta, titulo, *a, **k):
        self.figuras.append(titulo)


def _implementacion():
    doc = _Doc()
    rp.seccion_implementacion(doc)
    return doc


def test_la_seccion_de_implementacion_tiene_sus_cuatro_partes():
    doc = _implementacion()
    assert doc.titulos == ["Implementación y mantenimiento", "Puesta en marcha", "Mantenimiento de rutina",
                           "Fallas conocidas y qué hacer", "Al terminar el estudio"]
    assert list(doc.tablas) == ["Pasos para poner el sistema en marcha, en orden", "Qué se hace y cada cuánto",
                                "Las fallas más frecuentes y su solución"]
    fallas = doc.tablas["Las fallas más frecuentes y su solución"]
    assert [f[0] for f in fallas[1:]] == ["Docker Desktop colgado", "Base de la PC en recuperación tras un apagado "
                                          "brusco", "Corte de internet", "Sesión revocada en un celular",
                                          "Un participante deja de enviar", "Eventos rechazados"]
    assert "DLQ" in fallas[-1][1] and "corregir la app" in fallas[-1][2]
    assert "si el evento era inválido, no devolverlo" in fallas[-1][2]
    pasos = doc.tablas["Pasos para poner el sistema en marcha, en orden"]
    assert [f[0][:2] for f in pasos[1:]] == ["1.", "2.", "3.", "4.", "5."]
    assert all(len(f) == len(t[0]) for t in doc.tablas.values() for f in t)


def test_la_cifra_de_fallas_es_la_del_readme_de_infra():
    """Si se agrega una falla a infra/README, el reporte tiene que decir el número nuevo."""
    raiz = Path(__file__).resolve().parents[2]
    texto = (raiz / "infra" / "README.md").read_text(encoding="utf-8")
    tabla = texto.split("## Fallas conocidas y qué hacer", 1)[1].split("\n### ", 1)[0]
    n = sum(1 for linea in tabla.splitlines() if linea.startswith("| **"))
    llamadas = []
    doc = _Doc()
    doc.tabla = lambda titulo, filas, anchos, nota=None, **k: llamadas.append((titulo, anchos, nota))
    rp.seccion_implementacion(doc)
    nota = dict((t, x) for t, _, x in llamadas)["Las fallas más frecuentes y su solución"]
    assert f"las {n} fallas registradas" in nota
    assert all(abs(sum(anchos) - 1) < 1e-9 for _, anchos, _ in llamadas)


def test_los_subtitulos_con_tabla_larga_la_reservan():
    doc = _implementacion()
    assert doc.reservas["Mantenimiento de rutina"] == 10 * rp.cm
    assert doc.reservas["Fallas conocidas y qué hacer"] == 14 * rp.cm


def test_solo_con_la_prueba_de_campo_el_titulo_es_preliminar(tmp_path):
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_corrida"] = []
    doc, _ = _seccion(D, tmp_path)
    assert doc.titulos[0] == "Resultados preliminares del modelo"


def test_el_cuaderno_nombra_la_corrida_como_el_pdf():
    """El cuaderno decía fijo «corrida de control» y «preliminares»: con la oficial contradecía al PDF."""
    cuaderno = json.loads((Path(rp.__file__).parent / "participantes.ipynb").read_text(encoding="utf-8"))
    fuente = " ".join("".join(c["source"]) for c in cuaderno["cells"])
    assert "pa.TITULO_MODELO[R['corrida']]" in fuente and "pa.NOMBRE_CORRIDA[R['corrida']]" in fuente
    assert "corrida de control" not in fuente and "resultados preliminares" not in fuente.lower()


def test_el_subtitulo_reserva_lo_que_se_le_pide():
    doc = rp.Doc(Path("."))
    doc.h2("Con reserva", reserva=14 * rp.cm)
    doc.h2("Sin reserva")
    saltos = [x for x in doc.story if isinstance(x, rp.CondPageBreak)]
    assert [s.height for s in saltos] == [14 * rp.cm, 3.5 * rp.cm]


def test_el_reporte_llama_a_la_seccion_de_implementacion():
    import inspect
    fuente = inspect.getsource(rp.main)
    assert fuente.index("seccion_implementacion(doc)") < fuente.index('doc.h1("Avance frente al plan")')
    assert fuente.index('doc.h1("Validación técnica del sistema"') < fuente.index("seccion_implementacion(doc)")


def _seccion(D, tmp_path):
    doc = _Doc()
    rp.seccion_modelo(doc, D, tmp_path)
    return doc, " ".join(doc.textos)


@pytest.mark.parametrize("corrida, titulo, nombre, indicio", [
    ("control", "Resultados preliminares del modelo", "de la corrida de control", True),
    ("ensayo", "Resultados provisionales del modelo", "del ensayo", True),
    ("oficial", "Resultados del modelo", "de la corrida oficial", False),
])
def test_la_seccion_del_modelo_nombra_su_corrida(tmp_path, corrida, titulo, nombre, indicio):
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_corrida"][0]["corrida"] = corrida
    doc, texto = _seccion(D, tmp_path)
    assert doc.titulos[0] == titulo
    assert f"Estos resultados salen {nombre} sobre el corte" in texto and " de el " not in texto
    assert ("son un indicio y no el resultado del estudio" in texto) is indicio


def test_la_seccion_del_modelo_concuerda_en_numero(tmp_path):
    from test_participantes import con_modelo
    doc, texto = _seccion(con_modelo({}), tmp_path)
    assert "Resultados preliminares del modelo" in doc.titulos
    assert "De 2 candidatos, 1 cumple la regla de validez (P01)" in texto
    assert "«Fui yo» 1 vez." in texto and "1 veces" not in texto
    assert "Hubo 13 evaluaciones" in texto and "en 1 se pidió el PIN" in texto
    D = con_modelo({})
    for v in D["modelos_validez"]:
        v["valido"] = False
    D["campo_dia"] = D["campo_dia"][:1]
    D["campo_respuestas"] = [{"fui_yo": True, "n": 2}]
    _, texto = _seccion(D, tmp_path)
    assert "ninguno cumple la regla de validez" in texto and "(ninguno)" not in texto
    assert "Hubo 5 evaluaciones" in texto and "«Fui yo» 2 veces" in texto
    D["campo_dia"] = [{**D["campo_dia"][0], "n": 1}]
    _, texto = _seccion(D, tmp_path)
    assert "Hubo 1 evaluación de" in texto


def test_h1_no_se_da_por_apoyada_si_el_lugar_empeora(tmp_path):
    from test_participantes import con_modelo
    _, texto = _seccion(con_modelo({}), tmp_path)
    assert "Va en la dirección de H1" in texto and "(+0,240)" in texto
    D = con_modelo({})
    for r in D["modelos_metricas"]:
        if r["grupo"] == "LT":
            r["auc_roc"] = 0.5
    _, texto = _seccion(D, tmp_path)
    assert "Va en la dirección de H1" not in texto
    assert "No apoya H1" in texto and "(−0,200)" in texto
    assert "No muestra diferencia" in rp.texto_h1("bosque", {"T": 0.7, "LT": 0.7}, {"T": 0.6, "LT": 0.6})


def test_las_siglas_del_algoritmo_no_bajan(tmp_path):
    from test_participantes import con_modelo
    D = con_modelo({})
    for k in ("modelos_metricas", "modelos_seleccion"):
        for r in D[k]:
            r["algoritmo"] = {"bosque": "mlp", "knn": "isolation_forest"}[r["algoritmo"]]
    R = rp.pa.resumen_modelos(D)
    assert rp.texto_modelo(rp.pa.modelo_de(R, "P01")).startswith("modelo elegido: MLP LTM,")
    _, texto = _seccion(D, tmp_path)
    assert "el mejor algoritmo, MLP," in texto
    assert rp.en_frase("knn") == "kNN" and rp.en_frase("algo_nuevo") == "algo nuevo"


def test_los_motivos_de_ml_salen_sin_guion_bajo():
    assert rp.motivos({"motivo": "sin_inicio_oficial;retirado"}) == "Sin inicio oficial y se retiró"
    assert rp.motivos({"motivo": "sin_cobertura_exportada"}) == "Sin cobertura exportada"
    assert "_" not in rp.motivos({"motivo": "un_motivo_nuevo"})


def test_un_valido_sin_modelo_elegido_no_tiene_linea_en_la_ficha():
    assert rp.texto_modelo({"elegido": None, "validez": {"valido": True, "motivo": "cumple"}}) is None


def test_la_tabla_del_modelo_elegido_pone_cada_tasa_en_su_columna(tmp_path):
    from test_participantes import con_modelo
    doc, _ = _seccion(con_modelo({}), tmp_path)
    filas = doc.tablas["Modelo elegido para cada dueño válido, en la prueba"]
    fila = dict(zip(filas[0], filas[1]))
    assert (fila["PIN al dueño"], fila["Impostor sin PIN"]) == ("13,0 %", "9,0 %")
    assert fila["Modelo"] == "Bosque aleatorio LTM" and fila["Umbrales medio / alto"] == "0,600 / 0,780"


def test_una_corrida_exploratoria_se_dice(tmp_path):
    from test_participantes import con_modelo
    D = con_modelo({})
    _, texto = _seccion(D, tmp_path)
    assert "exploratoria" not in texto
    D["modelos_corrida"][0]["estado_muestra"] = "exploratorio"
    doc, texto = _seccion(D, tmp_path)
    assert "Es una corrida exploratoria" in texto


def test_sin_corrida_ni_campo_no_hay_seccion(tmp_path):
    doc = _Doc()
    assert rp.seccion_modelo(doc, {}, tmp_path) is None
    assert doc.titulos == [] and doc.textos == []


def test_main_pone_la_seccion_y_la_linea_del_modelo_en_la_ficha(tmp_path, monkeypatch):
    from test_participantes import escenario
    vistos = []
    real_figura = rp.Doc.figura

    def figura(self, ruta, titulo, nota_txt=None, *a, **k):
        vistos.append((titulo, nota_txt or ""))
        return real_figura(self, ruta, titulo, nota_txt, *a, **k)

    monkeypatch.setattr(rp.Doc, "figura", figura)
    datos = tmp_path / "datos.json"
    datos.write_text(json.dumps(escenario("normal")), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["reporte.py", str(datos), str(Path(rp.__file__).resolve().parents[2]),
                                      str(tmp_path / "r.pdf")])
    rp.main()
    titulos = [t for t, _ in vistos]
    assert "AUC-ROC por algoritmo y grupo de variables" in titulos
    ficha = next(n for t, n in vistos if t == "Ficha de P01")
    assert "modelo elegido: bosque aleatorio LTM, AUC-ROC 0,950 en la prueba" in ficha


# ------------------------------------------------- índice y método (01/12)

def _features():
    """ml/contextapp_ml/features.py sin instalar ml/: solo usa la biblioteca estándar y geo.py."""
    raiz_ml = Path(__file__).resolve().parents[2] / "ml"
    if str(raiz_ml) not in sys.path:
        sys.path.insert(0, str(raiz_ml))
    from contextapp_ml import features
    return features


def test_las_variables_del_reporte_son_las_del_modelo():
    f = _features()
    nombres = []
    for _, nombre, _, _ in rp.VARIABLES:
        for parte in nombre.split(", "):
            parte = parte.split(" (")[0]
            if "<categoría>" in parte:
                nombres += [parte.replace("<categoría>", c) for c in f.CATEGORIAS]
            elif "<actividad>" in parte:
                nombres += [parte.replace("<actividad>", a) for a in f.ACTIVIDADES]
            else:
                nombres.append(parte)
    assert nombres == f.nombres("LTM")
    # Los conteos de la tabla de grupos son los del modelo.
    assert [int(fila[2]) for fila in rp.GRUPOS_VARIABLES[1:]] == [len(f.nombres(g)) for g in ("T", "LT", "LTM")]


def test_el_nombre_de_una_variable_se_escapa_y_se_corta_en_un_guion_bajo():
    assert rp.nombre_variable("cat_<categoría> (14)") == "cat_&lt;categoría&gt; (14)"
    assert rp.nombre_variable("log_segundos_desde_desbloqueo") == "log_segundos_desde_<br/>desbloqueo"
    assert rp.nombre_variable("frecuencia_franja_lugar") == "frecuencia_franja_<br/>lugar"
    assert rp.nombre_variable("es_habil") == "es_habil"
    for n in ("log_segundos_desde_desbloqueo", "a_b_c_d_e_f_g_h_i_j_k_l_m_n_o_p"):
        assert rp.nombre_variable(n).replace("<br/>", "") == n


def test_el_indice_toma_solo_los_titulos_de_seccion(tmp_path):
    from reportlab.platypus import Paragraph
    from reportlab.platypus.tableofcontents import TableOfContents

    toc = TableOfContents(levelStyles=[rp.indice_1, rp.indice_2])
    historia = [Paragraph("Resumen en cifras", rp.h2),  # con el estilo h2, pero no es una sección
                rp.titulo_de_seccion("Método", rp.h1, 0), rp.titulo_de_seccion("Variables", rp.h2, 1),
                toc]
    rp.Documento(str(tmp_path / "i.pdf")).multiBuild(historia)
    assert [(nivel, texto) for nivel, texto, *_ in toc._entries] == [(0, "Método"), (1, "Variables")]
    assert all(pagina == 1 for _, _, pagina, *_ in toc._entries)


def test_el_metodo_trae_grupos_variables_algoritmos_y_metricas(tmp_path, monkeypatch):
    from test_participantes import escenario
    titulos, indices = [], []
    real = rp.Doc.tabla

    def tabla(self, titulo, filas, *a, **k):
        titulos.append(titulo)
        return real(self, titulo, filas, *a, **k)

    class Indice(rp.TableOfContents):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            indices.append(self)

    monkeypatch.setattr(rp.Doc, "tabla", tabla)
    monkeypatch.setattr(rp, "TableOfContents", Indice)
    datos = tmp_path / "datos.json"
    datos.write_text(json.dumps(escenario("normal")), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["reporte.py", str(datos), str(Path(rp.__file__).resolve().parents[2]),
                                      str(tmp_path / "r.pdf")])
    rp.main()
    for t in ("Grupos de variables de la ablación de H1", "Especificación de las variables del modelo",
              "Algoritmos que se comparan", "Métricas de evaluación"):
        assert t in titulos
    assert (tmp_path / "r.pdf").stat().st_size > 0
    # El índice del reporte real: está, se resolvió (multiBuild) y tiene secciones y subsecciones.
    assert len(indices) == 1
    entradas = [(nivel, texto) for nivel, texto, *_ in indices[0]._entries]
    assert (0, "Introducción") in entradas and (1, "Diseño del estudio y muestra") in entradas
    assert len(entradas) >= 20 and all(pagina > 0 for _, _, pagina, *_ in indices[0]._entries)


def test_ningun_algoritmo_se_da_por_ganador_en_el_metodo():
    # El ganador lo dicen los datos (resumen_modelos), no un texto fijo: si gana otro, el PDF se contradecía.
    assert not any("mejor" in celda.lower() for fila in rp.ALGORITMOS_DETALLE[1:] for celda in fila)


def test_un_subtitulo_antes_de_cualquier_seccion_no_rompe_el_indice(tmp_path):
    from reportlab.platypus.tableofcontents import TableOfContents

    toc = TableOfContents(levelStyles=[rp.indice_1, rp.indice_2])
    rp.Documento(str(tmp_path / "i.pdf")).multiBuild(
        [toc, rp.titulo_de_seccion("Sub", rp.h2, 1), rp.titulo_de_seccion("Sec", rp.h1, 0)])
    assert [texto for _, texto, *_ in toc._entries] == ["Sub", "Sec"]


def test_el_corte_de_nombres_en_sus_bordes():
    assert rp.nombre_variable("x" * 20 + "_y") == "x" * 20 + "_y"  # 22 caracteres: entra justo
    assert rp.nombre_variable("x" * 21 + "_y") == "x" * 21 + "_<br/>y"
    assert rp.nombre_variable("a" * 30 + "_b") == "a" * 30 + "_<br/>b"  # el primer trozo ya es largo


def test_los_conteos_del_texto_son_los_del_modelo():
    import re

    f = _features()
    conteos = {nombre: int(re.search(r"\((\d+)\)", nombre).group(1))
               for _, nombre, _, _ in rp.VARIABLES if "(" in nombre}
    assert conteos == {"cat_<categoría> (14)": len(f.CATEGORIAS), "ant_<categoría> (14)": len(f.CATEGORIAS),
                       "mov_<actividad> (4)": len(f.ACTIVIDADES)}
    partes = [[int(x) for x in re.findall(r"\((\d+)\)", fila[1])] for fila in rp.GRUPOS_VARIABLES[1:]]
    assert partes == [[len(f._nombres_tiempo()), len(f._nombres_app())], [len(f._nombres_ubicacion())],
                      [len(f._nombres_movimiento())]]


def test_el_parrafo_del_aporte_sigue_a_las_cifras():
    from test_participantes import con_modelo
    D = con_modelo({})
    I = rp.pa.resumen_importancia(D, rp.pa.resumen_modelos(D))
    texto = rp.texto_importancia(I)
    assert "las de lugar, 0,350, las de tiempo y aplicación, 0,040 y las de movimiento, 0,010" in texto
    assert "«distancia a su historial de ubicaciones» (0,120)" in texto
    assert "De las 4 variables, 1 casi no aporta (menos" in texto
    I["sin_aporte"] = 2
    assert "2 casi no aportan" in rp.texto_importancia(I)


def test_la_seccion_del_modelo_trae_el_aporte(tmp_path):
    from test_participantes import con_modelo
    doc, texto = _seccion(con_modelo({}), tmp_path)
    assert "Aporte de cada variable al modelo elegido" in doc.figuras
    D = con_modelo({})
    D["modelos_importancias"] = []
    doc, _ = _seccion(D, tmp_path)
    assert "Aporte de cada variable al modelo elegido" not in doc.figuras



def test_el_umbral_de_casi_no_aporta_es_el_del_texto():
    # F1: el texto decía «menos de 0,001» y se contaba con 0,0005.
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_importancias"] += [{**D["modelos_importancias"][3], "variable": v, "caida_auc_media": m}
                                  for v, m in (("es_habil", 0.0008), ("dia_sin", 0.0012))]
    I = rp.pa.resumen_importancia(D, rp.pa.resumen_modelos(D))
    assert I["sin_aporte"] == 2  # cat_banca (0) y es_habil (0,0008); dia_sin (0,0012) sí aporta
    assert "De las 6 variables, 2 casi no aportan (menos de 0,001)" in rp.texto_importancia(I)


def test_con_una_sola_variable_el_texto_concuerda():
    I = {"bloques": [("L", 0.3, 1)], "variables": [{"etiqueta": "Algo", "caida": 0.3}], "sin_aporte": 0,
         "total": 1}
    assert "De la única variable, 0 casi no aportan" in rp.texto_importancia(I)


def test_sin_bloques_no_hay_figura_del_aporte(tmp_path):
    doc = _Doc()
    rp.seccion_importancia(doc, {"bloques": [], "variables": [{"etiqueta": "x", "bloque": "T", "caida": 0.1}],
                                 "sin_aporte": 0, "total": 1}, tmp_path, "los dueños válidos")
    assert doc.figuras == [] and doc.textos == []


def test_la_matriz_de_confusion_cuenta_aperturas_al_umbral_de_la_app():
    # Mutación: cruzar FAR y FRR, o usar n_otros para el dueño, cambia las cuentas.
    e = {"codigo": "P04", "prueba": {"frr_medio": 0.13, "far_medio": 0.094, "n_dueno": 2345, "n_otros": 14225}}
    cabeza, fila = rp.filas_errores([e])
    assert cabeza[1] == "Al dueño se le pediría el PIN" and cabeza[4] == "Otra persona entra sin PIN"
    assert fila == ["P04", "305 de 2 345<br/>(13,0 %)", "2 040 de 2 345<br/>(87,0 %)",
                    "12 888 de 14 225<br/>(90,6 %)", "1 337 de 14 225<br/>(9,4 %)"]


def test_la_matriz_de_confusion_sin_datos_no_inventa_cifras():
    # Un elegido sin prueba, o con una tasa o un conteo que falta, deja «—», no un 0.
    faltan = [{"codigo": "P02", "prueba": None},
              {"codigo": "P21", "prueba": {"frr_medio": None, "far_medio": 0.2, "n_dueno": 10, "n_otros": 0}}]
    _, sin_prueba, sin_tasa = rp.filas_errores(faltan)
    assert sin_prueba == ["P02", "—", "—", "—", "—"]
    assert sin_tasa == ["P21", "—", "—", "—", "—"]
    assert rp.filas_errores([]) == [rp.filas_errores([])[0]]


def test_los_grupos_dicen_que_la_app_esta_en_t():
    # El profesor (01/12) no encontraba la aplicación en «T, LT y LTM».
    assert set(rp.ETIQUETAS_GRUPO) == set(rp.pa.GRUPOS)
    assert "app" in rp.ETIQUETAS_GRUPO["T"]
    assert "aplicación" in rp.GRUPOS_VARIABLES[1][0] and "aplicación" in rp.GRUPOS_VARIABLES[1][1]


def test_cada_par_de_la_matriz_suma_el_total():
    # Mutación: redondear el complemento por su cuenta da 2 + 2 de 3 con una tasa de 0,5.
    e = {"codigo": "P01", "prueba": {"frr_medio": 0.5, "far_medio": 0.5, "n_dueno": 3, "n_otros": 5}}
    _, (_, pin, directo, frenado, pasa) = rp.filas_errores([e])
    def cuenta(celda: str) -> int:
        return int(celda.split(" de ")[0])

    assert cuenta(pin) + cuenta(directo) == 3
    assert cuenta(frenado) + cuenta(pasa) == 5


def test_el_porcentaje_sale_de_lo_contado():
    # Mutación: usar la tasa y no k/n da «(50,0 %)» junto a «2 de 3».
    assert rp._partir(0.5, 3) == ("2 de 3<br/>(66,7 %)", "1 de 3<br/>(33,3 %)")


def test_la_seccion_lleva_la_matriz_y_los_rotulos_nuevos(tmp_path, monkeypatch):
    # Mutaciones: pasar list(pa.GRUPOS) a las figuras, o una lista vacía a la matriz.
    from test_participantes import con_modelo
    vistos = {}
    for nombre in ("calor_modelos", "h1_barras"):
        original = getattr(rp.g, nombre)

        def espia(*a, _n=nombre, _o=original, **k):
            vistos[_n] = a
            return _o(*a, **k)

        monkeypatch.setattr(rp.g, nombre, espia)
    doc, _ = _seccion(con_modelo({}), tmp_path)
    esperadas = [rp.ETIQUETAS_GRUPO[x] for x in rp.pa.GRUPOS]
    assert vistos["calor_modelos"][1] == esperadas and vistos["h1_barras"][0] == esperadas
    matriz = doc.tablas["Matriz de confusión al umbral de la app, en la prueba"]
    assert len(matriz) == 1 + len(rp.pa.resumen_modelos(con_modelo({}))["elegidos"]) and matriz[1][0] == "P01"
