"""Verificación de distribución sin cuentas externas o publicación."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import quality, scaffold, skill_state, toolchain as tc


def invoke(root, *parts):
    process = subprocess.run([sys.executable, "-E", "-s", "-X", "utf8", "harness.py", *parts],
                             cwd=root, capture_output=True, text=True, encoding="utf-8",
                             env={**os.environ, "RBX_SKILLS_OFFLINE": "1",
                                  "RBX_ASSET_LIBRARY": str(root.parent / ".release-library")}, timeout=240)
    if process.returncode:
        message = (process.stderr or process.stdout)[-1800:]
        raise ValueError(f"Falló {' '.join(parts)} en {root.name}\n{message}")
    return process.stdout


def reuse_tools(root):
    """Solo tras verify. El juego temporal vuelve a verificar los binarios y definiciones."""
    paths = [Path(tc.TYPES)]
    for name in tc.BINARIES:
        if (tc.CACHE / "bin" / tc.executable(name)).is_file():
            paths.extend((Path("bin", tc.executable(name)), Path("downloads", name + ".zip")))
    for path in paths:
        dest = root / ".rbx" / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tc.CACHE / path, dest)


def validate_game(root):
    for step in (("verify",), ("reference",), ("reference", "--check"), ("assets", "audit"),
                 ("studio-test", "prepare"), ("panel", "--json"), ("economy", "--compare")):
        invoke(root, *step)
    report = quality.read(root / "build/verification.json")
    return {"case_ids": report["lune"], "place_sha256": report["place"], "studio": report["studio"],
            "qa_copy": True, "docs_current": True, "assets_checked": True}


def creative_smoke(root):
    path = "build/sala-qa"
    invoke(root, "scene", "create", "Ciber QA", "--palette", "eclipse", "--out", path)
    audit = json.loads(invoke(root, "scene", "audit", path, "--palette", "eclipse"))
    sim = json.loads(invoke(root, "bots", "--players", "8", "--rounds", "2"))
    perf = json.loads(invoke(root, "performance", path + "/scene.json", "--strict"))
    if not audit["passed"] or not perf["passed"] or sim["completed"] != 16:
        raise ValueError("Fallaron las pruebas de distribución del escenario.")
    for cmd in (("assets", "resolve", "server rack"), ("media", "search", "teclado", "--kind", "sound")):
        data = json.loads(invoke(root, *cmd))
        if not (data.get("options") or data.get("matches")):
            raise ValueError("Catálogo sin resultados en la plantilla.")
    invoke(root, "panel", "--html", "--scene", path)
    panel = (root / "build/panel.html").read_text(encoding="utf-8")
    if "Escena verificada" not in panel or "16 recorridos" not in panel or "@@" in panel:
        raise ValueError("El panel no reflejó las pruebas del proyecto nuevo.")
    return dict(scene_parts=audit["parts"], bot_rounds=sim["completed"], performance=perf["passed"], panel=True)


def smoke(root):
    if json.loads(invoke(root, "status", "--json")) != []:
        raise ValueError("El juego recién creado debe tener el tablero vacío.")
    invoke(root, "task", "modelo-rack", "--goal", "Crear un rack en Blender",
           "--accept", "Se comprueba el pivote del modelo.")
    for client in skill_state.AGENTS:
        brief = invoke(root, "brief", "RBX-001", "--agent", client, "--offline")
        if "### modelado" not in brief or "### economia" in brief:
            raise ValueError("El encargo no quedó limitado al trabajo de modelado.")
    invoke(root, "team", "plan", "RBX-001", "--json")
    second = root.parent / "Otro"
    invoke(root, "new", str(second), "--name", "Otro")
    if (json.loads(invoke(second, "status", "--json")) != []
            or any((second / p).exists() for p in
                   (".rbx", "build", ".agent-team", ".harness-cache", ".git", "specs/modelo-rack"))):
        raise ValueError("Se copió estado local a una segunda generación.")
    invoke(second, "skills", "--audit")


def run(args):
    path = tc.ROOT / "build" / "release.json"
    path.unlink(missing_ok=True)
    result = {"version": tc.VERSION, "project": validate_game(tc.ROOT)}
    if "PICO-R6" in result["project"]["case_ids"]:
        result["demo"] = json.loads(invoke(tc.ROOT, "economy", "--demo"))
    with tempfile.TemporaryDirectory() as tmp:
        game = scaffold.create(Path(tmp).resolve() / "Juego temporal", "Juego temporal")
        reuse_tools(game)
        result["new_game"] = validate_game(game)
        result["creative"] = creative_smoke(game)
        smoke(game)
    result.update(clean_second_generation=True, briefs=list(skill_state.AGENTS),
                  live_accounts="pending", live_studio="pending", published=False)
    quality.save(path, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def commands(sub):
    p = sub.add_parser("release-check", help="Verificar el proyecto, un juego nuevo y una segunda generación")
    p.set_defaults(handler=run)
