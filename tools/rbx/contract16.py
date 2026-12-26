"""Contratos de intercambio y revisión por huella. No hay fusión textual de scripts."""
import re

from . import gameplan as gp, parts16, styling16, variants16 as v


def default(base):
    gui = "StarterGui"
    if gui in parts16.index(base):
        gui += "/" + styling16.PANEL
    return {"schema": 1, "components": {"luz": {"path": "Lighting"}, "entrada": {"path": gui}}}


def discover(doc, indexes):
    """Extender el contrato sin cambiar grupos ni mover sus protecciones."""
    rows = dict(doc["components"])
    base = indexes["a"]
    taken = {entry["path"].casefold() + "/" for entry in rows.values()}
    containers = {"Workspace", "ServerScriptService", "StarterGui", "StarterPlayer",
                  "ServerStorage", "ReplicatedStorage", "StarterPlayerScripts", "StarterCharacterScripts"}
    alternatives = [table for slot, table in indexes.items() if slot != "a"]
    paths = sorted(set().union(*alternatives), key=lambda s: (s.count("/"), s))
    for path in paths:
        prefix = path.casefold() + "/"
        old = base.get(path)
        if "/" in path and path.rpartition("/")[0] not in base:
            continue
        if any(prefix.startswith(p) or p.startswith(prefix) for p in taken):
            continue
        changed = [idx[path] for idx in alternatives if path in idx and idx[path] != old]
        if not changed:
            continue
        if old and (old["class"] in containers or (old["class"] not in ("Model","ScreenGui")
                and all(item["direct_sha256"] == old["direct_sha256"] for item in changed))):
            continue
        label = re.sub("[^a-z0-9]+","-",path.split("/")[-1].lower()).strip("-")[:23] or "objeto"
        name = "parte-" + label + "-" + gp.digest(path)[:8]
        v.require(len(rows) < 48 and name not in rows,
                  "Demasiadas diferencias. Limita la selección con un contrato explícito.")
        rows[name] = dict(path=path)
        taken.add(prefix)
    return validate(dict(schema=1, components=rows), indexes)


def _path(value):
    return (isinstance(value, str) and 0 < len(value) <= 1024 and value.isprintable()
            and all(p and p == p.strip() and p not in (".", "..") and "\\" not in p for p in value.split("/")))


def validate(doc, indexes):
    v.require(isinstance(doc, dict) and set(doc) == {"schema", "components"} and doc["schema"] == 1,
              "Contrato de variantes desconocido.")
    rows = doc["components"]
    v.require(isinstance(rows, dict) and 1 <= len(rows) <= 48, "Declara entre 1 y 48 componentes.")
    paths = []
    for key, item in rows.items():
        v.require(re.fullmatch("[a-z][a-z0-9-]{0,39}", key) and isinstance(item, dict) and
                  not set(item) - {"path", "requires", "group", "keep", "expects", "target"},
                  "ID o propiedad de componente inválidos.")
        path = item.get("path")
        v.require(_path(path) and any(path in idx for idx in indexes.values()),
                  "Ruta ausente o ambigua en todas las versiones · " + key)
        prefix = path.casefold() + "/"
        v.require(not any(prefix.startswith(p) or p.startswith(prefix) for p in paths),
                  "No mezcles padres con hijos ni repitas componentes.")
        paths.append(prefix)
        deps = item.get("requires", [])
        group = item.get("group", "")
        expects = item.get("expects", {})
        v.require(isinstance(deps, list) and all(isinstance(d, str) and d in rows and d != key for d in deps)
                  and len(set(deps)) == len(deps) and isinstance(group, str) and
                  (not group or re.fullmatch("[a-z][a-z0-9-]{0,39}", group))
                  and type(item.get("keep", False)) is bool and type(item.get("target", 80)) is int
                  and 0 <= item.get("target", 80) <= 100, "Dependencia, grupo, protección o meta inválidos.")
        v.require(isinstance(expects, dict) and len(expects) <= 48 and
                  all(_path(p) and isinstance(c, str) and re.fullmatch("[A-Za-z_][a-zA-Z0-9_]*", c)
                      for p,c in expects.items()), "Interfaz esperada inválida.")
    pending = set(rows)
    while pending:
        free = {k for k in pending if not pending.intersection(rows[k].get("requires", []))}
        v.require(free, "Hay un ciclo de dependencias. Usa un grupo para piezas indivisibles.")
        pending -= free
    return doc


