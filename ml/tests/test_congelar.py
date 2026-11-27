"""El congelamiento de un corte, ensayado sobre tablas sintéticas (sin bases)."""

import csv
import json
import shutil
import subprocess
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import pytest

from contextapp_ml import congelar as mod
from contextapp_ml.congelar import (
    GrupoInvalido,
    congelar,
    main,
    revisar_grupo,
    ultimo_dia,
    verificar,
)
from contextapp_ml.extraccion import leer

IDS = {f"P0{i}": f"{i}{i}{i}{i}{i}{i}{i}{i}-0000-0000-0000-000000000000" for i in range(1, 7)}
AHORA = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)  # 04:00 del 03/12 en Lima
TRAZA = {"commit": "abc1234", "arbol_limpio": True, "versiones": {"python": "3.12"},
         "uv_lock_sha256": "0" * 64}


def _utc(texto):
    return datetime.fromisoformat(texto).replace(tzinfo=UTC)


def tablas():
    """P01 y P02 terminaron antes del 03/12; P03 sigue; P04 se retiró; P05 sin día 1."""
    inicios = {
        "P01": _utc("2026-11-01T15:00"),   # día 1 el 01/11 → último 30/11
        # 04:00 UTC del 03/11 = 23:00 del 02/11 en Lima: día 1 el 02/11 → último 01/12.
        "P02": _utc("2026-11-03T04:00"),
        "P03": _utc("2026-11-10T15:00"),   # su día 30 sería el 09/12: último 02/12 (tope)
        "P04": _utc("2026-11-01T15:00"),
        "P05": None,
    }
    participantes = pd.DataFrame({
        "participante_id": [IDS[c] for c in inicios],
        "codigo": list(inicios),
        "inicio_recoleccion": list(inicios.values()),
        "retirado_en": [None, None, None, _utc("2026-11-20T15:00"), None],
    })
    t = _utc("2026-11-15T15:00")
    ubicaciones = pd.DataFrame({
        "participante_id": [IDS[c] for c in ("P01", "P02", "P03", "P04")],
        "evento_id": ["e1", "e2", "e3", "e4"],
        "capturado_en": [t] * 4,
        "latitud": [-12.05] * 4,
        "longitud": [-77.04] * 4,
        "recibido_en": [t] * 4,
    })
    return {"participantes": participantes, "ubicaciones": ubicaciones}


def correr(destino, codigos=("P01", "P02"), corte=date(2026, 12, 3), ahora=AHORA, datos=None):
    return congelar(datos or tablas(), destino, corte, list(codigos),
                    ahora=ahora, trazabilidad=TRAZA)


def test_congela_a_todos_con_huellas_y_registro(tmp_path):
    destino = tmp_path / "corte_2026-12-03"
    registro = correr(destino)
    # Todos los participantes quedan (impostores cruzados), menos quien se retiró.
    assert registro["participantes_en_datos"] == ["P01", "P02", "P03", "P05"]
    assert not (destino / "P04").exists()
    assert registro["grupo"] == {"P01": "2026-11-30", "P02": "2026-12-01"}
    assert registro["corte"] == "2026-12-03"
    assert registro["preliminar"] is False
    assert registro["extraido_en"] == "2026-12-03T04:00:00-05:00"
    assert registro["retirados_excluidos"] == 1
    assert registro["filas"] == {"participantes": 4, "ubicaciones": 3}
    assert registro["commit"] == "abc1234"
    guardado = json.loads((destino / "registro.json").read_text(encoding="utf-8"))
    assert guardado == registro
    with (destino / "huellas_sha256.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert [f["ruta"] for f in filas] == [
        f"{c}/{t}.parquet" for c in ("P01", "P02", "P03") for t in ("participantes", "ubicaciones")
    ] + ["P05/participantes.parquet"]
    assert all(f["sha256"] == mod.sha256_de(destino / f["ruta"]) for f in filas)
    assert not (tmp_path / "corte_2026-12-03.parcial").exists()
    assert verificar(destino) == []
    assert leer(destino)["ubicaciones"]["codigo"].tolist() == ["P01", "P02", "P03"]


