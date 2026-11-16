#!/usr/bin/env bash
# Prueba el aviso de sesiones caídas de infra/proyecto.ps1 (Test-SesionesCaidas):
#   1. su consulta, en un Postgres desechable con participantes inventados (se
#      lee del propio proyecto.ps1, así que se prueba la misma que corre
#      `estado`);
#   2. el mensaje que muestra según lo que devuelve Supabase, con PowerShell y
#      la consulta simulada;
#   3. que `prender` y `estado` lo llamen.
#
#     bash infra/test_sesiones_caidas.sh
#
# Necesita Docker y PowerShell (powershell.exe en Windows, pwsh en el CI). No toca
# Supabase ni la base de la PC. Corre en el CI: .github/workflows/infra.yml.

set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
script="$raiz/infra/proyecto.ps1"
# .gitattributes deja los .ps1 con CRLF también en Linux. El awk de Git Bash
# quita el \r, pero el de Ubuntu (CI) no: un patrón con `$` nunca coincidía.
# Todo se lee de esta copia sin \r.
fuente=$(tr -d '\r' < "$script")
leer() { printf '%s\n' "$fuente" | awk "$@"; }
consulta=$(leer '/^\$sqlSesionesCaidas = @"/{f=1;next} /^"@/{f=0} f')
if [ -z "$consulta" ]; then
  echo "No encontré \$sqlSesionesCaidas en infra/proyecto.ps1" >&2
  exit 1
fi

fallos=0
comprobar() {
  if [ "$2" = "$3" ]; then echo "ok    $1"; else echo "FALLA $1: esperaba «$3», salió «$2»"; fallos=$((fallos + 1)); fi
}

# --- 1. La consulta ---------------------------------------------------------
# Las revocaciones van a una hora fija, 2026-11-14 03:30 UTC, que en Lima es el
# 13/11 a las 22:30: así se ve la conversión a America/Lima y el formato de 24 h.
# El corte de los 30 días es una función propia (como en la 0019), no un
# intervalo fijo: la consulta debe usarla.
datos=$(cat <<'FIN'
create schema auth;
create table public.participantes (id uuid primary key, codigo text, retirado_en timestamptz, inicio_recoleccion timestamptz);
create table auth.sessions (id uuid primary key, user_id uuid, created_at timestamptz);
create table auth.refresh_tokens (id bigserial, session_id uuid, revoked bool, updated_at timestamptz);
create function public.fn_fin_recoleccion(inicio timestamptz) returns timestamptz
  language sql as $$ select inicio + interval '30 days' $$;

create function pb_participante(n int, retirado timestamptz, inicio timestamptz) returns uuid language sql as $$
  insert into public.participantes values (('00000000-0000-0000-0000-' || lpad((100 - n)::text, 12, '0'))::uuid,
    'P' || lpad(n::text, 2, '0'), retirado, inicio) returning id $$;
create function pb_id(n int) returns uuid language sql as $$
  select ('00000000-0000-0000-0000-' || lpad((100 - n)::text, 12, '0'))::uuid $$;
-- Una sesión creada hace `creada`, con un token por cada revocado[i] y su hora.
create function pb_sesion(p uuid, n int, creada interval, revocados bool[], horas timestamptz[]) returns void language sql as $$
  insert into auth.sessions values (('10000000-0000-0000-0000-' || lpad(n::text, 12, '0'))::uuid, p, now() - creada);
  insert into auth.refresh_tokens(session_id, revoked, updated_at)
    select ('10000000-0000-0000-0000-' || lpad(n::text, 12, '0'))::uuid, r, h
    from unnest(revocados, horas) as t(r, h) $$;

-- P07 se crea primero, y los id van al revés que los códigos (P01 tiene el
-- mayor): el orden de la lista solo puede salir de ordenar por código.
-- P07: caída antes de su primer envío (sin día 1). Debe salir.
select pb_sesion(pb_participante(7, null, null), 71, '2 days', array[true], array['2026-11-14 03:30+00'::timestamptz]);
-- P01: la sesión actual, revocada entera (la última revocación es la que cuenta);
-- una sesión vieja abandonada conserva un token sin revocar. Debe salir.
select pb_participante(1, null, now() - interval '5 days');
select pb_sesion(pb_id(1), 11, '20 days', array[false], array[now() - interval '20 days']);
select pb_sesion(pb_id(1), 12, '5 days', array[true, true],
  array['2026-11-13 20:00+00'::timestamptz, '2026-11-14 03:30+00'::timestamptz]);
-- P02: una sola sesión, revocada. Debe salir.
select pb_sesion(pb_participante(2, null, now() - interval '5 days'), 21, '5 days', array[true], array['2026-11-14 03:30+00'::timestamptz]);
-- P03: la sesión vieja murió, pero volvió a entrar (lo de P02 el 14/11). No sale.
select pb_participante(3, null, now() - interval '9 days');
select pb_sesion(pb_id(3), 31, '9 days', array[true, true], array[now() - interval '2 days', now() - interval '2 days']);
select pb_sesion(pb_id(3), 32, '1 hour', array[true, false], array[now() - interval '10 minutes', now() - interval '10 minutes']);
-- P04: sesión viva. No sale.
select pb_sesion(pb_participante(4, null, now() - interval '3 days'), 41, '3 days', array[true, false], array[now(), now()]);
-- P05: caída, pero se retiró. No sale.
select pb_sesion(pb_participante(5, now() - interval '1 day', now() - interval '5 days'), 51, '5 days', array[true], array[now() - interval '1 day']);
-- P06: caída, pero terminó sus 30 días hace una hora. No sale.
select pb_sesion(pb_participante(6, null, now() - interval '30 days 1 hour'), 61, '31 days', array[true], array[now() - interval '9 days']);
-- P08: nunca inició sesión. No sale.
select pb_participante(8, null, null);
-- P09: caída, y le queda una hora de sus 30 días. Debe salir.
select pb_sesion(pb_participante(9, null, now() - interval '29 days 23 hours'), 91, '29 days', array[true], array['2026-11-14 03:30+00'::timestamptz]);
FIN
)

