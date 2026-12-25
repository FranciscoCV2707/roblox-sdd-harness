"""Construye un proyecto separado. Jamás reemplaza el juego activo."""
import xml.etree.ElementTree as ET
from . import (audioplan as ap, director, gameplan as gp, jobqueue, quality,
               toolchain as tc, workflow, worldkit, worldart, commerceoffers)


def register(cmds):
    cmd = cmds.add_parser("build", help="Compilar un diseño de juego y recorrer todos sus objetivos")
    cmd.add_argument("--design", required=True)
    cmd.add_argument("--run", default="main")
    cmd.add_argument("--commercial", action="store_true")


def compile_game(out, result):
    text = tc.run("lune", "run", str(out/"tests/luau/run.luau"), capture=True)
    result["tests"] = quality.parse_tap(text, result["tests"])
    (out/"tests.tap").write_bytes(text.encode())
    place = out/"game.rbxlx"
    tc.run("rojo", "build", str(out/"default.project.json"), "-o", str(place), capture=True)
    tree = ET.parse(place)
    for kind in ("Script", "LocalScript", "ModuleScript"):
        if tree.find(f".//Item[@class='{kind}']") is None:
            raise ValueError("Falta código en el lugar compilado · " + kind)
    result["sha256"] = tc.sha(place.read_bytes())
    return result


def assemble(spec, out):
    result = worldkit.build(spec, out)
    result["art"] = worldart.install(spec, out)
    result["services"] = commerceoffers.install(spec, out)
    return compile_game(out, result)


def run(args):
    plan = director.plan(args.design, args.commercial)
    spec = plan["spec"]
    base = workflow.root(plan, args.run)
    with jobqueue.exclusive("production.lock"):
        path, result, cached = workflow.stage(base, "world", plan["identity"], lambda out: assemble(spec, out))
        ap.save(base/"design.json", spec)
        report = dict(result, version=tc.VERSION, id=spec["id"], cached=cached,
                      place=(path/"game.rbxlx").relative_to(tc.ROOT).as_posix(),
                      warnings=plan["warnings"], published=False, sales=False, approved=False)
        ap.save(base/"result.json", report)
        return report
