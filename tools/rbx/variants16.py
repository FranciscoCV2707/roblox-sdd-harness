"""Experimentos locales sobre una sola base. Los originales y las revisiones son inmutables."""
import json
from pathlib import Path
import re
import tempfile

from . import gameplan as gp, jobqueue, rebirthwork, rebirthxml, styling16, toolchain as tc

SLOTS = ("a", "b", "c")
ALL_SLOTS = (*SLOTS, "d", "e", "f")
PROVIDERS = ("rebirth", "forgegui", "ropilot")
AUTHOR_ORIGINS = (*PROVIDERS, "codex", "claude", "opencode", "promptblox")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def home(name):
    require(re.fullmatch("[a-z][a-z0-9-]{0,39}", name) and not gp.RESERVED.match(name),
            "Usa un ID de hasta 40 letras minúsculas, números o guiones que comience por una letra.")
    return gp.local(tc.ROOT, ".agent-team/variants/" + name)


def location(path):
    return path.relative_to(tc.ROOT).as_posix()


def read_json(path, limit=4194304):
    require(path.is_file() and path.absolute() == path.resolve() and path.stat().st_size <= limit,
            "JSON ausente, enlazado o demasiado grande.")
    return gp.read(path)


def save(folder, state):
    data = dict(state, seal=gp.digest(state))
    raw = gp.encode(data).encode()
    require(len(raw) <= 4194304, "Expediente demasiado grande. Inicia otro experimento.")
    tc.write(gp.local(folder, "state.json"), raw)


def load(folder):
    data = read_json(gp.local(folder, "state.json"))
    seal = data.pop("seal")
    require(data["schema"] == 1 and data["id"] == folder.name and gp.digest(data) == seal,
            "Experimento alterado o incompatible.")
    active = keys(data)
    require(len(active) >= 3 and active == ALL_SLOTS[:len(active)]
            and set(data["slots"]) <= {*active, "final"} and data["slots"]["a"]["sha256"] == data["base"],
            "El conjunto de variantes debe ser consecutivo desde A.")
    return data


def file(folder, digest, suffix=".rbxlx"):
    require(re.fullmatch("[a-f0-9]{64}", digest), "Huella inválida.")
    return gp.local(folder, f"objects/{digest}{suffix}")


def store(folder, raw, suffix=".rbxlx"):
    digest = tc.sha(raw)
    path = file(folder, digest, suffix)
    if path.exists():
        require(path.is_file() and tc.file_sha(path) == digest, "Se alteró un objeto del experimento.")
    else:
        tc.write(path, raw)
    return digest


def content(folder, digest):
    raw = rebirthwork._place(file(folder, digest))
    require(tc.sha(raw) == digest, "El XML cambió en disco. Importa otra copia o recupera la revisión.")
    return raw


def snapshot(folder, raw, origin):
    from . import parts16
    parts16.index(raw)
    info = rebirthxml.inspect(raw)
    return dict(sha256=store(folder, raw), origin=origin, instances=info["instances"],
                scripts=info["scripts"], warnings=info["warnings"])


def keys(state):
    return tuple(k for k in ALL_SLOTS if k in state["slots"])


def active_slots(args):
    supplied = [s for s in ALL_SLOTS[1:] if any(getattr(args, s + ext, None)
                                               for ext in ("_place", "_design"))]
    minimum = max([3] + [ALL_SLOTS.index(s) + 1 for s in supplied])
    count = getattr(args, "count", None)
    if count == "auto":
        from . import govern15
        count = max(minimum, {"ultraeco": 3, "eco": 4, "balanceado": 5,
                              "rendimiento": 6}[govern15.automatic()])
    elif count is None:
        count = 4 if args.four else minimum
    else:
        count = int(count)
    require(minimum <= count <= 6, "Hay una entrada fuera del número de variantes elegido.")
    return ALL_SLOTS[:count], bool(supplied)


def slots(folder, state):
    return {key: content(folder, state["slots"][key]["sha256"]) for key in keys(state)}


def check_export(raw):
    from . import privacy19
    require(not privacy19.report(tc.ROOT, raw)["secret_findings"],
            "Exportación detenida por posibles secretos o datos personales. Revisa variants privacy.")


def status(folder, state):
    from . import triple17
    return dict(**triple17.summary(state), id=state["id"], mode=state["mode"], private=state["private"],
                base=state["base"], providers=state["providers"], directory=location(folder),
                variants={k: dict(row, place=location(file(folder, row["sha256"])))
                          for k, row in state["slots"].items()},
                git=state.get("git"), pending_studio=True, sent=False, published=False, billing=False)


