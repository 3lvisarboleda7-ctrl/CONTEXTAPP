"""Entrenamiento por persona, selección en validación y entrega privada de ONNX.

No consulta bases ni publica modelos. La extracción se hace antes con
extraccion/congelar; el registro se ejecuta después, por separado.
"""

import argparse
import json
import re
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from contextapp_ml import features
from contextapp_ml.congelar import REGISTRO, sha256_de, trazabilidad, verificar
from contextapp_ml.evaluar import (
    CONJUNTOS_PRUEBA,
    calibrar,
    metricas,
    perfil_de,
    preparar_dueno,
    resumen,
)
from contextapp_ml.exportar_onnx import _json_limpio, comprobar, convertir, exportar_carpeta
from contextapp_ml.extraccion import DATOS, leer
from contextapp_ml.limpieza import COLUMNA_TIEMPO, limpiar
from contextapp_ml.modelos import ALGORITMOS, crear
from contextapp_ml.paridad import vectores_demo
from contextapp_ml.validez import participantes, seleccionar

CRITERIO = "auc_validacion_desc_eer_asc_far_asc_frr_asc_desempate_fijo"
# El del estudio y el de la prueba de campo (M18): el launcher solo evalúa las críticas.
CRITERIOS = {"todas": CRITERIO, "criticas": f"auc_validacion_criticas_desc_luego_{CRITERIO}"}
CLAVES = ["codigo", "grupo", "algoritmo", "familia", "conjunto"]
# tiempos.csv: lo que cuesta cada dueño, para estimar la escala (pedido del profesor, 01/12).
# Las filas son las aperturas de entrenamiento del dueño y de los otros (iguales en los 3 grupos), e
# impostores, cuántos participantes las aportan; entrenar suma el ajuste y la calibración de sus 21 candidatos.
TIEMPOS = ["codigo", "candidatos", "filas_dueno", "filas_otros", "impostores", "segundos_preparar",
           "segundos_entrenar", "segundos_analisis", "segundos_prueba", "segundos_exportar",
           "bytes_modelo"]


def elegir(candidatos, criterio="todas"):
    """Nunca recibe métricas de prueba. Desempate fijo: grupo y algoritmo.

    Con "criticas" va primero el AUC en las aperturas críticas de validación, las
    únicas que evalúa el launcher; con un empate, decide el criterio del estudio.
    """
    if criterio not in CRITERIOS:
        raise ValueError(f"criterio desconocido: {criterio}")
    criticas = criterio == "criticas"
    elegibles = [c for c in candidatos if all(np.isfinite(c["validacion"][k])
                  for k in ("auc_roc", "eer", "far_medio", "frr_medio"))
                 and (not criticas or np.isfinite(c["validacion_criticas"]["auc_roc"]))]
    if not elegibles:
        raise ValueError("sin candidatos con dueño e impostores en validación")
    return min(elegibles, key=lambda c: (
        -_doble_u(c["validacion_criticas"]) if criticas else 0,
        -c["validacion"]["auc_roc"], c["validacion"]["eer"],
        c["validacion"]["far_medio"], c["validacion"]["frr_medio"],
        tuple(features.GRUPOS).index(c["grupo"]), ALGORITMOS.index(c["algoritmo"]),
    ))


def _doble_u(m):
    """El AUC como el entero 2U (los empates valen medio par).

    Con pocas críticas los empates son comunes, y el mismo AUC exacto sale con un
    ruido de 1e-16 que ningún redondeo a decimales evita siempre. Todos los
    candidatos de una persona comparten la validación, así que los n son iguales.
    """
    return round(m["auc_roc"] * 2 * m["n_dueno"] * m["n_otros"])


def _puntajes(modelo, x):
    s = np.asarray(modelo.puntaje(x), dtype=float)
    if s.shape != (len(x),) or not np.isfinite(s).all() or (s < 0).any():
        raise ValueError("puntajes no finitos, negativos o de dimensión incorrecta")
    return s


