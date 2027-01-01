"""Comprobaciones escalonadas para juegos fuente. Solo verify certifica la entrega."""
from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import time

from . import (gameplan as gp, impact, perf14, quality, quick14,
               runner15, toolchain as tc)


def _state(edit):
    files = {}
    for folder in ("src", "tests/luau"):
        for path in gp.local(tc.ROOT, folder).rglob("*"):
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Enlace dentro de " + folder)
            if path.is_file() and path.suffix in (".lua", ".luau"):
                files[path.relative_to(tc.ROOT).as_posix()] = tc.file_sha(path)
    if not files:
        raise ValueError("Faltan fuentes y pruebas Luau para analizar.")
    config = {}
    for name in ("default.project.json", "rbx.json", "tools/rbx/tools.lock.json",
                 "selene.toml", "roblox_harness.yml", "stylua.toml", ".luaurc"):
        path = gp.local(tc.ROOT, name)
        if path.is_file():
            config[name] = tc.file_sha(path)
    if edit:
        config["selene"] = tc.file_sha(Path(tc.need("selene")))
    return dict(files=files, config=gp.digest([tc.VERSION, tc.host_key(), config]))


def _prior(path):
    if path.is_file() and path.stat().st_size <= 4 * 1024**2:
        try:
            row = gp.read(path)
            data = row["data"]
            if gp.digest(data) == row["hash"] and isinstance(data["files"], dict):
                return data
        except (ValueError, KeyError, TypeError, RecursionError):
            pass
    return dict(files={}, config=None)


def _delta(before, current, fresh):
    old, files = before["files"], current["files"]
    changed = sorted(k for k in old.keys() | files.keys() if old.get(k) != files.get(k))
    if fresh or before.get("config") != current["config"] or old.keys() - files.keys():
        affected = sorted(files)
        return dict(changed=changed, broad=True, reasons=["Revisión completa de las fuentes Luau"],
                    files=affected, tests=[p for p in affected if p.startswith("tests/luau/")])
    if not changed:
        return dict(changed=[], broad=False, reasons=[], files=[], tests=[])
    graph = impact.analyze(tc.ROOT, changed)
    graph.pop("dependencies")
    return dict(graph, changed=changed)


def _lint(files):
    # El límite de la línea de comandos de Windows requiere enviar lotes acotados.
    group, size = [], 0
    for name in files:
        amount = len(name.encode()) + 3
        if group and size + amount > 16000:
            tc.run("selene", *group, capture=True)
            group, size = [], 0
        group.append(name)
        size += amount
    if group:
        tc.run("selene", *group, capture=True)


def _scope():
    from . import delivery
    return quality.fingerprint(), delivery.inputs_digest()


def inspect(level, *, fresh=False, python=(), quiet=False):
    """Se llama con el bloqueo de la suite que gestiona la CLI del proyecto."""
    if level not in ("edit", "module", "integration", "stage", "full"):
        raise ValueError("Nivel de prueba desconocido.")
    build = level in ("integration", "stage", "full")
    edit = level == "edit"
    start = time.perf_counter()
    result = dict(level=level, full=level == "full", studio="pending", published=False,
                  checks=[], python=[], cached=False, tap=None, place=None)
    if level == "full":
        quality.verify(quiet=quiet)
        result["checks"].append("verify")
    else:
        if build:
            gp.local(tc.ROOT, "build/tests.tap").unlink(missing_ok=True)
        current = _state(edit)
        scope = _scope() if build else None
        quality.validate_source()
        result["checks"].append("source")
        index = perf14.local(f"build/performance/cache/{level}33.json")
        result["impact"] = delta = _delta(_prior(index), current, fresh)
        index.unlink(missing_ok=True)
        outputs = []
        if edit:
            _lint(delta["files"])
            result["cached"] = not delta["files"]
            result["checks"].append("selene")
        else:
            # Una sola entrada TAP. No se fragmenta ni se sintetizan éxitos
            # para casos que comparten estado o dependen del orden de ejecución.
            force = build or fresh or delta["broad"] or bool(delta["tests"])
            report = quick14.suite(quick14.Batch(), force, collect=outputs, cache_name="suite33")
            result.update(suite=report, cached=report["cached"],
                          outside_suite=sorted(set(delta["changed"]) - set(report["inputs"])))
            result["checks"].append("luau")
        if level == "stage":
            quality.format_check(quiet=quiet)
            quality.lint(quiet=quiet)
            quality.typecheck(quiet=quiet)
            quality.audit()
            result["checks"].extend(["format", "selene", "types", "audit"])
        if build:
            quality.build(quiet=quiet)
            result["checks"].append("build")
        if python:
            result["python"] = runner15.checks(python, True)
        if current != _state(edit) or (build and scope != _scope()):
            raise ValueError("Cambiaron las fuentes durante la prueba. Ejecuta de nuevo.")
        if build:
            if len(outputs) != 1 or report["cached"]:
                raise ValueError("Falta un TAP nuevo de este juego.")
            tap = outputs[0]
            result["cases"] = quality.parse_tap(tap, quality.plan()["tests"])
            tc.write(gp.local(tc.ROOT, "build/tests.tap"), tap.encode())
            if not quiet:
                print(tap, end="" if tap.endswith("\n") else "\n")
        perf14.save(index, dict(data=current, hash=gp.digest(current)))
    if build:
        result.update(tap="build/tests.tap", place="build/game.rbxlx",
                      tap_sha256=tc.file_sha(quality.OUT/"tests.tap"),
                      place_sha256=tc.file_sha(quality.PLACE))
    result["seconds"] = time.perf_counter() - start
    return result


def run(args):
    with redirect_stdout(io.StringIO()) if args.json else nullcontext():
        report = inspect(args.level, fresh=args.fresh, python=args.python, quiet=args.json)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
        return
    checks = ", ".join(report["checks"])
    print(f'{args.level} · {checks} · {report["seconds"]:.2f} s')
    if report.get("impact"):
        changes = report["impact"]
        print(f'{len(changes["changed"])} cambios Luau · {len(changes["tests"])} archivos de pruebas relacionados')
    if report.get("outside_suite"):
        print("Cambios fuera de la entrada Luau. Revisa su cobertura y las pruebas de Studio.")
    if report["cached"]:
        print("Resultado local reutilizado por contenido. Añade --fresh para repetir.")
    if report["tap"]:
        print(report["tap"], report["place"])
    if not report["full"]:
        print("Revisión parcial del juego. Ejecuta verify para la entrega. Studio pendiente.")
