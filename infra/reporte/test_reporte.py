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
                                          "Un participante deja de enviar", "Eventos rechazados",
                                          "La app no avisa de una versión nueva",
                                          "El launcher se cierra por falta de memoria",
                                          "Sin un punto de GPS reciente"]
    rechazados = fallas[6]
    assert "DLQ" in rechazados[1] and "corregir la app" in rechazados[2]
    assert "si el evento era inválido, no devolverlo" in rechazados[2]
    version, memoria, gps = fallas[7:]
    assert "Solo la APK compilada por el CI" in version[1] and "nunca avisa" in version[1]
    assert "Instalar la del CI" in version[2] and "desinstalar" in version[2]
    assert "se pierde lo que no se había enviado" in version[2]
    assert "no muestra la decisión" in memoria[1]
    assert "Volver al inicio y repetir" in memoria[2] and "cerrar los juegos" in memoria[2]
    assert "pide PIN u oculta al dueño" in gps[1] and "15 minutos previos con 100 m" in gps[1]
    assert "aun con la ubicación activada" in gps[2] and "M15" in gps[2]
    pasos = doc.tablas["Pasos para poner el sistema en marcha, en orden"]
    assert [f[0][:2] for f in pasos[1:]] == ["1.", "2.", "3.", "4.", "5."]


def test_la_puesta_en_marcha_y_el_juicio_dicen_lo_que_hace_el_celular():
    """Revisión de Steven (#239): la sombra no dura solo el día 1, y el cambio de hábitos son 3 días seguidos."""
    doc = _implementacion()
    pasos = {f[0]: f[1] for f in doc.tablas["Pasos para poner el sistema en marcha, en orden"][1:]}
    participante, modelo = pasos["4. Participante"], pasos["5. Modelo"]
    assert "desactiva la pausa por desuso" in participante and "marca sus apps críticas" in participante
    assert ("se activa al día siguiente del primer día de Lima con 5 evaluaciones o más y 10 % de PIN o menos"
            in modelo)
    assert "pasa el día 1 en sombra" not in modelo
    assert "solo trae la APK de desarrollo" in modelo and "no aparece en el cajón" in modelo
    assert "se elige como pantalla de inicio" in modelo
    responsables = {f[0]: f[2] for f in doc.tablas["Pasos para poner el sistema en marcha, en orden"][1:]}
    assert responsables["4. Participante"] == "Elvis y Steven"
    assert "manteniendo presionado el fondo" in modelo
    rutina = {f[0]: f[1] for f in doc.tablas["Qué se hace y cada cuánto"][1:]}
    assert "más del 10 % de PIN en 3 días seguidos con datos" in rutina["Cuando cambian los hábitos"]
    assert "menos de 5 evaluaciones no cuenta ni corta la racha" in rutina["Cuando cambian los hábitos"]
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
    assert "Las tres últimas son del celular" in nota and "mobile/README" in nota
    assert all(abs(sum(anchos) - 1) < 1e-9 for _, anchos, _ in llamadas)


def test_los_subtitulos_con_tabla_larga_la_reservan():
    doc = _implementacion()
    assert doc.reservas["Mantenimiento de rutina"] == 10 * rp.cm
    assert doc.reservas["Fallas conocidas y qué hacer"] == 19 * rp.cm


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
    assert fuente.index("seccion_implementacion(doc") < fuente.index('doc.h1("Avance frente al plan")')
    assert fuente.index('doc.h1("Validación técnica del sistema"') < fuente.index("seccion_implementacion(doc")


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


def test_el_nombre_de_una_tabla_se_corta_tras_el_esquema():
    # «adaptacion.evaluaciones» no tiene «_»: sin cortar en el punto se partía a mitad de palabra (05/12).
    assert rp.nombre_variable("adaptacion.evaluaciones", 16) == "adaptacion.<br/>evaluaciones"
    assert rp.nombre_variable("calidad.cobertura_diaria", 16) == "calidad.<br/>cobertura_diaria"
    assert rp.nombre_variable("ingesta.eventos", 16) == "ingesta.eventos"
    assert rp.nombre_variable("x" * 15 + ".y", 16) == "x" * 15 + ".<br/>y"
    assert rp.nombre_variable("x" * 14 + ".y", 16) == "x" * 14 + ".y"  # 16 caracteres: entra justo
    # El separador final de un trozo intermedio no cuenta para el ancho.
    assert rp.nombre_variable("aaaaaaa.bbbbbbbb.c", 16) == "aaaaaaa.bbbbbbbb.<br/>c"
    assert rp.nombre_variable("aaaaaaa_bbbbbbbb_c", 16) == "aaaaaaa_bbbbbbbb_<br/>c"


@pytest.mark.parametrize("nombre, ancho", [("x" * 22 + ".", 16), ("a" * 30 + "_", 22), ("a" * 16 + "..", 16),
                                           ("_" * 40, 22), ("." * 40, 16), ("a" * 20 + "__b", 16)])
def test_un_separador_suelto_no_abre_una_linea(nombre, ancho):
    # Antes, «xxx…x.» terminaba en «<br/>» y «aaa…a..» dejaba un «.» solo en la línea siguiente.
    lineas = rp.nombre_variable(nombre, ancho).split("<br/>")
    assert "".join(lineas) == nombre
    assert all(x.strip("_.") for x in lineas[1:])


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
              "Algoritmos que se comparan", "Métricas de evaluación",
              "Qué se descartó o se ajustó al preparar las variables, y por qué",
              "El modelo frente a la regla de solo ubicación, en la prueba",
              "Tiempo de actualizar los modelos de 1\xa0000 usuarios"):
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
    assert fila == ["P04", "305 de 2\xa0345<br/>(13,0 %)", "2\xa0040 de 2\xa0345<br/>(87,0 %)",
                    "12\xa0888 de 14\xa0225<br/>(90,6 %)", "1\xa0337 de 14\xa0225<br/>(9,4 %)"]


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


# ------------------------------------------------- pedidos del profesor del 01/12 (05/12)

@pytest.mark.parametrize("segundos, texto", [(0.4, "0,4 s"), (9.94, "9,9 s"), (9.96, "10 s"), (10, "10 s"),
                                             (90, "90 s"), (119, "119 s"), (119.96, "2,0 min"),
                                             (120, "2,0 min"), (600, "10 min"), (1500, "25 min"),
                                             (7100, "118 min"), (7199, "2,0 h"), (7200, "2,0 h"),
                                             (90000, "25 h"), (172799, "2,0 días"), (172800, "2,0 días"),
                                             (2_000_000, "23 días"), (500_000, "5,8 días"), (float("nan"), "—"), (None, "—")])
def test_duracion_elige_la_unidad(segundos, texto):
    assert rp.duracion(segundos) == texto


@pytest.mark.parametrize("n, texto", [(400, "0,4 kB"), (9_990, "10,0 kB"), (10_000, "10 kB"), (250_000, "250 kB"),
                                      (1_000_000, "1,0 MB"), (1_836_000, "1,8 MB"), (9_990_000, "10,0 MB"),
                                      (25_000_000, "25 MB"), (1_000_000_000, "1,0 GB"), (1_836_000_000, "1,8 GB"),
                                      (250_000_000_000, "250 GB"), (10_000_000, "10 MB"), (10_000_000_000, "10 GB"),
                                      # La unidad, con la cifra ya redondeada: no «1000 kB» ni «1000 MB».
                                      (999_500, "1,0 MB"), (999_999, "1,0 MB"), (999_499, "999 kB"),
                                      (999_950_000, "1,0 GB"), (999_999_999, "1,0 GB")])
def test_tamano(n, texto):
    assert rp.tamano(n) == texto


def test_miles_no_se_parte_entre_lineas():
    # Con el espacio fino (U+202F) reportlab cortaba «1 000» en «1» y «000» (05/12); el duro no se corta.
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph

    assert rp.miles(1000) == "1\xa0000" and rp.miles(1_234_567) == "1\xa0234\xa0567" and rp.miles(999) == "999"
    p = Paragraph("palabra palabra palabra palabra " + rp.miles(1000) + " usuarios", getSampleStyleSheet()["Normal"])
    p.wrap(150, 1000)
    lineas = [" ".join(w.text if hasattr(w, "text") else w for w in linea[1]) for linea in p.blPara.lines]
    assert len(lineas) == 2 and lineas[1].startswith(rp.miles(1000))