def datos_vigentes(tablas):
    """Excluye retirados también como impostores; exige metadatos del servidor."""
    meta = tablas.get("participantes")
    if meta is None or not {"participante_id", "codigo", "inicio_recoleccion",
                            "retirado_en"}.issubset(meta.columns):
        raise ValueError("Faltan metadatos oficiales de participantes y retiros")
    vigentes = set(meta.loc[meta["retirado_en"].isna(), "participante_id"].astype(str))
    return {nombre: tabla[tabla["participante_id"].astype(str).isin(vigentes)].copy()
            if "participante_id" in tabla else tabla.copy() for nombre, tabla in tablas.items()}


def _datos_al_corte(tablas, corte):
    limite = pd.Timestamp(corte, tz="America/Lima")
    salida = {}
    for nombre, t in datos_vigentes(tablas).items():
        tiempo = COLUMNA_TIEMPO.get(nombre)
        if tiempo and tiempo in t:
            t = t[t[tiempo] < limite]
        if nombre == "cobertura":
            t = t[pd.to_datetime(t["dia"]).dt.date < corte]
        salida[nombre] = t
    return limpiar(salida)


def _metricas_criticas(y, puntajes, medio, alto):
    """Como `metricas`, con todo ausente si el dueño no abrió ninguna crítica."""
    if not len(y):
        vacias = metricas(np.array([0, 1]), np.array([0., 1.]), .5, .9)
        return {k: 0 if k.startswith("n_") else float("nan") for k in vacias}
    return metricas(y, puntajes, medio, alto)


def _fila_tiempos(codigo, candidatos, filas_ent, reloj, bytes_modelo=None):
    return {"codigo": codigo, "candidatos": len(candidatos), "filas_dueno": filas_ent[0],
            "filas_otros": filas_ent[1], "impostores": filas_ent[2],
            **{f"segundos_{k}": v for k, v in reloj.items()},
            "bytes_modelo": bytes_modelo}


def entrenar_candidato(grupo, algoritmo, preparados):
    conjuntos, matrices = preparados
    # El celular entrega float32. Entrenamiento, calibración y medida usan esa
    # misma representación; el escalado sigue dentro del modelo entrenado.
    matrices = {n: (np.asarray(x, dtype=np.float32), y) for n, (x, y) in matrices.items()}
    x_ent, y_ent = matrices["entrenamiento"]
    x_val, y_val = matrices["validacion"]
    if not len(x_val) or set(np.unique(y_val)) != {0, 1}:
        raise ValueError("validación necesita usos del dueño y de impostores")
    modelo = crear(algoritmo).ajustar(x_ent, y_ent)
    puntajes = _puntajes(modelo, x_val)
    criticas = conjuntos["validacion"]["es_critica"].to_numpy(dtype=bool)
    medio, alto, calibracion = calibrar(puntajes[y_val == 0], criticas[y_val == 0])
    return {"grupo": grupo, "algoritmo": algoritmo, "familia": modelo.familia,
            "modelo": modelo, "matrices": matrices, "conjuntos": conjuntos,
            "medio": medio, "alto": alto, "calibracion": calibracion,
            "validacion": metricas(y_val, puntajes, medio, alto),
            "validacion_criticas": _metricas_criticas(
                y_val[criticas], puntajes[criticas], medio, alto)}


