"""Entrega verificable sin activar ventas, publicar ni conceder aprobaciones humanas."""
import json
from pathlib import Path
import tempfile

from . import (blueprint, cycle, delivery, gameplan as gp, jobqueue, playable, quality as q,
               rehearsal, release, rights, rules, scaffold, shop, stress, studio_test, toolchain as tc)


def examples():
    """Solo proyectos desechables. No se simula la aprobación del titular ni se modifica su juego."""
    output = gp.local(tc.ROOT, "build/examples")
    result = {}
    with tempfile.TemporaryDirectory(prefix="rbx-games-") as tmp:
        for name in rules.GAMES:
            root = scaffold.create(Path(tmp).resolve() / name, plan=tc.ROOT / "examples/plans" / (name + ".json"))
            release.reuse_tools(root)
            report, _, changes = playable._proposal(root)
            if report["game"] != name or report["approved"]:
                raise ValueError("Plan inesperado o autorización en un ejemplo temporal.")
            for file, content in changes.items():
                tc.write(gp.local(root, file), content.encode())
            release.invoke(root, "verify")
            info = gp.read(root / "build/verification.json")
            place = (root / "build/game.rbxlx").read_bytes()
            if (tc.sha(place) != info["place"] or not set(rules.required(name)) <= set(info["lune"])
                    or (root / gp.APPROVAL).exists()):
                raise ValueError("Falló el control de la plantilla " + name)
            release.invoke(root, "rehearsal", "prepare")
            if name == "cooperativo":
                release.invoke(root, "studio-test", "prepare")
                if not gp.read(root / "build/studio-test.json")["ticket"].startswith("Faro_"):
                    raise ValueError("Falta el escenario multijugador.")
            simulation = stress.simulate(name)
            result[name] = dict(sha256=info["place"], tests=info["lune"], simulation=simulation,
                                studio="pending", published=False, sales=False)
            tc.write(gp.local(output, name + ".rbxlx"), place)
            print("Compilado", name, flush=True)
    tc.write(gp.local(output, "report.json"), gp.encode(result).encode())
    return result


def capture(sheet):
    path = gp.local(tc.ROOT, "build/" + rehearsal.REPORT)
    if path.exists():
        info = gp.read(path)
        if info.get("place") == sheet["place"] and info.get("code") == sheet["code"]:
            image = info["image"]
            if Path(image).name != image or not image.endswith((".png", ".jpg")):
                raise ValueError("Nombre de captura inválido.")
            file = gp.local(q.OUT, image)
            if file.is_file() and tc.sha(file.read_bytes()) == info["sha256"]:
                return image
    return None


def assess(game, report, audit, store, gaps):
    commercial = list(audit["blockers"]) + list(store["blockers"]) + list(report["gaps"])
    ready = not gaps
    return dict(name=game, playtest=ready, playtest_gaps=gaps,
                commercial_candidate=bool(ready and report["ready"] and audit["ready"]
                                          and store["ready"] and not commercial),
                commercial_gaps=list(dict.fromkeys(gaps + commercial)), published=False)


def inspect():
    gp.require(tc.ROOT)
    config = q.plan()
    sheet = delivery.verify_build(config)
    plan = gp.read(gp.local(tc.ROOT, gp.PLAN))
    cases = delivery.matrix()
    gaps = []
    for f in plan["features"]:
        for rel in f["files"]:
            path = gp.local(tc.ROOT, rel)
            if not path.is_file() or not path.stat().st_size:
                gaps.append("Falta " + rel)
    for c in cases:
        if c["mode"] == "luau" and c["id"] not in config["tests"]:
            gaps.append("Falta una prueba registrada para " + c["id"])
    snapshot, store, audit = delivery.report(), shop.inspect(), rights.audit()
    if store["installed"] and not store["technical"]:
        gaps.extend(store["blockers"])
    if audit["build_sha256"] != sheet["place"]:
        gaps.append("La revisión de recursos no corresponde a esta compilación.")
    from . import artgate
    visual = artgate.inventory(studio=True)
    snapshot = dict(snapshot, gaps=[*snapshot["gaps"], *visual["blockers"]])
    result = assess(config["name"], snapshot, audit, store, gaps)
    result["art"] = visual
    result.update(version=tc.VERSION, place=sheet["place"], code=sheet["code"], source="build/game.rbxlx",
                  loop=plan["loop"], controls=plan["controls"], completion=plan["completion"],
                  criteria=cases, shop=store["mode"], rights_digest=audit["digest"],
                  screenshot=capture(sheet), studio="pending" if not snapshot["ready"] else "recorded")
    if delivery.verify_build(config) != sheet:
        raise ValueError("La evidencia cambió. Repite la entrega.")
    return result


