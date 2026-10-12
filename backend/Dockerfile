# Una sola imagen para todos los servicios de Python. Lo que cambia entre
# contenedores es el `command`, no la imagen: en la Fase 1 el relay y el
# lanzador son dos procesos del mismo código, y mantener dos Dockerfile que
# instalan lo mismo es dos sitios donde olvidarse de una dependencia.
#
# El contexto de build es la RAÍZ DEL REPO, no backend/. Hace falta porque la
# imagen necesita `contracts/`: sobre.py valida cada evento contra esos JSON
# Schema (es la fuente única), así que sin ellos el servicio arranca y se cae
# al primer mensaje. Se copian DENTRO de la imagen y no se montan como volumen
# a propósito: montados, el contenedor podría estar validando contra una
# versión distinta de los contratos que la que se probó.
#
#     docker build -f backend/Dockerfile -t contextapp-backend .
#
# La Fase 2 (un contenedor por servicio) no necesita otra imagen: necesita
# otros `command`. Ver infra/docker-compose.fase2.yml.

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# Sin esto, Python no vacía stdout hasta que se llena el búfer y los logs del
# contenedor llegan a Docker en ráfagas, minutos después de lo que pasó.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# psycopg[binary] trae sus propias librerías, así que no hace falta libpq-dev
# ni compilador. `curl` sí: lo usa el HEALTHCHECK.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

# Primero solo los manifiestos, para que la capa de dependencias se reutilice
# mientras no cambien. Tienen que estar TODOS los miembros del workspace o
# `uv sync --frozen` falla al resolverlo.
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
COPY backend/comun/pyproject.toml            comun/pyproject.toml
COPY backend/relay/pyproject.toml            relay/pyproject.toml
COPY backend/ingesta/pyproject.toml          ingesta/pyproject.toml
COPY backend/calidad/pyproject.toml          calidad/pyproject.toml
COPY backend/paradas/pyproject.toml          paradas/pyproject.toml
COPY backend/registro_modelos/pyproject.toml registro_modelos/pyproject.toml
COPY backend/adaptacion/pyproject.toml       adaptacion/pyproject.toml

# --frozen: usa uv.lock tal cual y falla si está desactualizado, en vez de
# resolver otra versión en silencio. --no-dev deja fuera pytest y ruff.
# Sin el código todavía, así que solo las dependencias externas.
RUN uv sync --frozen --no-dev --no-install-workspace

# Ahora el código. Cambia en cada commit, así que va en su propia capa.
COPY backend/ ./
# La fuente única de los contratos, dentro de la imagen.
COPY contracts/ /app/contracts/

# Los paquetes del workspace, ya con el código presente.
RUN uv sync --frozen --no-dev

# sobre.py busca contracts/ subiendo desde su archivo, lo que aquí también
# funcionaría; se fija explícito para que un cambio de rutas no lo rompa.
ENV CONTRACTS_DIR=/app/contracts

# Sin privilegios: estos servicios tienen la clave de Supabase en el entorno.
#
# NO se hace `chown -R` de /app ni de /opt/venv: el servicio solo necesita
# LEER, y los permisos por defecto ya lo permiten. Hacerlo costaba 394 s en
# Docker Desktop sobre Windows y duplicaba el venv entero en otra capa. Que
# los archivos sean de root y el proceso no, ademas, es mejor: el servicio no
# puede modificar su propio codigo.
RUN useradd --create-home --uid 10001 contextapp
USER contextapp

# El puerto lo elige PUERTO_METRICAS (9110 el lanzador, 9101 el relay), así
# que el healthcheck lo lee del entorno en vez de fijarlo. No se usa 9100:
# es el de Flutter DevTools, y la PC del equipo es también donde se
# desarrolla la app.
ENV PUERTO_METRICAS=9110
EXPOSE 9101 9102 9103 9110
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${PUERTO_METRICAS}/salud" || exit 1

# El lanzador por defecto; el relay lo sobrescribe en el compose.
CMD ["python", "lanzador_fase1.py"]