def test_el_ultimo_dia_se_cuenta_en_hora_de_lima_y_con_el_tope():
    assert ultimo_dia(pd.Timestamp(_utc("2026-11-03T04:00"))) == date(2026, 12, 1)
    assert ultimo_dia(pd.Timestamp(_utc("2026-11-03T05:00"))) == date(2026, 12, 2)
    # Empezó el 10/11: el día 30 sería el 09/12, pero el tope es el 02/12 (0024).
    assert ultimo_dia(pd.Timestamp(_utc("2026-11-10T15:00"))) == date(2026, 12, 2)
    # Empezó el 03/11: cumple sus 30 días justo el 02/12.
    assert ultimo_dia(pd.Timestamp(_utc("2026-11-03T15:00"))) == date(2026, 12, 2)


def test_el_corte_es_el_dia_siguiente_al_ultimo():
    participantes = tablas()["participantes"]
    # P02 termina el 01/12: el 02/12 ya se puede congelar, el 01/12 no.
    assert revisar_grupo(participantes, ["P02"], date(2026, 12, 2), date(2026, 12, 2))
    with pytest.raises(GrupoInvalido, match="P02: sigue en recolección hasta el 2026-12-01"):
        revisar_grupo(participantes, ["P02"], date(2026, 12, 1), date(2026, 12, 2))


@pytest.mark.parametrize("codigos,motivo", [
    (["P01", "P03"], "P03: sigue en recolección hasta el 2026-12-02"),
    (["P01", "P04"], "P04: se retiró"),
    (["P05"], "P05: no tiene día 1"),
    (["P09"], "P09: no existe"),
    (["P01", "P01"], "códigos repetidos: P01"),
    ([], "el grupo está vacío"),
])
def test_un_grupo_invalido_no_escribe_nada(tmp_path, codigos, motivo):
    # El 02/12, el día del tope: P03 todavía recolecta.
    with pytest.raises(GrupoInvalido, match=motivo):
        correr(tmp_path / "corte", codigos=codigos, corte=date(2026, 12, 2))
    assert list(tmp_path.iterdir()) == []


def test_avisa_todos_los_problemas_juntos(tmp_path):
    with pytest.raises(GrupoInvalido) as error:
        correr(tmp_path / "corte", codigos=["P03", "P04", "P09"], corte=date(2026, 12, 2))
    assert all(c in str(error.value) for c in ("P03:", "P04:", "P09:"))


def test_un_corte_que_todavia_no_llega_se_rechaza(tmp_path):
    with pytest.raises(GrupoInvalido, match="todavía no llegó"):
        # 03/12 a las 02:00 UTC todavía es el 02/12 en Lima.
        correr(tmp_path / "corte", ahora=_utc("2026-12-03T02:00"))
    assert list(tmp_path.iterdir()) == []


def test_codigos_repetidos_en_la_base_se_rechazan(tmp_path):
    datos = tablas()
    datos["participantes"].loc[1, "codigo"] = "P01"
    with pytest.raises(GrupoInvalido, match="repetidos en participantes"):
        correr(tmp_path / "corte", codigos=["P01"], datos=datos)


@pytest.mark.parametrize("existente", ["corte", "corte.parcial"])
def test_nunca_pisa_un_corte_existente(tmp_path, existente):
    (tmp_path / existente).mkdir()
    (tmp_path / existente / "nota.txt").write_text("anterior", encoding="utf-8")
    with pytest.raises(FileExistsError):
        correr(tmp_path / "corte")
    assert (tmp_path / existente / "nota.txt").read_text(encoding="utf-8") == "anterior"
    assert sorted(p.name for p in tmp_path.iterdir()) == [existente]


