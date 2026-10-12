"""El sobre se valida contra contracts/, no contra una copia de las reglas.

Estas pruebas usan los ejemplos reales de `contracts/ejemplos/`: si alguien
cambia un schema y rompe un ejemplo, falla aquí además de en contratos.yml.
Duplicar los casos a mano sería tener dos verdades.
"""

from __future__ import annotations

import json

import pytest
from contextapp_comun import sobre as sb


def _ejemplos(carpeta: str) -> list[tuple[str, dict]]:
    d = sb.dir_contratos() / "ejemplos" / carpeta
    return sorted(
        (p.name, json.loads(p.read_text("utf-8"))) for p in d.glob("*.json")
    )


VALIDOS = _ejemplos("validos")
INVALIDOS = _ejemplos("invalidos")


def test_hay_ejemplos():
    assert VALIDOS, "no se encontró contracts/ejemplos/validos"
    assert INVALIDOS


@pytest.mark.parametrize("nombre,crudo", VALIDOS, ids=[n for n, _ in VALIDOS])
def test_los_validos_se_leen(nombre, crudo):
    s = sb.leer(crudo)
    assert s.id == crudo["id"]
    assert s.tipo == crudo["type"]
    assert s.participante == crudo["subject"]


@pytest.mark.parametrize("nombre,crudo", INVALIDOS, ids=[n for n, _ in INVALIDOS])
def test_los_invalidos_se_rechazan(nombre, crudo):
    """Un inválido que se lee sin error significa que el sobre dejó de cubrir
    la regla que ese archivo rompe. Es exactamente el mismo contrato que
    comprueba contracts/validar.py, aquí desde el código que lo va a usar."""
    with pytest.raises(sb.SobreInvalido):
        sb.leer(crudo)


# --- routing key --------------------------------------------------------------


@pytest.mark.parametrize(
    "tipo,esperada",
    [
        ("pe.uni.contextapp.uso.registrado.v1", "uso.registrado"),
        ("pe.uni.contextapp.sesion.iniciada.v1", "sesion.iniciada"),
        ("pe.uni.contextapp.participante.retirado.v1", "participante.retirado"),
        # Una .v2 futura tiene que caer en la misma cola: un consumidor
        # suscrito a `uso.registrado` sigue recibiendo sin tocar la topología.
        ("pe.uni.contextapp.uso.registrado.v2", "uso.registrado"),
    ],
)
def test_routing_key_sin_prefijo_ni_version(tipo, esperada):
    s = sb.Sobre({"type": tipo})
    assert s.routing_key == esperada


def test_las_routing_keys_de_los_ejemplos_estan_en_la_topologia():
    """Todo evento con ejemplo tiene que tener a dónde ir en RabbitMQ."""
    definiciones = json.loads(
        (sb.dir_contratos().parent / "infra" / "rabbitmq" / "definitions.json").read_text(
            "utf-8"
        )
    )
    enlazadas = {
        b["routing_key"]
        for b in definiciones["bindings"]
        if b["source"] == "contextapp.eventos"
    }
    for nombre, crudo in VALIDOS:
        rk = sb.leer(crudo).routing_key
        assert rk in enlazadas, f"{nombre}: nadie consume {rk!r}"


# --- origen -------------------------------------------------------------------


def _con_origen(origen: str) -> dict:
    crudo = dict(VALIDOS[0][1])
    crudo["origen"] = origen
    return crudo


def test_simulacro_no_es_prueba():
    """La distinción que más importa: los de simulacro SÍ entran al análisis
    (son los conjuntos A y B), los de prueba no."""
    s = sb.leer(_con_origen("simulacro"))
    assert s.es_simulacro
    assert not s.es_prueba

    s = sb.leer(_con_origen("prueba"))
    assert s.es_prueba
    assert not s.es_simulacro


def test_simulado_de_la_v1_ya_no_vale():
    with pytest.raises(sb.SobreInvalido):
        sb.leer(_con_origen("simulado"))


# --- campos con consentimiento ------------------------------------------------


def test_campo_ausente_devuelve_el_defecto():
    """Degradación elegante: sin el consentimiento de ubicación, el evento
    llega sin latitud y el modelo T sigue funcionando (PLAN §10)."""
    crudo = next(
        c for n, c in VALIDOS if n.startswith("uso.registrado.v1.sin_ubicacion")
    )
    s = sb.leer(crudo)
    assert s.campo("latitud") is None
    assert s.campo("actividad", "desconocida") == "desconocida"
    # Lo que sí viene, viene.
    assert s.campo("categoria") == "mensajeria"


# --- tiempos ------------------------------------------------------------------


def test_ocurrido_en_conserva_la_zona_horaria():
    """Sin zona horaria, la hora del día —la variable principal del modelo—
    saldría corrida cinco horas."""
    crudo = next(c for n, c in VALIDOS if n.startswith("uso.registrado.v1.app_critica"))
    s = sb.leer(crudo)
    assert s.ocurrido_en.utcoffset() is not None
    assert s.ocurrido_en.utcoffset().total_seconds() == -5 * 3600


def test_recibido_en_es_opcional():
    """Un sobre que todavía no pasó por Supabase no lo trae."""
    crudo = dict(VALIDOS[0][1])
    del crudo["recibidoen"]
    assert sb.leer(crudo).recibido_en is None


# --- seguridad del dataschema -------------------------------------------------


@pytest.mark.parametrize(
    "dataschema",
    [
        "contracts/eventos/../../../etc/passwd",
        "/etc/passwd",
        "contracts/eventos/no.existe.v1.json",
    ],
)
def test_dataschema_no_puede_apuntar_fuera_de_contratos(dataschema):
    crudo = dict(VALIDOS[0][1])
    crudo["dataschema"] = dataschema
    with pytest.raises(sb.SobreInvalido):
        sb.leer(crudo)
