"""La única forma de escribir la tabla `modelos` de Supabase.

La usan dos piezas que no pueden importarse entre sí (backend/README.md):

- el relay, al recibir `modelo.publicado` de `relay.salida.q` (el camino normal);
- `registro_svc.publicar --directo`, para dev, donde no hay un relay escuchando
  (el de la PC escribe en el proyecto real).

Vive en `comun` para que haya una sola implementación: dos copias del mismo
`insert` terminarían diciendo cosas distintas sobre qué modelo está vigente.
"""

from __future__ import annotations

import json
import logging

import psycopg

from . import observabilidad as obs
from .sobre import Sobre


async def publicar_modelo(con: psycopg.AsyncConnection, s: Sobre, log: logging.Logger) -> None:
    """Inserta la versión en `modelos` y la deja como la única vigente.

    Las dos cosas en una transacción: si se marcara la nueva como vigente y
    fallara el apagado de la anterior, el índice único
    `modelos_vigente_por_participante` rechazaría el insert, pero al revés
    —apagar y no insertar— dejaría al participante sin ningún modelo vigente y
    su launcher sin nada que descargar.
    """
    async with con.transaction(), con.cursor() as cur:
        await cur.execute(
            "update public.modelos set vigente = false"
            " where participante_id = %s and vigente",
            (s.participante,),
        )
        await cur.execute(
            "insert into public.modelos"
            " (id, participante_id, version, ruta_onnx, sha256, familia, grupo_variables,"
            "  umbral_medio, umbral_alto, metricas, ruta_perfil, sha256_perfil, vigente)"
            " values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true)"
            " on conflict (participante_id, version) do update set"
            "  ruta_onnx = excluded.ruta_onnx,"
            "  sha256 = excluded.sha256,"
            "  ruta_perfil = excluded.ruta_perfil,"
            "  sha256_perfil = excluded.sha256_perfil,"
            "  umbral_medio = excluded.umbral_medio,"
            "  umbral_alto = excluded.umbral_alto,"
            "  metricas = excluded.metricas,"
            "  vigente = true",
            (
                s.campo("modeloId"),
                s.participante,
                s.campo("version"),
                s.campo("rutaOnnx"),
                s.campo("sha256"),
                s.campo("familia"),
                s.campo("grupoVariables"),
                s.campo("umbralMedio"),
                s.campo("umbralAlto"),
                json.dumps(s.campo("metricas", {})),
                # El perfil del dueño (#172): en LT y LTM lo exige el contrato.
                s.campo("rutaPerfil"),
                s.campo("sha256Perfil"),
            ),
        )

    log.info(
        "modelo %s (%s, %s) vigente para %s: umbrales %.4f / %.4f",
        s.campo("version"),
        s.campo("familia"),
        s.campo("grupoVariables"),
        obs.corto(s.participante),
        float(s.campo("umbralMedio")),
        float(s.campo("umbralAlto")),
    )
