"""Adaptar subárboles de un lugar XML al contrato de A. No reescribe ni ejecuta Luau."""
from pathlib import Path
from xml.etree import ElementTree as ET

from . import contract16, fusion16, gameplan as gp, licenses19, parts16, rebirthxml, variants16 as v


def register(add):
    p = add("adapt", "Probar un mapa de rutas del donante sobre A y guardarlo en la misma alternativa")
    p.add_argument("slot", choices=v.ALL_SLOTS[1:])
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--template", action="store_true", help="Imprimir un plan vacío con las huellas actuales")
    group.add_argument("--file", type=Path, help="Plan JSON con mapping de componente a ruta de origen")
    p.add_argument("--apply", action="store_true", help="Reemplazar el donante tras registrar sus licencias")


def template(state, slot):
    row = state["slots"][slot]
    return dict(schema=1, experiment=state["id"], slot=slot, base_sha256=state["base"],
                donor_sha256=row["sha256"], contract_sha256=gp.digest(state["contract"]),
                provenance_sha256=gp.digest(row), mapping={})


def _routes(plan, state, slot, indexes):
    expected = template(state, slot)
    v.require(isinstance(plan, dict) and type(plan.get("schema")) is int and
              dict(plan, mapping={}) == expected, "Plan desactualizado o ajeno. Vuelve a ejecutar adapt --template.")
    mapping, rows = plan.get("mapping"), state["contract"]["components"]
    v.require(isinstance(mapping, dict) and mapping and mapping.keys() <= rows.keys(),
              "Indica un mapping no vacío con IDs del contrato.")
    taken, routes = [], {}
    for key in sorted(mapping):
        item = rows[key]
        src, dst = mapping[key], item["path"]
        v.require(not item.get("keep"), "A conserva esta pieza · " + key)
        v.require(contract16._path(src) and src in indexes[slot], "Ruta donante ausente o ambigua · " + key)
        v.require(dst in indexes["a"] and indexes[slot][src]["class"] == indexes["a"][dst]["class"],
                  "Destino ausente en A o clase incompatible · " + key)
        prefix = src.casefold() + "/"
        v.require(not any(prefix.startswith(other) or other.startswith(prefix) for other in taken),
                  "No dupliques el origen ni lo mezcles con sus descendientes.")
        taken.append(prefix)
        routes[src] = dst
    return routes


def _rename(node, name):
    props = node.find("Properties")
    if props is None:
        props = ET.Element("Properties")
        node.insert(0, props)
    prop = props.find("string[@name='Name']")
    if prop is None:
        prop = ET.SubElement(props, "string", name="Name")
    prop.text = name


def _project(raw, routes, base):
    """Crear un donante transitorio. Solo las ramas explícitas comparten su espacio de referents."""
    donor = parts16._Place(raw)
    selected = {node for src in routes for node in donor.named[src].iter("Item")}
    for node in selected:
        v.require(donor.keys[node] in donor.named, "Hay nombres ambiguos dentro del origen.")
        kind, _, props = rebirthxml._item(node)
        linked = props.get("LinkedSource")
        v.require(kind != "PackageLink" and (linked is None or not "".join(linked.itertext()).strip()),
                  "Usa fuentes locales sin paquetes ni enlaces externos.")
        if kind in rebirthxml.SCRIPTS:
            source = props.get("Source")
            v.require(source is not None and source.tag in ("string", "ProtectedString") and not len(source),
                      "Falta la fuente local de un script.")
        for prop in node.findall("Properties//*"):
            v.require(prop not in donor.links or donor.links[prop] in selected,
                      "Un Ref sale de las ramas seleccionadas. Incluye su componente en mapping.")

    root = ET.Element("roblox", version="4")
    parents = {"":root}
    for src, dst in routes.items():
        parent, _, name = dst.rpartition("/")
        chain = []
        while parent not in parents:
            chain.append(parent)
            parent = parent.rpartition("/")[0]
        for path in reversed(chain):
            container = ET.SubElement(parents[parent], "Item", {"class":base[path]["class"]})
            _rename(container, path.rsplit("/", 1)[-1])
            parents[path] = container
            parent = path
        branch = donor.named[src]
        _rename(branch, name)
        parents[parent].append(branch)
    root.extend(donor.root.findall("SharedStrings"))
    stream = parts16._Output()
    ET.ElementTree(root).write(stream, encoding="utf-8")
    return stream.getvalue()


