"""Controles locales antes de usar un agente. No crean evidencia de entrega."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

from . import context, gameplan, quality, skill_cli, skill_state, toolchain as tc

RUNNER = "tests/luau/run.luau"
STANDALONE = "-- harness: standalone-tap"
TOOLS = ("stylua", "rojo", "selene", "lune")


def compact(text):
    lines = []
    for raw in str(text).replace(str(tc.ROOT), ".").replace(str(Path.home()), "~").splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
        if not line:
            continue
        if skill_state.SENSITIVE.search(line):
            line = "[detalle reservado]"
        lines.append("".join(x for x in line[:180] if x.isprintable()))
        if len(lines) >= 100:
            break
    return (context.digest(lines, limit=4) or list(dict.fromkeys(lines))[:4]) or ["Sin diagnóstico detallado."]


def existing(files):
    results = set()
    for rel in files:
        parts = PurePosixPath(rel).parts
        if not rel.endswith(".luau") or not (parts[:1] == ("src",) or parts[:2] == ("tests", "luau")):
            continue
        if not gameplan.safe_path(rel):
            raise ValueError("Ruta Luau fuera del alcance.")
        path = gameplan.local(tc.ROOT, rel)
        if path.is_file():
            results.add(rel)
    return sorted(results)


def scope(row):
    from . import impact
    declared = row.get("files_affected", []) if row else []
    if any(not gameplan.safe_path(p) for p in declared):
        raise ValueError("La tarea contiene rutas no admitidas.")
    info = impact.analyze(tc.ROOT, declared)
    tests = existing(info["tests"])
    affected = existing([*declared, *info["files"], *tests])
    broad = info["broad"] or not affected or any(p.endswith(".lua") for p in info["files"]) or sum(len(f) + 3 for f in affected) > 16000
    # El análisis puede ampliar las lecturas, nunca los archivos que se pueden modificar.
    return broad, quality.luau_paths() if broad else affected, existing(declared), tests


def execute(tool, *args):
    return tc.run(tool, *args, capture=True, capture_errors=True)


def format_scoped(work, files):
    if not files:
        raise ValueError("La tarea no declara archivos Luau existentes.")
    staged = {}
    for i, rel in enumerate(files):
        path = gameplan.local(tc.ROOT, rel)
        if path.stat().st_nlink != 1:
            raise ValueError("No se formatean archivos con enlaces físicos.")
        before = path.read_bytes()
        copy = work / f"{i}.luau"
        copy.write_bytes(before)
        execute("stylua", "--verify", "--config-path", "stylua.toml", str(copy))
        after = copy.read_bytes()
        if not after.startswith(b"--!strict") and before.startswith(b"--!strict"):
            raise ValueError("El formateador perdió la directiva strict.")
        if before != after:
            staged[rel] = (before, after)
    written = []
    try:
        for rel, (before, after) in staged.items():
            path = gameplan.local(tc.ROOT, rel)
            if path.read_bytes() != before:
                raise ValueError(f"Cambió el archivo durante el formato · {rel}")
            tc.write(path, after)
            written.append(rel)
    except Exception:
        for rel in reversed(written):
            path = gameplan.local(tc.ROOT, rel)
            before, after = staged[rel]
            if path.read_bytes() == after:
                tc.write(path, before)
        raise
    return written


def inspect(row=None, fix_format=False):
    report = dict(ok=False, category="config", stage="config", errors=[], passed=[], formatted=[],
                  focused=[], cases=[], full_verification=False, studio="pending")

    def stage(name, category):
        report["stage"] = name
        report["category"] = category

    try:
        if fix_format:
            if not row or row.get("status") not in ("spec_ready", "in_progress"):
                raise ValueError("El formato requiere el ID de una tarea autorizada para implementar.")
            if row not in quality.backlog():
                raise ValueError("El alcance no coincide con el tablero actual.")
            gameplan.require(tc.ROOT, row)
            quality.validate_approval(gameplan.local(tc.ROOT, "specs/" + row["name"] + "/requirements.md"))
        with redirect_stdout(io.StringIO()):
            quality.validate_source()
        required = quality.plan()["tests"]
        broad, paths, writable, tests = scope(row)
        report.update(broad=broad, paths=len(paths), affected_tests=len(tests))
        for path in ("default.project.json", RUNNER, "stylua.toml", "selene.toml"):
            if not gameplan.local(tc.ROOT, path).is_file():
                raise ValueError(f"Falta el archivo del proyecto · {path}")
        report["passed"].append("config")
        for tool in TOOLS:
            stage(tool, "tool")
            tc.need(tool)
        report["passed"].append("tools")
        with tempfile.TemporaryDirectory(prefix="rbx-check-") as tmp:
            work = Path(tmp)
            stage("format", "code")
            if fix_format:
                report["formatted"] = format_scoped(work, writable)
            execute("stylua", "--check", *paths)
            report["passed"].append("format")
            stage("sourcemap", "config")
            mapping = work / "sourcemap.json"
            execute("rojo", "sourcemap", "default.project.json", "--output", str(mapping))
            if json.loads(mapping.read_bytes()).get("className") != "DataModel":
                raise ValueError("Rojo no generó un mapa de DataModel.")
            report["passed"].append("sourcemap")
            stage("lint", "code")
            execute("selene", "--num-threads", "2", *paths)
            report["passed"].append("lint")
            stage("focused", "code")
            for path in tests:
                if not path.startswith("tests/luau/") or path == RUNNER:
                    continue
                with gameplan.local(tc.ROOT, path).open(encoding="utf-8") as stream:
                    if STANDALONE not in [stream.readline().strip() for _ in range(2)]:
                        continue
                quality.parse_tap(execute("lune", "run", path), [])
                report["focused"].append(path)
            if report["focused"]:
                report["passed"].append("focused")
            stage("lune", "code")
            report["cases"] = quality.parse_tap(execute("lune", "run", RUNNER), required)
            report["passed"].append("lune")
        report.update(ok=True, category="ok", stage="complete")
    except subprocess.TimeoutExpired:
        report.update(category="timeout", errors=["Tiempo agotado. Revisa el proceso antes de reintentar."])
    except subprocess.CalledProcessError as error:
        version = "--version" in error.cmd if error.cmd else False
        if version or error.returncode in (126, 127):
            report["category"] = "tool"
        evidence = "\n".join(str(s) for s in [error.stderr, error.stdout] if s)
        report["errors"] = compact(evidence or f"Error en {report['stage']} · salida {error.returncode}")
    except (zipfile.BadZipFile, PermissionError, OSError) as error:
        report.update(category="tool", errors=compact(error))
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        if report["stage"] in ("format", "lint", "sourcemap", "focused", "lune") and "setup" in str(error):
            report["category"] = "tool"
        report["errors"] = compact(error)
    return report


def run(args):
    try:
        row = skill_cli.task(args.id) if args.id else None
        result = inspect(row, args.fix_format)
    except (OSError, KeyError, ValueError, TypeError) as error:
        result = dict(ok=False, category="config", stage="task", errors=compact(error), full_verification=False)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("Resultado previo", result["category"], "·", result["stage"])
        if result.get("formatted"):
            print("Formateados", ", ".join(result["formatted"]))
        if result["ok"]:
            print("Casos TAP del ejecutor principal", len(result["cases"]), "· Focalizados", len(result["focused"]))
        for line in result["errors"]:
            print("-", line)
        print("Falta la verificación completa y la prueba de Studio.")
    if not result["ok"]:
        raise SystemExit(1)


def commands(sub):
    entry = sub.add_parser("preflight", help="Comprobar herramientas, mapa, formato, lint y Lune antes de delegar")
    entry.add_argument("id", nargs="?", help="ID o nombre de una tarea")
    entry.add_argument("--format", dest="fix_format", action="store_true", help="Formatear solo rutas declaradas")
    entry.add_argument("--json", action="store_true")
    entry.set_defaults(handler=run)
