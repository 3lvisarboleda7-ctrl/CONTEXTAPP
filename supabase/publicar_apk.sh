#!/usr/bin/env bash
# Publica las APK compiladas en el bucket público `apk` de un proyecto de
# Supabase y mueve ahí el aviso de actualización de la app (issue #20).
#
#     SUPABASE_URL=https://xxxx.supabase.co \
#     SUPABASE_SERVICE_ROLE_KEY=... \
#     bash supabase/publicar_apk.sh <rama> <build_sha> <carpeta-con-las-apk>
#
# Lo llama .github/workflows/apk.yml, pero vive aquí y no dentro del YAML a
# propósito: así se puede publicar a mano desde la laptop el día que Actions
# esté caído o se agoten los minutos, que es justo el día en que más falta hace
# poder darle la APK a alguien.
#
# Por qué Storage y no una release de GitHub (issue #20): el repo es privado,
# así que la URL de una release pide sesión y al participante le llega un 404.
# La URL del proyecto y la clave publishable ya van compiladas dentro de la APK
# —son públicas por diseño, las protege RLS—, así que un bucket público de ese
# mismo proyecto no expone nada que la APK no lleve ya dentro.
#
# El orden de los pasos no es casual:
#
#   1. registrar en la base ANTES de subir. Si alguien recompila el mismo
#      commit y le sale un binario distinto, fn_registrar_apk lo rechaza y el
#      archivo de ese commit no se llega a sobrescribir: lo que un participante
#      ya pudo instalar se queda como estaba.
#   2. comprobar la descarga SIN NINGUNA CREDENCIAL antes de avisar a la app.
#      Es la comprobación que faltaba y por la que el #20 llegó a un celular
#      real: el CI daba verde porque nunca intentó la descarga como un
#      participante.
#   3. mover el puntero al final. Así app_config nunca apunta a algo que no se
#      pueda bajar.
#
# Cada commit va a su propia ruta y no se sobrescribe nunca. Además de permitir
# volver atrás, eso evita un problema del CDN: Cloudflare cachea los objetos
# públicos, así que sobrescribir uno dejaría a parte de los participantes
# bajando los bytes viejos durante un rato sin forma de saberlo. Con una ruta
# por commit, una URL siempre devuelve el mismo binario o nada. (Y al revés:
# tras retirar una versión, su URL todavía responde un rato desde la caché;
# es inofensivo, pero explica por qué comprobar un borrado al instante puede
# dar 200.)
#
# De ahí que cada rama acabe con DOS enlaces, para dos usos distintos:
#
#   <rama>/<commit>/ContextApp-<rama>-arm64-v8a.apk
#       Inmutable. Es el que guarda app_config y el que la app ofrece al
#       pulsar «Actualizar», así que siempre entrega exactamente el binario
#       que dice el sha256 del historial.
#
#   <rama>/ultima/ContextApp-<rama>-arm64-v8a.apk
#       Se sobrescribe en cada publicación. Es el que se imprime en el QR de
#       la clase y el que se pasa por WhatsApp: no cambia nunca, así que se
#       puede imprimir una vez. Si el CDN lo sirve cacheado un rato, el
#       participante instala la versión anterior y la app le ofrece la nueva
#       al abrirse.

set -euo pipefail

rama="${1:-}"
build_sha="${2:-}"
carpeta="${3:-}"

BUCKET=apk
# Cuántas versiones por rama se conservan en Storage. El plan gratuito da 1 GB
# y cada versión son unos 40 MB entre las dos arquitecturas.
CONSERVAR="${APK_CONSERVAR:-5}"
ABIS=(arm64-v8a armeabi-v7a)
# La que ofrece el aviso dentro de la app: cualquier celular actual es de 64 bits.
ABI_PRINCIPAL=arm64-v8a

if [ -z "$rama" ] || [ -z "$build_sha" ] || [ -z "$carpeta" ]; then
  echo "uso: publicar_apk.sh <rama> <build_sha> <carpeta-con-las-apk>" >&2
  exit 64
