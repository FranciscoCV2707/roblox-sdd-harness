"""Tres proyectos completos desde un único diseño. Los archivos idénticos se almacenan una sola vez."""
from . import (build17, contract16, gameplan as gp, hud17, layout17, mechanics17, parts16,
               source17, toolchain as tc, variants16 as v)

MODULES = {"mapa":layout17, "mecanicas":mechanics17, "interfaz":hud17}


def wire(project):
    """La regla la elige el servidor. El cliente solo explica la que esté activa tras la fusión."""
    files = dict(project.files)
    venue = project.family == "venue"
    main = "src/server/" + ("World" if venue else "Main") + ".server.luau"
    name = "rules" if venue else "Rules"
    original = files[main].decode("utf8").replace("\r\n","\n")
    anchor = f"local {name} = require(script.Parent.Rules)"
    v.require(original.count(anchor) == 1, "El servidor ya no tiene la conexión de reglas prevista.")
    script = original.replace(anchor, anchor + '\ngame:GetService("ReplicatedStorage"):SetAttribute("VariantRule", '
                              + name + '.variantRule)')
    if not venue:
        anchor = "\tsession.contributed = true"
        v.require(script.count(anchor) == 1, "Falta el registro de la acción de campaña.")
        script = script.replace(anchor, "\tRules.assist(s, player.Character)\n" + anchor)
    files[main] = script.encode()
    return files


def candidate(project, slot, icon=None):
    files = wire(project)
    entries = {}
    sources = project.sources
    for part, module in MODULES.items():
        name = build17.TARGETS[project.family][part]
        updates, row = module.render(project.family, slot, sources, project.spec)
        v.require(set(updates) == {name} and type(row["score"]) in (int,float) and 0 <= row["score"] <= 100
                  and row["name"] and row["metrics"] and row["reasons"], "Propuesta incompleta · " + part)
        if icon and part == "interfaz" and slot == "c":
            updates[name] = hud17.badge(updates[name], project.family, icon["uri"])
            row["asset"] = dict(module=icon["module"], sha256=icon["sha256"], rights="pending")
        files[name] = updates[name].encode()
        entries[part] = dict(row, source=name, source_sha256=tc.sha(files[name]))
    simulation = build17.simulate(project, files[source17.RULES])
    raw, checks = build17.build(files)
    idx = parts16.index(raw)
    for key, detail in entries.items():
        path = build17.logical(detail["source"])
        detail.update(path=path, sha256=idx[path]["sha256"])
    return raw, files, dict(parts=entries, simulation=simulation, checks=checks, sha256=tc.sha(raw))


def generate(stage, design, query, icon_name=None):
    from . import provider16
    icon = provider16.verified_icon(icon_name)[0] if icon_name is not None else None
    project = source17.capture(design, query)
    doc = build17.contract(project.family)
    candidates, slots, indexes = {}, {}, {}
    targets = set(build17.TARGETS[project.family].values())
    common = None
    for slot in v.SLOTS:
        raw, files, row = candidate(project, slot, icon)
        hashes = {k:v.store(stage, data, ".bin") for k,data in files.items()}
        other = {k:h for k,h in hashes.items() if k not in targets}
        if common is None:
            common = other
        v.require(other == common, "Las versiones no comparten el mismo núcleo.")
        slots[slot] = v.snapshot(stage, raw, "complete")
        indexes[slot] = parts16.index(raw)
        candidates[slot] = dict(row, files=hashes)
    contract16.validate(doc, indexes)
    for key in MODULES:
        v.require(len({r["parts"][key]["sha256"] for r in candidates.values()}) == 3,
                  "No se generaron tres propuestas diferentes para " + key)
    spec = project.spec
    record = dict(version=tc.VERSION, family=project.family, forgegui_icon=icon_name, game=spec["id"], title=spec["title"],
                  seed=spec["seed"], original=v.store(stage, project.original), design_sha256=gp.digest(spec),
                  contract_sha256=gp.digest(doc), candidates=candidates,
                  scope=project.scope, provisional=bool(query or spec.get("provisional")), pending=project.contract.get("tasks", []))
    from . import multiplayer18
    record["scenario"] = multiplayer18.scenario(project)
    return slots, doc, record