def _origins(base, donor, routes):
    # El resto del árbol procede de A. Conservar también subencargos anidados del donante.
    origins = {p:o for p,o in base.get("path_origins", {}).items()
               if not any(p == dst or p.startswith(dst + "/") for dst in routes.values())}
    prior = donor.get("path_origins", {})
    for src, dst in routes.items():
        path = src
        while path and path not in prior:
            path = path.rpartition("/")[0]
        origins[dst] = prior.get(path, donor.get("base_origin", licenses19.provenance(donor)))
        for child, origin in prior.items():
            if child.startswith(src + "/"):
                origins[dst + child[len(src):]] = origin
    return dict(base_origin=base.get("base_origin", licenses19.provenance(base)), path_origins=origins)


def run(folder, state, args):
    slot = args.slot
    v.require(slot in v.keys(state)[1:], "Elige un donante existente de B a F. A es inmutable.")
    if getattr(args, "template", False):
        v.require(not args.apply, "Para aplicar cambios indica --file.")
        return template(state, slot)
    plan = v.read_json(args.file, 262144)
    raw, indexes, doc = contract16.matrices(folder, state)
    routes = _routes(plan, state, slot, indexes)
    projected = _project(raw[slot], routes, indexes["a"])
    items = parts16.index(projected)
    selected = {dst:(projected, items[dst]["sha256"]) for dst in routes.values()}
    output = parts16.merge(raw["a"], selected)
    result = parts16.index(output)
    v.require(result != indexes["a"], "La adaptación no cambia ningún componente de A.")
    # Evitar que un contrato descubierto pierda su única ruta al sustituir el donante.
    contract16.validate(doc, {**indexes, slot:result})
    choices = {k:slot if k in plan["mapping"] else "a" for k in doc["components"]}
    contract16.require_shape(doc, choices, result)
    checks = fusion16.check(output)

    donor = state["slots"][slot]
    inv = licenses19.inventory(state, raw[slot], {}, slot)
    rights = licenses19.report(folder, state, inv)
    stamp = gp.digest(plan)
    meta = _origins(state["slots"]["a"], donor, routes)
    meta.update(donor_sha256=donor["sha256"], plan_sha256=stamp, donor_registry_sha256=rights["registry_sha256"])
    # Ninguna revisión o evaluación automática se transfiere al nuevo lugar.
    preview = dict(state, slots={**state["slots"], slot:dict(meta, origin="adapted", sha256=checks["place_sha256"])},
                   reviews={})
    blocked = {k:contract16.guards(preview, {**raw, slot:output}, {"a":indexes["a"], slot:result}, k, slot)
               for k in plan["mapping"]}
    report = dict(experiment=state["id"], slot=slot, checks=checks, original_sha256=donor["sha256"],
                  plan_sha256=stamp, donor_rights=rights["status"], blocked=blocked, applied=False,
                  approved=False, executed=False, sent=False, published=False, billing=False)
    if args.apply:
        v.require(rights["status"] == "declared",
                  "Antes de aplicar, revisa y registra los permisos del donante con variants licenses.")
        # El XML original ya está en objects. Archivar su procedencia y el plan fuera del ZIP.
        meta["receipt_sha256"] = v.store(folder, gp.encode(dict(plan=plan, donor=donor)).encode(), ".json")
        v.replace(folder, state, slot, output, "adapted", **meta)
        report.update(applied=True, receipt_sha256=meta["receipt_sha256"])
    return report