def test_un_porcentaje_ausente_o_no_finito_es_una_raya():
    assert rp._pct(None) == rp._pct(float("nan")) == rp._pct(float("inf")) == "—"
    assert rp._pct(0.0921) == "9,2 %"


def test_el_criterio_de_las_variables_cita_los_hallazgos_y_la_regla_de_la_app():
    filas = rp.CRITERIO_VARIABLES
    assert filas[0] == ["Decisión", "Por qué"] and all(len(f) == 2 for f in filas)
    texto = " ".join(" ".join(f) for f in filas)
    for h in ("M6", "M13", "M14", "M15", "Stragapede", "H2", "otro celular"):
        assert h in texto
    assert "nunca se usa para elegir" in texto


def _regla(D):
    doc = _Doc()
    rp.seccion_regla(doc, rp.pa.resumen_regla(D))
    return doc, " ".join(doc.textos)


def test_la_regla_pone_cada_cifra_en_su_columna():
    from test_participantes import con_modelo
    doc, texto = _regla(con_modelo({}))
    assert doc.titulos == ["Comparación con una regla de solo ubicación"]
    t = doc.tablas["El modelo frente a la regla de solo ubicación, en la prueba"]
    assert len(t) == 7 and all(len(f) == 6 for f in t)
    assert t[1] == ["Todas", "Modelo", "0,900", "9,2 %", "39,6 %", "—"]
    assert t[2] == ["", "Regla; sin GPS, pide el PIN", "0,805", "45,5 %", "3,7 %", "66,0 %"]
    assert t[3] == ["", "Regla; sin GPS, deja pasar", "0,561", "28,0 %", "53,0 %", "75,0 %"]
    assert t[4][:3] == ["Críticas", "Modelo", "0,910"]
    assert ("deja pasar al 3,7 % de los impostores y le pide el PIN al dueño en el 45,5 % de sus aperturas y en "
            "el 45,5 % de sus críticas; el modelo, al 39,6 % y en el 9,2 %.") in texto
    assert "Con el mismo PIN al dueño que el modelo, la regla deja pasar al 66,0 % de los impostores." in texto
    assert "mayor AUC que la regla en 1 de 1 dueño." in texto
    assert "son el 15 % en los dueños y el 50 % en los impostores cruzados (M15)." in texto


def test_la_regla_sin_criticas_ni_por_dueno_no_inventa():
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_regla"] = [r for r in D["modelos_regla"] if r["aperturas"] == "todas"]
    D["modelos_regla_dueno"] = []
    doc, texto = _regla(D)
    t = doc.tablas["El modelo frente a la regla de solo ubicación, en la prueba"]
    assert [f[0] for f in t[1:]] == ["Todas", "", ""]
    assert "de sus aperturas; el modelo" in texto and "críticas" not in texto
    assert "mayor AUC" not in texto and "M15" not in texto
    D["modelos_regla"] = [{**r, "variante": "acepta"} for r in D["modelos_regla"]]
    doc, texto = _regla(D)
    t = doc.tablas["El modelo frente a la regla de solo ubicación, en la prueba"]
    assert [f[1] for f in t[1:]] == ["Modelo", "Regla; sin GPS, deja pasar"]
    assert "La regla que pide el PIN sin GPS" not in texto
    D["modelos_regla"] = []
    doc, _ = _regla(D)
    assert doc.titulos == [] and doc.tablas == {}


def test_la_regla_va_en_la_seccion_del_modelo(tmp_path):
    from test_participantes import con_modelo
    doc, _ = _seccion(con_modelo({}), tmp_path)
    assert "Comparación con una regla de solo ubicación" in doc.titulos
    assert doc.titulos.index("Comparación con una regla de solo ubicación") < doc.titulos.index(
        "Prueba de campo del launcher")


def test_el_pie_de_la_regla_dice_cuantos_duenos_hay_en_cada_media():
    from test_participantes import con_modelo
    D = con_modelo({})
    notas = {}
    doc = _Doc()
    doc.tabla = lambda titulo, filas, anchos, nota=None, **k: notas.update({titulo: nota})
    for r in D["modelos_regla"]:
        r["participantes"] = 4 if r["aperturas"] == "todas" else 3
    rp.seccion_regla(doc, rp.pa.resumen_regla(D))
    assert notas["El modelo frente a la regla de solo ubicación, en la prueba"].startswith(
        "Media de 4 dueños (3 en las críticas);")


def test_la_frase_de_m15_solo_si_los_impostores_tienen_mas_aperturas_sin_gps():
    from test_participantes import con_modelo
    D = con_modelo({})
    for r in D["modelos_regla_dueno"]:
        r["sin_ubicacion_otros"] = r["sin_ubicacion_dueno"]
    _, texto = _regla(D)
    assert "M15" not in texto and "mayor AUC que la regla en 1 de 1 dueño." in texto


def _escala(D, C=None, corrida="ensayo"):
    doc = _Doc()
    rp.seccion_implementacion(doc, rp.pa.resumen_escala(D), C, corrida)
    return doc, " ".join(doc.textos)


def test_la_escala_va_antes_del_cierre_con_las_cifras_medidas():
    from test_participantes import con_modelo
    D = con_modelo({})
    doc, texto = _escala(D, rp.pa.resumen_campo(D))
    assert doc.titulos[-2:] == ["Escala a 1\xa0000 usuarios", "Al terminar el estudio"]
    t = doc.tablas["Tiempo de actualizar los modelos de 1\xa0000 usuarios"]
    # 90 s por dueño: 25 h para 1000. Con todos de impostores: 90 × 7 994 000 / 10 000 = 71 946 s por
    # dueño (20 h), y 1000 veces eso, 832,7 días: «833 días».
    assert t[1] == ["Una muestra fija, del tamaño de la medida", "90 s", "25 h"]
    assert t[2] == ["Todas las aperturas de los demás", "20 h", "833 días"]
    assert "Se midió del ensayo" not in texto and "Se midió en la PC" not in texto
    assert "Se midió en el ensayo, en la PC del equipo y en un solo proceso: 90 s por dueño de media (90 s el que "            "más tardó)" in texto
    assert "con 10\xa0000 aperturas de entrenamiento, de las que 8\xa0000 son de los otros" in texto
    assert "pesa 250 kB: 250 MB en total" in texto and "en 12,5 ms de mediana" in texto


def test_el_peso_del_modelo_y_el_total_eligen_su_unidad():
    # Con 250 kB el formato viejo («{kB}: {MB} MB») y el nuevo escriben lo mismo; con 1,8 MB no (probador, 05/12).
    from test_participantes import con_modelo
    D = con_modelo({})
    for r in D["modelos_tiempos"]:
        r["bytes_modelo"] = 1_836_000
    _, texto = _escala(D)
    assert "pesa 1,8 MB: 1,8 GB en total para 1\xa0000 usuarios" in texto


def test_el_pie_de_la_escala_dice_de_cuantos_eran_los_impostores():
    from test_participantes import con_modelo
    notas = {}
    D = con_modelo({})
    D["modelos_tiempos"][0]["impostores"] = 10
    D["modelos_tiempos"].append({**D["modelos_tiempos"][0], "codigo": "P03", "impostores": 8})
    for caso, esperado in ((D, "las aperturas de entre 8 y 10 participantes, y con 1\xa0000 usuarios serían de 999."),
                           (con_modelo({}), "las aperturas de 1 participante, y con")):
        doc = _Doc()
        doc.tabla = lambda titulo, filas, anchos, nota=None, **k: notas.update({titulo: nota})
        rp.seccion_implementacion(doc, rp.pa.resumen_escala(caso), None, "oficial")
        assert esperado in notas["Tiempo de actualizar los modelos de 1\xa0000 usuarios"]


def test_sin_tiempos_no_hay_escala_y_sin_campo_no_hay_latencia():
    from test_participantes import con_modelo
    D = con_modelo({})
    doc, texto = _escala(D)
    assert "en el celular, así que ese costo no crece" in texto and "ms de mediana" not in texto
    D["modelos_tiempos"] = []
    doc, _ = _escala(D)
    assert "Escala a 1\xa0000 usuarios" not in doc.titulos and doc.titulos[-1] == "Al terminar el estudio"


def test_la_escala_sin_otros_participantes_tiene_una_sola_fila():
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_tiempos"][0]["impostores"] = 0
    D["modelos_tiempos"][0]["bytes_modelo"] = None
    doc, texto = _escala(D)
    assert len(doc.tablas["Tiempo de actualizar los modelos de 1\xa0000 usuarios"]) == 2
    assert "kB" not in texto


