"""De tres a seis proyectos desde un diseño. Los archivos idénticos se almacenan una sola vez."""
from copy import deepcopy

from . import (build17, contract16, gameplan as gp, hud17, layers23, layout17, mechanics17, parts16,
               rebirthxml, source17, toolchain as tc, variants16 as v)

MODULES = {"mapa":layout17, "mecanicas":mechanics17, "interfaz":hud17}


def component_names(state):
    """El expediente antiguo carece de expanded y conserva sus tres componentes."""
    if (state.get("complete") or {}).get("expanded") is True:
        return (*MODULES, *layers23.TARGETS)
    return tuple(MODULES)


def _targets(family, expanded):
    base = build17.TARGETS[family]
    return {**base, **layers23.TARGETS} if expanded else base


def contract(family, expanded=False):
    doc = build17.contract(family)
    if expanded:
        doc["components"].update({k: {"path": build17.logical(path)} for k, path in layers23.TARGETS.items()})
    return doc


def _original_contract(state):
    data = state.get("complete") or {}
    family = data.get("family")
    return (family in build17.TARGETS and type(data.get("expanded", False)) is bool
            and state.get("contract") == contract(family, data.get("expanded", False)))


def _badge(source, family, row, icon):
    row["asset"] = dict(module=icon["module"], sha256=icon["sha256"], rights="pending")
    return hud17.badge(source, family, icon["uri"])


def _icon_origin(record, icon, batch):
    record["forgegui_icon"] = icon["module"]
    record["icon_origin"] = dict(icon, provider="forgegui", request=batch["request_id"], rights="pending")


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


def candidate(project, slot, icon=None, *, expanded=False):
    files = wire(project)
    entries = {}
    sources = project.sources
    for part, name in _targets(project.family, expanded).items():
        if part in MODULES:
            updates, row = MODULES[part].render(project.family, slot, sources, project.spec)
        else:
            v.require(name not in files, "Ya existe una fuente en la ruta reservada · " + name)
            source, row = layers23.render(project.family, slot, part)
            updates = {name: source}
        v.require(set(updates) == {name} and type(row["score"]) in (int,float) and 0 <= row["score"] <= 100
                  and row["name"] and row["metrics"] and row["reasons"], "Propuesta incompleta · " + part)
        if icon and part == "interfaz" and slot == "c":
            updates[name] = _badge(updates[name], project.family, row, icon)
        files[name] = updates[name].encode()
        entries[part] = dict(row, source=name, source_sha256=tc.sha(files[name]))
    simulation = build17.simulate(project, files[source17.RULES])
    raw, checks = build17.build(files)
    idx = parts16.index(raw)
    for key, detail in entries.items():
        path = build17.logical(detail["source"])
        detail.update(path=path, sha256=idx[path]["sha256"])
    return raw, files, dict(parts=entries, simulation=simulation, checks=checks, sha256=tc.sha(raw))


def generate(stage, design, query, icon_name=None, four=False, *, active=None, expanded=False, factory=None):
    from . import provider16
    icon, batch = provider16.verified_icon(icon_name) if icon_name is not None else (None, None)
    project = source17.capture(design, query)
    doc = contract(project.family, expanded)
    candidates, slots, indexes = {}, {}, {}
    targets = set(_targets(project.family, expanded).values())
    common = None
    active = active or (v.ALL_SLOTS[:4] if four else v.SLOTS)
    for slot in active:
        raw, files, row = (factory or candidate)(project, slot, icon, expanded=expanded)
        hashes = {k:v.store(stage, data, ".bin") for k,data in files.items()}
        other = {k:h for k,h in hashes.items() if k not in targets}
        if common is None:
            common = other
        v.require(other == common, "Las versiones no comparten el mismo núcleo.")
        slots[slot] = v.snapshot(stage, raw, "complete")
        indexes[slot] = parts16.index(raw)
        candidates[slot] = dict(row, files=hashes)
    contract16.validate(doc, indexes)
    for key in doc["components"]:
        v.require(len({r["parts"][key]["sha256"] for r in candidates.values()}) == len(active),
                  "Se repitió una propuesta para " + key)
    spec = project.spec
    record = dict(version=tc.VERSION, family=project.family, forgegui_icon=icon_name, game=spec["id"], title=spec["title"],
                  seed=spec["seed"], original=v.store(stage, project.original), design_sha256=gp.digest(spec),
                  contract_sha256=gp.digest(doc), candidates=candidates,
                  scope=project.scope, provisional=bool(query or spec.get("provisional")), pending=project.contract.get("tasks", []))
    from . import multiplayer18
    record["scenario"] = multiplayer18.scenario(project)
    if expanded:
        record["expanded"] = True
    if icon:
        _icon_origin(record, icon, batch)
    return slots, doc, record