def test_si_falla_a_medias_no_queda_nada(tmp_path, monkeypatch):
    def romper(_carpeta):
        raise OSError("disco lleno")

    monkeypatch.setattr(mod, "escribir_huellas", romper)
    with pytest.raises(OSError, match="disco lleno"):
        correr(tmp_path / "corte")
    assert list(tmp_path.iterdir()) == []


def test_verificar_detecta_cada_cambio(tmp_path):
    destino = tmp_path / "corte"
    correr(destino)
    assert verificar(destino) == []

    (destino / "P01" / "ubicaciones.parquet").write_bytes(b"otro")
    (destino / "P02" / "ubicaciones.parquet").unlink()
    (destino / "P03" / "extra.parquet").write_bytes(b"x")
    assert verificar(destino) == [
        "falta P02/ubicaciones.parquet",
        "sobra P03/extra.parquet",
        "cambió P01/ubicaciones.parquet",
    ]


def test_verificar_detecta_huellas_editadas_y_archivos_faltantes(tmp_path):
    destino = tmp_path / "corte"
    correr(destino)
    huellas = destino / "huellas_sha256.csv"
    huellas.write_text(huellas.read_text(encoding="utf-8") + "P09/usos.parquet,"
                       + "0" * 64 + "\n", encoding="utf-8")
    problemas = verificar(destino)
    assert problemas[0] == "huellas_sha256.csv no es el que se registró"
    assert "falta P09/usos.parquet" in problemas
    huellas.unlink()
    assert verificar(destino) == ["falta huellas_sha256.csv"]


def test_la_linea_de_comandos_verifica(tmp_path, capsys):
    destino = tmp_path / "corte"
    correr(destino)
    assert main(["--verificar", str(destino)]) == 0
    assert "Corte intacto" in capsys.readouterr().out
    (destino / "P01" / "ubicaciones.parquet").write_bytes(b"otro")
    assert main(["--verificar", str(destino)]) == 1
    assert "FALLA cambió P01/ubicaciones.parquet" in capsys.readouterr().out


def test_sin_corte_o_sin_bases_no_toca_nada(monkeypatch):
    with pytest.raises(SystemExit):
        main(["--codigos", "P01"])
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    monkeypatch.delenv("SERVICIOS_DB_URL", raising=False)
    with pytest.raises(SystemExit):
        main(["--corte", "2026-12-03", "--codigos", "P01"])


def test_con_cambios_sin_commitear_se_niega(monkeypatch):
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://x")
    monkeypatch.setenv("SERVICIOS_DB_URL", "postgresql://y")
    monkeypatch.setattr(mod, "trazabilidad", lambda: {**TRAZA, "arbol_limpio": False})
    monkeypatch.setattr(mod.extraccion, "consultar",
                        lambda *a: pytest.fail("no debe consultar las bases"))
    with pytest.raises(SystemExit):
        main(["--corte", "2026-12-03", "--codigos", "P01"])


def test_la_trazabilidad_trae_commit_y_versiones():
    traza = mod.trazabilidad()
    assert len(traza["commit"]) == 40
    assert isinstance(traza["arbol_limpio"], bool)
    assert traza["versiones"]["pandas"] == pd.__version__
    assert len(traza["uv_lock_sha256"]) == 64


def test_trazabilidad_detecta_cambios_en_un_repositorio_temporal(tmp_path):
    """Un archivo nuevo sin seguimiento también cuenta como cambio en el árbol."""
    if shutil.which("git") is None:
        pytest.skip("Git no está disponible")

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("init")
    git("config", "--local", "user.name", "Prueba")
    git("config", "--local", "user.email", "prueba@example.invalid")
    (tmp_path / "ml").mkdir()
    lock = tmp_path / "ml" / "uv.lock"
    lock.write_text("original", encoding="utf-8")
    git("add", "-f", "ml/uv.lock")
    git("-c", "commit.gpgSign=false", "commit", "-m", "Inicial")

    traza = mod.trazabilidad(tmp_path)
    assert traza["arbol_limpio"] is True
    assert traza["commit"] == git("rev-parse", "HEAD")
    assert {"versiones", "uv_lock_sha256"} <= traza.keys()
    lock.write_text("modificado", encoding="utf-8")
    assert mod.trazabilidad(tmp_path)["arbol_limpio"] is False
    git("checkout", "--", "ml/uv.lock")
    (tmp_path / "nuevo.txt").write_text("nuevo", encoding="utf-8")
    assert mod.trazabilidad(tmp_path)["arbol_limpio"] is False