contenedor="contextapp-prueba-sesiones-caidas"
docker rm -f "$contenedor" >/dev/null 2>&1 || true
trap 'docker rm -f "$contenedor" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$contenedor" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16-alpine >/dev/null
for _ in $(seq 1 60); do
  docker exec "$contenedor" pg_isready -q -h localhost -U postgres && break
  sleep 1
done

correr() { docker exec -i "$contenedor" psql -X -q -t -A -F '|' -v ON_ERROR_STOP=1 -U postgres -d postgres; }

printf '%s\n' "$datos" | correr >/dev/null
resultado=$(printf '%s;\n' "$consulta" | correr)
comprobar "la consulta: quiénes, desde cuándo (hora de Lima) y en orden" "$resultado" \
  "4|P01 desde 13/11 22:30, P02 desde 13/11 22:30, P07 desde 13/11 22:30, P09 desde 13/11 22:30"

# Sin nadie caído, igual devuelve una fila con 0 (PowerShell no recibe $null).
printf 'update auth.refresh_tokens set revoked = false;\n' | correr >/dev/null
vacio=$(printf '%s;\n' "$consulta" | correr)
comprobar "la consulta sin nadie caído: una fila con 0" "$vacio" "0|"

# --- 2. El mensaje ----------------------------------------------------------
# La función se toma del script y se corre con Invoke-SqlSupabase simulado.
# En Windows, con powershell.exe (5.1, el que usa proyecto.ps1); en el CI
# (Ubuntu), con pwsh (7). En el CI es obligatorio: sin él la prueba no prueba.
if command -v powershell.exe >/dev/null 2>&1; then
  ps_correr() { powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w "$1")"; }
elif command -v pwsh >/dev/null 2>&1; then
  ps_correr() { pwsh -NoProfile -NonInteractive -File "$1"; }
elif [ -n "${CI:-}" ]; then
  echo "FALLA en el CI no hay powershell.exe ni pwsh: no se prueba el mensaje" >&2
  exit 1
fi
if declare -F ps_correr >/dev/null; then
  funcion=$(leer '/^function Test-SesionesCaidas/{f=1} f{print} f&&/^}/{exit}')
  temporal=$(mktemp -d)
  trap 'docker rm -f "$contenedor" >/dev/null 2>&1 || true; rm -rf "$temporal"' EXIT
  mensaje() {
    # $1: lo que devuelve la consulta simulada, como expresión de PowerShell.
    # Archivo con BOM: sin él, PowerShell 5.1 lee las tildes mal.
    local ps1="$temporal/mensaje.ps1"
    {
      printf '\xEF\xBB\xBF'
      cat <<FIN
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Paso(\$t) { Write-Output "PASO \$t" }
function Bien(\$t) { Write-Output "BIEN \$t" }
function Aviso(\$t) { Write-Output "AVISO \$t" }
function Info(\$t) { Write-Output "INFO \$t" }
function Invoke-SqlSupabase(\$sql) { return $1 }
\$sqlSesionesCaidas = 'x'
$funcion
Test-SesionesCaidas
FIN
    } > "$ps1"
    ps_correr "$ps1" 2>&1 | tr -d '\r'
  }
  m0=$(mensaje "@([pscustomobject]@{ n = 0; lista = '' })")
  comprobar "mensaje con 0" "$(printf '%s' "$m0" | tail -1)" "BIEN todos los que tuvieron sesión la tienen activa"
  m1=$(mensaje "@([pscustomobject]@{ n = 1; lista = 'P02 desde 12/11 19:44' })")
  comprobar "mensaje con 1" "$(printf '%s' "$m1" | grep -v '^PASO')" "AVISO 1 sin sesión: P02 desde 12/11 19:44
INFO Su celular captura pero no envía. Pídeles que abran ContextApp y vuelvan a iniciar sesión con su misma cuenta."
  m2=$(mensaje '$null')
  comprobar "mensaje sin respuesta de Supabase, y nada más" "$(printf '%s' "$m2" | grep -v '^PASO')" \
    "AVISO no pude leer Supabase tras 3 intentos (¿internet?). Vuelve a correr estado en un rato."
else
  echo "aviso: sin powershell.exe ni pwsh no se prueba el mensaje"
fi

# --- 3. Quién lo llama ------------------------------------------------------
llamadas=$(leer "/^    'prender' \{/{r=\"prender\"} /^    'apagar' \{/{r=\"apagar\"} /^    'estado' \{/{r=\"estado\"} /^        Test-SesionesCaidas\$/{print r}" | tr '\n' ' ')
comprobar "lo llaman prender y estado" "$llamadas" "prender estado "

[ "$fallos" -eq 0 ] && echo "Todo bien" || { echo "$fallos comprobación(es) fallaron"; exit 1; }