@pytest.mark.parametrize("corrida, frase", [("control", "Se midió en la corrida de control,"),
                                            ("oficial", "Se midió en la corrida oficial,"),
                                            (None, "Se midió en la corrida,")])
def test_la_escala_nombra_su_corrida(corrida, frase):
    from test_participantes import con_modelo
    _, texto = _escala(con_modelo({}), corrida=corrida)
    assert frase in texto


def test_el_reporte_pasa_la_escala_y_la_corrida_a_implementacion():
    import inspect
    fuente = inspect.getsource(rp.main)
    assert "pa.resumen_escala(D)" in fuente and 'R_modelo["corrida"]' in fuente


# --- Correlación entre las variables ---


def _correlacion(D, tmp_path):
    doc = _Doc()
    doc.notas = {}
    tabla = doc.tabla

    def con_nota(titulo, filas, anchos=None, nota=None, *a, **k):
        doc.notas[titulo] = nota
        tabla(titulo, filas)

    doc.tabla = con_nota
    rp.seccion_correlacion(doc, rp.pa.resumen_correlacion(D), tmp_path)
    return doc, " ".join(doc.textos)


def test_la_correlacion_lista_los_pares_fuertes_y_dice_por_que(tmp_path):
    from test_participantes import con_modelo
    doc, texto = _correlacion(con_modelo({}), tmp_path)
    assert doc.figuras == ["Correlación entre las variables con nombre propio",
                           "Correlación entre las 49 variables del modelo"]
    assert (tmp_path / "modelos_correlacion.png").is_file()
    assert (tmp_path / "modelos_correlacion_todas.png").is_file()

    t = doc.tablas["Los pares de variables más correlacionados"]
    assert t[0] == ["Variable", "Variable", "ρ medio", "Entre dueños", "Por qué van juntas"]
    assert all(len(f) == 5 for f in t) and len(t) == 6
    assert t[1] == ["Hay GPS reciente", "Distancia a su historial de ubicaciones", "−0,92", "−0,92 a −0,92",
                    "Por su cálculo: sin GPS, la otra toma un valor fijo"]
    assert t[3][4] == "Los datos" and t[4][:3] == ["Día de la semana (coseno)", "Día hábil", "−0,74"]
    assert "De los 7 pares de las 49 variables, 5 llegan a una correlación media de 0,7 o más" in texto
    assert "3 por cómo se calculan y 2 por los datos" in texto
    assert ("El par más correlacionado por los datos es «Distancia al lugar habitual» con «Distancia a su "
            "historial de ubicaciones» (ρ = 0,78)") in texto
    assert "se promedia entre 1 dueño." in texto
    assert "los 15 más fuertes" not in doc.notas["Los pares de variables más correlacionados"]


def test_la_figura_de_las_49_recibe_las_49_y_su_matriz(tmp_path, monkeypatch):
    """Probador, 08/12: pasarle la matriz de 17 a la figura «de las 49» no lo veía ninguna prueba."""
    from test_participantes import con_modelo
    llamadas = []
    monkeypatch.setattr(rp.g, "calor_correlacion_todas",
                        lambda e, m, grupos, carpeta: llamadas.append((e, m, grupos)) or tmp_path / "x.png")
    K = rp.pa.resumen_correlacion(con_modelo({}))
    rp.seccion_correlacion(_Doc(), K, tmp_path)
    (e, m, grupos), = llamadas
    assert e == K["etiquetas_todas"] and len(e) == 49 and m == K["matriz_todas"] and len(m) == 49
    assert grupos == rp.pa.GRUPOS_LTM


def test_la_correlacion_sin_pares_fuertes_no_pone_tabla(tmp_path):
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_correlacion"] = [r for r in D["modelos_correlacion"] if abs(r["rho_media"]) < 0.7]
    doc, texto = _correlacion(D, tmp_path)
    assert doc.tablas == {}
    assert "Ninguno de los 2 pares de las 49 variables llega a una correlación media de 0,7" in texto
    assert "El par más correlacionado" not in texto and "Fuera de los pares" not in texto


def test_la_correlacion_solo_por_construccion_lo_dice(tmp_path):
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_correlacion"] = [r for r in D["modelos_correlacion"]
                                if rp.pa.por_construccion(r["variable_a"], r["variable_b"])]
    doc, texto = _correlacion(D, tmp_path)
    assert "De los 4 pares de las 49 variables, 3 llegan" in texto
    assert "3 por cómo se calculan y 0 por los datos" in texto
    assert "Fuera de los pares que van juntos por su cálculo, ninguno llega a 0,7" in texto


def test_la_correlacion_con_un_solo_par_fuerte_concuerda(tmp_path):
    D = {"modelos_correlacion": [{"variable_a": "hora_sin", "variable_b": "hora_cos", "rho_media": 0.8,
                                  "rho_desviacion": 0.1, "rho_min": 0.7, "rho_max": 0.9, "duenos": 4}]}
    doc, texto = _correlacion(D, tmp_path)
    assert "uno llega a una correlación media" in texto and "se promedia entre 4 dueños." in texto
    assert doc.tablas["Los pares de variables más correlacionados"][1][3] == "0,70 a 0,90"


def test_la_correlacion_corta_la_tabla_a_los_mas_fuertes(tmp_path):
    cats = [f"cat_{c}" for c in ("banca", "billetera", "pagos", "correo", "autenticador", "mensajeria", "redes")]
    filas = [{"variable_a": a, "variable_b": b, "rho_media": -0.75 - 0.001 * k, "rho_desviacion": None,
              "rho_min": -0.8, "rho_max": -0.7, "duenos": 2}
             for k, (a, b) in enumerate((a, b) for i, a in enumerate(cats) for b in cats[i + 1:])]
    assert len(filas) == 21
    doc, _ = _correlacion({"modelos_correlacion": filas}, tmp_path)
    t = doc.tablas["Los pares de variables más correlacionados"]
    assert len(t) == 1 + rp.PARES_EN_TABLA == 16
    assert t[1][2] == "−0,77"  # el más fuerte primero
    assert "los 15 más fuertes de 21" in doc.notas["Los pares de variables más correlacionados"]


def test_sin_correlacion_no_hay_seccion(tmp_path):
    doc, texto = _correlacion({}, tmp_path)
    assert doc.figuras == [] and doc.tablas == {} and texto == ""


def test_la_correlacion_va_despues_de_la_importancia(tmp_path):
    from test_participantes import con_modelo
    doc, _ = _seccion(con_modelo({}), tmp_path)
    assert doc.figuras.index("Correlación entre las variables con nombre propio") == \
        doc.figuras.index("Aporte de cada variable al modelo elegido") + 1


def test_las_49_de_la_correlacion_son_las_del_modelo_en_su_orden():
    f = _features()
    assert rp.pa.VARIABLES_LTM == f.nombres("LTM")
    # Cada grupo de la figura empieza donde empieza en el modelo, y las de nombre propio están todas.
    inicios = {nombre: k for k, nombre in reversed(rp.pa.GRUPOS_LTM)}
    assert rp.pa.VARIABLES_LTM[:inicios["Categoría de la app"]] == f.nombres("T")[:5]
    assert rp.pa.VARIABLES_LTM[inicios["Lugar"]:inicios["Movimiento"]] == f.nombres("LT")[len(f.nombres("T")):]
    assert rp.pa.VARIABLES_LTM[inicios["Movimiento"]:] == f.nombres("LTM")[len(f.nombres("LT")):]
    assert [k for k, _ in rp.pa.GRUPOS_LTM] == sorted(k for k, _ in rp.pa.GRUPOS_LTM)
    assert all(v in rp.pa.VARIABLES_LTM for v in rp.pa.VARIABLES_CON_NOMBRE)


def test_la_nota_de_las_49_nombra_cada_grupo_con_sus_numeros(tmp_path, monkeypatch):
    from test_participantes import con_modelo
    notas = {}
    doc = _Doc()
    doc.figura = lambda ruta, titulo, nota=None, *a, **k: notas.update({titulo: (nota, k)})
    rp.seccion_correlacion(doc, rp.pa.resumen_correlacion(con_modelo({})), tmp_path)
    nota, k = notas["Correlación entre las 49 variables del modelo"]
    assert ("tiempo (1–5), categoría de la app (6–19), sesión (20–22), categoría anterior (23–37), "
            "sesión (38–39), lugar (40–44) y movimiento (45–49).") in nota
    assert k["alto_max"] > 17.5 * rp.cm  # ocupa más que una figura común: tiene 48 filas
    assert "están en la figura siguiente" in notas["Correlación entre las variables con nombre propio"][0]


