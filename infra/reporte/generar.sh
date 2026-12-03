#!/usr/bin/env bash
# Reporte visual del avance para el profesor: PDF con formato APA 7 y el
# cuaderno Jupyter por participante, todos con la fecha y hora del reporte.
#
#     bash infra/reporte/generar.sh
#     bash infra/reporte/generar.sh --docente "Nombre del docente"
#     bash infra/reporte/generar.sh --datos infra/reporte/salida/datos_2026-12-06_1000.json
#
# Con --datos (va primero) no extrae ni ejecuta el cuaderno: rehace solo el PDF con
# esos datos ya extraídos, en ~40 s y sin la Fase 1. Sirve para revisar el texto
# mientras se escribe; las cifras siguen siendo las de esa extracción, y el PDF
# lleva su sello para no confundirlo con uno de datos nuevos.
#
# 1. extraer.py lee Supabase real y el Postgres de la PC, solo en lectura, y
#    guarda AGREGADOS en salida/datos_<fecha>.json: conteos por participante
#    (código Pxx), por día, por hora, por categoría y por app del catálogo.
#    Ni coordenadas ni UUID ni el hash de las apps fuera del catálogo.
# 2. reporte.py dibuja las figuras y arma salida/Reporte_ContextApp_<fecha>.pdf.
#    Lee también el avance de docs/PENDIENTES.md y cuenta las pruebas del repo.
# 3. participantes.ipynb se ejecuta con el mismo datos_<fecha>.json y queda en
#    salida/Participantes_ContextApp_<fecha>.ipynb (con resultados) y .html. El del repo no se
#    toca: se sube sin resultados (lo vigila .github/workflows/reporte.yml).
#
# <fecha> es AAAA-MM-DD_HHMM en hora de Lima, para no pisar reportes
# anteriores y poder compararlos. Necesita la Fase 1 prendida («prender
# proyecto») e infra/.env. La carpeta salida/ no entra a git: se entrega a mano.

set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
aqui="$raiz/infra/reporte"
salida="$aqui/salida"
mkdir -p "$salida"

# Lima es UTC−5 todo el año (sin horario de verano): no depende de la zona de la PC.
sello="$(date -u -d '-5 hours' +%Y-%m-%d_%H%M)"
datos="$salida/datos_$sello.json"
pdf="$salida/Reporte_ContextApp_$sello.pdf"
cuaderno="Participantes_ContextApp_$sello"

# Versiones fijas: las mismas con las que se revisó el PDF del 11/11/2026.
deps=(--with "psycopg[binary]==3.3.6" --with "matplotlib==3.11.2" --with "reportlab==5.1.0"
      --with "numpy==2.5.4" --with "pillow==13.0.0")
deps_cuaderno=(--with "matplotlib==3.11.2" --with "numpy==2.5.4" --with "pandas==3.1.1"
               --with "nbconvert==7.17.2" --with "ipykernel==7.4.0")

export PYTHONIOENCODING=utf-8

if [[ "${1:-}" == "--datos" ]]; then
  [[ -f "${2:-}" ]] || { echo "falta el archivo de datos: ${2:-}" >&2; exit 2; }
  datos="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
  shift 2
  pdf="$salida/Reporte_ContextApp_$(basename "$datos" .json | sed 's/^datos_//')_texto_$sello.pdf"
  cd "$aqui"
  uv run --no-project -q --python 3.12 "${deps[@]}" python -X utf8 reporte.py "$datos" "$raiz" "$pdf" "$@"
  echo "listo: $pdf  (solo el PDF, con los datos de $(basename "$datos"))"
  exit 0
fi
# --datos en otro lugar extraería de las bases sin querer: se avisa antes de tocarlas.
for arg in "$@"; do
  [[ "$arg" == "--datos" ]] && { echo "--datos tiene que ir primero: generar.sh --datos <archivo> [--docente …]" >&2; exit 2; }
done

cd "$aqui"
uv run --no-project -q --python 3.12 "${deps[@]}" python -X utf8 extraer.py "$raiz" "$datos"
uv run --no-project -q --python 3.12 "${deps[@]}" python -X utf8 reporte.py \
  "$datos" "$raiz" "$pdf" "$@"
# El cuaderno ejecutado (.ipynb con resultados) es el entregable: se abre en
# Jupyter o VS Code y se puede volver a ejecutar. El HTML es la misma copia
# para quien no tiene Jupyter; se convierte sin volver a ejecutar.
DATOS="$datos" uv run --no-project -q --python 3.12 "${deps_cuaderno[@]}" \
  jupyter nbconvert --to notebook --execute participantes.ipynb \
  --output-dir "$salida" --output "$cuaderno" --ExecutePreprocessor.timeout=600
uv run --no-project -q --python 3.12 "${deps_cuaderno[@]}" \
  jupyter nbconvert --to html "$salida/$cuaderno.ipynb" --output-dir "$salida" --output "$cuaderno"
echo "listo: $pdf"
echo "       $salida/$cuaderno.ipynb  (cuaderno Jupyter con resultados)"
echo "       $salida/$cuaderno.html   (el mismo cuaderno, para verlo sin Jupyter)"
