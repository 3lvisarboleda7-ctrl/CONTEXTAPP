#!/usr/bin/env bash
# Reporte visual del avance para el profesor: PDF con formato APA 7.
#
#     bash infra/reporte/generar.sh
#     bash infra/reporte/generar.sh --docente "Nombre del docente"
#
# 1. extraer.py lee Supabase real y el Postgres de la PC, solo en lectura, y
#    guarda AGREGADOS en salida/datos.json: conteos por participante (código
#    Pxx), por día y por categoría. Ni coordenadas ni UUID.
# 2. reporte.py dibuja las figuras y arma salida/Reporte_ContextApp.pdf. Lee
#    también el avance de docs/PENDIENTES.md y cuenta las pruebas del repo.
#
# Necesita la Fase 1 prendida («prender proyecto») e infra/.env. La carpeta
# salida/ no entra a git: el PDF se entrega a mano.

set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
aqui="$raiz/infra/reporte"
salida="$aqui/salida"
mkdir -p "$salida"

# Versiones fijas: las mismas con las que se revisó el PDF del 10/11/2026.
deps=(--with "psycopg[binary]==3.3.6" --with "matplotlib==3.11.2" --with "reportlab==5.1.0"
      --with "numpy==2.5.4" --with "pillow==13.0.0")

export PYTHONIOENCODING=utf-8
cd "$aqui"
uv run --no-project -q --python 3.12 "${deps[@]}" python -X utf8 extraer.py "$raiz" "$salida/datos.json"
uv run --no-project -q --python 3.12 "${deps[@]}" python -X utf8 reporte.py \
  "$salida/datos.json" "$raiz" "$salida/Reporte_ContextApp.pdf" "$@"