def test_las_filas_sin_participante_no_se_congelan_y_se_cuentan(tmp_path):
    """Una cuenta borrada en Supabase deja sus filas en la PC sin código."""
    datos = tablas()
    t = _utc("2026-11-15T15:00")
    huerfana = {"participante_id": "99999999-0000-0000-0000-000000000000", "evento_id": "e9",
                "capturado_en": t, "latitud": -12.05, "longitud": -77.04, "recibido_en": t}
    datos["ubicaciones"] = pd.concat([datos["ubicaciones"], pd.DataFrame([huerfana])],
                                     ignore_index=True)
    destino = tmp_path / "corte"
    registro = correr(destino, datos=datos)
    assert not (destino / "sin_codigo").exists()
    assert "sin_codigo" not in registro["participantes_en_datos"]
    assert registro["filas_sin_participante_excluidas"] == {"ubicaciones": 1}
    assert registro["filas"]["ubicaciones"] == 3
    assert verificar(destino) == []


def test_sin_filas_huerfanas_el_registro_lo_dice_vacio(tmp_path):
    assert correr(tmp_path / "corte")["filas_sin_participante_excluidas"] == {}


def test_un_parcial_existente_se_avisa_antes_que_el_grupo(tmp_path):
    (tmp_path / "corte.parcial").mkdir()
    (tmp_path / "corte.parcial" / "nota.txt").write_text("anterior", encoding="utf-8")
    with pytest.raises(FileExistsError, match="corte.parcial"):
        correr(tmp_path / "corte", codigos=["P09"])
    assert (tmp_path / "corte.parcial" / "nota.txt").read_text(encoding="utf-8") == "anterior"


@pytest.mark.parametrize("contenido,archivo", [
    ("{", "registro.json"), ("[1, 2]", "registro.json"), (b"\xff\xfe", "registro.json"),
    ("otra,cosa\nx,y\n", "huellas_sha256.csv"),
])
def test_verificar_con_un_archivo_ilegible_lo_dice_sin_caerse(tmp_path, capsys, contenido,
                                                               archivo):
    destino = tmp_path / "corte"
    correr(destino)
    ruta = destino / archivo
    if isinstance(contenido, bytes):
        ruta.write_bytes(contenido)
    else:
        ruta.write_text(contenido, encoding="utf-8")
    assert f"{archivo} ilegible" in verificar(destino)
    assert main(["--verificar", str(destino)]) == 1
    assert f"FALLA {archivo} ilegible" in capsys.readouterr().out


