#!/usr/bin/env bash
# Aplica las migraciones sobre una base limpia y corre las pruebas SQL
# (heredado del proyecto anterior).
#
# En la PC (necesita Docker): levanta una base desechable con la misma imagen
# de Postgres que usan los proyectos de Supabase, con los roles anon,
# authenticated y service_role y la función auth.uid(). Al terminar la borra.
#
#     bash supabase/tests/ejecutar.sh
#
# En CI, o contra otra base LIMPIA (nunca un proyecto de Supabase: las
# migraciones se aplican desde cero):
#
#     PGURL=postgresql://postgres:postgres@localhost:5432/postgres bash supabase/tests/ejecutar.sh
#
# Cada archivo de prueba corre dentro de una transacción que termina en
# ROLLBACK, así que no deja datos. Ninguna prueba afirma sobre un id concreto,
# porque las secuencias no vuelven atrás con el ROLLBACK.

set -euo pipefail
shopt -s nullglob

# La misma versión que los proyectos remotos (supabase/.temp/postgres-version)
# y que .github/workflows/supabase-sql.yml. Al subirla, cambiar los dos.
IMAGEN="supabase/postgres:17.11.0.002"
CONTENEDOR="contextapp-sql-pruebas"

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
migraciones=("$raiz"/supabase/migrations/*.sql)

if [ "${#migraciones[@]}" -eq 0 ]; then
  echo "== Todavía no hay migraciones: nada que probar =="
  exit 0
fi

if [ -n "${PGURL:-}" ]; then
  # Las opciones van ANTES de la URL. El psql de Linux acepta cualquier orden,
  # pero el de Windows deja de leer opciones en el primer argumento suelto:
  # con la URL primero ignoraba -f y ON_ERROR_STOP, no ejecutaba nada y cada
  # archivo "pasaba".
  correr() { psql -v ON_ERROR_STOP=1 -q -f "$1" "$PGURL"; }
else
  command -v docker >/dev/null 2>&1 || {
    echo "Hace falta Docker, o la variable PGURL apuntando a una base limpia." >&2
    exit 1
  }
  docker rm -f "$CONTENEDOR" >/dev/null 2>&1 || true
  trap 'docker rm -f "$CONTENEDOR" >/dev/null 2>&1 || true' EXIT
  echo "== Levantando una base desechable ($IMAGEN) =="
  docker run -d --name "$CONTENEDOR" -e POSTGRES_PASSWORD=postgres "$IMAGEN" >/dev/null
  # Por TCP y no por el socket: durante la inicialización, Postgres solo escucha
  # en el socket, así que esto no responde hasta que la base está lista de verdad.
  for _ in $(seq 1 90); do
    docker exec "$CONTENEDOR" pg_isready -q -h localhost -U postgres && break
    sleep 2
  done
  docker exec "$CONTENEDOR" pg_isready -q -h localhost -U postgres || {
    echo "La base desechable no arrancó. Revisar: docker logs $CONTENEDOR" >&2
    exit 1
  }
  correr() {
    docker exec -i -e PGPASSWORD=postgres "$CONTENEDOR" \
      psql -h localhost -U postgres -d postgres -v ON_ERROR_STOP=1 -q < "$1"
  }
fi

echo "== Aplicando migraciones =="
correr "$raiz/supabase/tests/preparar_base.sql"
for archivo in "${migraciones[@]}"; do
  echo "   $(basename "$archivo")"
  correr "$archivo"
done

echo "== Pruebas =="
correr "$raiz/supabase/tests/00_ayudas.sql"

fallos=0
for archivo in "$raiz"/supabase/tests/[0-9][0-9]_*.sql; do
  nombre="$(basename "$archivo")"
  [ "$nombre" = "00_ayudas.sql" ] && continue

  if salida="$(correr "$archivo" 2>&1)"; then
    echo "   PASA  $nombre"
  else
    echo "   FALLA $nombre"
    echo "$salida" | grep -E "FALLO|ERROR" | head -5 || true
    fallos=$((fallos + 1))
  fi
done

if [ "$fallos" -gt 0 ]; then
  echo "== $fallos archivo(s) con fallos =="
  exit 1
fi

echo "== Todas las pruebas SQL pasaron =="