def test_el_resumen_trae_la_matriz_de_las_49_con_los_mismos_valores():
    D = {"modelos_correlacion": [
        {"variable_a": a, "variable_b": b, "rho_media": r, "rho_desviacion": None, "rho_min": r, "rho_max": r,
         "duenos": 2}
        for a, b, r in [("cat_banca", "ant_banca", 0.4), ("hora_sin", "velocidad_ms", -0.2),
                        ("mov_quieto", "mov_a_pie", -0.9)]]}
    K = rp.pa.resumen_correlacion(D)
    vs, M = rp.pa.VARIABLES_LTM, K["matriz_todas"]
    assert len(M) == len(K["etiquetas_todas"]) == 49 and all(len(fila) == 49 for fila in M)
    i, j = vs.index("cat_banca"), vs.index("ant_banca")
    assert M[i][j] == M[j][i] == 0.4  # simétrica, en la celda de cada par
    assert M[vs.index("mov_a_pie")][vs.index("mov_quieto")] == -0.9
    assert M[0][vs.index("velocidad_ms")] == -0.2 and M[0][1] is None and M[5][5] is None
    assert K["etiquetas_todas"][i] == "Categoría de la app: banca"
    # La de 17 sigue con sus propios valores.
    assert K["matriz"][0][rp.pa.VARIABLES_CON_NOMBRE.index("velocidad_ms")] == -0.2


def test_la_correlacion_nombra_las_variables_que_no_cambiaron(tmp_path):
    vs = rp.pa.VARIABLES_LTM
    # Todos los pares entre las 49, menos los de cat_pagos y velocidad_ms: esas dos quedan sin valor.
    filas = [{"variable_a": a, "variable_b": b, "rho_media": 0.1, "rho_desviacion": None, "rho_min": 0.1,
              "rho_max": 0.1, "duenos": 4}
             for i, a in enumerate(vs) for b in vs[i + 1:] if not {a, b} & {"cat_pagos", "velocidad_ms"}]
    K = rp.pa.resumen_correlacion({"modelos_correlacion": filas})
    assert K["constantes"] == ["cat_pagos", "velocidad_ms"] and K["pares"] == 47 * 46 // 2
    _, texto = _correlacion({"modelos_correlacion": filas}, tmp_path)
    assert ("De las 49 variables, 2 no cambiaron en las aperturas de entrenamiento de ningún dueño, así que no "
            "le aportan nada al modelo: «Categoría de la app: pagos» y «Velocidad». En la figura, todos los pares de cada una van en gris.") in texto
    _, texto = _correlacion({"modelos_correlacion": [f for f in filas if "velocidad_ms" not in f.values()]
                             + [{**filas[0], "variable_b": "velocidad_ms"}]}, tmp_path)
    assert "De las 49 variables, una no cambió" in texto and "le aporta nada al modelo: «Categoría de la app: " \
        "pagos». En la figura, todos sus pares van en gris." in texto
    _, texto = _correlacion({"modelos_correlacion": filas + [{**filas[0], "variable_b": "cat_pagos"},
                                                             {**filas[0], "variable_b": "velocidad_ms"}]}, tmp_path)
    assert "no cambi" not in texto


def test_un_par_sin_valor_no_se_culpa_a_una_variable_que_si_cambio(tmp_path):
    """Probador, 08/12: autenticador solo cambia en un dueño y billetera solo en otro; el par queda sin
    valor sin que ninguna sea constante, y la nota decía que una de las dos no había cambiado."""
    vs = rp.pa.VARIABLES_LTM
    filas = [{"variable_a": a, "variable_b": b, "rho_media": 0.1, "rho_desviacion": None, "rho_min": 0.1,
              "rho_max": 0.1, "duenos": 2}
             for i, a in enumerate(vs) for b in vs[i + 1:] if {a, b} != {"cat_autenticador", "cat_billetera"}]
    K = rp.pa.resumen_correlacion({"modelos_correlacion": filas})
    assert K["constantes"] == []
    i, j = vs.index("cat_autenticador"), vs.index("cat_billetera")
    assert K["matriz_todas"][i][j] is None
    notas = {}
    doc = _Doc()
    doc.figura = lambda ruta, titulo, nota=None, *a, **k: notas.update({titulo: nota})
    rp.seccion_correlacion(doc, K, tmp_path)
    for nota in notas.values():
        assert "no cambió" not in nota
    assert "ningún dueño tuvo las dos variables cambiando a la vez" in notas[
        "Correlación entre las 49 variables del modelo"]
    assert "Una raya: ningún dueño tuvo las dos variables cambiando a la vez" in notas[
        "Correlación entre las variables con nombre propio"]
    assert "no cambi" not in " ".join(doc.textos)


def test_el_mapa_de_las_49_pone_cada_par_en_su_celda_marca_los_fuertes_y_los_grupos(tmp_path, monkeypatch):
    import graficos as g
    import numpy as np
    figuras = []
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: figuras.append((fig, nombre)) or tmp_path)
    # 4 variables, 2 grupos: (a, b) y (c, d). Pares: (b,a)=0,75; (c,a)=−0,2; (d,c)=−0,9; (d,b) y (c,b) sin valor.
    m = [[None, 0.75, -0.2, None], [0.75, None, None, None], [-0.2, None, None, -0.9], [None, None, -0.9, None]]
    g.calor_correlacion_todas(["a", "b", "c", "d"], m, [(0, "Uno"), (2, "Dos")], tmp_path)
    # 0,7 justo (con cualquier signo) también lleva recuadro, como en la tabla, que usa ≥.
    m7 = [[None, 0.7, -0.7, None], [0.7, None, None, None], [-0.7, None, None, 0.69], [None, None, 0.69, None]]
    g.calor_correlacion_todas(["a", "b", "c", "d"], m7, [(0, "Uno"), (2, "Dos")], tmp_path)
    assert {(round(p.get_x() + 0.5), round(p.get_y() + 0.5)) for p in figuras[1][0].axes[0].patches} ==         {(0, 0), (0, 1)}  # (x, y) = (columna, fila): (b,a) y (c,a)
    fig, nombre = figuras[0]
    assert nombre == "modelos_correlacion_todas" and nombre in g.LEYENDAS
    ax = fig.axes[0]
    gris, color = ax.images
    datos = color.get_array()
    assert datos.shape == (3, 3)
    assert datos[0, 0] == 0.75 and datos[1, 0] == -0.2 and datos[2, 2] == -0.9
    assert all(np.ma.is_masked(datos[i, j]) for i, j in [(0, 1), (0, 2), (1, 2), (1, 1), (2, 0), (2, 1)])
    assert color.get_cmap().name == "divergente" and color.get_clim() == (-1, 1)
    # Gris solo en los pares sin valor bajo la diagonal: (c,b) y (d,a), (d,b).
    sin_valor = ~np.ma.getmaskarray(gris.get_array())
    assert {tuple(x) for x in np.argwhere(sin_valor)} == {(1, 1), (2, 0), (2, 1)}
    # Recuadro en los fuertes (|ρ| ≥ 0,7), en su celda: (b,a) en (0,0) y (d,c) en (2,2).
    esquinas = {(round(p.get_x() + 0.5), round(p.get_y() + 0.5)) for p in ax.patches}
    assert esquinas == {(0, 0), (2, 2)}
    # El grupo «Dos» empieza en c (índice 2): línea bajo la fila de b y a la izquierda de la columna de c.
    lineas = [(tuple(l.get_xdata()), tuple(l.get_ydata())) for l in ax.lines]
    assert sorted(lineas) == sorted([((-0.5, 1.5), (0.5, 0.5)), ((1.5, 1.5), (0.5, 2.5))])  # solo entre grupos
    rotulos = {t.get_text(): t.get_position() for t in ax.texts}
    # En el blanco sobre la diagonal: «Dos» a la derecha de la columna de c y a la altura de su fila (b).
    assert set(rotulos) == {"Uno", "Dos"} and rotulos["Dos"] == (2.8, 1.5) and rotulos["Uno"] == (0.8, -0.5)