def ejecutar(tablas, salida, *, corte, commit, codigos=None, exploratorio=False,
             algoritmos=ALGORITMOS, grupos=tuple(features.GRUPOS), analizar=False,
             con_shap=False, perfiles=None, repeticiones_importancia=5, criterio="todas"):
    """Corre 7 × 3 por dueño válido; un ensayo corto requiere exploratorio=True.

    La salida contiene solo agregados por Pxx, salvo el manifiesto privado que
    necesita el UUID para el registro. Nunca se escriben filas ni coordenadas.
    No sobrescribe una corrida anterior. Un fallo de exportación queda visible;
    no se cambia de ganador tras mirar prueba ni se relaja la paridad.
    """
    corte = date.fromisoformat(str(corte))
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise ValueError("commit debe identificar el código con hexadecimal en minúsculas")
    if not algoritmos or len(set(algoritmos)) != len(algoritmos) or set(algoritmos) - set(ALGORITMOS):
        raise ValueError("Algoritmos vacíos, duplicados o desconocidos")
    if not grupos or len(set(grupos)) != len(grupos) or set(grupos) - set(features.GRUPOS):
        raise ValueError("Grupos vacíos, duplicados o desconocidos")
    if criterio not in CRITERIOS:
        raise ValueError(f"criterio desconocido: {criterio}")
    if con_shap and not analizar:
        raise ValueError("SHAP requiere activar el análisis")
    tablas = _datos_al_corte(tablas, corte)
    informe = seleccionar(participantes(tablas, corte), codigos)
    if informe["codigo"].isna().any() or informe["codigo"].duplicated().any() or not all(
        re.fullmatch(r"P[0-9]{2,}", str(c)) for c in informe["codigo"]
    ):
        raise ValueError("Se necesitan códigos Pxx únicos para los reportes")
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=False)
    estado = "exploratorio" if exploratorio else "validez_plan"
    informe.drop(columns="participante_id").to_csv(salida / "validez.csv", index=False)
    filas, selecciones, errores = [], [], []
    importancias, explicaciones, diagnosticos = [], [], []
    tiempos = []
    permitidos = informe if exploratorio else informe[informe["valido"]]
    for persona in permitidos.itertuples():
        candidatos = []
        reloj = {"preparar": 0.0, "entrenar": 0.0, "analisis": 0.0, "prueba": 0.0, "exportar": 0.0}
        filas_ent = (0, 0, 0)
        for grupo in grupos:
            t0 = time.perf_counter()
            preparados = preparar_dueno(tablas, persona.participante_id, grupo)
            reloj["preparar"] += time.perf_counter() - t0
            y_ent = np.asarray(preparados[1]["entrenamiento"][1])
            ent = preparados[0]["entrenamiento"]
            otros = ent.loc[ent["etiqueta"] == 1, "participante_id"].nunique() if len(ent) else 0
            filas_ent = max(filas_ent, (int((y_ent == 0).sum()), int((y_ent == 1).sum()), int(otros)))
            for algoritmo in algoritmos:
                t0 = time.perf_counter()
                try:
                    c = entrenar_candidato(grupo, algoritmo, preparados)
                except ValueError:
                    # No se vuelca el mensaje de una biblioteca: puede contener
                    # datos de entrada. La etapa y el candidato permiten reproducir.
                    errores.append({"codigo": persona.codigo, "grupo": grupo,
                                    "algoritmo": algoritmo, "etapa": "ajuste_validacion"})
                    continue
                finally:
                    reloj["entrenar"] += time.perf_counter() - t0
                candidatos.append(c)
                filas.append({"codigo": persona.codigo, "grupo": grupo, "algoritmo": algoritmo,
                              "familia": c["familia"], "conjunto": "validacion",
                              "umbral_medio": c["medio"], "umbral_alto": c["alto"],
                              "calibracion": c["calibracion"], **c["validacion"]})
        if not candidatos:
            errores.append({"codigo": persona.codigo, "etapa": "sin_candidatos"})
            tiempos.append(_fila_tiempos(persona.codigo, candidatos, filas_ent, reloj))
            continue
        try:
            ganador = elegir(candidatos, criterio)
        except ValueError:
            # Sin aperturas críticas en validación no hay con qué elegir: se miden
            # todos, pero no se exporta ninguno.
            errores.append({"codigo": persona.codigo, "etapa": f"eleccion_{criterio}"})
            ganador = None
        t0 = time.perf_counter()
        if analizar:
            from contextapp_ml.analisis_s7 import segmentos
            from contextapp_ml.interpretabilidad import permutacion, shap_arboles

            for c in candidatos:
                claves = {"codigo": persona.codigo, "grupo": c["grupo"],
                          "algoritmo": c["algoritmo"], "estado_muestra": estado}
                x_val, y_val = c["matrices"]["validacion"]
                importancias.append(permutacion(c["modelo"], x_val, y_val, c["grupo"],
                    repeticiones=repeticiones_importancia).assign(**claves, conjunto="validacion"))
                diagnosticos.append(segmentos(c).assign(**claves))
                if con_shap and c["algoritmo"] in ("arbol", "bosque", "isolation_forest"):
                    explicaciones.append(shap_arboles(c["modelo"], c["matrices"]["entrenamiento"][0],
                        x_val, c["grupo"]).assign(**claves, conjunto="validacion"))
        reloj["analisis"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        # La elección ya está cerrada ANTES de puntuar los tres escenarios.
        pruebas_ganador = {}
        for c in candidatos:
            for nombre in CONJUNTOS_PRUEBA:
                x, y = c["matrices"][nombre]
                if not len(x) or not (y == 1).any():
                    continue
                m = metricas(y, _puntajes(c["modelo"], x), c["medio"], c["alto"])
                filas.append({"codigo": persona.codigo, "grupo": c["grupo"],
                              "algoritmo": c["algoritmo"], "familia": c["familia"],
                              "conjunto": nombre, "umbral_medio": c["medio"],
                              "umbral_alto": c["alto"], "calibracion": c["calibracion"], **m})
                if c is ganador:
                    pruebas_ganador[nombre] = m
        reloj["prueba"] = time.perf_counter() - t0
        if ganador is None:
            tiempos.append(_fila_tiempos(persona.codigo, candidatos, filas_ent, reloj))
            continue
        marca = "" if criterio == "todas" else f"{criterio}-"
        version = (f"{'ensayo-' if exploratorio else ''}{corte}-{marca}"
                   f"{ganador['grupo'].lower()}-{commit[:7]}")
        seleccion = {"codigo": persona.codigo, "grupo": ganador["grupo"],
                     "algoritmo": ganador["algoritmo"], "criterio": CRITERIOS[criterio],
                     "auc_validacion": ganador["validacion"]["auc_roc"],
                     **{f"{k}_criticas": ganador["validacion_criticas"][k] for k in
                        ("n_dueno", "auc_roc", "far_medio", "frr_medio")},
                     "calibracion": ganador["calibracion"],
                     "version": version, "exportado": False}
        t0 = time.perf_counter()
        try:
            d = len(features.nombres(ganador["grupo"]))
            control_validacion = comprobar(ganador["modelo"],
                convertir(ganador["modelo"], ganador["grupo"]),
                ganador["matrices"]["validacion"][0])
            exportar_carpeta(
                ganador["modelo"], salida / "modelos" / persona.codigo, vectores_demo()[:, :d],
                participante_id=persona.participante_id, version=version,
                grupo=ganador["grupo"], umbral_medio=ganador["medio"],
                umbral_alto=ganador["alto"],
                metricas={"calibracion": ganador["calibracion"],
                          "validacion": ganador["validacion"],
                          "validacion_criticas": ganador["validacion_criticas"],
                          **pruebas_ganador,
                          "paridad_validacion": control_validacion},
                corte=corte, commit=commit,
                perfil=perfil_de(tablas, persona.participante_id),
            )
            seleccion["exportado"] = True
        except ValueError:
            errores.append({"codigo": persona.codigo, "grupo": ganador["grupo"],
                            "algoritmo": ganador["algoritmo"], "etapa": "exportacion"})
        reloj["exportar"] = time.perf_counter() - t0
        carpeta = salida / "modelos" / persona.codigo
        # Lo que descarga el celular: el modelo, su perfil de lugares y el manifiesto.
        tiempos.append(_fila_tiempos(persona.codigo, candidatos, filas_ent, reloj, sum(
            f.stat().st_size for f in carpeta.rglob("*") if f.is_file()) if seleccion["exportado"] else None))
        selecciones.append(seleccion)
    resultados = pd.DataFrame(filas, columns=[*CLAVES, "umbral_medio", "umbral_alto", "calibracion",
                           *metricas(np.array([0, 1]), np.array([0., 1.]), .5, .9)])
    resultados["estado_muestra"] = estado
    resultados.to_csv(salida / "metricas.csv", index=False)
    resumen(resultados).to_csv(salida / "resumen.csv")
    if analizar:
        from contextapp_ml.analisis_s7 import generar

        for nombre, partes in [("importancias", importancias), ("shap", explicaciones),
                                ("segmentos", diagnosticos)]:
            if partes:
                pd.concat(partes, ignore_index=True).to_csv(salida / f"{nombre}.csv", index=False)
        generar(resultados, salida / "analisis", perfiles=perfiles)
    seleccionados = pd.DataFrame(selecciones, columns=["codigo", "grupo", "algoritmo",
                 "criterio", "auc_validacion", "n_dueno_criticas", "auc_roc_criticas",
                 "far_medio_criticas", "frr_medio_criticas", "calibracion", "version", "exportado"])
    seleccionados.to_csv(salida / "seleccion.csv", index=False)
    pd.DataFrame(errores, columns=["codigo", "grupo", "algoritmo", "etapa"]).to_csv(
        salida / "incidencias.csv", index=False)
    pd.DataFrame(tiempos, columns=TIEMPOS).to_csv(salida / "tiempos.csv", index=False)
    registro = {"corte": corte.isoformat(), "commit": commit, "estado_muestra": estado,
                "criterio": CRITERIOS[criterio], "algoritmos": list(algoritmos), "grupos": list(grupos),
                "duenos_candidatos": len(informe), "duenos_evaluados": len(permitidos),
                "modelos_exportados": sum(s["exportado"] for s in selecciones),
                "incidencias": len(errores), "publicado": False,
                "analisis": analizar, "shap": con_shap,
                "h2": "calculado" if analizar and perfiles is not None
                else "pendiente_perfiles_autorizados"}
    (salida / "corrida.json").write_text(
        json.dumps(_json_limpio(registro), indent=2, allow_nan=False), encoding="utf-8")
    return resultados, seleccionados, registro


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--corte", type=date.fromisoformat, required=True)
    parser.add_argument("--codigos", nargs="+")
    parser.add_argument("--exploratorio", action="store_true")
    parser.add_argument("--analisis", action="store_true",
                        help="Permutación sobre AUC, M14/M15, H1 y figuras")
    parser.add_argument("--shap", action="store_true", help="Requiere --analisis y extra interpretabilidad")
    parser.add_argument("--criterio", choices=tuple(CRITERIOS), default="todas",
                        help="Con qué aperturas de validación se elige: todas (el del estudio)"
                             " o criticas (los modelos de la prueba de campo, M18)")
    parser.add_argument("--perfiles", type=Path, help="CSV privado autorizado para H2")
    args = parser.parse_args(argv)
    if args.shap and not args.analisis:
        parser.error("--shap necesita --analisis")
    raiz = DATOS.parent.parent.resolve()
    destino = args.salida.resolve()
    if destino.is_relative_to(raiz) and not any(destino.is_relative_to(p.resolve()) for p in
                                               (DATOS, DATOS.parent / "modelos")):
        parser.error("La salida debe ser privada: ml/datos/, ml/modelos/ o fuera del repositorio")
    procedencia = trazabilidad()
    if not procedencia["arbol_limpio"]:
        parser.error("Commitea el código antes de la corrida para registrar su versión exacta")
    if not args.exploratorio:
        problemas = verificar(args.datos)
        if problemas:
            parser.error("El corte no está verificado: " + "; ".join(problemas))
        registro = json.loads((args.datos / REGISTRO).read_text(encoding="utf-8"))
        if registro["corte"] != args.corte.isoformat():
            parser.error("La fecha no coincide con el corte congelado")
        permitidos = set(registro["grupo"])
        if args.codigos and set(args.codigos) - permitidos:
            parser.error("Se solicitaron dueños fuera del grupo congelado")
        args.codigos = args.codigos or sorted(permitidos)
    def huellas():
        return {p.relative_to(args.datos).as_posix(): sha256_de(p)
                for p in sorted(args.datos.glob("*/*.parquet"))}

    antes = huellas()
    tablas = leer(args.datos)
    if huellas() != antes:
        parser.error("El dataset cambió mientras se leía; repetir con una copia estable")
    procedencia["datos_sha256"] = antes
    _, _, r = ejecutar(tablas, args.salida, corte=args.corte,
                       commit=procedencia["commit"], codigos=args.codigos,
                       exploratorio=args.exploratorio, analizar=args.analisis,
                       con_shap=args.shap, criterio=args.criterio,
                       perfiles=pd.read_csv(args.perfiles) if args.perfiles else None)
    (args.salida / "procedencia.json").write_text(
        json.dumps(procedencia, indent=2), encoding="utf-8")
    print(f"{r['estado_muestra']}: {r['modelos_exportados']} modelos; "
          f"{r['incidencias']} incidencias. No se publicó nada.")
    return 1 if r["incidencias"] or not r["modelos_exportados"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
