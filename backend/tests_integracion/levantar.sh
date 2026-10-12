#!/usr/bin/env bash
# Levanta RabbitMQ y las dos bases, y corre las pruebas de integración.
#
#     bash backend/tests_integracion/levantar.sh
#     bash backend/tests_integracion/levantar.sh -k relay    # una sola
#
# Todo es desechable: al terminar se borra. No toca ningún proyecto de Supabase
# ni la Fase 1 de infra/, que puede quedarse corriendo en paralelo (usa otros
# puertos a propósito: 5434 y 5673).
#
# La base que hace de Supabase es la MISMA imagen que los proyectos
# (supabase/postgres) con las migraciones aplicadas. Un postgres:17 normal no
# tendría auth.uid() ni los roles, y las escrituras pasarían por motivos
# equivocados.

set -euo pipefail

IMAGEN_SB="supabase/postgres:17.11.0.002"   # la misma que supabase/tests/ejecutar.sh
IMAGEN_MQ="rabbitmq:4-management"
RED="contextapp-int"
C_SB="contextapp-int-supabase"
C_MQ="contextapp-int-rabbit"
PUERTO_SB=5434   # 5432 es el Postgres local, 5433 es la Fase 1
PUERTO_MQ=5673   # 5672 es la Fase 1

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

limpiar() {
  docker rm -f "$C_SB" "$C_MQ" >/dev/null 2>&1 || true
  docker network rm "$RED" >/dev/null 2>&1 || true
}
trap limpiar EXIT
limpiar

command -v docker >/dev/null || { echo "Hace falta Docker." >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "Abrir Docker Desktop primero." >&2; exit 1; }

echo "== Levantando el entorno =="
docker network create "$RED" >/dev/null

docker run -d --name "$C_SB" --network "$RED" \
  -e POSTGRES_PASSWORD=postgres -p "127.0.0.1:$PUERTO_SB:5432" "$IMAGEN_SB" >/dev/null

docker run -d --name "$C_MQ" --network "$RED" \
  -e RABBITMQ_DEFAULT_USER=contextapp \
  -e RABBITMQ_DEFAULT_PASS=contextapp \
  -e RABBITMQ_DEFAULT_VHOST=contextapp \
  -p "127.0.0.1:$PUERTO_MQ:5672" "$IMAGEN_MQ" >/dev/null

echo -n "   Postgres"
for _ in $(seq 1 90); do
  docker exec "$C_SB" pg_isready -q -h localhost -U postgres && break
  echo -n "."; sleep 2
done
docker exec "$C_SB" pg_isready -q -h localhost -U postgres || {
  echo " no arrancó"; docker logs --tail 20 "$C_SB"; exit 1; }
echo " listo"

echo -n "   RabbitMQ"
for _ in $(seq 1 90); do
  docker exec "$C_MQ" rabbitmq-diagnostics -q check_port_connectivity >/dev/null 2>&1 && break
  echo -n "."; sleep 2
done
echo " listo"

psql_sb() {
  docker exec -i -e PGPASSWORD=postgres "$C_SB" \
    psql -h localhost -U postgres -d "${1:-postgres}" -v ON_ERROR_STOP=1 -q
}

echo "== Aplicando migraciones a la base que hace de Supabase =="
psql_sb < "$raiz/supabase/tests/preparar_base.sql"
for m in "$raiz"/supabase/migrations/*.sql; do
  echo "   $(basename "$m")"
  psql_sb < "$m"
done

echo "== Base de los servicios =="
echo "create database servicios" | psql_sb

echo "== Topología de RabbitMQ =="
# Por stdin y NO con -v: montar un archivo de Windows dentro del contenedor
# falla con "option --data-binary: error encountered when reading a file".
docker run --rm --network "$RED" -i curlimages/curl:8.10.1 \
  -fsS --retry 5 --retry-connrefused --retry-delay 3 \
  -u contextapp:contextapp -H "content-type: application/json" \
  -X POST --data-binary @- "http://$C_MQ:15672/api/definitions" \
  < "$raiz/infra/rabbitmq/definitions.json" >/dev/null
echo "   importada"

# 127.0.0.1 y NO localhost. En Windows, localhost resuelve ::1 antes que
# 127.0.0.1; Docker publica estos puertos solo en IPv4, y psycopg en modo
# asíncrono se queda COLGADO esperando, sin error y sin timeout. Las pruebas
# se mueren por el timeout del runner y no dicen por qué.
export AMQP_URL="amqp://contextapp:contextapp@127.0.0.1:$PUERTO_MQ/contextapp"
export SUPABASE_DB_URL="postgresql://postgres:postgres@127.0.0.1:$PUERTO_SB/postgres"
export SERVICIOS_DB_URL="postgresql://postgres:postgres@127.0.0.1:$PUERTO_SB/servicios"
export PYTHONUNBUFFERED=1

echo "== Pruebas de integración =="
cd "$raiz/backend"
uv run pytest tests_integracion -q "$@"