def local_base(place=None, design=None, query=None):
    if place:
        return rebirthwork._place(place), "xml"
    if design or query:
        from . import source17
        return source17.produce(design, query)[2], "produce"
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory).resolve() / "Juego.rbxlx"
        tc.run("rojo", "build", "default.project.json", "-o", str(output), capture=True)
        return rebirthwork._place(output), "rojo"


def generate(folder, args):
    require(not folder.exists(), "Ese ensayo ya existe. Elige otro ID para conservar las copias.")
    require((args.mode == "custom") == bool(args.provider),
            "Solo custom requiere --provider rebirth, forgegui o ropilot, repetible.")
    require(not (args.private or args.no_extra_cost) or args.mode == "eco",
            "Los diseños privados o sin gasto adicional deben usar el modo eco.")
    providers = sorted(set(args.provider or (PROVIDERS if args.mode != "eco" else ())))
    title = args.title or gp.read(gp.local(tc.ROOT, "rbx.json"))["name"]
    require(isinstance(title, str) and title.isprintable() and 1 <= len(title.strip()) <= 80,
            "Indica un título breve con --title.")
    active, supplied = active_slots(args)
    custom_inputs = supplied or args.contract
    if args.complete or (not args.classic and (args.design or args.query) and not custom_inputs):
        require(not (args.place or custom_inputs)
                and (args.design or args.query), "El modo completo parte de un solo --design o --query.")
        from . import triple17
        folder.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
            stage = Path(temp)
            slots, doc, report = triple17.generate(stage, args.design, args.query, args.forgegui_icon,
                                                   active=active, expanded=bool(getattr(args, "count", None)))
            if args.variant_action == "auto":
                clients = args.clients or min(8, report["scenario"]["players"])
                if clients >= 2:
                    report["test_clients"] = clients
            state = dict(schema=1, id=folder.name, base=slots["a"]["sha256"], mode=args.mode,
                         private=args.private, providers=providers, title=args.title or report["title"],
                         slots=slots, contract=doc, complete=report, evidence={}, revisions=[])
            if args.git:
                checkpoint(stage, state)
            save(stage, state)
            stage.rename(folder)
        return status(folder, state)
    require(not args.forgegui_icon, "Para integrar este icono usa un único diseño en modo completo.")
    raw, source = local_base(args.place, args.design, args.query)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp)
        a = snapshot(stage, raw, source)
        rows = {"a": a}
        custom = False
        styles = {"b": "local-warm", "c": "local-cool", "d": "local-dusk",
                  "e": "local-mist", "f": "local-dawn"}
        for k in active[1:]:
            name = styles[k]
            place, design = getattr(args, k + "_place"), getattr(args, k + "_design")
            if place or design:
                custom = True
                candidate, name = local_base(place, design)
            else:
                candidate = styling16.render(raw, k, title.strip())
            rows[k] = snapshot(stage, candidate, name)
        state = dict(schema=1, id=folder.name, base=a["sha256"], slots=rows, mode=args.mode,
                     private=args.private, providers=providers, title=title.strip(), evidence={}, revisions=[])
        from . import contract16
        state["contract"] = contract16.default(raw)
        if custom or args.contract:
            from . import parts16
            idx = {k: parts16.index(content(stage, r["sha256"])) for k,r in rows.items()}
            if args.contract:
                state["contract"] = contract16.validate(read_json(args.contract, 262144), idx)
            else:
                mapping = state["contract"]["components"]
                missing = [k for k,item in mapping.items() if not any(item["path"] in table for table in idx.values())]
                for key in missing:
                    del mapping[key]
                extended = contract16.discover(state["contract"], idx) if any(idx[s] != idx["a"] for s in keys(state)[1:]) else None
                if extended:
                    state["contract"] = extended
                elif not mapping:
                    first = next(iter(idx["a"]), None)
                    require(first, "Indica una ruta inequívoca con --contract.")
                    mapping["base"] = dict(path=first)
        if args.git:
            checkpoint(stage, state)
        save(stage, state)
        stage.rename(folder)
    return status(folder, state)


def replace(folder, state, key, raw, origin, **meta):
    require(key in keys(state)[1:], "Usa una alternativa existente. A es inmutable.")
    row = dict(snapshot(folder, raw, origin), **meta)
    from . import licenses19
    licenses19.remember(state, key, row)
    state["slots"][key] = row
    state.get("reviews", {}).pop(key, None)
    state["evidence"].pop(key, None)
    state["slots"].pop("final", None)
    state["evidence"].pop("final", None)
    if state.get("git"):
        checkpoint(folder, state)
    save(folder, state)
    return status(folder, state)


def checkpoint(folder, state):
    from . import branch16
    data = {k: content(folder, item["sha256"]) for k, item in state["slots"].items()}
    info = branch16.record(folder, data["a"], data)
    state["git"] = {k: info["branches"][k] for k in data}