def test_el_mapa_de_correlacion_tiene_su_leyenda(tmp_path):
    import graficos as g
    assert "modelos_correlacion" in g.LEYENDAS
    K = rp.pa.resumen_correlacion({"modelos_correlacion": [
        {"variable_a": "hora_sin", "variable_b": "hora_cos", "rho_media": -0.5, "rho_desviacion": None,
         "rho_min": -0.5, "rho_max": -0.5, "duenos": 1}]})
    assert g.calor_correlacion(K["etiquetas"], K["matriz"], tmp_path).is_file()


def test_el_mapa_de_correlacion_pone_cada_par_en_su_celda_y_con_la_escala_divergente(tmp_path, monkeypatch):
    """Probador, 05/12: sin esto, una figura con las celdas corridas o sin la paleta de signos pasaba."""
    import graficos as g
    import numpy as np
    figuras = []
    monkeypatch.setattr(g, "_guardar", lambda fig, carpeta, nombre: figuras.append(fig) or tmp_path / "x.png")
    m = [[None, 0.5, -0.8], [0.5, None, None], [-0.8, None, None]]
    g.calor_correlacion(["a", "b", "c"], m, tmp_path)
    img = figuras[0].axes[0].images[0]
    datos = img.get_array()
    # Filas b y c; columnas a y b; solo bajo la diagonal: (b,a)=0,5, (c,a)=-0,8; (c,b) sin valor; arriba, oculto.
    assert datos.shape == (2, 2)
    assert datos[0, 0] == 0.5 and datos[1, 0] == -0.8
    assert np.ma.is_masked(datos[0, 1]) and np.ma.is_masked(datos[1, 1])
    assert img.get_cmap().name == "divergente" and img.get_clim() == (-1, 1)
    rojo, blanco, azul = (img.get_cmap()(v) for v in (1.0, 0.5, 0.0))
    assert rojo[0] > rojo[2] and azul[2] > azul[0] and min(blanco[:3]) > 0.95
    textos = {t.get_text() for t in figuras[0].axes[0].texts}
    assert {"0,50", "−0,80", "–"} <= textos  # el par sin valor lleva una raya


# --- Modelo de datos ---

RAIZ = Path(__file__).resolve().parents[2]


def _tablas_creadas() -> set[str]:
    """Cada tabla que crean las migraciones de Supabase (public) o los servicios de la PC (esquema.tabla)."""
    import re
    creadas = set()
    for f in (RAIZ / "supabase" / "migrations").glob("*.sql"):
        for m in re.finditer(r"(?i)create table (?:if not exists )?(?:public\.)?(\w+)", f.read_text(encoding="utf-8")):
            creadas.add(m.group(1))
    for f in (RAIZ / "backend").glob("*/*_svc/*.py"):
        # «{ESQUEMA}.tabla»: el esquema del servicio es el de su paquete (ingesta_svc → ingesta), y
        # tiene que ser el que declara el paquete (ESQUEMA = "ingesta", en alguno de sus archivos).
        esquema = f.parent.name.removesuffix("_svc")
        declarados = {m for g in f.parent.glob("*.py")
                      for m in re.findall(r'(?m)^ESQUEMA = "(\w+)"', g.read_text(encoding="utf-8"))}
        for m in re.finditer(r"(?i)create table (?:if not exists )?(\{ESQUEMA\}|\w+)\.(\w+)",
                             f.read_text(encoding="utf-8")):
            if m.group(1) == "{ESQUEMA}":
                assert declarados == {esquema}, (f, declarados)
                creadas.add(f"{esquema}.{m.group(2)}")
            else:
                creadas.add(f"{m.group(1)}.{m.group(2)}")
    return creadas


def test_cada_tabla_del_modelo_de_datos_existe():
    creadas = _tablas_creadas()
    nombres = [t for _, t, *_ in rp.TABLAS_DATOS] + rp.TABLAS_CONTROL
    assert len(nombres) == len(set(nombres))
    assert [n for n in nombres if n not in creadas] == []
    assert {"participantes", "ingesta.usos", "paradas.lugares", "adaptacion.juicios"} <= creadas
    assert {"participantes", "ingesta.usos", "paradas.lugares"} <= set(nombres)


def test_las_tablas_del_diagrama_son_las_de_la_tabla():
    import re
    fuente = (RAIZ / "docs" / "arquitectura" / "modelo_datos.puml").read_text(encoding="utf-8")
    entidades = {re.sub(r" \(.*\)$", "", m) for m in re.findall(r'entity "([^"]+)"', fuente)}
    assert entidades == {t for _, t, *_ in rp.TABLAS_DATOS}


def test_el_png_del_diagrama_es_el_del_puml():
    """PlantUML guarda su fuente en el PNG: si se cambió el .puml sin volver a renderizar, falla aquí."""
    import struct
    import zlib
    b = (RAIZ / "docs" / "arquitectura" / "modelo_datos.png").read_bytes()
    incrustada, i = None, 8
    while i < len(b):
        n, = struct.unpack(">I", b[i:i + 4])
        tipo, datos = b[i + 4:i + 8], b[i + 8:i + 8 + n]
        if tipo == b"iTXt" and datos.startswith(b"plantuml\0"):
            resto = datos[len(b"plantuml\0"):]
            comprimido, resto = resto[0], resto[2:]
            resto = resto.split(b"\0", 2)[2]
            incrustada = (zlib.decompress(resto) if comprimido else resto).decode("utf-8")
        i += 12 + n
    fuente = (RAIZ / "docs" / "arquitectura" / "modelo_datos.puml").read_text(encoding="utf-8")
    assert incrustada is not None
    assert incrustada.split("@enduml")[0].strip() == fuente.split("@enduml")[0].strip()


def test_la_seccion_del_modelo_de_datos_trae_el_diagrama_y_la_tabla():
    doc = _Doc()
    rp.seccion_modelo_datos(doc, RAIZ / "docs" / "arquitectura" / "modelo_datos.png")
    assert doc.titulos == ["Modelo de datos"]
    assert doc.figuras == ["Modelo relacional de los datos de ContextApp"]
    t = doc.tablas["Las tablas de datos: qué guarda cada una y quién la usa"]
    assert len(t) == 1 + len(rp.TABLAS_DATOS) and all(len(f) == 5 for f in t)
    assert [f[0] for f in t[1:] if f[0]] == ["Supabase", "PC"]
    texto = " ".join(doc.textos)
    assert "no entra al modelo" in texto and "IMEI" in texto


def test_el_reporte_llama_al_modelo_de_datos_tras_la_arquitectura():
    import inspect
    fuente = inspect.getsource(rp.main)
    i = fuente.index("seccion_modelo_datos(doc, diagrama_datos)")
    assert fuente.index('doc.h2("Arquitectura del sistema")') < i < fuente.index('doc.h2("Modelo y protocolo')
    assert '"modelo_datos.png"' in fuente


# ---- Cifras definitivas en los criterios, el resumen y H1 (06/12) ---------------------------------

def _R(corrida="oficial", auc=0.9, frr=0.13, t=0.689, lt=0.898, validos=4):
    """Un resumen_modelos mínimo: lo que leen filas_criterios, texto_resultado_resumen y H1."""
    codigos = [f"P{i:02d}" for i in range(1, validos + 1)]
    return {"corrida": corrida, "estado": "validez_plan", "validos": codigos, "duenos": codigos,
            "elegidos": [{"codigo": c} for c in codigos],
            "resumen": {"auc_roc": (auc, 0.02), "frr_medio": (frr, 0.05)},
            "mejor_grupo": {"T": t, "LT": lt, "LTM": lt}}


def _fila(filas, nombre):
    return next(f for f in filas if f[0] == nombre)


def test_los_criterios_sin_corrida_ni_campo_quedan_pendientes():
    filas = rp.filas_criterios(dt.date(2026, 12, 3), 2, 2, 0.6, None, None)
    for nombre in ("AUC-ROC en impostores cruzados", "FRR en el nivel medio", "H1: diferencia de AUC (LT − T)",
                   "Latencia de la inferencia"):
        assert _fila(filas, nombre)[3] == "Pendiente"
    assert _fila(filas, "Batería atribuible a la app")[2:] == ["Sin medir", "Pendiente"]
    assert _fila(filas, "Borrador del artículo")[2:] == ["Introducción y métodos", "En curso"]
    assert _fila(filas, "Cobertura media de captura")[3] == "Por debajo"
    assert filas[0] == ["Criterio", "Meta", "Al 03/12", "Estado"]