fi
if [ -z "${SUPABASE_URL:-}" ] || [ -z "${SUPABASE_SERVICE_ROLE_KEY:-}" ]; then
  echo "Hacen falta SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY." >&2
  exit 64
fi
if [ ! -d "$carpeta" ]; then
  echo "No existe la carpeta $carpeta." >&2
  exit 66
fi

url="${SUPABASE_URL%/}"
clave="$SUPABASE_SERVICE_ROLE_KEY"
publica="$url/storage/v1/object/public/$BUCKET"

trabajo="$(mktemp -d)"
trap 'rm -rf "$trabajo"' EXIT

# --- Llamadas a la API -------------------------------------------------------

# Storage EXIGE la cabecera Authorization: con solo `apikey` contesta
#   400 {"message":"headers must have required property 'authorization'"}
# así que la clave va siempre en las dos cabeceras.
#
# Sirven los dos formatos de clave secreta, el `sb_secret_...` nuevo y la
# `service_role` legada (JWT): comprobado contra el proyecto dev el 2026-10-12,
# en PostgREST y en Storage. El reintento con `apikey` a secas de más abajo es
# solo una red por si algún día PostgREST dejara de aceptar una de las dos como
# Bearer; hoy no hace falta, y en Storage no se usa porque allí la cabecera no
# es opcional.
BEARER_REST=si

# llamar <bearer:si|no> <metodo> <url> <archivo-respuesta> [curl extra...]
#   -> imprime el código HTTP
#
# Reintenta los fallos de red (código 000: DNS, TLS, conexión cortada). Sin
# esto, un hipo del DNS deja la publicación a medias; pasó mientras se probaba
# este script. El error de curl NO se tira a /dev/null: un 000 sin motivo es
# imposible de diagnosticar, y esconderlo costó un rato.
llamar() {
  local bearer="$1" metodo="$2" destino="$3" salida="$4"
  shift 4
  local -a cab=(-H "apikey: $clave")
  if [ "$bearer" = si ]; then
    cab+=(-H "Authorization: Bearer $clave")
  fi

  local codigo intento
  for intento in 1 2 3; do
    codigo="$(curl -sS --connect-timeout 20 --max-time 900 \
      -o "$salida" -w '%{http_code}' \
      -X "$metodo" "$destino" "${cab[@]}" "$@" 2>"$trabajo/curl.err" || true)"
    if [ "$codigo" != "000" ]; then
      printf '%s' "$codigo"
      return 0
    fi
    [ -s "$trabajo/curl.err" ] && sed 's/^/   curl: /' "$trabajo/curl.err" >&2
    [ "$intento" -lt 3 ] && { echo "   reintento $intento de 3…" >&2; sleep $((intento * 3)); }
  done
  printf '000'
}

# rpc <funcion> <json> -> imprime el cuerpo de la respuesta
rpc() {
  local fn="$1" cuerpo="$2" codigo
  codigo="$(llamar "$BEARER_REST" POST "$url/rest/v1/rpc/$fn" "$trabajo/rpc.json" \
    -H "Content-Type: application/json" -d "$cuerpo")"
  case "$codigo" in
    401|403)
      if [ "$BEARER_REST" = si ]; then
        BEARER_REST=no
        echo "   (la clave no vale como Bearer en PostgREST; se usa solo apikey)" >&2
        codigo="$(llamar no POST "$url/rest/v1/rpc/$fn" "$trabajo/rpc.json" \
          -H "Content-Type: application/json" -d "$cuerpo")"
      fi
      ;;
  esac
  case "$codigo" in
    2??) cat "$trabajo/rpc.json" ;;
    404)
      echo "::error::$fn no existe en este proyecto. Falta aplicar supabase/migrations/0012_apk.sql." >&2
      exit 1 ;;
    *)
      echo "::error::$fn respondió HTTP $codigo" >&2
      cat "$trabajo/rpc.json" >&2
      exit 1 ;;
  esac
}