def git_operation(folder, state, args):
    from . import branch16
    if args.variant_action == "snapshot":
        checkpoint(folder, state)
        save(folder, state)
        return dict(branches=state["git"], repo=location(folder / "variants.git"), remote=False)
    if args.variant_action == "history":
        return dict(branch=args.slot, commits=branch16.history(folder, args.slot))
    raw = branch16.read(folder, args.slot, args.commit)
    if args.slot in ALL_SLOTS[1:]:
        return replace(folder, state, args.slot, raw, "git", commit=args.commit)
    # Las entregas recuperadas son copias independientes y no reciben una aprobación.
    check_export(raw)
    target = gp.local(folder, f"restored/{args.slot}-{args.commit}.rbxlx")
    if target.exists():
        require(tc.file_sha(target) == tc.sha(raw), "La copia recuperada fue modificada.")
    else:
        tc.write(target, raw)
    return dict(place=location(target), sha256=tc.sha(raw), applied=False, approved=False)


def run(args):
    folder = home(args.experiment)
    action = args.variant_action
    if action == "auto":
        from . import triple17
        return triple17.automatic(folder, args)
    if action == "generate":
        return generate(folder, args)
    state = load(folder)
    from . import contract16
    if "contract" not in state:
        state["contract"] = contract16.default(content(folder, state["base"]))
    if getattr(args, "slot", None) in ALL_SLOTS:
        require(args.slot in keys(state), "No existe esa variante en el experimento. Comprueba --count.")
    if action == "adapt":
        from . import adapter23
        return adapter23.run(folder, state, args)
    if action == "refine":
        from . import round23
        return round23.run(folder, state, args)
    if action == "rubric":
        from . import evaluation23
        return evaluation23.run(folder, state, args)
    if action == "licenses":
        from . import licenses19
        return licenses19.run(folder, state, args)
    if action == "playtest":
        from . import playtest19
        return playtest19.run(folder, state, args)
    if action == "privacy":
        from . import privacy19
        def inspect(slot):
            item = state["slots"][slot]
            issues = privacy19.report(tc.ROOT, content(folder, item["sha256"]), state["contract"]["components"])
            if state["mode"] == "eco" or state["private"]:
                for row in issues["components"].values():
                    row["export"] = "blocked"
            return dict(issues, place_sha256=item["sha256"])
        return dict(id=state["id"], private=state["private"], mode=state["mode"],
                    variants={k: inspect(k) for k in state["slots"]}, sent=False)
    if action == "multiplayer":
        from . import multiplayer18
        return multiplayer18.run(folder, state, args.clients)
    if action == "equip":
        from . import equip18
        return equip18.run(folder, state, args)
    if action in ("contract", "review"):
        return contract16.run(folder, state, args)
    if action in ("evidence", "metrics", "probe"):
        from . import evidence16
        return evidence16.run(folder, state, args)
    if action in ("snapshot", "history", "restore"):
        return git_operation(folder, state, args)
    if action in ("merge", "audit", "rollback"):
        from . import fusion16
        return fusion16.run(folder, state, args)
    if action in ("request", "adopt", "icon", "budget"):
        from . import provider16
        return provider16.run(folder, state, args)
    if action == "compare":
        from . import compare16
        return compare16.run(folder, state, args)
    if action == "checkout":
        parent = gp.local(tc.ROOT, "build/variants/" + state["id"])
        parent.mkdir(parents=True, exist_ok=True)
        copies = {}
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            stage = Path(tmp)
            dest = parent / ("copias-" + stage.name)
            for slot, item in state["slots"].items():
                name = slot.upper() + ".rbxlx"
                raw = content(folder, item["sha256"])
                check_export(raw)
                tc.write(stage / name, raw)
                copies[slot] = location(dest / name)
            stage.rename(dest)
        return dict(copies=copies, studio="pending", executed=False)
    if action == "status":
        for item in state["slots"].values():
            content(folder, item["sha256"])
        return status(folder, state)
    if action == "import":
        return replace(folder, state, args.slot, rebirthwork._place(args.place), "xml-local")
    raise ValueError("Operación de variantes desconocida.")


def cli(args):
    with jobqueue.exclusive("variants-" + home(args.experiment).name + ".lock"):
        result = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    if args.variant_action == "request" and (
            result.get("job", {}).get("state") in ("failed", "cancelled", "canceled", "outcome_unknown",
                                                    "needs_reconciliation")
            or result.get("asset", {}).get("status") == "reject"):
        raise SystemExit(1)
    if args.variant_action == "licenses" and args.strict and result["status"] != "declared":
        raise SystemExit(1)
    if args.variant_action == "audit" and (not result["passed"] or (args.strict and result["pending"])):
        raise SystemExit(1)


