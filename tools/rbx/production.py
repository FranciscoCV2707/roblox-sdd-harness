"""Construye un proyecto separado. Jamás reemplaza el juego activo."""
import xml.etree.ElementTree as ET
from . import (audioplan as ap, director, gameplan as gp, jobqueue, quality,
               toolchain as tc, workflow, worldkit, worldart, commerceoffers, worldqa, worldmetrics)


def register(cmds):
    cmd = cmds.add_parser("build", help="Compilar un diseño de juego y recorrer todos sus objetivos")
    cmd.add_argument("--design", required=True)
    cmd.add_argument("--run", default="main")
    cmd.add_argument("--auto-repair", action="store_true", help="Corregir contraste en una copia y repetir QA")
    cmd.add_argument("--commercial", action="store_true")


def compile_game(out, result):
    text = tc.run("lune", "run", str(out/"tests/luau/run.luau"), capture=True)
    result["tests"] = quality.parse_tap(text, result["tests"])
    (out/"tests.tap").write_bytes(text.encode())
    bots = out/"tests/luau/bots.luau"
    tc.write(bots, gp.local(tc.ROOT, "tools/production/Bots.luau").read_bytes())
    text = tc.run("lune", "run", str(bots), capture=True)
    result["tests"] += quality.parse_tap(text, ["PLAY-R1"])
    result["simulated_rounds"] = 16
    (out/"bots.tap").write_bytes(text.encode())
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
    result["analytics"] = worldmetrics.install(spec, out)
    return compile_game(out, result)


def prepare(args):
    plan = director.plan(args.design, args.commercial)
    spec = plan["spec"]
    plan["repairs"] = []
    issues = worldart.inspect(spec)["issues"]
    if issues and args.auto_repair:
        fixed = worldart.correct(spec)
        if worldart.inspect(fixed)["issues"]:
            raise ValueError("Revisa la paleta. El contraste sigue fuera de los límites.")
        plan["repairs"].append(dict(stage="palette", issues=issues, before=spec["palette"], after=fixed["palette"]))
        plan.update(spec=fixed, identity=gp.digest([plan["identity"], fixed]))
    return plan


def relative(path):
    return path.relative_to(tc.ROOT).as_posix()


def build(plan, base):
    spec = plan["spec"]
    path, result, cached = workflow.stage(base, "world", plan["identity"], lambda out: assemble(spec, out))
    ap.save(base/"design.json", spec)
    qa, _, _ = workflow.stage(base, "qa", [plan["identity"], result["sha256"]],
                              lambda out: worldqa.prepare(spec, path, out))
    evidence = worldqa.evidence(qa)
    report = dict(result, version=tc.VERSION, id=spec["id"], cached=cached,
                  place=relative(path/"game.rbxlx"), board=relative(path/"direction.html"),
                  qa_dir=relative(qa), studio=evidence["studio"], studio_origin=evidence["origin"],
                  studio_errors=evidence["errors"], repairs=plan["repairs"], warnings=plan["warnings"],
                  published=False, sales=False, approved=False)
    ap.save(base/"result.json", report)
    return report


def run(args):
    plan = prepare(args)
    with jobqueue.exclusive("production.lock"):
        return build(plan, workflow.root(plan, args.run))
