"""Taller completo en una carpeta de propuestas. Sin instalación, publicación ni aprobación automática."""
from pathlib import Path
from types import SimpleNamespace
import tempfile

from . import art, artboard, artguide, artmatch, artpuppet, artrefine, artreview, artstage, artsurface
from . import artteam, crew, eyes, gameplan as gp, meshcheck, routes, toolchain as tc


def prepare(args, brief):
    if (args.herdr and args.recipes) or len(args.recipes) > 2:
        raise ValueError("Usa --herdr o hasta dos recetas locales.")
    if not 96 <= args.size <= 512:
        raise ValueError("Elige de 96 a 512 píxeles.")
    target = brief.get("target")
    if target:
        from tools.art import pixels
        with art.local(target["image"]).open("rb") as stream:
            if pixels.size(stream.read(33))[:2] != (args.size, args.size):
                raise ValueError("Ajusta --size a la resolución de la máscara.")
    work = []
    if args.surface or args.finish or args.bake_color:
        materials, files = artsurface.finishes(args.finish)
        work.append(("surface", dict(materials=materials, quads=True, bake_color=args.bake_color), files))
    if args.rig:
        plan = artsurface.config_file(args.rig)
        artpuppet.validate(plan)
        work.append(("puppet", dict(rig=plan, size=args.size), {}))
    return work


def relative(path):
    return path.relative_to(tc.ROOT).as_posix()


def candidate(args, direction, recipe, work, dest, label):
    b = direction["brief"]
    history = []
    notes = []
    extras = {}
    if recipe:
        request = SimpleNamespace(id=args.id, recipe=recipe, vision=args.vision,
                                  size=args.size, rounds=args.rounds, ratio=0)
        result, best = artrefine.refine(request, include_best=True)
        previous = art.local(result["output"]+"/"+result["best"])
        history.append(dict(stage="refine", report=result["output"]+"/report.json", board=result["board"],
                            recipe=result["recipe"]))
        notes.extend(result["notices"])
        raw = art.local(result["glb"]).read_bytes()
        selected = next(step for step in result["rounds"] if step["name"] == result["best"])
        if tc.sha(raw) != selected["sha256"]:
            raise ValueError("Cambió la propuesta refinada.")
    else:
        raw, _ = art.intake(direction)
    for worker, config, maps in work:
        result = artsurface.execute(args.id, worker, config, maps, candidate=raw)
        history.append(dict(stage=worker, output=result["output"]))
        output = art.local(result["output"])
        raw = gp.local(output, worker+".glb").read_bytes()
        receipt = gp.read(gp.local(output, "receipt.json"))
        for name in ("pose-01", "pose-02", "pose-03", "albedo"):
            key = name+".png"
            if key in receipt["outputs"]:
                data = gp.local(output, key).read_bytes()
                if tc.sha(data) != receipt["outputs"][key]:
                    raise ValueError("Cambió una vista de la propuesta.")
                extras[name] = data
        if tc.sha(raw) != result["model"]["sha256"]:
            raise ValueError("Cambió la malla procesada.")
    model = meshcheck.inspect(raw)
    model.update(total_visible=model["triangles"] * b["copies"],
                 issues=["Excede el presupuesto."] if model["triangles"] > b["max_triangles"] else [])
    folder = dest/label
    if recipe and not work:
        # Las vistas y la crítica corresponden a estos mismos bytes. Evita un segundo render y otra consulta.
        info, review, vision = best["info"], best["review"], best["vision"]
        tc.write(dest/(label+".glb"), raw)
        for name, digest in info["files"].items():
            data = gp.local(previous, name).read_bytes()
            if tc.sha(data) != digest:
                raise ValueError("Cambió una vista durante el refinamiento.")
            tc.write(folder/name, data)
    else:
        info = artstage.process(args, direction, raw, model, folder)
        review = artreview.inspect(folder, info)
        vision = artrefine._blind(folder, info, args.vision) if args.vision else None
    for name, data in extras.items():
        tc.write(folder/(name+".png"), data)
    if b.get("target"):
        artmatch.evaluate(folder, b["target"], folder/"overlay.png")
        extras["overlay"] = None
    blockers = list(review["issues"])
    if args.vision and not vision:
        blockers.append("Falta la crítica local solicitada.")
    if vision:
        blockers.extend(vision["blockers"])
        if sum(vision["scores"].values()) < 85:
            blockers.append("La crítica visual recomienda otra revisión.")
    if art.direction(args.id) != direction:
        raise ValueError("El encargo o una referencia cambió durante la evaluación.")
    row = dict(folder=label, model=label+".glb", title="Propuesta "+label, kind=b["kind"],
               signature=b["signature"], info=info, review=review, vision=vision, extras=list(extras))
    art.save(folder/"inspection.json", row)
    return row, dict(name=label, glb=relative(dest/(label+".glb")), sha256=model["sha256"],
                     triangles=model["triangles"], stages=history, blockers=blockers, notices=notes,
                     score=sum(vision["scores"].values()) if vision else None)