def test_al_congelar_muestra_la_huella_del_registro(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://x")
    monkeypatch.setenv("SERVICIOS_DB_URL", "postgresql://y")
    monkeypatch.setattr(mod, "trazabilidad", lambda: TRAZA)
    monkeypatch.setattr(mod.extraccion, "consultar", lambda *a: tablas())
    monkeypatch.setattr(mod, "datetime", type("Reloj", (), {"now": staticmethod(lambda tz: AHORA)}))
    destino = tmp_path / "corte"
    assert main(["--corte", "2026-12-03", "--codigos", "P01", "P02",
                 "--destino", str(destino)]) == 0
    salida = capsys.readouterr().out
    assert f"Huella de registro.json: {mod.sha256_de(destino / 'registro.json')}" in salida


# --- Corte preliminar (las tandas del 25 y el 27/11, cronograma del 22/11) ----

def _con_datos_en_el_borde(corte):
    """Una ubicación de P03 un minuto antes de las 00:00 de Lima del corte y otra justo a
    esa hora, y su cobertura del día anterior y del día del corte."""
    datos = tablas()
    # En UTC, como las demás filas: así salen de la base.
    limite = pd.Timestamp(corte).tz_localize("America/Lima").tz_convert("UTC").to_pydatetime()
    borde = pd.DataFrame({
        "participante_id": [IDS["P03"]] * 2,
        "evento_id": ["antes", "en_el_corte"],
        "capturado_en": [limite - timedelta(minutes=1), limite],
        "latitud": [-12.05] * 2,
        "longitud": [-77.04] * 2,
        "recibido_en": [limite, limite],
    })
    datos["ubicaciones"] = pd.concat([datos["ubicaciones"], borde], ignore_index=True)
    datos["cobertura"] = pd.DataFrame({
        "participante_id": [IDS["P03"]] * 2,
        "dia": [corte - timedelta(days=1), corte],
        "ventanas": [96, 10],
        "eventos": [100, 5],
    })
    return datos


def test_un_corte_preliminar_acepta_a_quien_sigue_y_deja_solo_lo_de_antes(tmp_path):
    corte = date(2026, 11, 25)
    destino = tmp_path / "corte_2026-11-25"
    registro = congelar(_con_datos_en_el_borde(corte), destino, corte, ["P01", "P03"],
                        ahora=datetime(2026, 11, 25, 13, 0, tzinfo=UTC), trazabilidad=TRAZA,
                        preliminar=True)
    assert registro["preliminar"] is True
    # Los dos siguen en recolección: entran hasta el día anterior al corte.
    assert registro["grupo"] == {"P01": "2026-11-24", "P03": "2026-11-24"}
    datos = leer(destino)
    assert sorted(datos["ubicaciones"]["evento_id"]) == ["antes", "e1", "e2", "e3"]
    assert list(pd.to_datetime(datos["cobertura"]["dia"]).dt.date) == [date(2026, 11, 24)]
    assert verificar(destino) == []


def test_preliminar_respeta_el_dia_local_y_el_corte_al_correr_un_dia_despues(tmp_path):
    """Con la misma extracción, ambas corridas incluyen solo lo anterior a medianoche en Lima."""
    corte = date(2026, 11, 25)
    datos = _con_datos_en_el_borde(corte)
    participantes = datos["participantes"]
    # A las 22:00 del 24/11 en Lima ya es 25/11 en UTC.
    participantes.loc[participantes["codigo"] == "P03", "inicio_recoleccion"] = _utc("2026-11-25T03:00")
    datos["simulacros"] = pd.DataFrame({
        "participante_id": [IDS["P03"]] * 2,
        "simulacro_id": ["antes", "medianoche"],
        "iniciado_en": [_utc("2026-11-25T04:59"), _utc("2026-11-25T05:00")],
        "terminado_en": [_utc("2026-11-25T05:05")] * 2,
    })
    for dias in (0, 1):
        ahora = _utc("2026-11-25T13:00") + timedelta(days=dias)
        destino = tmp_path / f"corrida_{dias}"
        registro = congelar(datos, destino, corte, ["P03"], ahora=ahora, trazabilidad=TRAZA, preliminar=True)
        assert registro["grupo"] == {"P03": "2026-11-24"}
        guardadas = leer(destino)
        assert guardadas["simulacros"]["simulacro_id"].tolist() == ["antes"]
        assert sorted(guardadas["ubicaciones"]["evento_id"]) == ["antes", "e1", "e2", "e3"]
        assert pd.to_datetime(guardadas["cobertura"]["dia"]).dt.date.tolist() == [date(2026, 11, 24)]


def test_sin_preliminar_el_mismo_corte_rechaza_a_quien_sigue():
    with pytest.raises(GrupoInvalido, match="P03: sigue en recolección hasta el 2026-12-02"):
        revisar_grupo(tablas()["participantes"], ["P03"], date(2026, 11, 25), date(2026, 11, 25))
    assert revisar_grupo(tablas()["participantes"], ["P03"], date(2026, 11, 25),
                         date(2026, 11, 25), preliminar=True) == {"P03": date(2026, 11, 24)}


def test_un_corte_normal_no_recorta_los_datos(tmp_path):
    """Al final ya nadie recolecta: el corte normal guarda lo extraído tal cual."""
    corte = date(2026, 12, 3)
    destino = tmp_path / "corte"
    congelar(_con_datos_en_el_borde(corte), destino, corte, ["P01", "P03"], ahora=AHORA,
             trazabilidad=TRAZA)
    assert "en_el_corte" in set(leer(destino)["ubicaciones"]["evento_id"])


def test_la_linea_de_comandos_hace_el_corte_preliminar(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://x")
    monkeypatch.setenv("SERVICIOS_DB_URL", "postgresql://y")
    monkeypatch.setattr(mod, "trazabilidad", lambda: TRAZA)
    monkeypatch.setattr(mod.extraccion, "consultar",
                        lambda *a: _con_datos_en_el_borde(date(2026, 11, 25)))
    monkeypatch.setattr(mod, "datetime", type("Reloj", (), {"now": staticmethod(lambda tz: AHORA)}))
    destino = tmp_path / "corte"
    assert main(["--corte", "2026-11-25", "--codigos", "P03", "--preliminar",
                 "--destino", str(destino)]) == 0
    registro = json.loads((destino / "registro.json").read_text(encoding="utf-8"))
    assert registro["preliminar"] is True
    assert registro["grupo"] == {"P03": "2026-11-24"}
    assert "en_el_corte" not in set(leer(destino)["ubicaciones"]["evento_id"])


def test_un_preliminar_rechaza_a_quien_empieza_el_dia_del_corte():
    """Entraría con un último día anterior a su día 1, sin un solo dato."""
    participantes = tablas()["participantes"].copy()
    participantes.loc[participantes["codigo"] == "P03", "inicio_recoleccion"] = _utc(
        "2026-11-25T15:00")
    with pytest.raises(GrupoInvalido,
                       match="P03: su día 1 es el 2026-11-25, no tiene días antes del corte"):
        revisar_grupo(participantes, ["P03"], date(2026, 11, 25), date(2026, 11, 25),
                      preliminar=True)
    # Con un día de datos, sí entra.
    assert revisar_grupo(participantes, ["P03"], date(2026, 11, 26), date(2026, 11, 26),
                         preliminar=True) == {"P03": date(2026, 11, 25)}


def test_el_preliminar_recorta_cada_tabla_por_la_hora_del_celular():
    lima = "America/Lima"
    antes = pd.Timestamp("2026-11-24 23:59", tz=lima)
    en_el_corte = pd.Timestamp("2026-11-25 00:00", tz=lima)
    tablas_ = {
        "usos": pd.DataFrame({"abierta_en": [antes, en_el_corte]}),
        "sesiones": pd.DataFrame({"iniciada_en": [antes, en_el_corte]}),
        "movimiento": pd.DataFrame({"cambiado_en": [antes, en_el_corte]}),
        # Empezó antes del corte y terminó después: queda, se recorta por cuándo empezó.
        "simulacros": pd.DataFrame({"iniciado_en": [pd.Timestamp("2026-11-24 23:55", tz=lima)],
                                    "terminado_en": [pd.Timestamp("2026-11-25 00:05", tz=lima)]}),
        "participantes": pd.DataFrame({"codigo": ["P01"]}),
    }
    recortadas = mod.antes_del_corte(tablas_, date(2026, 11, 25))
    assert {n: len(df) for n, df in recortadas.items()} == {
        "usos": 1, "sesiones": 1, "movimiento": 1, "simulacros": 1, "participantes": 1}
