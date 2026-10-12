#!/usr/bin/env bash
# Comprueba que las consultas de los paneles corren contra un Postgres real.
#
#     bash infra/grafana/dashboards/verificar.sh
#
# Levanta un Postgres desechable, crea el esquema `calidad` con participantes
# sintéticos y ejecuta cada consulta de cada panel. Al terminar lo borra. No
# toca la Fase 1 ni ningún proyecto de Supabase.

set -euo pipefail

IMAGEN="postgres:17"
CONTENEDOR="contextapp-paneles"
PUERTO=5435   # 5432 local, 5433 Fase 1, 5434 integración

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

limpiar() { docker rm -f "$CONTENEDOR" >/dev/null 2>&1 || true; }
trap limpiar EXIT
limpiar

command -v docker >/dev/null || { echo "Hace falta Docker." >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "Abrir Docker Desktop primero." >&2; exit 1; }

echo "== Postgres desechable =="
docker run -d --name "$CONTENEDOR" -e POSTGRES_PASSWORD=postgres \
  -p "127.0.0.1:$PUERTO:5432" "$IMAGEN" >/dev/null

echo -n "   esperando"
for _ in $(seq 1 60); do
  docker exec "$CONTENEDOR" pg_isready -q -h localhost -U postgres && break
  echo -n "."; sleep 2
done
docker exec "$CONTENEDOR" pg_isready -q -h localhost -U postgres || {
  echo " no arrancó"; exit 1; }
echo " listo"

# 127.0.0.1 y no localhost: en Windows, localhost resuelve ::1 y Docker publica
# solo en IPv4.
export PGURL="postgresql://postgres:postgres@127.0.0.1:$PUERTO/postgres"

echo "== Consultas de los paneles =="
cd "$raiz"
uv run --with psycopg[binary] python infra/grafana/dashboards/verificar.py