# --- 1. El bucket ------------------------------------------------------------

# Se crea por API y no en una migración porque el esquema `storage` lo crea el
# servicio de Storage, no Postgres: supabase/tests/ejecutar.sh y el CI de SQL
# aplican las migraciones contra la imagen de Postgres pelada, que no lo tiene,
# y un `insert into storage.buckets` las pondría en rojo a las dos. Hacerlo
# aquí, además, quita un paso manual en el dashboard al estrenar un proyecto.
echo "== Bucket $BUCKET =="

# El límite por archivo del bucket no puede pasarse del límite global del
# proyecto: pedir 200 MB en el plan gratuito devuelve
#   413 {"error":"Payload too large","code":"EntityTooLarge"}
# y el bucket no se crea. 50 MB sobra —una APK son 15-21 MB— y si algún día el
# plan diera menos, el 413 hace que se reintente sin el campo y el bucket
# herede el límite del proyecto, en vez de no crearse.
# No se restringen los mime: una APK es un ZIP por dentro, asi que una
# comprobacion de tipo podria rechazar el binario de verdad, y el bucket solo
# lo escribe service_role, de modo que no anadiria seguridad.
crear_bucket() {
  llamar si POST "$url/storage/v1/bucket" "$trabajo/bucket.json" \
    -H "Content-Type: application/json" -d "$1"
}
codigo="$(crear_bucket "{\"id\":\"$BUCKET\",\"name\":\"$BUCKET\",\"public\":true,\"file_size_limit\":52428800}")"
if [ "$codigo" = 413 ]; then
  echo "   (el proyecto no admite 50 MB por archivo; se usa su límite)"
  codigo="$(crear_bucket "{\"id\":\"$BUCKET\",\"name\":\"$BUCKET\",\"public\":true}")"
fi

case "$codigo" in
  2??) echo "   creado" ;;
  409) echo "   ya existía" ;;
  400)
    # Storage contesta 400 tanto para "ya existe" como para un error de
    # verdad, así que hay que mirar el cuerpo.
    if grep -qi 'already exists\|duplicate' "$trabajo/bucket.json"; then
      echo "   ya existía"
    else
      echo "::error::no se pudo crear el bucket (HTTP 400)"
      cat "$trabajo/bucket.json"
      exit 1
    fi ;;
  401|403)
    echo "::error::Storage rechazó la clave (HTTP $codigo)."
    echo "         Storage exige la clave también en Authorization y el script ya"
    echo "         la manda ahí, así que no es el formato de la clave: o no es la"
    echo "         clave secreta del proyecto (¿se puso la publishable?), o fue"
    echo "         rotada. Dashboard > Project Settings > API Keys."
    cat "$trabajo/bucket.json"
    exit 1 ;;
  *)
    echo "::error::no se pudo crear el bucket (HTTP $codigo)"
    cat "$trabajo/bucket.json"
    exit 1 ;;
esac

# --- 2. Registrar y subir ----------------------------------------------------

