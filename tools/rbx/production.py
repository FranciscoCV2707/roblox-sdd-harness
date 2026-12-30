"""Construye un proyecto separado. Jamás reemplaza el juego activo."""
import xml.etree.ElementTree as ET
from . import (audioplan as ap, hybrid14, director, gameplan as gp, jobqueue, quality,
               toolchain as tc, workflow, gameplay, worldkit, worldart, commerceoffers, worldqa, worldmetrics)


def register(cmds):
    cmd = cmds.add_parser("build", help="Compilar un diseño de juego y recorrer todos sus objetivos")
    options(cmd)


def options(cmd):
    director.source(cmd)
    cmd.add_argument("--run", default="main")
    cmd.add_argument("--auto-repair", action="store_true", help="Corregir contraste en una copia y repetir QA")
    cmd.add_argument("--commercial", action="store_true")


def compile_game(out, result):
    text = hybrid14.run_tests(out/"tests/luau/run.luau")
    result["tests"] = quality.parse_tap(text, result["tests"])
    (out/"tests.tap").write_bytes(text.encode())
    bots = out/"tests/luau/bots.luau"
    tc.write(bots, gp.local(tc.ROOT, "tools/production/Bots.luau").read_bytes())
    text = hybrid14.run_tests(bots)
    result["tests"] += quality.parse_tap(text, ["PLAY-R1"])
    result["simulated_rounds"] = 16
    (out/"bots.tap").write_bytes(text.encode())
    selected = result["mechanics"]["available"]
    if selected:
        # Ejecuta la copia de las reglas que usa ESTE lugar, fuera de la partida.
        lines = []
        cases = []
        for i,key in enumerate(selected, 1):
            module = gameplay.PACKS[key][0]
            script = out/"tests/luau"/("check-"+module+".luau")
            check = hybrid14.run_tests(script)
            if check.strip() != "PASS "+module:
                raise ValueError("Falló la mecánica "+key)
            cases.append("PACK-"+key.upper()+"-R1")
            lines.append(f"ok {i} - {cases[-1]} {module}")
        text = "\n".join([*lines, "1.."+str(len(lines)), ""])
        result["tests"] += quality.parse_tap(text, cases)
        (out/"mechanics.tap").write_bytes(text.encode())
    place = out/"game.rbxlx"
    tc.run("rojo", "build", str(out/"default.project.json"), "-o", str(place), capture=True)
    tree = ET.parse(place)
    for kind in ("Script", "LocalScript", "ModuleScript"):
        if tree.find(f".//Item[@class='{kind}']") is None:
            raise ValueError("Falta código en el lugar compilado · " + kind)
    result["sha256"] = tc.sha(place.read_bytes())
    result["size"] = dict(place_bytes=place.stat().st_size,
                          luau_bytes=sum(p.stat().st_size for p in (out/"src").rglob("*.luau")),
                          scripts=len(list((out/"src").rglob("*.luau"))))
    return result


def assemble(spec, out, audio=None, analyze=False):
    result = worldkit.build(spec, out)
    result["art"] = worldart.install(spec, out)
    if "prop" in spec:
        from . import props
        result["prop"]=props.install(spec,out)
    result["services"] = commerceoffers.install(spec, out)
    result["analytics"] = worldmetrics.install(spec, out)
    result["mechanics"] = gameplay.install(spec, out)
    if audio is not None:
        from . import gameproduction
        gameproduction.install_audio(out, audio)
        worldart.install_skin(out,audio.get("skin"))
        result["hud"]=audio.get("skin",{})
        if analyze:
            gameproduction.analyze(out)
        result["typechecked"] = analyze
    return compile_game(out, result)


def prepare(args):
    plan = director.plan(args.design, args.commercial, getattr(args, "query", None))
    spec = plan["spec"]
    inputs = {p.relative_to(tc.ROOT).as_posix(): tc.sha(p.read_bytes())
              for folder in ("worldkit", "commercekit", "worldqa", "production", "audio", "gameplay", "oss")
              for p in (tc.ROOT/"tools"/folder).glob("*") if p.is_file() and p.suffix != ".md"}
    for code in ("hud17.py", "hud26.py", "worldkit.py"):
        inputs["tools/rbx/"+code] = tc.file_sha(worldkit.TEMPLATES.parent/"rbx"/code)
    if "prop" in spec:
        from . import props
        inputs["prop"]=props.read(spec)[1]
    plan["templates"] = gp.digest(inputs)
    plan["identity"] = gp.digest([plan["identity"], plan["templates"]])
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


def build(plan, base, audio=None, analyze=False):
    spec = plan["spec"]
    path, result, cached = workflow.stage(base, "world", plan["identity"], lambda out: assemble(spec, out, audio, analyze))
    if "contract" in plan:
        ap.save(base/"contract.json", plan["contract"])
    previous = gp.local(base,"design.json")
    if previous.exists() and gp.read(previous) != spec:
        raise ValueError("El diseño guardado cambió. Conserva la copia y elige otro --run.")
    ap.save(previous, spec)
    qa, _, _ = workflow.stage(base, "qa", [plan["identity"], result["sha256"]],
                              lambda out: worldqa.prepare(spec, path, out))
    evidence = worldqa.evidence(qa)
    report = dict(result, version=tc.VERSION, id=spec["id"], cached=cached,
                  design=relative(base/"design.json"), place=relative(path/"game.rbxlx"), board=relative(path/"direction.html"),
                  qa_dir=relative(qa), studio=evidence["studio"], studio_origin=evidence["origin"],
                  studio_errors=evidence["errors"], repairs=plan["repairs"], warnings=plan["warnings"],
                  published=False, sales=False, approved=False)
    ap.save(base/"result.json", report)
    return report


def run(args):
    plan = prepare(args)
    with jobqueue.exclusive("production.lock"):
        return build(plan, workflow.root(plan, args.run))
