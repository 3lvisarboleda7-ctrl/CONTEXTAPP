"""Los resultados de la prueba de campo, sin bases de datos."""

import json
from datetime import UTC, date, datetime, timedelta

import pytest
from adaptacion_svc import juicio, resultados
from contextapp_comun import bucle
from test_juicio import LIMA, MOMENTO, P1, P2, confirmado, rid
from test_juicio import _sobre as sobre_de

DESDE, HASTA = date(2026, 12, 19), date(2026, 12, 25)
CODIGOS = {P1: "P05", P2: "P01"}


def evaluado(participante, n, *, nivel="bajo", modo="activo", puntaje=0.7, latencia=3,
             version="v1", **kw):
    accion = {"bajo": "permitio", "medio": "pidio_pin", "alto": "oculto"}[nivel]
    data = {
        "eventoRiesgoId": rid(n), "modeloVersion": version, "puntaje": puntaje, "nivel": nivel,
        "accion": accion if modo == "activo" else "permitio", "modo": modo, "esCritica": True}
    if latencia is not None:
        data["latenciaMs"] = latencia
    return sobre_de("riesgo.evaluado.v1", data, participante, **kw)


def calcular(sobres, **kw):
    return resultados.calcular(sobres, CODIGOS, DESDE, HASTA, **kw)


@pytest.mark.parametrize(
    ("k", "n", "inferior", "superior"),
    # Valores de statsmodels.stats.proportion.proportion_confint(method="wilson").
    [(11, 217, 0.0285378, 0.0884758), (0, 13, 0.0, 0.2280954), (5, 5, 0.5655175, 1.0)],
)
def test_el_intervalo_es_el_de_wilson(k, n, inferior, superior):
    p = resultados.wilson(k, n)
    assert (p.valor, p.inferior, p.superior) == pytest.approx((k / n, inferior, superior), abs=1e-6)


def test_el_intervalo_no_se_sale_de_0_a_1():
    # Sin acotar, el redondeo da 1.0000000000000002 y -1.4e-17.
    assert resultados.wilson(16, 16).superior == 1.0
    assert resultados.wilson(0, 21).inferior == 0.0


def test_sin_datos_no_hay_proporcion_y_una_imposible_se_rechaza():
    assert resultados.wilson(0, 0) == resultados.Proporcion(0, 0, None, None, None)
    for k, n in ((2, 1), (-1, 3), (1, 0), (-1, 0)):
        with pytest.raises(ValueError):
            resultados.wilson(k, n)


def test_el_frr_cuenta_medio_y_alto_en_todos_los_modos():
    r = calcular([
        evaluado(P1, 1), evaluado(P1, 2, nivel="medio"), evaluado(P1, 3, nivel="alto"),
        evaluado(P1, 4, nivel="medio", modo="sombra"), evaluado(P1, 5, modo="pausado"),
    ])["P05"]
    assert (r.frr.k, r.frr.n, r.frr_oculta.k, r.frr_oculta.n) == (3, 5, 1, 5)
    assert {m: (p.k, p.n) for m, p in r.por_modo.items()} == {
        "sombra": (1, 1), "activo": (2, 3), "pausado": (0, 1)}


def test_lo_de_otra_persona_no_es_del_dueno():
    r = calcular([
        evaluado(P1, 1), evaluado(P1, 2, nivel="medio"),
        confirmado(P1, rid(2), False),
        evaluado(P1, 3, nivel="alto", origen="simulacro"),
        evaluado(P1, 4, origen="simulacro"),
    ])["P05"]
    assert (r.frr.k, r.frr.n) == (0, 1)
    assert (r.simulacro_detectado.k, r.simulacro_detectado.n) == (1, 2)
    assert r.tasa_por_dia == {"2026-12-19": None}


def test_las_respuestas_son_de_los_pin_pedidos_en_activo():
    r = calcular([
        *(evaluado(P1, n, nivel="medio") for n in (1, 2, 3)),
        *(confirmado(P1, rid(n), True) for n in (1, 2, 3)),
        *(evaluado(P1, n, nivel="alto") for n in (4, 5)),
        *(confirmado(P1, rid(n), False) for n in (4, 5)),
        evaluado(P1, 6, nivel="medio"),
        evaluado(P1, 7, nivel="medio", modo="sombra"),
        evaluado(P1, 8),
        evaluado(P1, 9, nivel="medio", origen="simulacro"),
    ])["P05"]
    assert (r.pin_pedidos, r.fui_yo, r.no_fui_yo, r.sin_responder) == (6, 3, 2, 1)