def matrices(folder, state):
    raw = v.slots(folder, state)
    idx = {k: parts16.index(p) for k, p in raw.items()}
    doc = state.get("contract") or default(raw["a"])
    return raw, idx, validate(doc, idx)


def token(state, key, slot, digest):
    return gp.digest([state["base"], state["slots"][slot]["sha256"], state["contract"], key, slot, digest])


def guards(state, raw, idx, key, slot):
    if slot == "a":
        return []
    item = state["contract"]["components"][key]
    path = item["path"]
    base = idx["a"].get(path)
    row = idx[slot].get(path)
    if not row:
        return ["No existe una ruta inequívoca."]
    if base == row:
        return []
    problems = []
    if item.get("keep"):
        problems.append("El contrato conserva la pieza de A.")
    if base and row["class"] != base["class"]:
        problems.append("Clase diferente a la base.")
    if "/" in path and path.rpartition("/")[0] not in idx["a"]:
        problems.append("No existe un padre inequívoco en A.")
    if (path.split("/")[0] in ("ServerScriptService", "ServerStorage") or
            row["sensitive"] or (base and base["sensitive"])):
        from . import triple17
        if triple17.assessment(state, key, slot, row["sha256"]) is not None:
            return problems
        expected = token(state, key, slot, row["sha256"])
        if state.get("reviews", {}).get(slot, {}).get(key) != expected:
            problems.append("Se necesita revisión explícita de código, servidor o comunicaciones.")
    return problems


def require_shape(doc, selection, output):
    groups = {}
    for key, item in doc["components"].items():
        source = selection[key]
        group = item.get("group")
        if group:
            v.require(groups.setdefault(group, source) == source, "El grupo exige una misma variante · " + group)
        if item["path"] not in output:
            v.require(source == "a", "Falta una pieza seleccionada · " + key)
            continue
        for dep in item.get("requires", []):
            v.require(doc["components"][dep]["path"] in output, "Dependencia ausente · " + dep)
        for path, kind in item.get("expects", {}).items():
            v.require(output.get(path, {}).get("class") == kind, "Interfaz incompatible · " + path)


def register(add):
    from pathlib import Path
    p = add("contract", "Inspeccionar rutas o instalar un contrato de componentes JSON")
    choice = p.add_mutually_exclusive_group()
    choice.add_argument("--file", type=Path)
    choice.add_argument("--discover", action="store_true", help="Agregar las diferencias detectables al contrato")
    p.add_argument("--paths", action="store_true", help="Listar también las rutas seleccionables")
    p = add("review", "Registrar la revisión humana de una pieza exacta")
    p.add_argument("slot", choices=v.ALL_SLOTS[1:])
    p.add_argument("component")
    p.add_argument("--sha256", required=True, help="Huella del componente en variants contract")
    p.add_argument("--reviewed", action="store_true", required=True)


def run(folder, state, args):
    raw = v.slots(folder, state)
    idx = {k: parts16.index(p) for k, p in raw.items()}
    if args.variant_action == "contract" and (args.file or args.discover):
        doc = discover(state["contract"],idx) if args.discover else validate(v.read_json(args.file, 262144), idx)
        if doc != state.get("contract"):
            state.update(contract=doc, reviews={}, evidence={})
            state["slots"].pop("final", None)
            state.get("git", {}).pop("final", None)
            v.save(folder, state)
    if args.variant_action == "review":
        path = state["contract"]["components"][args.component]["path"]
        digest = idx[args.slot][path]["sha256"]
        v.require(args.reviewed and digest == args.sha256, "La pieza cambió. Vuelve a revisar su contenido.")
        state.setdefault("reviews", {}).setdefault(args.slot, {})[args.component] = token(
            state, args.component, args.slot, digest)
        v.save(folder, state)
        return dict(reviewed=args.component, slot=args.slot, sha256=digest, published=False)
    doc = state["contract"]
    rows = {key: {k: dict(idx[k].get(row["path"], {}), blocked=guards(state,raw,idx,key,k))
                  for k in v.keys(state)} for key, row in doc["components"].items()}
    result = dict(contract=doc, components=rows)
    if args.paths:
        result["paths"] = {s: sorted(items) for s, items in idx.items()}
    return result