def assessment(state, key, slot, digest):
    """La excepción de revisión solo corresponde al módulo local exacto, en el contrato original."""
    data = state.get("complete")
    row = state["slots"][slot]
    if not data or key not in component_names(state) or row.get("origin") != "complete" or not digest:
        return None
    candidate = data["candidates"].get(slot)
    if not candidate:
        return None
    part = candidate["parts"].get(key)
    if not part or (data.get("expanded") and (not _original_contract(state)
            or part.get("source") != _targets(data["family"], True)[key])):
        return None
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


def local_projects(state, selection=None):
    """Comprueba solo los proyectos necesarios si hay una selección. A aporta siempre el núcleo."""
    data = state.get("complete")
    if not data or gp.digest(state["contract"]) != data["contract_sha256"]:
        return False
    if data.get("expanded") and not _original_contract(state):
        return False
    keys = set(v.keys(state))
    if set(data["candidates"]) != keys:
        return False
    if selection is not None:
        if set(selection) != set(component_names(state)) or not set(selection.values()) <= keys:
            return False
        keys = {"a", *selection.values()}
    return all(state["slots"][k]["origin"] == "complete"
               and state["slots"][k]["sha256"] == data["candidates"][k]["sha256"] for k in keys)


def files_for(folder, state, selection):
    v.require(local_projects(state, selection),
              "La mezcla contiene ediciones externas. Conserva los XML y revisa sus fuentes.")
    data = state["complete"]
    candidates = data["candidates"]
    hashes = dict(candidates["a"]["files"])
    for key, path in _targets(data["family"], data.get("expanded") is True).items():
        hashes[path] = candidates[selection[key]]["files"][path]
    files = {}
    for name, digest in hashes.items():
        path = v.file(folder, digest, ".bin")
        v.require(path.is_file() and path.stat().st_size <= 32*1024**2, "Falta una fuente del proyecto.")
        files[name] = path.read_bytes()
        v.require(tc.sha(files[name]) == digest, "La fuente cambió durante la fusión · " + name)
    return files


def can_validate(state):
    """Solo las rutas de la plantilla local, sin rutas aportadas por el proveedor."""
    return (_original_contract(state)
            and state.get("base") == state["slots"]["a"]["sha256"]
            and local_projects(state, dict.fromkeys(component_names(state), "a")))


def attach_icon(folder, state, icon, batch):
    """Recompilar solo C con un PNG enlazado. Las reglas conservan el ensayo de la misma fuente."""
    plan = dict.fromkeys(component_names(state), "c")
    v.require(can_validate(state) and local_projects(state, plan),
              "Se requiere la variante C local intacta y su contrato original.")
    updated = deepcopy(state)
    data = updated["complete"]
    row = data["candidates"]["c"]
    detail = row["parts"]["interfaz"]
    v.require(not data.get("forgegui_icon") and "icon_origin" not in data and "asset" not in detail,
              "C ya contiene un icono. Crea otro experimento para compararlo.")
    original = v.content(folder, row["sha256"])
    before = parts16.index(original)
    for key, spec in state["contract"]["components"].items():
        digest = before.get(spec["path"], {}).get("sha256")
        v.require(assessment(state, key, "c", digest), "Cambió una pieza local de C · " + key)
    files = files_for(folder, state, plan)
    build17.inspect_sources(original, files)
    name = build17.TARGETS[data["family"]]["interfaz"]
    path = build17.logical(name)
    code = files[name].decode("utf8")
    v.require("local badge17 =" not in code, "C ya contiene un icono en el menú.")
    files[name] = _badge(code, data["family"], detail, icon).encode()
    raw, checks = build17.build(files)
    index = parts16.index(raw)
    hud_hash = index[path]["sha256"]
    patched = parts16.merge(original, {path:(raw, hud_hash)})
    v.require(parts16.index(patched) == index and hud_hash != before[path]["sha256"],
              "La compilación cambió elementos ajenos al HUD de C.")
    row["files"][name] = v.store(folder, files[name], ".bin")
    detail.update(source_sha256=row["files"][name], sha256=hud_hash)
    row.update(sha256=tc.sha(raw), checks=checks)
    _icon_origin(data, icon, batch)
    updated.pop("integrations", None)
    result = v.replace(folder, updated, "c", raw, "complete")
    state.clear()
    state.update(updated)
    return result