def test_el_dia_es_el_de_lima_y_los_dos_bordes_entran():
    def en(*cuando, n):
        return evaluado(P1, n, nivel="medio", momento=datetime(*cuando, tzinfo=LIMA))

    r = calcular([
        en(2026, 12, 18, 23, 59, n=1), en(2026, 12, 19, 0, 0, n=2),
        en(2026, 12, 25, 23, 59, n=3), en(2026, 12, 26, 0, 0, n=4),
    ])["P05"]
    assert (r.frr.n, r.dias) == (2, 2)
    assert list(r.tasa_por_dia) == ["2026-12-19", "2026-12-25"]


def test_el_dia_es_el_de_lima_aunque_la_hora_venga_en_utc():
    def en(*cuando, n, **kw):
        return evaluado(P1, n, momento=datetime(*cuando, tzinfo=UTC), **kw)

    r = calcular([
        en(2026, 12, 19, 4, 59, n=1),  # el 18 en Lima
        en(2026, 12, 19, 15, 0, n=2), en(2026, 12, 20, 4, 30, n=3),  # las dos, el 19
        en(2026, 12, 26, 4, 59, n=4),  # el 25
        en(2026, 12, 22, 15, 0, n=5, origen="simulacro"),  # no es un día del dueño
    ])["P05"]
    assert (r.frr.n, r.dias, list(r.tasa_por_dia)) == (3, 2, ["2026-12-19", "2026-12-25"])


def test_la_tasa_del_dia_es_solo_del_dueno():
    r = calcular([
        *(evaluado(P1, n) for n in range(1, 6)),
        *(evaluado(P1, n, nivel="alto", origen="simulacro") for n in range(6, 11)),
        *(evaluado(P1, n, nivel="alto") for n in (11, 12)),
        *(confirmado(P1, rid(n), False) for n in (11, 12)),
    ])["P05"]
    assert r.tasa_por_dia == {"2026-12-19": 0.0}


def test_el_primer_dia_activo_no_es_el_de_una_pausa_y_cuenta_el_de_un_simulacro():
    dia = timedelta(days=1)
    r = calcular([
        evaluado(P1, 1, modo="pausado"),
        evaluado(P1, 2, momento=MOMENTO + dia, origen="simulacro"),
        evaluado(P1, 3, momento=MOMENTO + 2 * dia),
    ])["P05"]
    assert r.primer_dia_activo == "2026-12-20"


def test_solo_pausado_no_dice_que_siguio_en_sombra():
    t = resultados.texto(calcular([evaluado(P1, 1, modo="pausado")]))
    assert "ninguno en estas fechas" in t
    assert "siguió" not in t


def test_la_tasa_del_dia_necesita_cinco_y_el_primer_dia_activo_es_el_primero():
    un_dia = timedelta(days=1)
    r = calcular(
        [evaluado(P1, n, nivel="medio" if n == 1 else "bajo", modo="sombra") for n in range(1, 6)]
        + [evaluado(P1, n, momento=MOMENTO + un_dia * (n - 9)) for n in (12, 11)]
    )["P05"]
    assert r.tasa_por_dia == {"2026-12-19": 0.2, "2026-12-21": None, "2026-12-22": None}
    assert r.primer_dia_activo == "2026-12-21"
    assert calcular([evaluado(P1, 1, modo="sombra")])["P05"].primer_dia_activo is None


def test_la_latencia_cuenta_todas_y_sobrevive_a_las_que_no_la_traen():
    r = calcular([
        *(evaluado(P1, n, latencia=n) for n in range(1, 21)),
        evaluado(P1, 30, latencia=100, origen="simulacro"), evaluado(P1, 31, latencia=None),
        evaluado(P1, 32, latencia=0),
    ])["P05"]
    assert (r.latencia_n, r.latencia_max_ms) == (22, 100)
    assert r.latencia_mediana_ms == pytest.approx(10.5)
    assert r.latencia_p95_ms == pytest.approx(19.95)
    sin = calcular([evaluado(P1, 1, latencia=None)])["P05"]
    assert (sin.latencia_n, sin.latencia_mediana_ms, sin.latencia_max_ms) == (0, None, None)