def test_los_criterios_toman_las_cifras_de_la_corrida_oficial():
    C = {"latencia": {"n": 363, "mediana": 13.0, "p95": 36.0, "maximo": 89.0}}
    filas = rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, _R(), C)
    assert _fila(filas, "AUC-ROC en impostores cruzados")[2:] == ["0,900 (media de 4 dueños)", "Cumple"]
    assert _fila(filas, "FRR en el nivel medio")[2:] == ["13,0 % (media en la prueba)", "Por encima"]
    assert _fila(filas, "H1: diferencia de AUC (LT − T)")[2:] == ["+0,209, sin IC (4 dueños)", "Descriptiva"]
    assert _fila(filas, "Latencia de la inferencia")[2:] == ["13,0 ms de mediana (máx. 89 ms)", "Cumple"]
    assert _fila(filas, "Batería atribuible a la app")[2:] == list(rp.BATERIA[1:])
    assert _fila(filas, "Borrador del artículo")[2:] == list(rp.ARTICULO[1:])
    assert _fila(filas, "Cobertura media de captura")[3] == "Cumple"


def test_los_criterios_marcan_lo_que_no_cumple_y_los_bordes():
    filas = rp.filas_criterios(dt.date(2026, 12, 6), 5, 3, 0.8, _R(auc=0.7, frr=0.05, t=0.8, lt=0.7, validos=5),
                               {"latencia": {"n": 3, "mediana": 100.0, "maximo": 140.0}})
    assert _fila(filas, "AUC-ROC en impostores cruzados")[3] == "Por debajo"
    assert _fila(filas, "FRR en el nivel medio")[3] == "Cumple"
    assert _fila(filas, "H1: diferencia de AUC (LT − T)")[2:] == ["−0,100", "IC en el artículo"]
    assert _fila(filas, "Latencia de la inferencia")[3] == "Por encima"
    # Justo en la meta del AUC cumple.
    assert _fila(rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, _R(auc=0.75), None),
                 "AUC-ROC en impostores cruzados")[3] == "Cumple"


def test_una_corrida_que_no_es_la_oficial_da_cifras_provisionales():
    filas = rp.filas_criterios(dt.date(2026, 12, 3), 4, 2, 0.7, _R(corrida="ensayo", auc=0.5), None)
    for nombre in ("AUC-ROC en impostores cruzados", "FRR en el nivel medio", "H1: diferencia de AUC (LT − T)"):
        assert _fila(filas, nombre)[3] == "Provisional"
    assert "sin IC" not in _fila(filas, "H1: diferencia de AUC (LT − T)")[2]


def test_un_auc_que_no_es_numero_o_sin_elegidos_queda_pendiente():
    R = _R(auc=float("nan"))
    assert _fila(rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, R, None),
                 "AUC-ROC en impostores cruzados")[3] == "Pendiente"
    R = dict(_R(), elegidos=[])
    filas = rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, R, None)
    assert _fila(filas, "FRR en el nivel medio")[3] == "Pendiente"
    assert _fila(filas, "Latencia de la inferencia")[3] == "Pendiente"
    assert _fila(rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, None, {"latencia": {"n": 0}}),
                 "Latencia de la inferencia")[3] == "Pendiente"


def test_h1_cierra_segun_la_corrida_y_los_duenos():
    mg, med = {"T": 0.689, "LT": 0.898, "LTM": 0.898}, {"T": 0.646, "LT": 0.804}
    assert rp.texto_h1("bosque", mg, med).endswith("se hace con el corte oficial.")
    cuatro = rp.texto_h1("bosque", mg, med, 4)
    assert "Con 4 dueños no hay pares suficientes" in cuatro and "hacen falta 5" in cuatro
    assert cuatro.endswith("H1 se informa como descriptiva.") and "corte oficial" not in cuatro
    assert "Con 1 dueño no hay" in rp.texto_h1("bosque", mg, med, 1)
    assert rp.texto_h1("bosque", mg, med, 5).endswith("El intervalo de confianza por participante está en el artículo.")


def test_la_seccion_oficial_dice_que_h1_es_descriptiva(tmp_path):
    from test_participantes import con_modelo
    D = con_modelo({})
    D["modelos_corrida"][0]["corrida"] = "oficial"
    _, texto = _seccion(D, tmp_path)
    assert "no hay pares suficientes" in texto and "se hace con el corte oficial" not in texto
    D["modelos_corrida"][0]["corrida"] = "ensayo"
    _, texto = _seccion(D, tmp_path)
    assert "se hace con el corte oficial" in texto


def test_el_resumen_da_el_resultado_solo_con_la_corrida_oficial():
    assert rp.texto_resultado_resumen(None).endswith("están en su sección.")
    assert rp.texto_resultado_resumen(_R(corrida="ensayo")).endswith("están en su sección.")
    assert rp.texto_resultado_resumen(_R(auc=float("nan"))).endswith("están en su sección.")
    texto = rp.texto_resultado_resumen(_R())
    assert "4 participantes cumplen la regla de validez" in texto and "AUC-ROC medio de 0,900" in texto
    assert "1 participante cumple" in rp.texto_resultado_resumen(_R(validos=1))


def _tablas_y_parrafos(tmp_path, monkeypatch, D):
    datos = tmp_path / "datos.json"
    datos.write_text(json.dumps(D), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["reporte", str(datos), str(RAIZ), str(tmp_path / "reporte.pdf")])
    monkeypatch.setattr(rp, "g", Mock())
    doc = Mock(ntab=0, nfig=0)
    monkeypatch.setattr(rp, "Doc", Mock(return_value=doc))
    monkeypatch.setattr(rp, "Documento", Mock())  # sin armar el PDF: aquí solo importa el texto
    rp.main()
    tablas = {c.args[0]: c.args[1] for c in doc.tabla.call_args_list}
    parrafos = " ".join(str(c.args[0]) for c in doc.p.call_args_list if c.args)
    return tablas, parrafos


def test_el_reporte_despues_del_tope_habla_en_pasado_y_usa_los_criterios(tmp_path, monkeypatch):
    from test_participantes import con_modelo
    D = con_modelo(escenario("tope"))  # extraído el 04/12, después del tope del 02/12
    D["modelos_corrida"][0]["corrida"] = "oficial"
    tablas, parrafos = _tablas_y_parrafos(tmp_path, monkeypatch, D)
    hitos = dict(map(tuple, tablas["Próximos hitos"][1:]))
    assert hitos["07/12"] == "Cifras definitivas" and hitos["08/12"] == "Ensayo general y presentación final"
    riesgos = {f[0].split(" (")[0]: f[2] for f in tablas["Riesgos principales y cómo se atienden"][1:]}
    assert riesgos["Pocos participantes"].startswith("Recolección cerrada el 02/12")
    assert riesgos["Muestra joven y homogénea"].startswith("Se declara como limitación")
    criterios = tablas["Criterios de éxito medibles y su estado actual"]
    assert _fila(criterios, "Latencia de la inferencia")[3] == "Cumple"
    assert "enviaron datos reales; la meta era" in parrafos and "recogidos muestran" in parrafos
    assert "Con el corte oficial" in parrafos and "datos congelados se presentan por separado" not in parrafos
    # Antes del tope, el mismo reporte habla en presente.
    tablas, parrafos = _tablas_y_parrafos(tmp_path, monkeypatch, con_modelo(escenario("normal")))
    assert dict(map(tuple, tablas["Próximos hitos"][1:]))["08/12"] == "Ensayo general y presentación final"
    assert "envían datos reales; la meta es" in parrafos and "que llegan ya muestran" in parrafos
    riesgos = {f[0].split(" (")[0]: f[2] for f in tablas["Riesgos principales y cómo se atienden"][1:]}
    assert riesgos["Pocos participantes"].startswith("Reclutamiento hasta el 16/11")