def run(args):
    d = art.direction(args.id)
    b = d["brief"]
    work = prepare(args, b)
    tasks = ["direction", "model", "materials", "review", "delivery"]
    if args.rig:
        tasks.insert(3, "motion")
    plan = dict(id=args.id, direction=d["digest"], specialists={k: artguide.select(b, k) for k in tasks},
                mode="herdr" if args.herdr else ("recipes" if args.recipes else "registered"),
                stages=[op for op, _, _ in work], vision=args.vision, installed=False,
                approved=False, studio="pending", rights="pending", published=False, sent=False)
    if args.vision:
        routes.pin(args.vision, "direct")
    if not args.execute:
        if args.herdr:
            plan["preview"] = artteam.round_start(args)
        return plan
    args.strict_art = True
    artstage.blender()
    if args.vision:
        eyes._check_model(args.vision)
    base = gp.local(art.folder(args.id, True), "production")
    base.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base, prefix="run-"))
    plan.update(output=relative(dest), candidates=[], status="working")
    log = dest/"report.json"
    art.save(log, plan)
    try:
        recipes = args.recipes or [None]
        if args.herdr:
            result = artteam.round_start(args)
            plan.update(panels=result["panels"], sent=True)
            art.save(log, plan)
            recipes = artteam.collect(result["panels"])
        rows = []
        for recipe, label in zip(recipes, ("A", "B")):
            row, report = candidate(args, d, recipe, work, dest, label)
            rows.append(row)
            plan["candidates"].append(report)
            art.save(log, plan)
        plan["board"] = artboard.page(dest, "Selección de " + args.id, rows)
        eligible = [r for r in plan["candidates"] if not r["blockers"]]
        plan["shortlist"] = [r["name"] for r in sorted(eligible, key=lambda r: -(r["score"] or 0))]
        plan.update(status="human_review" if eligible else "rework", passed=bool(eligible))
    except Exception:
        plan.update(status="interrupted", passed=False)
        raise
    finally:
        art.save(log, plan)
    return plan


def options(command):
    p = command("production", "Coordinar propuestas, acabados y evaluación local con Herdr opcional", run)
    p.add_argument("recipes", nargs="*", metavar="RECETA")
    p.add_argument("--herdr", action="store_true", help="Solicitar dos propuestas a las sesiones de suscripción")
    p.add_argument("--session", default="roblox")
    p.add_argument("--first", choices=crew.AGENTS, default="codex")
    p.add_argument("--budget", type=int, default=12000)
    p.add_argument("--rounds", type=int, choices=(1, 2, 3), default=1)
    p.add_argument("--size", type=int, default=256)
    p.add_argument("--surface", action="store_true")
    p.add_argument("--finish", metavar="ACABADOS.json")
    p.add_argument("--bake-color", type=int, choices=(128, 256, 512, 1024, 2048))
    p.add_argument("--rig", metavar="ESQUELETO.json")
    p.add_argument("--vision", metavar="MODELO:ETIQUETA")
    p.add_argument("--execute", action="store_true")
    p.set_defaults(workers=2, ratio=0, strict_art=False)
