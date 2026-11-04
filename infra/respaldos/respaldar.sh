#!/usr/bin/env bash
# Respaldo del Postgres de los servicios: el histórico de la PC (PLAN §8.5).
#
# Desde la versión 2.2 del plan, `usos`, `sesiones`, `movimiento` y la copia
# cruda de los eventos viven SOLO aquí: el barrido borra del outbox de Supabase
# lo que tiene más de 3 días. Si el disco falla sin respaldo, se pierde el
# dataset (PLAN §16).
#
#     bash infra/respaldos/respaldar.sh
#
# Variables (opcionales):
#   RESPALDOS_DIR        carpeta destino (por defecto /c/respaldos/contextapp: el SSD,
#                        otro disco físico que el de los datos de Docker, en D:)
#   RESPALDOS_CONSERVAR  cuántos respaldos guardar (por defecto 14)
#
# Necesita la Fase 1 corriendo (el contenedor postgres-servicios). El respaldo
# lleva coordenadas a 4 decimales: la carpeta destino no se comparte ni se
# sincroniza con una nube sin cifrarla antes.

set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
destino="${RESPALDOS_DIR:-/c/respaldos/contextapp}"
conservar="${RESPALDOS_CONSERVAR:-14}"

compose() { docker compose -f "$raiz/infra/docker-compose.fase1.yml" "$@"; }

docker info >/dev/null 2>&1 || { echo "Docker no responde: abrir Docker Desktop." >&2; exit 1; }

mkdir -p "$destino"
archivo="$destino/servicios_$(date +%Y%m%d_%H%M).dump"

echo "== Respaldando contextapp_servicios =="
# Formato custom (-Fc): comprimido y restaurable tabla por tabla. Se escribe a
# un .parcial y se renombra al final, así un corte nunca deja un archivo con
# nombre de respaldo bueno a medio escribir.
compose exec -T postgres-servicios \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d contextapp_servicios -Fc' > "$archivo.parcial"

# Un respaldo que no se puede leer no es un respaldo.
compose exec -T postgres-servicios pg_restore --list < "$archivo.parcial" > /dev/null
mv "$archivo.parcial" "$archivo"
echo "   $(basename "$archivo") ($(du -h "$archivo" | cut -f1))"

# Rotación: se quedan los $conservar más recientes.
mapfile -t viejos < <(ls -1t "$destino"/servicios_*.dump | tail -n +"$((conservar + 1))")
if [ "${#viejos[@]}" -gt 0 ]; then
  rm -f -- "${viejos[@]}"
  echo "   borrados ${#viejos[@]} respaldo(s) viejo(s)"
fi

echo "== Listo: $(ls -1 "$destino"/servicios_*.dump | wc -l) respaldo(s) en $destino =="
