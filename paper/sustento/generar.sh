#!/usr/bin/env bash
# Informe APA 7 que sustenta cada decisión del modelo con la literatura.
#
#     bash paper/sustento/generar.sh
#     bash paper/sustento/generar.sh --docente "Nombre del docente"
#
# No lee datos de participantes ni necesita la Fase 1: el texto está en
# sustento.py. El PDF queda en docs/entrega/, junto a los otros entregables.
# Los artículos citados están en paper/fuentes/articulos/ (fuera de git).

set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PYTHONIOENCODING=utf-8
uv run --no-project -q --python 3.12 --with "reportlab==5.1.0" \
  python -X utf8 "$raiz/paper/sustento/sustento.py" "$raiz/docs/entrega/SUSTENTO_DECISIONES.pdf" "$@"