def test_una_latencia_imposible_no_frena_a_las_demas():
    r = calcular([
        evaluado(P1, 1, latencia=10**400), evaluado(P1, 2, latencia=3_600_001),
        evaluado(P1, 3, latencia=3_600_000), evaluado(P1, 4, latencia=2),
    ])
    assert (r["P05"].latencia_n, r["P05"].latencias_imposibles) == (2, 2)
    assert (r["P05"].latencia_mediana_ms, r["P05"].latencia_max_ms) == (1_800_001, 3_600_000)
    assert "2 imposibles descartadas" in resultados.texto(r)


def test_un_puntaje_0_no_es_sin_puntaje_y_el_de_un_simulacro_tambien_cuenta():
    r = calcular([
        evaluado(P1, 1, puntaje=0), evaluado(P1, 2, puntaje=None, nivel="alto", origen="simulacro"),
    ])["P05"]
    assert r.sin_puntaje == 1


def test_los_sin_puntaje_y_las_versiones():
    r = calcular([
        evaluado(P1, 1, puntaje=None, nivel="alto"), evaluado(P1, 2, version="v2"),
        evaluado(P1, 3, version="v2"),
    ])["P05"]
    assert (r.sin_puntaje, r.versiones) == (1, ["v1", "v2"])


def test_cada_persona_aparte_y_todos_juntos():
    sobres = [evaluado(P1, 1, nivel="medio"), evaluado(P2, 2), evaluado(P2, 3)]
    r = calcular(sobres, nombres={"P05": "P02"})
    assert list(r) == ["P01", "P02", "todos"]
    assert [(x.frr.k, x.frr.n) for x in r.values()] == [(0, 2), (1, 1), (1, 3)]
    assert list(calcular(sobres[:1])) == ["P05"], "una sola persona no lleva total"
    assert calcular([]) == {}


def test_el_texto_dice_lo_que_hay_y_no_identifica_a_nadie():
    t = resultados.texto(calcular([
        evaluado(P1, 1, nivel="medio"), evaluado(P1, 2, modo="sombra"),
        evaluado(P2, 3, latencia=None, modo="sombra"),
    ]))
    assert "50.0% (1 de 2; IC 95 %" in t
    assert "sombra 1, activo 1, pausado 0" in t
    assert "ninguno en estas fechas" in t
    assert "imposibles" not in t
    assert P1 not in t and P2 not in t
    assert resultados.texto({}) == "sin evaluaciones en esas fechas"


def test_el_texto_completo_de_una_persona():
    """Todos los números distintos: así una línea con el dato de otra se nota."""
    un_dia = timedelta(days=1)
    sobres = [
        *(evaluado(P1, n, latencia=n) for n in range(1, 13)),
        *(evaluado(P1, n, nivel="medio", latencia=20) for n in range(13, 16)),
        evaluado(P1, 16, nivel="alto", latencia=40, puntaje=None),
        evaluado(P1, 17, nivel="alto", latencia=40, momento=MOMENTO + un_dia, modo="pausado"),
        *(evaluado(P1, n, nivel="medio", origen="simulacro", latencia=9) for n in range(20, 26)),
        evaluado(P1, 26, origen="simulacro", latencia=9, version="v2"),
        confirmado(P1, rid(13), True), confirmado(P1, rid(14), True), confirmado(P1, rid(15), True),
    ]
    assert resultados.texto(calcular(sobres)) == (
        "== P05\n"
        "   FRR (PIN u ocultar al dueño): 29.4% (5 de 17; IC 95 % 13.3% a 53.1%)\n"
        "   de eso, ocultar:              11.8% (2 de 17; IC 95 % 3.3% a 34.3%)\n"
        "   evaluaciones del dueño:       17 en 2 días (sombra 0, activo 16, pausado 1)\n"
        "   tasa por día:                 12-19 25%, 12-20 —\n"
        "   primer día activo:            2026-12-19\n"
        "   PIN pedidos en activo:        4 (fui yo 3, no fui yo 0, sin responder 1)\n"
        "   latencia:                     mediana 9 ms, P95 37 ms, máxima 40 ms (24)\n"
        "   sin puntaje (M4):             1\n"
        "   simulacros detectados:        85.7% (6 de 7; IC 95 % 48.7% a 97.4%)\n"
        "   modelos:                      v1, v2"
    )


