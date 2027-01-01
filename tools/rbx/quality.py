"""Checks shared by the portable CLI, GitHub Actions and the upstream Bash runner."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import hybrid14, meter14, toolchain as tc

ROOT = tc.ROOT
OUT = ROOT / "build"
PLACE = OUT / "game.rbxlx"
PLAN = ROOT / "rbx.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    tc.write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())


def plan():
    data = read(PLAN)
    tests, studio = data.get("tests"), data.get("studio")
    if (not isinstance(tests, list) or not tests
            or not all(isinstance(t, str) and re.fullmatch(r"[A-Z0-9-]+-R[1-9]\d*", t) for t in tests)
            or len(set(tests)) != len(tests)):
        raise ValueError("rbx.json requiere identificadores de prueba únicos como BASE-R1.")
    if not isinstance(studio, dict) or not studio or not all(
        k.strip() and isinstance(v, str) and v.strip() for k, v in studio.items()
    ):
        raise ValueError("rbx.json requiere casos de prueba manuales.")
    return data


def verify_graph(rows):
    if not isinstance(rows, list):
        raise ValueError("Se esperaba una lista de tareas")
    names = {}
    ids, keys = set(), set()
    for row in rows:
        name, key, number = row["name"], row.get("external_id", str(row["id"])), row["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in names:
            raise ValueError(f"Nombre inválido o duplicado {name}")
        if type(number) is not int or number in ids or not isinstance(key, str) or not key or key in keys:
            raise ValueError(f"ID inválido o duplicado en {name}")
        if row["status"] not in {"pending", "spec_ready", "in_progress", "done"}:
            raise ValueError(f"Estado inválido en {name}")
        names[name] = row
        ids.add(number)
        keys.add(key)
    visiting, done = set(), set()

    def walk(name):
        if name in visiting or name not in names:
            raise ValueError(f"Dependencia circular o desconocida en {name}")
        if name in done:
            return
        visiting.add(name)
        row = names[name]
        depends = row.get("depends_on", [])
        if not isinstance(depends, list):
            raise ValueError("depends_on debe ser una lista")
        for parent in depends:
            walk(parent)
            if row["status"] in {"in_progress", "done"} and names[parent]["status"] != "done":
                raise ValueError(f"{name} requiere terminar {parent}")
        visiting.remove(name)
        done.add(name)
    for name in names:
        walk(name)
    return rows


def backlog():
    return verify_graph(read(ROOT / "feature_list.json"))


def validate_approval(path):
    spec = path.read_text(encoding="utf-8")
    if not re.match(r"\A---\n(?:(?!^---).)*?^status: *approved *$", spec, re.S | re.M):
        raise ValueError(f"Falta spec aprobada en {path}")
    mark = re.findall(r"^- \[[xX]\] Aprobado por humano \(fecha: (\d{4}-\d{2}-\d{2})\)", spec, re.M)
    if len(mark) != 1:
        raise ValueError(f"Se requiere una aprobación en {path}")
    datetime.date.fromisoformat(mark[0])


def validate_source():
    from . import gameplan
    config = plan()
    rows = backlog()
    gameplan.verify_done(ROOT, rows, config)
    for row in rows:
        if row["status"] == "pending":
            continue
        path = ROOT / "specs" / row["name"] / "requirements.md"
        validate_approval(path)
    tree = read(ROOT / "default.project.json")["tree"]
    if tree["$className"] != "DataModel":
        raise ValueError("La raíz debe ser DataModel")
    paths = []

    def visit(node, ancestry):
        if not isinstance(node, dict):
            return
        if "$path" in node:
            if not ancestry:
                raise ValueError("No montes una ruta sobre la raíz del lugar.")
            target = (ROOT / node["$path"]).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                raise ValueError(f"Ruta de Rojo externa o ausente {target}")
            if target == ROOT or target == ROOT / "src":
                raise ValueError("Monta cada lado por separado")
            private = ROOT / "src/server"
            if target.is_relative_to(private) and ancestry[0] not in ("ServerScriptService", "ServerStorage"):
                raise ValueError("Módulo de servidor en zona replicada")
            paths.append((target, ancestry))
        for key, child in node.items():
            if not key.startswith("$"):
                visit(child, ancestry + [key])
    visit(tree, [])
    for role, service in (("server", "ServerScriptService"), ("client", "StarterPlayer"),
                          ("shared", "ReplicatedStorage")):
        folder = ROOT / "src" / role
        if not any(target == folder and chain[0] == service for target, chain in paths):
            raise ValueError(f"Falta src/{role} en {service}")
    for path in (ROOT / "src").rglob("*.luau"):
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT / "src"):
            raise ValueError(f"Enlace externo {path}")
        if not path.read_text(encoding="utf-8").startswith("--!strict\n"):
            raise ValueError(f"Falta --!strict en {path}")
    print("Reglas locales, plan de pruebas, tareas y mapeo de Rojo correctos.", flush=True)


def suite_timeout():
    """El límite general de unittest es independiente del límite de cada herramienta."""
    value = os.getenv("RBX_TEST_TIMEOUT", "1800")
    if not re.fullmatch(r"[0-9]{3,4}", value) or not 600 <= int(value) <= 7200:
        raise ValueError("RBX_TEST_TIMEOUT admite de 600 a 7200 segundos.")
    return int(value)


def check(*, quiet=False):
    from . import skill_router, assets
    skill_router.audit()
    assets.audit()
    validate_source()
    meter14.run([sys.executable, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests"],
                cwd=ROOT, check=True, timeout=suite_timeout(), stdout=sys.stderr if quiet else None,
                env={k: v for k, v in os.environ.items() if k != "RBX_MEASURE_FILE"})


def parse_tap(text, required):
    lines = text.strip().splitlines()
    if len(lines) < 2 or lines[-1] != f"1..{len(lines)-1}":
        raise ValueError("Informe TAP vacío, incompleto o sin plan final")
    seen = set()
    for i, line in enumerate(lines[:-1], 1):
        match = re.fullmatch(rf"ok {i} - ([A-Z0-9-]+-R[1-9]\d*)\s+(.+)", line)
        if not match or re.search(r"#\s*(skip|todo)\b", line, re.I) or match[1] in seen:
            raise ValueError(f"Resultado TAP inválido o duplicado en {line}")
        seen.add(match[1])
    missing = set(required) - seen
    if missing:
        raise ValueError(f"Faltan casos obligatorios {sorted(missing)}")
    return sorted(seen)


def test(*, quiet=False):
    report = OUT / "tests.tap"
    report.unlink(missing_ok=True)
    check(quiet=quiet)
    text = hybrid14.run_tests("tests/luau/run.luau")
    print(text, end="", flush=True)
    cases = parse_tap(text, plan()["tests"])
    tc.write(report, text.encode())
    if os.environ.get("HARNESS_TEST_REPORT"):
        tc.write(Path(os.environ["HARNESS_TEST_REPORT"]), text.encode())
    return cases


def build(*, quiet=False):
    validate_source()
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        staged = Path(tmp) / "game.rbxlx"
        tc.run("rojo", "build", "default.project.json", "-o", staged, capture=quiet)
        root = ET.parse(staged).getroot()
        classes = [item.get("class") for item in root.iter("Item")]
        if root.tag != "roblox" or not {"Script", "LocalScript", "ModuleScript"}.issubset(classes):
            raise ValueError("El lugar carece de scripts de servidor, cliente o módulo")
        staged.replace(PLACE)
    print("Abre build/game.rbxlx en Studio y pulsa Jugar.", flush=True)


def luau_paths():
    folders = ["src", "tests/luau", "tools/studio"]
    if (ROOT / "tools/economy/demo.luau").exists():
        folders.append("tools/economy")
    return folders


def lint(*, quiet=False):
    tc.run("selene", *luau_paths(), capture=quiet)


def format_check(*, quiet=False):
    tc.run("stylua", "--check", *luau_paths(), capture=quiet)


def typecheck(*, quiet=False):
    if not tc.types_ready():
        raise ValueError("Ejecuta python harness.py setup --types-only")
    OUT.mkdir(exist_ok=True)
    mapping = OUT / "sourcemap.json"
    tc.run("rojo", "sourcemap", "default.project.json", "--output", mapping, capture=quiet)
    tc.run("luau-lsp", "analyze", f"--definitions={tc.CACHE / tc.TYPES}",
           f"--sourcemap={mapping}", *luau_paths(), capture=quiet)


def audit():
    validate_source()
    for name in tc.BINARIES:
        tc.need(name)
    if not tc.types_ready():
        raise ValueError("Faltan definiciones verificadas.")
    for path in (ROOT / "src").rglob("*.luau"):
        if re.search(r"\b(loadstring\s*\(|require\s*\(\s*\d+)", path.read_text(encoding="utf-8")):
            raise ValueError(f"Revisa la carga dinámica detectada en {path}")
    print("Herramientas y reglas de carga dinámica revisadas. Sin análisis remoto de CVE.")


def fingerprint():
    files = [ROOT / "default.project.json", PLAN, ROOT / "tools/rbx/tools.lock.json"]
    from . import gameplan
    files.extend(ROOT / p for p in (gameplan.PLAN, gameplan.LOCK) if (ROOT / p).is_file())
    for directory in ["src", "tests/luau", "tools/studio"]:
        files.extend(sorted(p for p in (ROOT / directory).rglob("*") if p.is_file()))
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def verify(*, quiet=False):
    from . import delivery
    report = OUT / "verification.json"
    report.unlink(missing_ok=True)
    start = fingerprint()
    scope = delivery.inputs_digest()
    cases = test(quiet=quiet)
    from . import stress
    simulations = stress.batch(tuple(stress.MODULES), 100, 42, fresh=True, cache=False)
    print("Simulación completa · 100 rondas por plantilla", flush=True)
    format_check(quiet=quiet)
    lint(quiet=quiet)
    typecheck(quiet=quiet)
    audit()
    build(quiet=quiet)
    if start != fingerprint() or scope != delivery.inputs_digest():
        raise ValueError("Cambió el código durante la ejecución. Repite verify.")
    save(report, {"simulations": simulations, "delivery_sha256": scope, "tap_sha256": tc.sha((OUT / "tests.tap").read_bytes()),
                  "code": start, "place": tc.sha(PLACE.read_bytes()), "lune": cases,
                  "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "studio": "pending"})
    print("Verificación automática completa. Studio sigue pendiente de prueba manual.")


def studio_sheet():
    data = read(OUT / "verification.json")
    if data["code"] != fingerprint() or data["place"] != tc.sha(PLACE.read_bytes()):
        raise ValueError("Cambió el juego. Ejecuta verify y genera otra ficha.")
    config = plan()
    expected = {}
    from .studio_test import suite
    selected = suite(config)
    if selected == "Pico":
        expected = {
            "play": {"balance": 0, "sales": 30, "duplicateCredits": 0},
            "clients": {"players": 2, "crossPlayerChanges": 0},
            "respawn": {"hudCount": 1, "sameStage": True},
            "touch": {"promptsUsed": 4, "keyboardRequired": False},
        }
    elif selected == "Base":
        expected = {"play": {"onPadAfterRespawn": True}}
    cases = {}
    for key, step in config["studio"].items():
        case = dict(step=step, passed=False, observed="")
        if key in expected:
            case.update(expected=expected[key], measurements=dict.fromkeys(expected[key]))
        cases[key] = case
    return dict(code=data["code"], place=data["place"], tester="", device="", cases=cases)


def check_sheet(expected, result):
    for field in ("code", "place"):
        if result.get(field) != expected[field]:
            raise ValueError("La evidencia corresponde a otra compilación.")
    for field in ("tester", "device"):
        if not isinstance(result.get(field), str) or not result[field].strip():
            raise ValueError("Anota quién probó y en qué equipo.")
    seen = set()
    for name, case in expected["cases"].items():
        value = result["cases"][name]
        detail = value.get("observed")
        text = " ".join(detail.casefold().split()) if isinstance(detail, str) else ""
        if (value.get("passed") is not True or value.get("step") != case["step"]
                or len(text) < 8 or text in seen or text == case["step"].casefold()):
            raise ValueError(f"Falta evidencia manual concreta y distinta para {name}.")
        seen.add(text)
        if "expected" in case:
            measured = value.get("measurements")
            if (value.get("expected") != case["expected"] or not isinstance(measured, dict)
                    or any(type(measured.get(k)) is not type(v) or measured[k] != v
                           for k, v in case["expected"].items())):
                raise ValueError(f"Mediciones ausentes o distintas del resultado esperado para {name}.")
