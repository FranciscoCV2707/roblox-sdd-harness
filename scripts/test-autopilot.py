"""Integración manual sin cuentas. Desde la raíz del harness usa python3 scripts/test-autopilot.py."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
source = Path.cwd().resolve()
sys.path.insert(0, str(source))
from tools.rbx import gameplan, quality, release, scaffold

SLUG = "sumar-bono"
TARGET = "src/shared/Bonus.luau"
CASE = "RBX-001-R1"
CODE = """--!strict
local Bonus = {}

function Bonus.add(a: number, b: number): number
	return a + b
end

return Bonus
"""
DRIVER = r'''
import json, runpy, sys
from unittest.mock import patch
from tools.rbx import native_client
responses = json.load(sys.stdin)
calls = []

def send(agent, prompt):
    assert prompt and "RBX-001" in prompt, (agent, prompt[:180])
    assert agent == ["codex", "claude"][len(calls)], (calls, agent)
    calls.append(agent)
    return dict(text=json.dumps(responses[agent]), model="fake", input_tokens=100,
                output_tokens=40, cached_tokens=0)

sys.argv = ["harness.py", "autopilot", "--execute", "--limit", "1"]
with patch.object(native_client, "check", return_value=None), patch.object(native_client, "send", send):
    try:
        runpy.run_path("harness.py", run_name="__main__")
    except SystemExit as exc:
        if exc.code not in (0, None):
            raise
assert calls == ["codex", "claude"], calls
'''


def use_installed_rust(env):
    """Resolver el compilador antes de cambiar HOME sin heredar perfiles ni descargar herramientas."""
    rustup, compiler = shutil.which("rustup"), shutil.which("rustc")
    if not rustup or not compiler or Path(rustup).parent != Path(compiler).parent:
        return
    probe = subprocess.run([rustup, "which", "rustc"], stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, encoding="utf-8", timeout=15, env=dict(os.environ, RUSTUP_AUTO_INSTALL="0"))
    binary = Path(probe.stdout.strip())
    if (probe.returncode or not binary.is_absolute() or not binary.is_file()
            or binary.name.lower() != Path(compiler).name.lower()):
        return
    path_key = next((k for k in env if k.upper() == "PATH"), "PATH")
    env[path_key] = str(binary.parent) + os.pathsep + env.get(path_key, "")


def smoke(base, prepare_only):
    plan = gameplan.read(source / "examples/plans/obby.json")
    plan["features"] = [dict(slug=SLUG, goal="Sumar en Luau los dos bonos obtenidos por el corredor.",
                             files=[TARGET], depends_on=[], criteria=[dict(
                                 accept="La función Bonus.add devuelve 3 al sumar los bonos 1 y 2.",
                                 test="Invocar Bonus.add(1, 2) y exigir que el resultado sea 3.",
                                 mode="luau")])]
    path = base / "plan.json"
    path.write_bytes(gameplan.encode(plan).encode())
    root = scaffold.create(base / "Prueba temporal ágil", plan=path)
    assert root.parent == base and not (root / ".git").exists()
    release.reuse_tools(root)
    env = {k: v for k, v in os.environ.items() if k.upper() in
           {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "LANG", "LC_ALL",
            "TMP", "TEMP", "TMPDIR", "LD_LIBRARY_PATH"}}
    use_installed_rust(env)
    env.update(HOME=str(base), USERPROFILE=str(base), PYTHONUTF8="1", RBX_SKILLS_OFFLINE="1",
               RBX_ASSET_LIBRARY=str(base / "library"), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")

    def run(*args, payload=None, timeout=90):
        proc = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", input=payload, timeout=timeout)
        if proc.returncode:
            print(proc.stdout, proc.stderr, file=sys.stderr)
            record = root / ".agent-team/native" / (SLUG + ".json")
            if record.is_file():
                print(record.read_text(encoding="utf-8"), file=sys.stderr)
            raise RuntimeError(f"{args[0]} terminó con código {proc.returncode}")
        return proc.stdout

    def git(*args):
        return run("git", *args).strip()

    def cli(*args):
        return run(sys.executable, "-X", "utf8", "harness.py", *args)

    state = json.loads(cli("plan", "check", "--json"))
    assert state["applied"] and state["percent"] == 100 and not state["approved"], state
    # Estas aprobaciones de prueba solo existen dentro de TemporaryDirectory.
    cli("plan", "approve", "--digest", state["digest"])
    req = root / "specs" / SLUG / "requirements.md"
    text = req.read_text(encoding="utf-8").replace("status: draft", "status: approved")
    req.write_bytes(text.replace("[ ] Aprobado", "[x] Aprobado").replace("____-__-__", "2026-01-01").encode())
    board = root / "feature_list.json"
    rows = gameplan.read(board)
    assert len(rows) == 1 and rows[0]["status"] == "pending"
    rows[0]["status"] = "spec_ready"
    board.write_bytes(gameplan.encode(rows).encode())
    git("init", "-b", "main")
    git("config", "--local", "user.name", "Prueba temporal")
    git("config", "--local", "user.email", "smoke@example.invalid")
    git("config", "--local", "core.autocrlf", "false")
    git("add", "--all")
    git("commit", "-m", "Plan de prueba local de un solo criterio Luau")
    before = git("rev-parse", "HEAD")
    assert not git("remote") and not git("status", "--porcelain")
    queue = json.loads(cli("queue", "show"))
    assert queue["next"] == SLUG, queue
    if prepare_only:
        prepared = json.loads(cli("queue", "prepare", "--agent", "codex"))
        assert prepared["ok"], prepared
        print("OK · plan, autorización temporal, Git, cola y control previo verificados")
        return
    payload = {"codex": {"files": {TARGET: CODE},
                         "tests": {CASE: {"module": TARGET, "fn": "add", "args": [1, 2], "expected": 3}}},
               "claude": {"approved": True, "reason": "OK"}}
    result = run(sys.executable, "-X", "utf8", "-c", DRIVER, payload=json.dumps(payload), timeout=600)
    print(result, flush=True)
    rows = json.loads(cli("status", "--json"))
    assert len(rows) == 1 and rows[0]["external_id"] == "RBX-001" and rows[0]["status"] == "done", rows
    assert git("branch", "--show-current") == "main" and not git("remote")
    after = git("rev-parse", "HEAD")
    assert after != before
    git("merge-base", "--is-ancestor", before, after)
    assert json.loads(git("show", "HEAD:feature_list.json")) == rows
    assert git("show", "HEAD:" + TARGET) == CODE.strip()
    assert CASE in json.loads(git("show", "HEAD:rbx.json"))["tests"]
    assert not git("status", "--porcelain"), git("status", "--porcelain")
    # Ejecuta Lune de nuevo en la rama integrada sin lanzar otra suite de Python.
    from tools.rbx import toolchain as tc
    lune = root / ".rbx" / tc.host_key() / "bin" / tc.executable("lune")
    tap = run(str(lune), "run", "tests/luau/run.luau")
    assert CASE in quality.parse_tap(tap, gameplan.read(root / "rbx.json")["tests"]), tap
    print(tap.rstrip())
    print(f"OK · RBX-001 done · main {before[:8]} -> {after[:8]} · codex y claude simulados · sin remotos")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--prepare-only"]):
        sys.exit("Uso: python3 scripts/test-autopilot.py [--prepare-only]")
    with tempfile.TemporaryDirectory(prefix="rbx-smoke-") as tmp:
        smoke(Path(tmp).resolve(), "--prepare-only" in sys.argv)