def test_no_se_puede_negar_la_evaluacion_que_ocupo_el_lugar_de_otro():
    pares = juicio.emparejar([
        confirmado(P1, rid(1), False), evaluado(P2, 1), evaluado(P1, 1)])
    assert [(s.participante, f) for s, _, f in pares] == [(P2, None)]


def test_emparejar_devuelve_los_simulacros_y_el_juicio_los_descarta():
    sobres = [evaluado(P1, 1), evaluado(P1, 2, origen="simulacro"), confirmado(P1, rid(2), False)]
    assert [(s.campo("eventoRiesgoId"), f) for s, _, f in juicio.emparejar(sobres)] == [
        (rid(1), None), (rid(2), False)]
    assert len(juicio.desde_sobres(sobres)[P1]) == 1


class _Conexion:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


@pytest.fixture
def con_outbox(monkeypatch):
    async def conectar(url, **_):
        assert url == "postgresql://dev"
        return _Conexion()

    async def leer(_datos, _log):
        return [evaluado(P1, 1, nivel="medio"), evaluado(P2, 2)], CODIGOS

    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://dev")
    monkeypatch.setattr(resultados.psycopg.AsyncConnection, "connect", conectar)
    monkeypatch.setattr(juicio, "leer_outbox", leer)


FECHAS = ["--desde", "2026-12-19", "--hasta", "2026-12-25"]


def test_la_linea_de_comandos_imprime_y_guarda(con_outbox, capsys, tmp_path):
    salida = tmp_path / "r.json"
    bucle.ejecutar(resultados.main([*FECHAS, "--codigo", "P05=P02", "--json", str(salida)]))
    assert "== P02" in capsys.readouterr().out
    guardado = json.loads(salida.read_text(encoding="utf-8"))
    assert list(guardado) == ["P01", "P02", "todos"]
    assert guardado["P02"]["frr"]["k"] == 1
    assert P1 not in salida.read_text(encoding="utf-8")


@pytest.mark.parametrize("malos", [
    [],
    ["--desde", "2026-12-19"],
    ["--desde", "2026-12-25", "--hasta", "2026-12-19"],
    [*FECHAS, "--codigo", "P05"],
    [*FECHAS, "--codigo", "=P02"],
    [*FECHAS, "--codigo", "P05=P09", "--codigo", "P01=P09"],
    [*FECHAS, "--codigo", "P05=P01"],
    [*FECHAS, "--codigo", "P05=P02", "--codigo", "P05=P03"],
    [*FECHAS, "--codigo", "P05=P02", "--codigo", "P05=P02"],
    [*FECHAS, "--codigo", "P05=todos"],
    [*FECHAS, "--codigo", "P05=P02=P03"],
    [*FECHAS, "--codigo", "P05= P02"],
    [*FECHAS, "--codigo", "P5=P02"],
    [*FECHAS, "--codigo", "P05=P12345"],
])
def test_los_argumentos_que_mezclarian_personas_o_fechas_se_rechazan(con_outbox, malos):
    with pytest.raises(SystemExit):
        bucle.ejecutar(resultados.main(malos))


def test_avisa_de_un_codigo_sin_evaluaciones(con_outbox, monkeypatch):
    avisos = []

    class Registro:
        def warning(self, texto, *args):
            avisos.append(texto % args)

    monkeypatch.setattr(resultados.obs, "configurar_log", lambda _: Registro())
    bucle.ejecutar(resultados.main([*FECHAS, "--codigo", "P05=P02", "--codigo", "P09=P08"]))
    assert avisos == ["sin evaluaciones de P09"]


def test_intercambiar_dos_codigos_si_vale(con_outbox, capsys):
    bucle.ejecutar(resultados.main([*FECHAS, "--codigo", "P05=P01", "--codigo", "P01=P05"]))
    assert "== P01\n   FRR (PIN u ocultar al dueño): 100.0%" in capsys.readouterr().out


def test_un_solo_dia_vale(con_outbox, capsys):
    bucle.ejecutar(resultados.main(["--desde", "2026-12-19", "--hasta", "2026-12-19"]))
    assert "== todos" in capsys.readouterr().out
