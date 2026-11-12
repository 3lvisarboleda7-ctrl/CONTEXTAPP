"""Hooks del agente probador (.claude/settings.json).

Hacen que la revisión independiente no dependa de que el autor se acuerde:

    inicio   SubagentStart del probador: guarda la foto del árbol y le dice qué cambió.
    entrega  PreToolUse de SubagentHandback: guarda el informe final del probador.
    fin      SubagentStop del probador: exige la línea RESULTADO al final del
             informe, comprueba que el árbol quedó igual y guarda el veredicto
             en .git/probador/<huella>.json.
    exigir   PreToolUse de Bash y PowerShell: ante un commit, push o gh pr
             create/merge, deja pasar solo si el código tiene un veredicto
             limpio del probador. Si no, le PREGUNTA a la persona (permiso
             «ask»), con el motivo: así Claude puede commitear cuando el equipo
             lo aprueba, pero nunca darse el visto bueno solo.

El veredicto lo escribe este hook a partir del informe del subagente, no el
agente principal. Ojo: nada impide hoy que el agente principal escriba un
veredicto falso en .git/probador/ (no hay una regla de permisos que lo niegue);
el control frena errores y olvidos, no a quien quiera saltárselo a propósito.

La huella es el contenido de los archivos de código que difieren de la rama
base (origin/main o main), incluidos los sin seguimiento. Cambiar una línea de
código la cambia y hay que volver a probar; cambiar solo .md no. Además, lo que
se publica tiene que ser lo probado: un commit con contenido preparado (git add)
distinto del árbol, o un push con cambios de código sin commitear o de otra
rama, también pregunta.

Si algo falla al comprobarlo, también pregunta. Claude Code toma la salida 1 de
un PreToolUse como un error que no bloquea, así que una excepción sin capturar
dejaría pasar el comando.

Solo usa la biblioteca estándar. Las pruebas: .claude/hooks/test_probador.py.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

# Lo que no es código: cambiarlo no pide volver a pasar por el probador.
NO_CODIGO = (".md", ".pdf", ".png", ".jpg", ".jpeg", ".svg", ".gif")
# El informe termina exactamente con esta línea.
RESULTADO = re.compile(r"RESULTADO: detectadas=(\d+) total=(\d+) fallos=(\d+)")
# Rigor según lo que se toca (decidido por Elvis el 12/11). Lo que maneja datos
# de participantes, su captura o su privacidad es crítico: el veredicto exige
# 0 fallos y al menos MIN_DETECCION de las mutaciones detectadas. En lo demás
# (reporte, gráficos, scripts, documentación, estos hooks) basta con 0 fallos:
# el porcentaje solo se informa. Exigir el 100 % no termina nunca, porque cada
# pasada del probador inventa mutaciones nuevas.
RUTAS_CRITICAS = ("supabase/", "mobile/", "contracts/", "backend/", "ml/paridad/",
                  "ml/contextapp_ml/features.py", "infra/reporte/extraer.py", "infra/respaldos/",
                  "infra/postgres/")
MIN_DETECCION = 0.9


def es_critico(rutas) -> bool:
    return any(p.replace("\\", "/").startswith(RUTAS_CRITICAS) for p in rutas)
GIT_CON_VALOR = {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env"}
GH_CON_VALOR = {"-R", "--repo"}
GH_ACCIONES = {"create", "new", "merge"}  # «gh pr new» es un alias de create
AYUDA = {"--help", "-h"}
PUSH_CON_VALOR = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
CAMBIO_DE_CARPETA = {"cd", "set-location", "sl", "pushd", "chdir"}
# Lo que puede ir pegado a un comando: $(git …), `git …`, (git …), & git …
ADORNOS = "$(`&{"


def git(raiz: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=raiz, capture_output=True,
                       text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout


def base(raiz: Path) -> str:
    """La rama base. Sin origin/main ni main no hay con qué comparar: falla (y exigir pregunta)."""
    for ref in ("origin/main", "main"):
        try:
            return git(raiz, "merge-base", ref, "HEAD").strip()
        except RuntimeError:
            continue
    raise RuntimeError("no hay rama base (origin/main ni main) para saber qué cambió")


def lista_z(texto: str) -> list[str]:
    return [p for p in texto.split("\0") if p]


def cambiados(raiz: Path) -> list[str]:
    """Archivos que difieren de la base: commiteados en la rama, sin commitear y nuevos.

    Con -z git no escapa los nombres: sin eso, «señal.py» llega como
    "se\\303\\261al.py", esa ruta no existe y su contenido no entra a la huella.
    Con --no-renames, renombrar a.py a a.md cuenta como borrar código.
    """
    dif = lista_z(git(raiz, "diff", "--name-only", "-z", "--no-renames", base(raiz)))
    nuevos = lista_z(git(raiz, "ls-files", "-z", "--others", "--exclude-standard"))
    return sorted(set(dif + nuevos))


def es_codigo(p: str) -> bool:
    return not p.lower().endswith(NO_CODIGO)


def foto(raiz: Path, solo_codigo: bool) -> dict[str, str]:
    out = {}
    for p in cambiados(raiz):
        if solo_codigo and not es_codigo(p):
            continue
        f = raiz / p
        out[p] = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else "borrado"
    return out


def huella(raiz: Path) -> str | None:
    """None si el cambio no toca código."""
    f = foto(raiz, solo_codigo=True)
    if not f:
        return None
    return hashlib.sha256(json.dumps(f, sort_keys=True).encode()).hexdigest()[:16]


def preparado_distinto(raiz: Path) -> list[str]:
    """Código preparado con git add que no es lo del árbol (ni lo de HEAD): eso se commitearía sin probar."""
    en_indice = set(lista_z(git(raiz, "diff", "--cached", "--name-only", "-z", "--no-renames")))
    distinto_del_arbol = set(lista_z(git(raiz, "diff", "--name-only", "-z", "--no-renames")))
    return sorted(p for p in en_indice & distinto_del_arbol if es_codigo(p))


def sin_commitear(raiz: Path) -> list[str]:
    """Código que difiere entre el árbol y HEAD: un push no lo enviaría, así que lo enviado no es lo probado."""
    try:
        dif = lista_z(git(raiz, "diff", "HEAD", "--name-only", "-z", "--no-renames"))
    except RuntimeError:
        dif = []
    nuevos = lista_z(git(raiz, "ls-files", "-z", "--others", "--exclude-standard"))
    return sorted(p for p in set(dif + nuevos) if es_codigo(p))


def carpeta(raiz: Path) -> Path:
    c = raiz / git(raiz, "rev-parse", "--git-dir").strip() / "probador"
    c.mkdir(parents=True, exist_ok=True)
    return c


def ruta_windows(ruta: str) -> str:
    """En Windows, /d/x (Git Bash) o /cygdrive/d/x es D:/x; en otro sistema, la ruta queda igual."""
    if os.name == "nt":
        m = re.match(r"^/(?:cygdrive/)?([a-zA-Z])(/.*)?$", ruta)
        if m:
            return f"{m.group(1).upper()}:{m.group(2) or '/'}"
    return ruta


def raiz_de(entrada: dict, extra: str | None = None) -> Path:
    cwd = ruta_windows(entrada.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or ".")
    if extra:
        cwd = str(Path(cwd) / ruta_windows(extra))  # una ruta absoluta en extra reemplaza a cwd
    if not Path(cwd).is_dir():
        raise RuntimeError(f"no existe la carpeta {cwd}")
    return Path(git(Path(cwd), "rev-parse", "--show-toplevel").strip())


# ------------------------------------------------------------------ comandos

# Palabras tras las que viene un comando entre comillas: bash -c '…', powershell -Command "…", cmd /c "…".
PALABRAS_DE_COMANDO = {"-c", "-command", "/c"}


def sin_heredocs(comando: str) -> str:
    """Quita el cuerpo de los heredoc (<<'EOF' … EOF) y de los here-string de PowerShell (@' … '@).

    Es texto, no comandos: un mensaje de commit que dice «git push» no es un push.
    """
    comando = re.sub(r"@(['\"])\r?\n.*?\r?\n\1@", "''", comando, flags=re.S)
    out, lineas, i = [], comando.split("\n"), 0
    while i < len(lineas):
        out.append(lineas[i])
        m = re.search(r"<<-?\s*(['\"]?)(\w+)\1", lineas[i])
        i += 1
        if m:
            while i < len(lineas) and lineas[i].strip() != m.group(2):
                i += 1
            i += 1  # la línea del delimitador
    return "\n".join(out)


def tramos(comando: str) -> list[str]:
    """Corta en ;, &&, ||, |, & y saltos de línea, pero no dentro de comillas."""
    out, actual, comilla, i = [], [], None, 0
    while i < len(comando):
        ch = comando[i]
        if comilla:
            if ch == comilla:
                comilla = None
            actual.append(ch)
        elif ch in "'\"":
            comilla = ch
            actual.append(ch)
        elif comando.startswith(("&&", "||"), i):
            out.append("".join(actual))
            actual = []
            i += 1
        elif ch in ";&|\n":
            out.append("".join(actual))
            actual = []
        else:
            actual.append(ch)
        i += 1
    out.append("".join(actual))
    return out

def palabras(tramo: str) -> list[str]:
    """Palabras del tramo sin comillas. posix=False conserva las \\ de Windows."""
    try:
        crudas = shlex.split(tramo, posix=False)
    except ValueError:
        crudas = tramo.split()
    return [w[1:-1] if len(w) >= 2 and w[0] == w[-1] and w[0] in "'\"" else w for w in crudas]


def sin_opciones(ws: list[str], desde: int, con_valor: set[str]) -> tuple[list[str], list[str]]:
    """(palabras que no son opciones, valores de -C) desde la posición dada."""
    resto, carpetas, i = [], [], desde
    while i < len(ws):
        w = ws[i]
        if w.startswith("-") and not resto:
            if w in con_valor:
                if w == "-C" and i + 1 < len(ws):
                    carpetas.append(ws[i + 1])
                i += 2
            else:
                i += 1
            continue
        resto.append(w)
        i += 1
    return resto, carpetas


def limpiar(w: str) -> str:
    """La última parte no vacía después de $(, `, ( o {, sin lo que la cierra."""
    partes = [x for x in re.split(r"[(`{]", w) if x]
    return (partes[-1] if partes else w).lstrip(ADORNOS).rstrip(")`}") or w


def acciones(comando: str, prof: int = 0) -> list[dict]:
    """Cada commit, push o gh pr create/merge del comando, con sus carpetas -C y sus argumentos.

    Reconoce `git -c x=y commit`, `git.exe push`, `bash -c 'git push'` o
    `powershell -Command "git push"`. Cuenta el subcomando real (el primero que
    no es una opción): `git stash push` o `git log --grep push` no publican, y
    `--help` tampoco.
    """
    out = []
    cd = None  # un cd/Set-Location anterior en el mismo comando cambia el repositorio
    for tramo in tramos(sin_heredocs(comando or "")):
        # «x=$(git», «`git», «(git», «& git»: lo que va pegado delante no es parte del comando.
        ws = [limpiar(w) for w in palabras(tramo)]
        if ws and ws[0].lower() in CAMBIO_DE_CARPETA and len(ws) > 1:
            cd = str(Path(cd or ".") / ruta_windows(ws[1]))
            continue
        for i, w in enumerate(ws):
            n = Path(w.replace("\\", "/")).name.lower()
            if n in ("git", "git.exe"):
                resto, carpetas = sin_opciones(ws, i + 1, GIT_CON_VALOR)
                if resto and resto[0] in ("commit", "push") and not AYUDA & set(resto):
                    # Como git: cada -C se suma al anterior (y al cd previo).
                    carpeta = cd
                    for c in carpetas:
                        carpeta = str(Path(carpeta or ".") / ruta_windows(c))
                    out.append({"accion": resto[0], "carpetas": [carpeta] if carpeta else [], "args": resto[1:]})
                break  # el resto del tramo son argumentos de git (un mensaje de commit no es un comando)
            if n in ("gh", "gh.exe"):
                resto, _ = sin_opciones(ws, i + 1, GH_CON_VALOR)
                if len(resto) >= 2 and resto[0] == "pr" and resto[1] in GH_ACCIONES and not AYUDA & set(resto):
                    out.append({"accion": "merge" if resto[1] == "merge" else "gh", "carpetas": [cd] if cd else [],
                                "args": resto[2:]})
                break
            # Un comando entre comillas tras bash -c, powershell -Command o cmd /c.
            if prof < 4 and i > 0 and ws[i - 1].lower() in PALABRAS_DE_COMANDO and re.search(r"\s", w):
                out += acciones(w, prof + 1)
    return out


def publica(comando: str) -> tuple[bool, str | None]:
    """Compatibilidad: ¿publica? y la última carpeta -C."""
    a = acciones(comando)
    carpetas = [c for x in a for c in x["carpetas"]]
    return bool(a), (carpetas[-1] if carpetas else None)


def otras_ramas(raiz: Path, args: list[str]) -> list[str]:
    """Lo que un push enviaría además de la rama actual (otra rama, --all, --mirror, --tags)."""
    actual = git(raiz, "rev-parse", "--abbrev-ref", "HEAD").strip()
    otras = [a for a in args if a in ("--all", "--mirror", "--tags")]
    posicionales, i = [], 0
    while i < len(args):
        if args[i] in PUSH_CON_VALOR:
            i += 2
            continue
        if not args[i].startswith("-"):
            posicionales.append(args[i])
        i += 1
    for ref in posicionales[1:]:  # el primero es el remoto
        origen = ref.lstrip("+").split(":", 1)[0]
        if origen not in ("", "HEAD", "@", actual, f"refs/heads/{actual}"):
            otras.append(ref)
    return otras


# ------------------------------------------------------------------ informe

def informe_de(entrada: dict, raiz: Path) -> str:
    """El informe final: lo que entregó con SubagentHandback, o su último mensaje.

    Nunca cualquier texto de la transcripción: un resultado de herramienta (por
    ejemplo, leer test_probador.py) puede traer una línea RESULTADO que no es suya.
    """
    guardado = carpeta(raiz) / f"entrega-{entrada.get('agent_id', 'x')}.txt"
    if guardado.exists():
        return guardado.read_text(encoding="utf-8")
    t = Path(entrada.get("agent_transcript_path") or "").expanduser()
    if entrada.get("agent_transcript_path") and t.is_file():
        ultimo = ""
        for linea in t.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                o = json.loads(linea)
            except ValueError:
                continue
            m = o.get("message") if isinstance(o, dict) else None
            if not isinstance(m, dict) or m.get("role") != "assistant" or not isinstance(m.get("content"), list):
                continue
            for c in m["content"]:
                if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "SubagentHandback":
                    ultimo = (c.get("input") or {}).get("message", "") or ultimo
        if ultimo:
            return ultimo
    return entrada.get("last_assistant_message") or ""


def leer_resultado(informe: str) -> tuple[int, int, int] | None:
    """La última línea con texto (sin cercas de código) tiene que ser RESULTADO, con cuentas posibles."""
    lineas = [x.strip().strip("`").strip() for x in informe.strip().splitlines()]
    lineas = [x for x in lineas if x]
    m = RESULTADO.fullmatch(lineas[-1]) if lineas else None
    if not m:
        return None
    det, tot, fal = (int(x) for x in m.groups())
    return (det, tot, fal) if det <= tot else None


# ------------------------------------------------------------------ hooks

def entrega(entrada: dict) -> None:
    if entrada.get("agent_type") != "probador":
        return None
    raiz = raiz_de(entrada)
    mensaje = (entrada.get("tool_input") or {}).get("message", "")
    (carpeta(raiz) / f"entrega-{entrada.get('agent_id', 'x')}.txt").write_text(mensaje, encoding="utf-8")
    return None


def inicio(entrada: dict) -> dict:
    raiz = raiz_de(entrada)
    f = foto(raiz, solo_codigo=False)
    datos = {"foto": f, "huella": huella(raiz)}
    (carpeta(raiz) / f"inicio-{entrada.get('agent_id', 'x')}.json").write_text(json.dumps(datos), encoding="utf-8")
    lista = "\n".join(f"- {p}" for p in f) or "- (ninguno)"
    return {"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": (
        f"El hook guardó la foto inicial del árbol ({len(f)} archivos distintos de origin/main). "
        f"Al terminar, el árbol tiene que quedar igual a ella o el veredicto no vale.\n"
        f"Archivos del cambio:\n{lista}")}}