def test_el_estado_se_decide_con_la_cifra_que_se_lee():
    # Probador, 06/12: «5,0 %» quedaba «Por encima» de «≈ 5 %» por un error de coma flotante.
    import numpy as np
    def estado(nombre, **k):
        lat = k.pop("lat", None)
        filas = rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, _R(**k), lat and {"latencia": lat})
        return _fila(filas, nombre)[2:]
    assert estado("FRR en el nivel medio", frr=float(np.mean([0.04, 0.06, 0.05]))) == [
        "5,0 % (media en la prueba)", "Cumple"]
    assert estado("FRR en el nivel medio", frr=0.0505)[1] == "Por encima"  # se lee 5,1 %
    assert estado("AUC-ROC en impostores cruzados", auc=0.74995) == ["0,750 (media de 4 dueños)", "Cumple"]
    assert estado("AUC-ROC en impostores cruzados", auc=0.7494)[1] == "Por debajo"
    assert estado("Latencia de la inferencia", lat={"n": 5, "mediana": 99.96, "maximo": 120.0})[1] == "Por encima"
    assert estado("Latencia de la inferencia", lat={"n": 5, "mediana": 99.94, "maximo": 120.0})[1] == "Cumple"
    assert estado("H1: diferencia de AUC (LT − T)", t=0.8004, lt=0.8)[0] == "0,000, sin IC (4 dueños)"
    assert estado("H1: diferencia de AUC (LT − T)", t=0.8, lt=0.8)[0] == "0,000, sin IC (4 dueños)"


def test_una_corrida_oficial_exploratoria_cuenta_los_duenos_evaluados(tmp_path):
    # Probador, 06/12: sin validos, la tabla decía «sin IC (0 dueños)» y el resumen «0 participantes cumplen».
    seis = [f"P{i:02d}" for i in range(1, 7)]
    R = dict(_R(validos=0), estado="exploratoria", duenos=seis, elegidos=[{"codigo": c} for c in seis])
    filas = rp.filas_criterios(dt.date(2026, 12, 6), 0, 2, 0.7, R, None)
    assert _fila(filas, "H1: diferencia de AUC (LT − T)")[2:] == ["+0,209", "IC en el artículo"]
    assert _fila(filas, "AUC-ROC en impostores cruzados")[2] == "0,900 (media de 6 dueños)"
    assert rp.texto_resultado_resumen(R).endswith("están en su sección.")
    filas = rp.filas_criterios(dt.date(2026, 12, 6), 0, 2, 0.7, dict(R, duenos=seis[:3]), None)
    assert _fila(filas, "H1: diferencia de AUC (LT − T)")[2] == "+0,209, sin IC (3 dueños)"


def test_bordes_de_la_latencia_la_bateria_y_el_tope(tmp_path, monkeypatch):
    sin_medir = rp.filas_criterios(dt.date(2026, 12, 6), 4, 2, 0.7, None, {"latencia": {"n": 0, "mediana": 3.0}})
    assert _fila(sin_medir, "Latencia de la inferencia")[3] == "Pendiente"
    # La batería se midió el 04/12: ese mismo día ya cuenta.
    assert _fila(rp.filas_criterios(dt.date(2026, 12, 4), 4, 2, 0.7, None, None),
                 "Batería atribuible a la app")[2:] == list(rp.BATERIA[1:])
    # El día del tope todavía se recoge: el resumen sigue en presente.
    from test_participantes import con_modelo
    D = con_modelo(escenario("tope"))
    D["extraido_en"] = dt.datetime(2026, 12, 2, 20, 0, tzinfo=rp.pa.LIMA).isoformat()
    _, parrafos = _tablas_y_parrafos(tmp_path, monkeypatch, D)
    assert "envían datos reales; la meta es" in parrafos


def test_h2_no_se_responde_si_los_duenos_no_llegan_al_minimo_por_grupo():
    cuatro = rp.texto_h2(4)
    assert "no se responde" in cuatro and "4 dueños válidos" in cuatro and "al menos 5" in cuatro
    assert "no se responde" in rp.texto_h2(1) and "1 dueño válido" in rp.texto_h2(1)
    cinco = rp.texto_h2(5)
    assert "no se responde" not in cinco and "está en el artículo" in cinco


@pytest.mark.parametrize("v, texto", [(None, "—"), (0.2093, "+0,209"), (-0.0342, "−0,034"),
                                      (-0.00018, "0,000"), (0.0004, "0,000"), (0.0, "0,000")])
def test_el_signo_es_el_de_la_cifra_redondeada(v, texto):
    assert rp._con_signo(v) == texto


@pytest.mark.parametrize("algoritmo, nombre", [("bosque", "bosque aleatorio"), ("mlp", "MLP"), ("knn", "kNN"),
                                               ("isolation_forest", "Isolation Forest"),
                                               ("autoencoder", "autoencoder"), ("otro", "otro")])
def test_nombre_del_algoritmo_en_una_frase(algoritmo, nombre):
    assert rp._nombre(algoritmo) == nombre


def _R_algoritmos(cambios: dict | None = None):
    """El resumen de _dos_duenos, con {(código, algoritmo, grupo, métrica): valor} cambiados."""
    from test_participantes import _dos_duenos
    D = _dos_duenos()
    for (cod, alg, grupo, metrica), v in (cambios or {}).items():
        for r in D["modelos_metricas"]:
            if (r["codigo"], r["algoritmo"], r["grupo"]) == (cod, alg, grupo):
                r[metrica] = v
    return rp.pa.resumen_modelos(D)


def test_los_textos_por_algoritmo_dicen_las_cifras_de_la_corrida():
    R = _R_algoritmos()
    auc = rp.texto_auc_algoritmos(R)
    # Con LT: bosque 0,89 y knn 0,70; solo el bosque llega a 0,75. El knn gana 0,15 y el bosque 0,24.
    assert "1 de 2 algoritmos llega a la meta de 0,75 (bosque aleatorio)" in auc
    assert "El que menos gana con el lugar es el kNN: de 0,550 a 0,700" in auc
    assert "rayas son anchas" in auc  # 2 dueños
    eer = rp.texto_eer_algoritmos(R)
    assert "el EER del bosque aleatorio no cambia (0,210); sumar el movimiento lo deja en 0,210" in eer
    err = rp.texto_errores_algoritmos(R)
    assert "un FRR bajo solo sirve si el FAR también lo es" in err
    assert "El bosque aleatorio, el de mejor AUC-ROC, se lo pide al dueño en el 9,0 %" in err
    assert "casi no le pide" not in err  # el de menor FRR es el mismo bosque


def test_el_contraste_de_errores_nombra_al_de_menor_frr_si_no_es_el_mejor():
    R = _R_algoritmos({("P01", "knn", "LT", "frr_medio"): 0.0, ("P02", "knn", "LT", "frr_medio"): 0.02,
                       ("P01", "knn", "LT", "far_medio"): 0.9, ("P02", "knn", "LT", "far_medio"): 0.94})
    err = rp.texto_errores_algoritmos(R)
    assert "el kNN casi no le pide el PIN al dueño (1,0 %), pero deja pasar sin PIN el 92,0 %" in err
    eer = rp.texto_eer_algoritmos(_R_algoritmos({("P01", "knn", "LT", "eer"): 0.01,
                                                   ("P02", "knn", "LT", "eer"): 0.03}))
    assert "El más bajo con LT es el del kNN (0,020)." in eer


def test_la_tabla_de_h1_por_algoritmo_y_su_nota():
    filas = rp.filas_h1_algoritmos(_R_algoritmos())
    assert filas[0] == ["Algoritmo", "T → LT", "T → LTM", "LT → LTM"]
    assert filas[1] == ["Bosque aleatorio", "+0,240", "+0,250", "+0,010"]
    assert filas[2][0] == "kNN" and filas[2][3] == "−0,010"


def test_los_textos_por_algoritmo_aguantan_una_corrida_sin_cifras():
    R = {"algoritmos": [], "duenos": [], "mejor": None, "por_metrica": {}, "h1_algoritmos": []}
    for texto in (rp.texto_auc_algoritmos(R), rp.texto_eer_algoritmos(R), rp.texto_errores_algoritmos(R)):
        assert texto and "None" not in texto
    assert rp.filas_h1_algoritmos(R) == [["Algoritmo", "T → LT", "T → LTM", "LT → LTM"]]
    doc = Mock()
    rp.seccion_algoritmos(doc, R, Path("."), "los dueños válidos", [])
    assert not doc.mock_calls  # sin algoritmos, ni el subtítulo
    # Un datos.json anterior, sin por_metrica: los textos no se rompen.
    viejo = {"algoritmos": ["bosque"], "duenos": ["P01"], "mejor": "bosque"}
    assert "None" not in rp.texto_eer_algoritmos(viejo) + rp.texto_errores_algoritmos(viejo)


