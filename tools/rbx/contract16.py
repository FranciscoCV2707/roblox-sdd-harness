"""Contratos de intercambio y revisión por huella. No hay fusión textual de scripts."""
import re

from . import gameplan as gp, parts16, rebirthxml, styling16, variants16 as v

PROTECTED = {"Script", "ModuleScript", "LocalScript", "RemoteEvent", "RemoteFunction",
             "UnreliableRemoteEvent", "BindableEvent", "BindableFunction", "PackageLink"}


def default(base):
    gui = "StarterGui"
    if gui in parts16.index(base):
        gui += "/" + styling16.PANEL
    return {"schema": 1, "components": {"luz": {"path": "Lighting"}, "entrada": {"path": gui}}}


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
                  "Ruta ausente o ambigua en las tres versiones · " + key)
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


def _sensitive(raw, path):
    # La bienvenida generada solo se exime si su script y su clase coinciden exactamente.
    root, _ = rebirthxml._tree(raw)
    node = styling16.path_item(root, path)
    for item in node.iter("Item"):
        kind, name, props = rebirthxml._item(item)
        if kind in PROTECTED or kind.endswith("Script"):
            if (kind == "LocalScript" and name == "Mostrar" and "Source" in props
                    and props["Source"].text == styling16.WELCOME and "LinkedSource" not in props):
                continue
            return True
    return False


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
            _sensitive(raw[slot], path) or (base and _sensitive(raw["a"], path))):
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
    p.add_argument("--file", type=Path)
    p.add_argument("--paths", action="store_true", help="Listar también las rutas seleccionables")
    p = add("review", "Registrar la revisión humana de una pieza exacta")
    p.add_argument("slot", choices=("b", "c"))
    p.add_argument("component")
    p.add_argument("--sha256", required=True, help="Huella del componente en variants contract")
    p.add_argument("--reviewed", action="store_true", required=True)


def run(folder, state, args):
    raw = v.slots(folder, state)
    idx = {k: parts16.index(p) for k, p in raw.items()}
    if args.variant_action == "contract" and args.file:
        doc = validate(v.read_json(args.file, 262144), idx)
        if doc != state.get("contract"):
            state.update(contract=doc, reviews={}, evidence={})
            state["slots"].pop("final", None)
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
                  for k in v.SLOTS} for key, row in doc["components"].items()}
    result = dict(contract=doc, components=rows)
    if args.paths:
        result["paths"] = {s: sorted(items) for s, items in idx.items()}
    return result