def fin(entrada: dict) -> dict | None:
    raiz = raiz_de(entrada)
    reintento = entrada.get("stop_hook_active", False)
    agente = entrada.get("agent_id", "x")
    ini_ruta = carpeta(raiz) / f"inicio-{agente}.json"
    ini = json.loads(ini_ruta.read_text(encoding="utf-8")) if ini_ruta.exists() else None
    ahora = foto(raiz, solo_codigo=False)
    antes = ini["foto"] if ini else {}
    distintos = sorted(p for p in set(ahora) | set(antes) if ini and ahora.get(p) != antes.get(p))
    if distintos and not reintento:
        return {"decision": "block", "reason": (
            "El árbol no quedó como al empezar; difieren: " + ", ".join(distintos)
            + ". Restáuralos desde tus copias (sin git restore ni checkout) y vuelve a terminar.")}
    informe = informe_de(entrada, raiz)
    r = leer_resultado(informe)
    if r is None and not reintento:
        return {"decision": "block", "reason": (
            "La última línea del informe tiene que ser exactamente "
            "«RESULTADO: detectadas=<n> total=<n> fallos=<n>», con detectadas ≤ total. Entrega de nuevo el "
            "informe completo terminado en esa línea.")}
    det, tot, fal = r if r else (0, 0, -1)
    h = huella(raiz)
    if h:
        veredicto = {"huella": h, "fecha": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                     "agente": agente, "detectadas": det, "total": tot, "fallos": fal,
                     "critico": es_critico(foto(raiz, solo_codigo=True)),
                     "arbol_igual": ini is not None and not distintos, "informe": informe[-6000:]}
        (carpeta(raiz) / f"{h}.json").write_text(json.dumps(veredicto, ensure_ascii=False, indent=1),
                                                 encoding="utf-8")
    ini_ruta.unlink(missing_ok=True)
    (carpeta(raiz) / f"entrega-{agente}.txt").unlink(missing_ok=True)
    return None


