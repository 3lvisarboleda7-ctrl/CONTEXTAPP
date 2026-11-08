"""El bucket privado `modelos` de Supabase Storage (0022).

Cada participante tiene su carpeta, `<participante_id>/`, y la política de
Storage solo le deja leer la suya. Aquí entra el registro con la clave de
servicio, que vive en `infra/.env` de la PC y no sale de ahí.

Las llamadas siguen a `supabase/publicar_apk.sh`, que ya las usa contra los
proyectos reales: la clave va en `apikey` y en `Authorization` (con solo
`apikey`, Storage contesta 400), y `x-upsert` hace que reintentar la misma
subida no choque con lo que dejó el intento anterior.

Es síncrono a propósito (urllib, sin dependencias nuevas): el comando corre una
vez por modelo, y el consumidor lo llama con `asyncio.to_thread`.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Protocol

BUCKET = "modelos"


class ErrorAlmacen(RuntimeError):
    """Storage respondió con un error. Lleva el código y el cuerpo."""


class Almacen(Protocol):
    def subir(self, ruta: str, contenido: bytes) -> None: ...
    def descargar(self, ruta: str) -> bytes: ...
    def listar(self, carpeta: str) -> list[str]: ...
    def borrar(self, rutas: list[str]) -> None: ...


class AlmacenSupabase:
    def __init__(self, url: str, clave: str, bucket: str = BUCKET, espera_s: float = 60) -> None:
        self._base = url.rstrip("/") + "/storage/v1"
        self._clave = clave
        self._bucket = bucket
        self._espera = espera_s

    @classmethod
    def desde_entorno(cls) -> AlmacenSupabase:
        url, clave = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not clave:
            raise RuntimeError(
                "Faltan SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY (infra/.env)."
            )
        return cls(url, clave)

    def _pedir(
        self, metodo: str, camino: str, cuerpo: bytes | None = None,
        cabeceras: dict[str, str] | None = None,
    ) -> bytes:
        pedido = urllib.request.Request(
            self._base + camino, data=cuerpo, method=metodo,
            headers={"apikey": self._clave, "Authorization": f"Bearer {self._clave}",
                     **(cabeceras or {})},
        )
        try:
            with urllib.request.urlopen(pedido, timeout=self._espera) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise ErrorAlmacen(f"{metodo} {camino}: HTTP {e.code} {e.read()[:300]!r}") from e

    @staticmethod
    def _camino(ruta: str) -> str:
        return urllib.parse.quote(ruta, safe="/")

    def subir(self, ruta: str, contenido: bytes) -> None:
        self._pedir("POST", f"/object/{self._bucket}/{self._camino(ruta)}", contenido,
                    {"Content-Type": "application/octet-stream", "x-upsert": "true"})

    def descargar(self, ruta: str) -> bytes:
        return self._pedir("GET", f"/object/authenticated/{self._bucket}/{self._camino(ruta)}")

    def listar(self, carpeta: str) -> list[str]:
        cuerpo = json.dumps({"prefix": carpeta, "limit": 1000, "offset": 0}).encode()
        filas = json.loads(self._pedir("POST", f"/object/list/{self._bucket}", cuerpo,
                                       {"Content-Type": "application/json"}))
        # Storage devuelve los nombres relativos a la carpeta.
        return [f"{carpeta}/{f['name']}" for f in filas if f.get("name")]

    def borrar(self, rutas: list[str]) -> None:
        if not rutas:
            return
        cuerpo = json.dumps({"prefixes": rutas}).encode()
        self._pedir("DELETE", f"/object/{self._bucket}", cuerpo,
                    {"Content-Type": "application/json"})


class AlmacenMemoria:
    """El mismo contrato, en memoria: para las pruebas y para ensayar sin red."""

    def __init__(self) -> None:
        self.archivos: dict[str, bytes] = {}

    def subir(self, ruta: str, contenido: bytes) -> None:
        self.archivos[ruta] = contenido

    def descargar(self, ruta: str) -> bytes:
        if ruta not in self.archivos:
            raise ErrorAlmacen(f"GET {ruta}: HTTP 404")
        return self.archivos[ruta]

    def listar(self, carpeta: str) -> list[str]:
        return sorted(r for r in self.archivos if r.startswith(carpeta + "/"))

    def borrar(self, rutas: list[str]) -> None:
        for r in rutas:
            self.archivos.pop(r, None)