def test_el_eer_dice_si_sube_baja_o_no_cambia():
    sube = rp.texto_eer_algoritmos(_R_algoritmos({("P01", "bosque", "T", "eer"): 0.10, ("P02", "bosque", "T", "eer"): 0.10,
                                                  ("P01", "bosque", "LT", "eer"): 0.30,
                                                  ("P02", "bosque", "LT", "eer"): 0.30}))
    assert "sube de 0,100 a 0,300" in sube and "baja" not in sube
    baja = rp.texto_eer_algoritmos(_R_algoritmos({("P01", "bosque", "LT", "eer"): 0.02,
                                                  ("P02", "bosque", "LT", "eer"): 0.02}))
    assert "baja de 0,210 a 0,020" in baja
    # Empate en el EER con LT: gana el bosque, que ya se nombró; no se repite.
    assert "El más bajo con LT" not in rp.texto_eer_algoritmos(_R_algoritmos())


def test_el_contraste_de_errores_solo_si_deja_pasar_a_casi_todos():
    # El kNN pide poco el PIN, pero también deja pasar poco: no es «un modelo que no pide el PIN a nadie».
    R = _R_algoritmos({("P01", "knn", "LT", "frr_medio"): 0.05, ("P02", "knn", "LT", "frr_medio"): 0.05,
                       ("P01", "knn", "LT", "far_medio"): 0.05, ("P02", "knn", "LT", "far_medio"): 0.05})
    err = rp.texto_errores_algoritmos(R)
    assert "casi no le pide" not in err and "a nadie" not in err
    # Si el mejor deja pasar menos de lo que molesta al dueño, no se habla de «el precio».
    R = _R_algoritmos({(c, "bosque", "LT", m): v for c in ("P01", "P02")
                       for m, v in (("frr_medio", 0.30), ("far_medio", 0.10))})
    err = rp.texto_errores_algoritmos(R)
    assert "deja pasar el 10,0 % de las de otra persona." in err and "el precio" not in err


def test_con_un_solo_dueno_no_hay_raya():
    from test_participantes import con_modelo
    auc = rp.texto_auc_algoritmos(rp.pa.resumen_modelos(con_modelo({})))
    assert "del único dueño" in auc and "los 1 dueño" not in auc and "rayas son anchas" not in auc


def _R_manual(auc_t: dict, auc_lt: dict, duenos: int) -> dict:
    por = {"auc_roc": {**{(a, "T"): (v, None) for a, v in auc_t.items()},
                       **{(a, "LT"): (v, None) for a, v in auc_lt.items()}}}
    return {"algoritmos": list(auc_lt), "duenos": [f"P{i:02d}" for i in range(duenos)], "mejor": list(auc_lt)[0],
            "por_metrica": por}


def test_la_meta_cuenta_la_cifra_como_se_escribe_y_los_bordes_del_texto():
    texto = rp.texto_auc_algoritmos(_R_manual({"bosque": 0.6, "knn": 0.6}, {"bosque": 0.75, "knn": 0.7496}, 5))
    assert "2 de 2 algoritmos llegan a la meta" in texto
    assert "rayas son anchas" not in texto  # con 5 dueños ya no se avisa
    uno = rp.texto_auc_algoritmos(_R_manual({"bosque": 0.6}, {"bosque": 0.8}, 4))
    assert "El que menos gana" not in uno and "1 de 1 algoritmo llega" in uno and "rayas son anchas" in uno
    pierden = rp.texto_auc_algoritmos(_R_manual({"bosque": 0.7, "knn": 0.65}, {"bosque": 0.6, "knn": 0.4}, 4))
    assert "El que más pierde con el lugar es el kNN: de 0,650 a 0,400" in pierden


def test_la_nota_de_h1_por_algoritmo_segun_los_duenos():
    for n, esperado in ((4, "Sin intervalo de confianza"), (5, "analisis/h1.csv")):
        R = _R_algoritmos()
        R["duenos"] = [f"P{i:02d}" for i in range(n)]
        doc = Mock()
        monkeypatch_g = Mock()
        viejo = rp.g
        rp.g = monkeypatch_g
        try:
            rp.seccion_algoritmos(doc, R, Path("."), "los dueños válidos", ["T", "LT", "LTM"])
        finally:
            rp.g = viejo
        nota = doc.tabla.call_args.args[3]
        assert esperado in nota
        assert doc.figura.call_count == 3


def test_los_femeninos_llevan_la_y_de_la():
    assert rp._el("regresion_logistica") == "la regresión logística"
    assert rp._el("bosque", mayuscula=True) == "El bosque aleatorio"
    assert rp._del("regresion_logistica") == "de la regresión logística" and rp._del("knn") == "del kNN"
    R = _R_manual({"regresion_logistica": 0.6, "bosque": 0.6}, {"regresion_logistica": 0.65, "bosque": 0.9}, 4)
    R["mejor"] = "bosque"
    assert "El que menos gana con el lugar es la regresión logística" in rp.texto_auc_algoritmos(R)
    R = _R_algoritmos()
    R["mejor"] = "regresion_logistica"
    R["por_metrica"]["eer"][("regresion_logistica", "T")] = (0.3, None)
    R["por_metrica"]["eer"][("regresion_logistica", "LT")] = (0.2, None)
    R["por_metrica"]["frr_medio"][("regresion_logistica", "LT")] = (0.1, None)
    R["por_metrica"]["far_medio"][("regresion_logistica", "LT")] = (0.4, None)
    eer, err = rp.texto_eer_algoritmos(R), rp.texto_errores_algoritmos(R)
    assert "el EER de la regresión logística baja" in eer and "del regresión" not in eer
    assert "La regresión logística, el de mejor AUC-ROC" in err and "El regresión" not in err


def test_las_comparaciones_usan_la_cifra_que_se_escribe():
    assert rp._cambio(0.2101, 0.2099) == "no cambia (0,210)"
    casi = rp.texto_auc_algoritmos(_R_manual({"bosque": 0.6, "knn": 0.7004}, {"bosque": 0.9, "knn": 0.6996}, 5))
    assert "El que menos gana con el lugar es el kNN: de 0,700 a 0,700" in casi and "pierde" not in casi
    R = _R_algoritmos({(c, "bosque", "LT", m): v for c in ("P01", "P02")
                       for m, v in (("frr_medio", 0.1), ("far_medio", 0.10001))})
    assert "el precio" not in rp.texto_errores_algoritmos(R)
    # Empate escrito en el EER con LT: no se nombra a otro como «el más bajo».
    R = _R_algoritmos({(c, "knn", "LT", "eer"): 0.2099 for c in ("P01", "P02")}
                      | {(c, "bosque", "LT", "eer"): 0.2101 for c in ("P01", "P02")})
    assert "El más bajo con LT" not in rp.texto_eer_algoritmos(R)


def test_bordes_del_contraste_de_errores():
    def con(frr_knn, far_knn, far_bosque):
        return rp.texto_errores_algoritmos(_R_algoritmos(
            {(c, a, "LT", m): v for c in ("P01", "P02") for a, m, v in
             (("knn", "frr_medio", frr_knn), ("knn", "far_medio", far_knn), ("bosque", "far_medio", far_bosque))}))
    assert "casi no le pide" in con(0.01, 0.5, 0.2)       # 0,5 justo cuenta
    assert "casi no le pide" not in con(0.01, 0.6, 0.8)   # deja pasar menos que el mejor
    igual = rp.texto_errores_algoritmos(_R_algoritmos(
        {(c, "bosque", "LT", m): 0.2 for c in ("P01", "P02") for m in ("frr_medio", "far_medio")}))
    assert "deja pasar el 20,0 % de las de otra persona." in igual and "el precio" not in igual


def test_sin_duenos_no_se_habla_del_unico():
    assert "único dueño" not in rp.texto_auc_algoritmos(_R_manual({"bosque": 0.6}, {"bosque": 0.8}, 0))


def test_la_tabla_de_h1_dice_cuantos_duenos_cuando_faltan():
    from test_participantes import _dos_duenos
    D = _dos_duenos()
    D["modelos_metricas"] = [r for r in D["modelos_metricas"]
                             if (r["codigo"], r["algoritmo"], r["grupo"]) != ("P02", "knn", "LT")]
    R = rp.pa.resumen_modelos(D)
    filas = rp.filas_h1_algoritmos(R)
    assert filas[2][1] == "+0,150 (1)" and filas[2][2] == "+0,140" and filas[1][1] == "+0,240"
    assert rp._h1_incompleta(R) and not rp._h1_incompleta(_R_algoritmos())