def register(sub):
    cmd = sub.add_parser("variants", help="Generar y comparar de tres a seis alternativas sobre el mismo juego")
    cmd.set_defaults(handler=cli)
    actions = cmd.add_subparsers(dest="variant_action", required=True)

    def add(name, text):
        parser = actions.add_parser(name, help=text, allow_abbrev=False)
        parser.add_argument("experiment", metavar="ID")
        return parser

    p = add("generate", "Crear de tres a seis variantes en local, sin acceder a los proveedores")
    style = p.add_mutually_exclusive_group()
    style.add_argument("--complete", action="store_true", help="Exigir juegos completos desde un solo diseño")
    style.add_argument("--classic", action="store_true", help="Conservar los tratamientos de luz y bienvenida")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--place", type=Path, help="Partir de una copia XML local .rbxlx")
    source.add_argument("--design", help="Generar la base con produce desde un diseño JSON o Markdown")
    source.add_argument("--query", help="Generar la base con produce desde un objetivo breve")
    for k in ALL_SLOTS[1:]:
        variant = p.add_mutually_exclusive_group()
        variant.add_argument("--" + k + "-place", type=Path, help="Usar un XML para " + k.upper())
        variant.add_argument("--" + k + "-design", help="Compilar otro diseño para " + k.upper())
    p.add_argument("--contract", type=Path, help="Contrato común de componentes JSON")
    p.add_argument("--title", help="Nombre para las variantes visuales")
    def common(parser):
        size = parser.add_mutually_exclusive_group()
        size.add_argument("--count", choices=("3", "4", "5", "6", "auto"),
                          help="De tres a seis juegos. auto ajusta según carga de CPU y memoria libre")
        size.add_argument("--four", action="store_true", help="Añadir D local y aceptar RoPilot en esa plaza")
        parser.add_argument("--mode", choices=("eco", "hybrid", "competitive", "custom"), default="eco")
        parser.add_argument("--provider", choices=PROVIDERS, action="append")
        parser.add_argument("--forgegui-icon", metavar="MODULO", help="Icono local verificado para el HUD de C")
        parser.add_argument("--git", action="store_true", help="Activar el historial Git local aislado")
        parser.add_argument("--private", action="store_true")
        parser.add_argument("--no-extra-cost", action="store_true")
    common(p)
    p = add("auto", "Crear y fusionar de tres a seis juegos completos y comprobar la entrega")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--design", help="Diseño JSON o Markdown")
    source.add_argument("--query", help="Idea breve para un diseño provisional")
    common(p)
    from . import equip18
    equip18.options(p)
    p.add_argument("--clients", type=int, choices=range(2, 9),
                   help="Clientes simulados en Lune. Por defecto, los del diseño multijugador hasta ocho.")
    equip18.options(add("equip", "Añadir perfiles y panel de equipo a las copias locales verificadas"))
    p.add_argument("--threshold", type=int, help="Mejora mínima para cambiar una pieza de A")
    p.set_defaults(complete=True, classic=False, title=None, place=None, b_place=None, b_design=None,
                   c_place=None, c_design=None, d_place=None, d_design=None, contract=None, auto_fix=True, pick=[])
    check = add("multiplayer", "Simular clientes sobre las reglas locales con Lune")
    check.add_argument("--clients", type=int, choices=range(2, 9), default=2)
    add("checkout", "Exportar copias editables de las variantes sin mover las ramas")
    add("privacy", "Clasificar componentes localmente sin imprimir el contenido protegido")
    add("status", "Ver procedencia, ubicaciones y huellas")
    p = add("import", "Sustituir una alternativa por un XML local sin ejecutarlo")
    p.add_argument("slot", choices=ALL_SLOTS[1:])
    p.add_argument("place", type=Path)
    from . import contract16
    contract16.register(add)
    from . import adapter23
    adapter23.register(add)
    from . import evaluation23
    evaluation23.register(add)
    from . import round23
    round23.register(add)
    add("snapshot", "Activar y actualizar las ramas locales del experimento")
    p = add("history", "Consultar una rama del experimento")
    p.add_argument("slot", choices=(*ALL_SLOTS, "final", "base"))
    p = add("restore", "Restaurar una variante B a F, o recuperar una copia independiente de A o final")
    p.add_argument("slot", choices=(*ALL_SLOTS, "final", "base"))
    p.add_argument("commit", help="SHA completo del historial local")
    from . import evidence16
    evidence16.register(add)
    from . import playtest19
    playtest19.register(add)
    from . import licenses19
    licenses19.register(add)
    from . import compare16
    compare16.register(add)
    from . import fusion16
    fusion16.register(add)
    from . import provider16
    provider16.register(add)