def problemas(v: dict) -> list[str]:
    out = []
    if not v["arbol_igual"]:
        out.append("el probador no dejó el árbol como lo encontró (o no hubo foto de inicio)")
    if v["fallos"] < 0:
        out.append("el informe no terminó con una línea RESULTADO válida")
    if v["fallos"] > 0:
        out.append(f"encontró {v['fallos']} fallo(s)")
    # Un veredicto viejo, sin el campo, se trata como crítico.
    if v.get("critico", True) and v["total"] and v["detectadas"] < MIN_DETECCION * v["total"]:
        out.append(f"el cambio toca rutas críticas y las pruebas detectan {v['detectadas']} de {v['total']} "
                   f"mutaciones, menos del {MIN_DETECCION:.0%} que se exige ahí")
    if v["total"] == 0 and v["fallos"] == 0:
        out.append("no probó ninguna mutación")
    return out


def preguntar(motivo: str) -> dict:
    """Permiso «ask»: Claude Code le muestra el motivo a la persona y ella decide; el clasificador no."""
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                   "permissionDecisionReason": "Control del probador: " + motivo
                                   + " Apruébalo solo si tú le pediste a Claude este commit o push."}}


def revisar(entrada: dict, a: dict) -> str | None:
    """El motivo para preguntar por una acción, o None si puede pasar."""
    if a["accion"] == "merge":
        # gh fusiona lo que está en GitHub, no lo de esta carpeta: el hook no puede saber si es lo probado.
        return "gh pr merge fusiona el PR que está en GitHub, y el hook no puede comprobar que sea lo probado."
    for extra in a["carpetas"] or [None]:
        raiz = raiz_de(entrada, extra)
        h = huella(raiz)
        if a["accion"] == "commit" and (p := preparado_distinto(raiz)):
            return (f"lo preparado con git add en {', '.join(p)} no es lo que hay en el árbol, así que el commit "
                    "llevaría código que el probador no vio.")
        if a["accion"] == "push":
            if p := sin_commitear(raiz):
                return (f"hay código sin commitear ({', '.join(p[:5])}): lo que se envía no es lo que se probó.")
            if o := otras_ramas(raiz, a["args"]):
                return f"el push envía además {', '.join(o)}, y el veredicto cubre solo la rama actual."
        if h is None:
            continue  # solo documentación
        ruta = carpeta(raiz) / f"{h}.json"
        if not ruta.exists():
            return (f"este cambio de código (huella {h}) no pasó por el probador. Para no preguntar, lanzar el Agent "
                    "tool con subagent_type «probador», pasándole solo el alcance, y esperar su informe.")
        v = json.loads(ruta.read_text(encoding="utf-8"))
        if p := problemas(v):
            return (f"el probador revisó este cambio (huella {h}, {v['fecha']}) y no está limpio: " + "; ".join(p)
                    + ".")
    return None


def exigir(entrada: dict) -> dict | None:
    try:
        comando = (entrada.get("tool_input") or {}).get("command") or ""
        for a in acciones(str(comando)):
            if motivo := revisar(entrada, a):
                return preguntar(motivo)
    except Exception as e:  # noqa: BLE001 — ante cualquier error, pregunta
        return preguntar(f"el hook no pudo comprobar el cambio ({type(e).__name__}: {e}).")
    return None


def main() -> None:
    accion = sys.argv[1]
    # Bytes en UTF-8 de ida y vuelta: en Windows, sys.stdin/stdout usan cp1252 y
    # las tildes del motivo llegarían rotas a Claude Code.
    try:
        entrada = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        entrada = {}
    if not isinstance(entrada, dict):
        entrada = {}
    acciones_hook = {"inicio": inicio, "entrega": entrega, "fin": fin, "exigir": exigir}
    salida = acciones_hook[accion](entrada)
    if salida:
        sys.stdout.buffer.write(json.dumps(salida, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