echo "== Subiendo =="
url_principal=""
for abi in "${ABIS[@]}"; do
  nombre="ContextApp-$rama-$abi.apk"
  archivo="$carpeta/$nombre"
  if [ ! -f "$archivo" ]; then
    if [ "$abi" = "$ABI_PRINCIPAL" ]; then
      echo "::error::falta $archivo, que es la APK que ofrece el aviso de actualización."
      exit 1
    fi
    echo "   $abi: no se compiló, se omite"
    continue
  fi

  bytes="$(wc -c < "$archivo" | tr -d ' ')"
  sha256="$(sha256sum "$archivo" | cut -d' ' -f1)"
  objeto="$rama/$build_sha/$nombre"

  # Primero la base: si este commit ya tiene otro binario registrado, falla
  # aquí y no se sobrescribe nada.
  rpc fn_registrar_apk \
    "$(printf '{"p_rama":"%s","p_build_sha":"%s","p_abi":"%s","p_url":"%s","p_bytes":%s,"p_sha256":"%s"}' \
      "$rama" "$build_sha" "$abi" "$publica/$objeto" "$bytes" "$sha256")" >/dev/null

  # x-upsert para que un reintento del mismo paso no choque con lo que dejó el
  # intento anterior. Es seguro porque el registro de arriba ya garantizó que
  # el binario de este commit es exactamente este.
  codigo="$(llamar si POST "$url/storage/v1/object/$BUCKET/$objeto" "$trabajo/subida.json" \
    -H "Content-Type: application/vnd.android.package-archive" \
    -H "x-upsert: true" \
    --data-binary "@$archivo")"
  case "$codigo" in
    2??) echo "   $abi  $((bytes / 1048576)) MB  ${sha256:0:12}" ;;
    401|403)
      echo "::error::Storage rechazó la clave (HTTP $codigo)."
      echo "         Storage exige la clave también en Authorization y el script ya"
      echo "         la manda ahí, así que no es el formato de la clave: o no es la"
      echo "         clave secreta del proyecto (¿se puso la publishable?), o fue"
      echo "         rotada. Dashboard > Project Settings > API Keys."
      cat "$trabajo/subida.json"
      exit 1 ;;
    *)
      echo "::error::no se pudo subir $objeto (HTTP $codigo)"
      cat "$trabajo/subida.json"
      exit 1 ;;
  esac

  if [ "$abi" = "$ABI_PRINCIPAL" ]; then
    url_principal="$publica/$objeto"
  fi
done

# --- 2b. El alias estable para el QR -----------------------------------------

# Además de la ruta por commit, una copia en `<rama>/ultima/` que SÍ se
# sobrescribe. Hace falta porque el QR de la clase y los enlaces que se pasan
# por WhatsApp se imprimen una vez y no pueden cambiar en cada compilación.
#
# El aviso de actualización de la app NO usa esta URL, sino la del commit: al
# sobrescribir un objeto el CDN puede seguir sirviendo los bytes viejos un
# rato, y para una instalación desde cero eso es inofensivo —la app ofrecerá
# la actualización al abrirse— pero para el aviso sería servir una versión
# distinta de la que dice app_config.
echo "== Alias estable (para el QR) =="
for abi in "${ABIS[@]}"; do
  nombre="ContextApp-$rama-$abi.apk"
  [ -f "$carpeta/$nombre" ] || continue
  codigo="$(llamar si POST "$url/storage/v1/object/$BUCKET/$rama/ultima/$nombre" "$trabajo/alias.json" \
    -H "Content-Type: application/vnd.android.package-archive" \
    -H "x-upsert: true" \
    --data-binary "@$carpeta/$nombre")"
  case "$codigo" in
    2??) ;;
    *)
      echo "::warning::no se pudo actualizar el alias $rama/ultima/$nombre (HTTP $codigo); el enlace fijo seguirá dando la versión anterior."
      cat "$trabajo/alias.json" ;;
  esac
done
alias_principal="$publica/$rama/ultima/ContextApp-$rama-$ABI_PRINCIPAL.apk"
echo "   $alias_principal"

# --- 3. Comprobarlo como un participante -------------------------------------

# Sin apikey, sin Authorization y sin cookies: tal cual lo abre el navegador de
# un celular. Es la comprobación que el #20 demostró que faltaba, y por eso no
# es opcional: si no pasa, no se avisa a la app.
echo "== Descarga sin credenciales =="
esperado="$(wc -c < "$carpeta/ContextApp-$rama-$ABI_PRINCIPAL.apk" | tr -d ' ')"