def assessment(state, key, slot, digest):
    """La excepción de revisión solo corresponde al módulo local exacto, en el contrato original."""
    data = state.get("complete")
    row = state["slots"][slot]
    if not data or key not in MODULES or row.get("origin") != "complete" or not digest:
        return None
    candidate = data["candidates"][slot]
    part = candidate["parts"][key]
    if (candidate["sha256"] != row["sha256"] or part["sha256"] != digest
            or data["contract_sha256"] != gp.digest(state["contract"])
            or part["path"] != state["contract"]["components"][key]["path"]
            or candidate["files"][part["source"]] != part["source_sha256"]):
        return None
    return part


def summary(state):
    data = state.get("complete")
    if not data:
        return {}
    rows = {}
    for slot, row in data["candidates"].items():
        if state["slots"][slot]["sha256"] != row["sha256"] or state["slots"][slot]["origin"] != "complete":
            continue
        rows[slot] = dict(simulation=row["simulation"], typechecked=row["checks"]["typechecked"],
                          components={key:dict(name=item["name"],score=item["score"]) for key,item in row["parts"].items()})
    return dict(complete={**{k:item for k,item in data.items() if k not in ("candidates", "scenario")}, "candidates":rows})


def local_projects(state):
    data = state.get("complete")
    if not data or gp.digest(state["contract"]) != data["contract_sha256"]:
        return False
    return all(state["slots"][k]["origin"] == "complete"
               and state["slots"][k]["sha256"] == row["sha256"] for k,row in data["candidates"].items())


def files_for(folder, state, selection):
    v.require(local_projects(state), "La mezcla contiene ediciones externas. Conserva los XML y revisa sus fuentes.")
    data = state["complete"]
    candidates = data["candidates"]
    hashes = dict(candidates["a"]["files"])
    for key, path in build17.TARGETS[data["family"]].items():
        hashes[path] = candidates[selection[key]]["files"][path]
    files = {}
    for name, digest in hashes.items():
        path = v.file(folder, digest, ".bin")
        v.require(path.is_file() and path.stat().st_size <= 32*1024**2, "Falta una fuente del proyecto.")
        files[name] = path.read_bytes()
        v.require(tc.sha(files[name]) == digest, "La fuente cambió durante la fusión · " + name)
    return files


def validate_final(folder, state, selection, raw):
    """La composición de XML y el proyecto de fuentes deben reconstruir el mismo árbol."""
    files = files_for(folder, state, selection)
    build17.inspect_sources(raw, files)
    built, checks = build17.build(files)
    v.require(parts16.index(built) == parts16.index(raw),
              "El árbol de Rojo no coincide con el resultado de la fusión.")
    return dict(typechecked=checks["typechecked"], compiled=checks["compiled"], tree_verified=True,
                source_sha256=gp.digest({k:tc.sha(value) for k,value in files.items()}),
                simulation=state["complete"]["candidates"][selection["mecanicas"]]["simulation"])


def automatic(folder, args):
    from . import fusion16
    v.require(args.threshold is None or 0 <= args.threshold <= 100, "Usa un umbral entre 0 y 100.")
    from . import equip18, packages18
    names = equip18.selected(args)
    if names:
        packages18.sources(names)
    initial = v.generate(folder, args)
    state = v.load(folder)
    merged = fusion16.run(folder, state, args)
    audit = fusion16.audit(folder, state)
    v.require(audit["passed"] and audit["reproducible"], "No se pudo verificar la combinación.")
    from . import delivery17
    delivery17.validate(folder, state)
    if names:
        merged["integrations"] = equip18.run(folder, state, args)
    return dict(merged, id=state["id"], versions=initial["complete"], audit=audit,
                providers=state["providers"], billing=False, studio="pending", approved=False)