def mixed_files(folder, state, selection, raw):
    """Admitir únicamente texto de las rutas previstas, revisado para esta huella y este contrato."""
    v.require(can_validate(state) and set(selection) == set(component_names(state))
              and set(selection.values()) <= set(v.keys(state)), "La selección no corresponde al diseño.")
    files = files_for(folder, state, dict.fromkeys(component_names(state), "a"))
    sources = rebirthxml.scripts(raw)
    result = parts16.index(raw)
    targets = _targets(state["complete"]["family"], state["complete"].get("expanded") is True)
    originals = {k:v.content(folder, state["slots"][k]["sha256"]) for k in {"a", *selection.values()}}
    idx = {k:parts16.index(blob) for k,blob in originals.items()}
    for key, slot in selection.items():
        name = targets[key]
        path = build17.logical(name)
        blocked = contract16.guards(state, originals, idx, key, slot)
        v.require(not blocked, " ".join(blocked))
        v.require(path in sources and sources[path].strip() and result[path] == idx[slot].get(path),
                  "Falta la fuente local o difiere del componente revisado · " + key)
        v.require(not any(line.lstrip().startswith("--!nocheck") for line in sources[path].splitlines()),
                  "No se admite omitir el análisis de tipos · " + key)
        files[name] = sources[path].encode("utf8")
    return files


def sources_digest(files):
    return gp.digest({k:tc.sha(value) for k,value in files.items()})


def _rebuild(raw, files):
    """La composición de XML y el proyecto de fuentes deben reconstruir el mismo árbol."""
    build17.inspect_sources(raw, files)
    built, checks = build17.build(files)
    v.require(parts16.index(built) == parts16.index(raw),
              "El árbol de Rojo no coincide con el resultado de la fusión.")
    return dict(typechecked=checks["typechecked"], compiled=checks["compiled"], tree_verified=True,
                source_sha256=sources_digest(files))


def validate_mixed(folder, state, selection, raw):
    """Rojo y análisis estático. No se ejecutan las fuentes externas ni se heredan ensayos anteriores."""
    external = sorted(k for k in set(selection.values()) if k in v.keys(state)
                      and not local_projects(state, dict.fromkeys(component_names(state), k)))
    v.require(external, "Se esperaba una mezcla con piezas externas.")
    files = mixed_files(folder, state, selection, raw)
    # El informe de una recuperación puede salir en el ZIP. Los diagnósticos del analizador
    # pueden contener texto del tercero o rutas absolutas de la máquina donde se compiló.
    try:
        checks = _rebuild(raw, files)
    except ValueError as exc:
        if str(exc).startswith("Análisis del juego"):
            raise ValueError("Análisis de tipos fallido en la mezcla. Revisa las firmas de los módulos.") from None
        raise
    return dict(checks, simulation=None, executed=False, external_slots=external,
                place_sha256=tc.sha(raw))


def validate_final(folder, state, selection, raw):
    files = files_for(folder, state, selection)
    return dict(_rebuild(raw, files),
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
    # audit ya comprueba el paquete y los XML de las versiones actuales.
    audit = fusion16.audit(folder, state)
    v.require("bundle" in merged and audit["passed"] and audit["reproducible"],
              "No se pudo verificar la combinación y su entrega de fuentes.")
    if names:
        merged["integrations"] = equip18.run(folder, state, args)
    return dict(merged, id=state["id"], versions=initial["complete"], audit=audit,
                providers=state["providers"], billing=False, studio="pending", approved=False)
