"""Pasada de mutaciones, para quien no tenga el agente `probador` de Claude (AGENTS.md, paso 6).

Rompe el código a propósito, una mutación por vez, corre la prueba y anota si la detectó.
Restaura cada archivo desde su copia y comprueba su hash: el árbol queda como estaba.

    python .github/probador/mutar.py mutaciones.json
    python .github/probador/mutar.py mutaciones.json M3 M7      # solo esas

mutaciones.json (fuera del repo, por ejemplo en una carpeta temporal):
    [{"id": "M1", "archivo": "mobile/lib/x.dart", "buscar": "n >= 18", "reemplazo": "n > 18",
      "regla": "meta de 18 válidos", "prueba": "cd mobile && flutter test --no-pub test/unidad/x_test.dart"}]

`buscar` tiene que aparecer exactamente una vez en `archivo`. `prueba` corre en el bash de Git desde
la raíz del repo (en Windows, nunca el de WSL: da todo por detectado). Antes de mutar se corre cada
prueba sin cambios: si no pasa, no hay pasada que valga.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash") if os.name != "nt" else r"C:\Program Files\Git\bin\bash.exe"


def correr(prueba: str) -> int:
    entorno = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    r = subprocess.run([BASH, "-c", prueba], cwd=RAIZ, env=entorno, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode


def main() -> None:
    mutaciones = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    solo = set(sys.argv[2:])
    if solo:
        mutaciones = [m for m in mutaciones if m["id"] in solo]
    for prueba in sorted({m["prueba"] for m in mutaciones}):
        if correr(prueba) != 0:
            sys.exit(f"La prueba no pasa sin mutar, no sirve para medir: {prueba}")
    detectadas = 0
    for m in mutaciones:
        ruta = RAIZ / m["archivo"]
        original = ruta.read_bytes()
        huella = hashlib.sha256(original).hexdigest()
        try:
            texto = original.decode("utf-8")
            veces = texto.count(m["buscar"])
            if veces != 1:
                print(f"{m['id']}: OMITIDA, «buscar» aparece {veces} veces en {m['archivo']}", flush=True)
                continue
            ruta.write_bytes(texto.replace(m["buscar"], m["reemplazo"]).encode("utf-8"))
            vista = correr(m["prueba"]) != 0
            detectadas += vista
            print(f"{m['id']}: {'DETECTADA' if vista else 'VIVA'}  ({m.get('regla', '')})", flush=True)
        finally:
            ruta.write_bytes(original)
            assert hashlib.sha256(ruta.read_bytes()).hexdigest() == huella, f"no se restauró {ruta}"
    print(f"RESULTADO: detectadas={detectadas} total={len(mutaciones)}")


if __name__ == "__main__":
    main()