def report(data):
    label = "Lista para prueba local" if data["playtest"] else "Implementación pendiente"
    flag = "Candidata a revisión de lanzamiento" if data["commercial_candidate"] else "Revisión comercial pendiente"
    lines = ["# " + data["name"], "", label + " · " + flag, "",
             "La compilación local está en `build/game.rbxlx`. La publicación requiere al titular.",
             "", "## Qué probar", ""]
    # Los datos del plan se muestran como texto y no como Markdown o imágenes externas.
    def literal(text):
        lines.extend("    " + line for line in str(text).splitlines())
        lines.append("")
    for key in ("loop", "controls", "completion"):
        literal(data[key])
    for item in data["criteria"]:
        literal(item["id"] + " · " + item["mode"] + " · " + item["test"])
    lines += ["## Pendientes antes del lanzamiento", ""]
    for gap in data["commercial_gaps"]:
        literal(gap)
    lines += ["## Referencia de la compilación", "", "`" + data["place"] + "`", ""]
    if data["screenshot"]:
        literal("Captura de arranque en build/" + data["screenshot"])
    for file, content in [("HANDOFF.md", "\n".join(lines)), ("handoff.json", gp.encode(data))]:
        tc.write(gp.local(q.OUT, file), content.encode())


def build(args):
    gp.require(tc.ROOT)
    if args.install:
        playable.install(tc.ROOT, args.install)
    elif args.execute:
        with jobqueue.exclusive("cycle.lock"):
            progress = cycle.run_cycle(args)
            print(gp.encode(progress))
    if shop.inspect()["installed"]:
        shop.simulate()
    q.verify()
    if q.plan().get("playable"):
        rehearsal.prepare()
        if q.plan()["playable"] == "cooperativo":
            studio_test.prepare()
    rights.export(rights.audit())
    return inspect()


def feedback(key, message):
    from .skill_state import SENSITIVE
    if not gp.meaningful(message) or SENSITIVE.search(message):
        raise ValueError("Escribe una observación concreta sin información privada.")
    item = next((c for c in delivery.matrix() if c["id"] == key), None)
    if not item:
        raise ValueError("Elige un criterio de delivery matrix.")
    graph = blueprint.graph()
    hits = set()
    affected = []
    for job in graph["jobs"]:
        if key in job["criteria"] or hits.intersection(job["depends_on"]):
            hits.add(job["id"])
            affected.extend(job["files"])
    data = dict(observation=message, reproduce=item["test"], expected=item["accept"], criterion=key,
                plan=graph["plan"], affected=affected, status="proposed")
    path = gp.local(tc.ROOT, "build/feedback/" + gp.digest(data)[:20] + ".json")
    tc.write(path, gp.encode(data).encode())
    return data


def run(args):
    if args.action == "examples":
        print(gp.encode(examples()))
        return
    if args.action == "feedback":
        print(gp.encode(feedback(args.criterion, args.note)))
        return
    data = build(args) if args.action == "build" else inspect()
    report(data)
    print(gp.encode(data))
    if not data["playtest"] or (args.commercial and not data["commercial_candidate"]):
        raise SystemExit(1)


def parser(sub):
    p = sub.add_parser("factory", help="Generar y comprobar entregas locales y sus pendientes")
    p.set_defaults(handler=run)
    actions = p.add_subparsers(dest="action", required=True)
    actions.add_parser("examples")
    f = actions.add_parser("feedback")
    f.add_argument("criterion")
    f.add_argument("note")
    check = actions.add_parser("check")
    create = actions.add_parser("build")
    for m in (check, create):
        m.add_argument("--commercial", action="store_true")
    group = create.add_mutually_exclusive_group()
    group.add_argument("--install", metavar="HUELLA_DEL_EJEMPLO")
    group.add_argument("--execute", action="store_true", help="Ejecutar el ciclo de agentes autorizado")
    cycle.options(create)
