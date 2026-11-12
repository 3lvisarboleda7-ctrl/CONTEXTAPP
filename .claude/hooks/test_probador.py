"""Pruebas de los hooks del probador, sobre un repositorio git temporal.

    uv run --no-project --with pytest pytest -q .claude/hooks
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
HOOK = AQUI / "probador.py"
BIEN = "| 1 | a.py:1 | ... | ... | DETECTADA | test_x |\nRESULTADO: detectadas=3 total=3 fallos=0"


def correr(repo: Path, accion: str, **entrada) -> dict | None:
    """Ejecuta el hook como Claude Code; check=True: una salida distinta de 0 es un fallo."""
    entrada.setdefault("cwd", str(repo))
    r = subprocess.run([sys.executable, str(HOOK), accion], input=json.dumps(entrada), capture_output=True,
                       text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


def pregunta(salida: dict | None) -> bool:
    """El hook no niega: le pide a la persona que apruebe (permiso «ask»)."""
    return bool(salida) and salida["hookSpecificOutput"]["permissionDecision"] == "ask"


def motivo(salida: dict) -> str:
    return salida["hookSpecificOutput"]["permissionDecisionReason"]


def exigir(repo: Path, comando: str = "git push -u origin rama", **extra) -> dict | None:
    return correr(repo, "exigir", tool_input={"command": comando}, **extra)


def probar(repo: Path, informe: str = BIEN, agente: str = "a1", **extra) -> dict | None:
    correr(repo, "inicio", agent_id=agente)
    return correr(repo, "fin", agent_id=agente, last_assistant_message=informe, **extra)


def git(repo: Path, *a: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True,
                   capture_output=True)


def escribir(ruta: Path, texto: str) -> None:
    ruta.write_text(texto + "\n", encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    escribir(r / "a.py", "x = 1")
    escribir(r / "LEEME.md", "hola")
    git(r, "add", ".")
    git(r, "commit", "-q", "-m", "inicio")
    git(r, "switch", "-q", "-c", "rama")
    return r


# ---------------------------------------------------------------- qué es publicar

def test_ignora_lo_que_no_publica(repo):
    escribir(repo / "a.py", "x = 2")
    for c in ("git status", "git log --oneline", "git diff", "ls", "git fetch", "gh pr view 3", "echo hola",
              "gh pr checks 140", "git commit-graph write", "git stash push -u -m x", "git log --grep push",
              "git -c core.pager=less log", "git -C d status", "gh -R o/r pr view 3", "git commit --help",
              "gh pr create --help"):
        assert exigir(repo, c) is None, c


@pytest.mark.parametrize("comando", [
    "git commit -m x", "cd d && git push", "git -C . commit -q -F -", "gh pr create --base main",
    "git add . ; git commit -m 'a'", "true&&git push", "git -c user.name=x commit -m y", "git --no-pager push",
    "git -P commit -m x", "git --git-dir=.git commit -m x", "git.exe commit -m x", "& git.exe push",
    "bash -c 'git push'", 'powershell -Command "git push"', "C:\\Program Files\\Git\\cmd\\git.exe push",
    "/usr/bin/git commit -am x", "gh pr merge 141 --squash", "git add x\ngit commit -m y",
    "gh -R o/r pr create -t x", "git -C . -c a=b push", "gh pr new -t x", "git -c a=b -C . push",
    r'& "C:\Program Files\Git\cmd\git.exe" push', r'"C:\Program Files\Git\cmd\git.exe" commit -m x',
    "x=$(git push)", "echo `git push`", "(git push)", """powershell -Command "bash -c 'git push'" """,
])
def test_detecta_las_formas_de_publicar(repo, comando):
    escribir(repo / "a.py", "x = 2")
    assert pregunta(exigir(repo, comando)), comando


# ---------------------------------------------------------------- qué es código

def test_solo_documentacion_no_pide_probador(repo):
    escribir(repo / "NOTAS.MD", "en mayúsculas")
    escribir(repo / "LEEME.md", "cambio")
    escribir(repo / "nuevo.md", "otro")
    escribir(repo / "Guía.md", "con tilde")
    assert exigir(repo) is None


def test_codigo_sin_probador_pregunta(repo):
    escribir(repo / "a.py", "x = 2")
    s = exigir(repo)
    assert pregunta(s) and "probador" in motivo(s) and "Apruébalo solo si" in motivo(s)


def test_archivo_nuevo_sin_seguimiento_cuenta(repo):
    escribir(repo / "b.py", "y = 1")
    assert pregunta(exigir(repo))


def test_archivo_borrado_cuenta(repo):
    (repo / "a.py").unlink()
    assert pregunta(exigir(repo))


def test_lo_commiteado_en_la_rama_cuenta(repo):
    escribir(repo / "a.py", "x = 2")
    git(repo, "commit", "-qam", "sin probador")
    assert pregunta(exigir(repo))


def test_nombre_con_tilde_entra_a_la_huella(repo):
    escribir(repo / "señal.py", "s = 1")
    probar(repo)
    assert exigir(repo, "git add . && git commit -m x") is None
    escribir(repo / "señal.py", "s = 2")
    assert pregunta(exigir(repo, "git add . && git commit -m x"))


def test_lo_ignorado_no_entra_a_la_huella(repo):
    escribir(repo / ".gitignore", "datos/")
    (repo / "datos").mkdir()
    escribir(repo / "datos" / "x.parquet", "1")
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    escribir(repo / "datos" / "x.parquet", "2")
    assert exigir(repo, "git commit -am x") is None


def test_renombrar_codigo_a_md_cuenta(repo):
    git(repo, "mv", "a.py", "a.md")
    git(repo, "commit", "-qm", "renombrar")
    assert pregunta(exigir(repo))


# ---------------------------------------------------------------- veredictos

def test_veredicto_limpio_permite(repo):
    escribir(repo / "a.py", "x = 2")
    assert probar(repo) is None
    assert exigir(repo, "git commit -am x") is None
    assert exigir(repo, "gh pr create --title t") is None


def test_cambiar_codigo_despues_invalida_el_veredicto(repo):
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    escribir(repo / "a.py", "x = 3")
    assert pregunta(exigir(repo, "git commit -am x"))
    escribir(repo / "LEEME.md", "solo docs")
    escribir(repo / "a.py", "x = 2")
    assert exigir(repo, "git commit -am x") is None  # vuelve al código probado; los .md no cuentan


def test_el_veredicto_sobrevive_al_commit(repo):
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    git(repo, "commit", "-qam", "c")
    assert exigir(repo) is None


@pytest.mark.parametrize("informe, texto", [
    ("RESULTADO: detectadas=3 total=3 fallos=1", "fallo"),
    ("RESULTADO: detectadas=2 total=3 fallos=0", "no las detecta"),
    ("RESULTADO: detectadas=0 total=0 fallos=0", "ninguna mutación"),
])
def test_veredicto_sucio_pregunta(repo, informe, texto):
    escribir(repo / "a.py", "x = 2")
    probar(repo, informe)
    s = exigir(repo, "git commit -am x")
    assert pregunta(s) and texto in motivo(s)


def test_vale_la_ultima_linea(repo):
    escribir(repo / "a.py", "x = 2")
    assert probar(repo, "RESULTADO: detectadas=1 total=3 fallos=2\n...\n" + BIEN) is None
    assert exigir(repo, "git commit -am x") is None


def test_resultado_entre_comillas_invertidas_o_cerca(repo):
    escribir(repo / "a.py", "x = 2")
    assert probar(repo, "tabla\n`RESULTADO: detectadas=3 total=3 fallos=0`") is None
    assert probar(repo, "tabla\n```\nRESULTADO: detectadas=3 total=3 fallos=0\n```", agente="a9") is None
    assert exigir(repo, "git commit -am x") is None


@pytest.mark.parametrize("informe", [
    "todo bien, confía",
    BIEN + "\nP.D.: en realidad hay fallos",
    "RESULTADO: detectadas=9 total=3 fallos=0",
    "RESULTADO: detectadas=3 total=3 fallos=0 (más o menos)",
])
def test_informe_invalido_hace_seguir_al_probador(repo, informe):
    escribir(repo / "a.py", "x = 2")
    s = probar(repo, informe)
    assert s["decision"] == "block" and "RESULTADO" in s["reason"]
    # Si insiste, el veredicto queda inválido.
    correr(repo, "fin", agent_id="a1", last_assistant_message=informe, stop_hook_active=True)
    s = exigir(repo, "git commit -am x")
    assert pregunta(s) and "RESULTADO válida" in motivo(s)


def test_fin_sin_foto_de_inicio_no_vale(repo):
    escribir(repo / "a.py", "x = 2")
    correr(repo, "fin", agent_id="sin_inicio", last_assistant_message=BIEN)
    s = exigir(repo, "git commit -am x")
    assert pregunta(s) and "árbol" in motivo(s)


# ---------------------------------------------------------------- de dónde sale el informe

def transcripcion(ruta: Path, *mensajes: dict) -> Path:
    ruta.write_text("\n".join(json.dumps(m) for m in mensajes) + "\n", encoding="utf-8")
    return ruta


def test_informe_desde_la_entrega_en_la_transcripcion(repo, tmp_path):
    escribir(repo / "a.py", "x = 2")
    t = transcripcion(tmp_path / "t.jsonl", {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "name": "SubagentHandback", "input": {"message": BIEN}}]}})
    assert probar(repo, "", agent_transcript_path=str(t)) is None
    assert exigir(repo, "git commit -am x") is None


def test_no_toma_resultado_de_un_resultado_de_herramienta(repo, tmp_path):
    escribir(repo / "a.py", "x = 2")
    t = transcripcion(tmp_path / "t.jsonl", {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "content": BIEN}]}})
    assert probar(repo, "terminé", agent_transcript_path=str(t))["decision"] == "block"


def test_solo_vale_la_entrega_de_subagenthandback(repo, tmp_path):
    escribir(repo / "a.py", "x = 2")
    t = transcripcion(tmp_path / "t.jsonl", {"type": "assistant", "message": {"role": "assistant", "content": [
        "texto suelto", {"type": "tool_use", "name": "Write", "input": {"message": BIEN}}]}})
    assert probar(repo, "listo", agent_transcript_path=str(t))["decision"] == "block"


def test_entrega_guardada_por_el_hook(repo):
    escribir(repo / "a.py", "x = 2")
    correr(repo, "inicio", agent_id="a5")
    correr(repo, "entrega", agent_id="a5", agent_type="probador", tool_input={"message": BIEN})
    assert correr(repo, "fin", agent_id="a5", last_assistant_message="listo") is None
    assert exigir(repo, "git commit -am x") is None


def test_entrega_de_otro_agente_no_cuenta(repo):
    escribir(repo / "a.py", "x = 2")
    correr(repo, "inicio", agent_id="a6")
    correr(repo, "entrega", agent_id="a6", agent_type="general-purpose", tool_input={"message": BIEN})
    assert correr(repo, "fin", agent_id="a6", last_assistant_message="listo")["decision"] == "block"


# ---------------------------------------------------------------- árbol

def test_arbol_sin_restaurar_hace_seguir_al_probador(repo):
    escribir(repo / "a.py", "x = 2")
    correr(repo, "inicio", agent_id="a3")
    escribir(repo / "a.py", "x = 2  # mutación olvidada")
    s = correr(repo, "fin", agent_id="a3", last_assistant_message=BIEN)
    assert s["decision"] == "block" and "a.py" in s["reason"]
    correr(repo, "fin", agent_id="a3", last_assistant_message=BIEN, stop_hook_active=True)
    assert pregunta(exigir(repo, "git commit -am x"))


def test_archivo_nuevo_borrado_por_el_probador(repo):
    escribir(repo / "b.py", "y = 1")
    correr(repo, "inicio", agent_id="a7")
    (repo / "b.py").unlink()
    s = correr(repo, "fin", agent_id="a7", last_assistant_message=BIEN)
    assert s["decision"] == "block" and "b.py" in s["reason"]


def test_inicio_le_dice_que_cambio(repo):
    escribir(repo / "a.py", "x = 2")
    s = correr(repo, "inicio", agent_id="a4")
    assert "a.py" in s["hookSpecificOutput"]["additionalContext"]


# ---------------------------------------------------------------- lo publicado es lo probado

def test_commit_de_lo_preparado_distinto_del_arbol(repo):
    escribir(repo / "a.py", "x = 999  # nunca probado")
    git(repo, "add", "a.py")
    escribir(repo / "a.py", "x = 2")
    probar(repo)  # el probador vio x = 2
    s = exigir(repo, "git commit -m y")
    assert pregunta(s) and "git add" in motivo(s)


def test_commit_normal_despues_de_probar(repo):
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    assert exigir(repo, "git add . && git commit -m y") is None
    git(repo, "add", "a.py")
    assert exigir(repo, "git commit -m y") is None  # lo preparado es lo del árbol


def test_push_con_codigo_sin_commitear(repo):
    escribir(repo / "a.py", "x = 999")
    git(repo, "commit", "-qam", "sin probar")
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    s = exigir(repo, "git push")
    assert pregunta(s) and "sin commitear" in motivo(s)


@pytest.mark.parametrize("comando", ["git push origin otra", "git push --all", "git push origin otra:main",
                                     "git push --mirror", "git push --tags"])
def test_push_de_otra_rama(repo, comando):
    git(repo, "branch", "otra")
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    git(repo, "commit", "-qam", "probado")
    assert exigir(repo, "git push origin rama") is None
    assert exigir(repo, "git push -u origin HEAD") is None
    for misma in ("git push origin +rama", "git push origin refs/heads/rama", "git push origin @",
                  "git push -o ci.skip origin rama"):
        assert exigir(repo, misma) is None, misma
    assert pregunta(exigir(repo, comando)), comando


# ---------------------------------------------------------------- si algo falla, pregunta

def test_git_C_mira_el_repositorio_indicado(repo, tmp_path):
    escribir(repo / "a.py", "x = 2")
    limpio = tmp_path / "limpio"
    limpio.mkdir()
    git(limpio, "init", "-q", "-b", "main")
    escribir(limpio / "z.py", "z = 1")
    git(limpio, "add", ".")
    git(limpio, "commit", "-q", "-m", "z")
    assert exigir(limpio, "git push", cwd=str(limpio)) is None
    for c in (f'git -C "{repo}" commit -am x', f'git -c a=b -C "{repo}" push',
              f'git -C "{repo}" commit -m x && git -C "{limpio}" push'):
        assert pregunta(exigir(limpio, c, cwd=str(limpio))), c


def test_error_del_hook_pregunta_con_salida_0(tmp_path, monkeypatch):
    fuera = tmp_path / "fuera"
    fuera.mkdir()
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    s = correr(fuera, "exigir", tool_input={"command": "git commit -m x"}, cwd=str(fuera))
    assert pregunta(s) and "no pudo comprobar" in motivo(s)


def test_veredicto_ilegible_pregunta(repo):
    escribir(repo / "a.py", "x = 2")
    probar(repo)
    for v in (repo / ".git" / "probador").glob("*.json"):
        v.write_text("{roto", encoding="utf-8")
    s = exigir(repo, "git commit -am x")
    assert pregunta(s) and "no pudo comprobar" in motivo(s)


def test_sin_rama_base_pregunta(tmp_path):
    r = tmp_path / "m"
    r.mkdir()
    git(r, "init", "-q", "-b", "master")
    escribir(r / "a.py", "x = 1")
    git(r, "add", ".")
    git(r, "commit", "-q", "-m", "c")
    assert pregunta(exigir(r, "git push"))


@pytest.mark.parametrize("entrada", [{"tool_input": {"command": None}}, {"tool_input": None}, {}])
def test_entradas_raras_no_rompen(repo, entrada):
    assert correr(repo, "exigir", **entrada) is None


def test_entrada_utf8_cruda_con_tildes(tmp_path):
    r = tmp_path / "ñandú"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    escribir(r / "a.py", "x = 1")
    git(r, "add", ".")
    git(r, "commit", "-q", "-m", "c")
    escribir(r / "a.py", "x = 2")
    datos = json.dumps({"cwd": str(r), "tool_input": {"command": "git commit -m 'versión'"}}, ensure_ascii=False)
    out = subprocess.run([sys.executable, str(HOOK), "exigir"], input=datos.encode("utf-8"), capture_output=True,
                         check=True).stdout.decode("utf-8")
    s = json.loads(out)
    assert pregunta(s) and "no pasó por el probador" in motivo(s)


# ---------------------------------------------------------------- settings.json

def test_settings_conecta_cada_hook():
    cfg = json.loads((AQUI.parent / "settings.json").read_text(encoding="utf-8"))["hooks"]

    def accion(grupo):
        (h,) = grupo["hooks"]
        assert h["type"] == "command" and h["command"] == "uv" and h["timeout"] >= 30
        assert h["args"][:4] == ["run", "--no-project", "-q", "python"]
        assert h["args"][-2] == "${CLAUDE_PROJECT_DIR}/.claude/hooks/probador.py"  # sirve tras un cd
        return h["args"][-1]

    assert [(g["matcher"], accion(g)) for g in cfg["SubagentStart"]] == [("^probador$", "inicio")]
    assert [(g["matcher"], accion(g)) for g in cfg["SubagentStop"]] == [("^probador$", "fin")]
    pre = {g["matcher"]: (accion(g), g["hooks"][0].get("if")) for g in cfg["PreToolUse"]}
    assert pre == {"^(Bash|PowerShell)$": ("exigir", None), "^SubagentHandback$": ("entrega", None)}


# ---------------------------------------------------------------- tercera pasada del probador (12/11)

def test_vale_la_ultima_entrega(repo, tmp_path):
    escribir(repo / "a.py", "x = 2")
    entrega = lambda m: {"type": "assistant", "message": {"role": "assistant", "content": [  # noqa: E731
        {"type": "tool_use", "name": "SubagentHandback", "input": {"message": m}}]}}
    t = transcripcion(tmp_path / "t.jsonl", entrega(BIEN), entrega("RESULTADO: detectadas=1 total=3 fallos=2"))
    probar(repo, "", agent_transcript_path=str(t))
    assert pregunta(exigir(repo, "git commit -am x"))


def test_push_con_archivo_nuevo_sin_commitear(repo):
    escribir(repo / "a.py", "x = 2")
    escribir(repo / "b.py", "y = 1")
    probar(repo)
    git(repo, "commit", "-qm", "c", "a.py")
    s = exigir(repo, "git push origin rama")
    assert pregunta(s) and "sin commitear" in motivo(s) and "b.py" in motivo(s)


def test_la_foto_de_inicio_se_usa_una_sola_vez(repo):
    escribir(repo / "a.py", "x = 2")
    probar(repo, agente="a1")
    assert not (repo / ".git" / "probador" / "inicio-a1.json").exists()
    correr(repo, "fin", agent_id="a1", last_assistant_message=BIEN, stop_hook_active=True)
    s = exigir(repo, "git commit -am x")
    assert pregunta(s) and "árbol" in motivo(s)


def test_merge_siempre_pregunta(repo):
    git(repo, "switch", "-q", "main")
    s = exigir(repo, "gh pr merge 141 --squash")
    assert pregunta(s) and "GitHub" in motivo(s)


def test_cd_antes_de_publicar(repo, tmp_path):
    escribir(repo / "a.py", "x = 2")
    limpio = tmp_path / "limpio2"
    limpio.mkdir()
    git(limpio, "init", "-q", "-b", "main")
    escribir(limpio / "z.py", "z = 1")
    git(limpio, "add", ".")
    git(limpio, "commit", "-q", "-m", "z")
    for c in (f'cd "{repo}" && git commit -am x', f'Set-Location "{repo}"; git commit -am x',
              f'pushd "{repo}" && git push'):
        assert pregunta(exigir(limpio, c, cwd=str(limpio))), c