# comprobar_descarga <url> <que-es> -> 0 si un participante la puede bajar
comprobar_descarga() {
  local destino="$1" que="$2" codigo largo
  codigo="$(curl -sS -L --connect-timeout 20 --max-time 600 \
    -o /dev/null -D "$trabajo/cabeceras" -w '%{http_code}' "$destino" || true)"
  largo="$(tr -d '\r' < "$trabajo/cabeceras" \
    | awk 'tolower($1) == "content-length:" { v = $2 } END { print v }')"

  if [ "$codigo" != "200" ]; then
    echo "::error::un participante recibiría HTTP $codigo al abrir $que."
    echo "         $destino"
    echo "         Si es 400 o 404, el bucket $BUCKET existe pero no es público."
    return 1
  fi
  if [ -n "$largo" ] && [ "$largo" != "$esperado" ]; then
    echo "::error::$que da $largo bytes y la APK tiene $esperado: se subió a medias."
    return 1
  fi
  echo "   $que: HTTP 200, $((esperado / 1048576)) MB"
}

comprobar_descarga "$url_principal" "la del aviso" || exit 1

# El alias se acaba de sobrescribir, así que hay que esquivar la caché del CDN
# para comprobar lo que de verdad quedó arriba: con la URL tal cual, Cloudflare
# podría contestar con el tamaño de la versión anterior y la comprobación daría
# un falso error. El `?v=` no forma parte del enlace que se reparte.
comprobar_descarga "$alias_principal?v=$build_sha" "el alias del QR" \
  || echo "::warning::el enlace fijo del QR no quedó bien; la del aviso sí. Revisar antes de imprimir el QR."

# --- 4. Mover el puntero -----------------------------------------------------

echo "== Aviso a la app =="
vigente="$(rpc fn_apk_vigente \
  "$(printf '{"p_rama":"%s","p_build_sha":"%s"}' "$rama" "$build_sha")" | tr -d '"')"
echo "   $vigente"

# --- 5. Retirar lo que ya no cabe --------------------------------------------

echo "== Retención (se conservan las $CONSERVAR más nuevas de cada rama) =="
a_retirar="$(rpc fn_apk_a_retirar \
  "$(printf '{"p_rama":"%s","p_conservar":%s}' "$rama" "$CONSERVAR")")"

# Sin jq: en el runner está, pero este script también se corre desde Git Bash
# en Windows, donde no.
rutas="$(printf '%s' "$a_retirar" | tr ',' '\012' | sed -n 's/.*"objeto":"\([^"]*\)".*/\1/p')"
shas="$(printf '%s' "$a_retirar" | tr ',' '\012' | sed -n 's/.*"build_sha":"\([^"]*\)".*/\1/p' | sort -u)"

if [ -z "$rutas" ]; then
  echo "   nada que retirar"
else
  # Los objetos primero: si se borrara la fila y esto fallara, el binario
  # quedaría ocupando espacio sin que nada lo recuerde.
  lista="$(printf '%s' "$rutas" | sed 's/.*/"&"/' | paste -sd, -)"
  codigo="$(llamar si DELETE "$url/storage/v1/object/$BUCKET" "$trabajo/borrado.json" \
    -H "Content-Type: application/json" -d "{\"prefixes\":[$lista]}")"
  case "$codigo" in
    2??)
      echo "$rutas" | sed 's/^/   - /'
      # Las filas solo después de que los objetos se hayan ido de verdad.
      for sha in $shas; do
        rpc fn_apk_retirar \
          "$(printf '{"p_rama":"%s","p_build_sha":"%s"}' "$rama" "$sha")" >/dev/null
      done ;;
    *)
      # No se corta la publicación por esto: la APK ya está arriba y la app ya
      # tiene su aviso. Las filas se quedan, así que la próxima publicación lo
      # vuelve a intentar con las mismas rutas.
      echo "::warning::no se pudieron borrar las versiones viejas (HTTP $codigo); se reintentará en la próxima publicación."
      cat "$trabajo/borrado.json" ;;
  esac
fi

echo "== Publicado =="
echo "   la app ofrecerá:  $vigente"
echo "   enlace fijo (QR): $alias_principal"
