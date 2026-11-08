"""Las llamadas a Storage, contra un servidor HTTP local que las registra.

No prueba Storage: prueba que el cliente pide lo que `publicar_apk.sh` ya
comprobó contra los proyectos reales (las dos cabeceras de la clave, x-upsert,
las rutas). Contra Storage de verdad se prueba en el ensayo de dev.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from registro_svc.almacen import AlmacenSupabase, ErrorAlmacen

P = "11111111-1111-1111-1111-111111111111"


@pytest.fixture
def servidor():
    pedidos: list[dict] = []
    respuestas: dict[tuple[str, str], tuple[int, bytes]] = {}

    class Manejador(BaseHTTPRequestHandler):
        def _atender(self):
            largo = int(self.headers.get("Content-Length") or 0)
            cabeceras = {k.lower(): v for k, v in self.headers.items()}
            pedidos.append({"metodo": self.command, "camino": self.path,
                            "cabeceras": cabeceras, "cuerpo": self.rfile.read(largo)})
            codigo, cuerpo = respuestas.get((self.command, self.path), (200, b"{}"))
            self.send_response(codigo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        do_GET = do_POST = do_DELETE = _atender

        def log_message(self, *a):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Manejador)
    hilo = threading.Thread(target=httpd.serve_forever, daemon=True)
    hilo.start()
    url = f"http://127.0.0.1:{httpd.server_port}"
    yield AlmacenSupabase(url, "clave-secreta", espera_s=5), pedidos, respuestas
    httpd.shutdown()


def test_subir_lleva_la_clave_en_las_dos_cabeceras_y_upsert(servidor):
    almacen, pedidos, _ = servidor
    almacen.subir(f"{P}/v1.onnx", b"onnx")
    p = pedidos[0]
    assert (p["metodo"], p["camino"]) == ("POST", f"/storage/v1/object/modelos/{P}/v1.onnx")
    assert p["cabeceras"]["apikey"] == "clave-secreta"
    assert p["cabeceras"]["authorization"] == "Bearer clave-secreta"
    assert p["cabeceras"]["x-upsert"] == "true", "un reintento no puede chocar con el anterior"
    assert p["cuerpo"] == b"onnx"


def test_descargar_usa_la_ruta_autenticada_del_bucket_privado(servidor):
    almacen, pedidos, respuestas = servidor
    respuestas[("GET", f"/storage/v1/object/authenticated/modelos/{P}/v1.onnx")] = (200, b"onnx")
    assert almacen.descargar(f"{P}/v1.onnx") == b"onnx"


def test_listar_devuelve_rutas_completas(servidor):
    almacen, pedidos, respuestas = servidor
    respuestas[("POST", "/storage/v1/object/list/modelos")] = (
        200, json.dumps([{"name": "v1.onnx"}, {"name": "v2.onnx"}]).encode())
    assert almacen.listar(P) == [f"{P}/v1.onnx", f"{P}/v2.onnx"]
    assert json.loads(pedidos[0]["cuerpo"])["prefix"] == P


def test_borrar_manda_las_rutas_y_no_llama_si_no_hay_nada(servidor):
    almacen, pedidos, _ = servidor
    almacen.borrar([])
    assert pedidos == []
    almacen.borrar([f"{P}/v1.onnx"])
    assert (pedidos[0]["metodo"], pedidos[0]["camino"]) == ("DELETE", "/storage/v1/object/modelos")
    assert json.loads(pedidos[0]["cuerpo"]) == {"prefixes": [f"{P}/v1.onnx"]}


def test_un_error_de_storage_no_se_traga(servidor):
    almacen, _, respuestas = servidor
    respuestas[("POST", f"/storage/v1/object/modelos/{P}/v1.onnx")] = (400, b'{"error":"x"}')
    with pytest.raises(ErrorAlmacen, match="400"):
        almacen.subir(f"{P}/v1.onnx", b"onnx")
