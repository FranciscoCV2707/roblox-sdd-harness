"""Manifiesto por compilación. La procedencia de un activo y el permiso de uso se comprueban por separado."""
from datetime import date
from pathlib import Path
import re

from . import gameplan as gp, parts16, rights, toolchain as tc, variants16 as v

SOURCE = ("origin", "module", "batch", "request", "asset_sha256", "commit", "source_slot", "origin_evidence")
DYNAMIC = re.compile(r"""(?i)rbxassetid://(?![0-9])|(?:LoadAsset|GetObjects)\s*\(\s*[^0-9\s"']|\b(?:SoundId|Image|MeshId|TextureID|AnimationId)\s*=\s*[a-z_]""")
LIMIT = 2 * 1024**2


def register(add):
    p = add("licenses", "Inventariar recursos, registrar su revisión humana o comprobar permisos")
    p.add_argument("slot", choices=(*v.ALL_SLOTS, "final"))
    p.add_argument("--init", action="store_true", help="Escribir una plantilla sin pisar una existente")
    p.add_argument("--register", type=Path, help="Registro completado con permisos y evidencias")
    p.add_argument("--reviewed", action="store_true")
    p.add_argument("--strict", action="store_true", help="Fallar si queda una revisión pendiente")


def provenance(row):
    return {key: row[key] for key in SOURCE if key in row}


def lineage(previous, row):
    """Conservar identidad de las demás piezas al aplicar encargos sucesivos sobre la misma candidata."""
    paths = row.get("paths") or ([row["path"]] if row.get("path") else [])
    if not paths:
        return
    # Una edición dirigida se injerta en la versión previa. No atribuir el resto del XML al servicio.
    row["base_origin"] = previous.get("base_origin", provenance(previous))
    origins = row["path_origins"] = dict(previous.get("path_origins", {}))
    for path in paths:
        origins[path] = provenance(row)


def _source_tree(row):
    # Guardar únicamente procedencia. Nunca importar permisos de ejecución, pruebas o revisiones.
    data = {k: row[k] for k in ("source_slot", "origin_evidence", "request", "path_origins",
                                "receipt_sha256", "donor_sha256", "plan_sha256", "donor_registry_sha256") if k in row}
    data["base_origin"] = row.get("base_origin", provenance(row))
    return data


def remember(state, slot, row):
    """Resolver el origen de los bytes aparte del canal de entrada (Git o archivo)."""
    previous = state["slots"][slot]
    lineage(previous, row)
    versions = state.setdefault("source_history", {})
    history = versions.setdefault(slot, {})
    history[previous["sha256"]] = _source_tree(previous)
    if row["origin"] not in ("git", "xml-local"):
        return
    digest = row["sha256"]
    source = history.get(digest)
    if source is None:
        # El historial Git de cada candidata también contiene la base. Una copia XML
        # puede venir de otra plaza. Evitar atribuciones arbitrarias si hay ambigüedad.
        matches = [table[digest] for table in versions.values() if digest in table]
        matches.extend(_source_tree(state["slots"][k]) for k in v.keys(state)
                       if state["slots"][k]["sha256"] == digest)
        if matches:
            v.require(all(m == matches[0] for m in matches),
                      "Este XML tiene varias procedencias. Restáuralo en su plaza original.")
            source = matches[0]
    if source:
        row.update(source)


def inventory(state, raw, selection, default="a"):
    place = parts16._Place(raw)
    assets, dynamic = {}, set()
    routes = {item["path"]: key for key, item in state["contract"]["components"].items()}
    icon = state.get("complete", {}).get("icon_origin") or {}
    components = {}

    def owner(path):
        branch = path
        while branch and branch not in routes:
            branch = branch.rpartition("/")[0]
        component = routes.get(branch)
        slot = selection.get(component, default)
        item = state["slots"][slot]
        where = item.get("base_origin", provenance(item))
        prefix = path
        while prefix:
            if prefix in item.get("path_origins", {}):
                where = item["path_origins"][prefix]
                break
            prefix = prefix.rpartition("/")[0]
        return dict(where, slot=slot, component=component)

    def record(key, digest, src):
        row = assets.setdefault(key, dict(sha256=digest, origins=[]))
        if src not in row["origins"]:
            row["origins"].append(src)
        v.require(len(assets) <= 2048, "Inventario excesivo. Divide la revisión por proyecto.")

    # El contrato solo delimita piezas intercambiables. También se conserva el
    # núcleo de A, incluso al seleccionar todos los componentes de otras plazas.
    if state.get("authors"):
        original = state["slots"][default]
        who = owner("")
        if who.get("source_slot"):
            record("author/input", original["sha256"], who)
    for path, key in routes.items():
        if path not in place.rows:
            continue
        digest = place.rows[path]["sha256"]
        src = owner(path)
        components[key] = dict(src, sha256=digest)
        # También exigir prueba de procedencia para componentes importados sin un ID remoto.
        if src["origin"] not in ("complete", "local-warm", "local-cool", "local-dusk", "local-mist", "local-dawn", "rojo", "produce"):
            record("component/" + key, digest, src)

    for item, path in place.keys.items():
        src = owner(path)
        for node in item.findall("Properties/*"):
            text = "".join(node.itertext())
            numbers = rights.ID.findall(text) + rights.NUMERIC.findall(text) + rights.PROPERTY.findall(text)
            if node.get("name") in {"Image", "SoundId", "MeshId", "TextureID", "AnimationId", "Texture"} and re.fullmatch("[1-9][0-9]{0,19}", text):
                numbers.append(text)
            if DYNAMIC.search(text):
                dynamic.add(src.get("component") or "base")
            for number in set(numbers):
                uri = "rbxassetid://" + number
                meta = src
                if src["slot"] == "c" and icon.get("uri") == uri:
                    meta = dict(src, origin="forgegui", asset_sha256=icon["sha256"],
                                module=icon["module"], batch=icon["batch"], request=icon["request"])
                record(uri, tc.sha(uri.encode()), meta)
    return dict(build_sha256=tc.sha(raw), assets=assets, components=components, dynamic=sorted(dynamic),
                contract_sha256=gp.digest(state["contract"]), base=state["base"])


def draft(inv):
    doc = rights.draft(inv["build_sha256"], inv["assets"])
    doc["inventory_sha256"] = gp.digest(inv)
    for key, row in doc["assets"].items():
        if key.startswith("rbxassetid://"):
            row["revision"] = ""
        if any(i["origin"] in v.AUTHOR_ORIGINS for i in inv["assets"][key]["origins"]):
            row.update(license="AI", model="", plan="", terms="", references="")
    return doc


def validate(inv, doc):
    v.require(isinstance(doc, dict) and doc.get("schema") == 1 and doc.get("inventory_sha256") == gp.digest(inv)
              and doc.get("build_sha256") == inv["build_sha256"] and isinstance(doc.get("assets"), dict),
              "La declaración no corresponde a esta versión y sus orígenes.")
    v.require(rights.text(doc.get("reviewed_by")) and doc.get("runtime_reviewed") is True,
              "Registra responsable y revisión en ejecución.")
    v.require(isinstance(doc.get("reviewed_on"), str), "Falta la fecha ISO de revisión.")
    date.fromisoformat(doc["reviewed_on"])
    dynamic = doc.get("declared_ids")
    v.require(isinstance(dynamic, list) and len(dynamic) <= 2048 and
              all(isinstance(key, str) and re.fullmatch("rbxassetid://[1-9][0-9]{0,19}", key) for key in dynamic),
              "Identificadores declarados inválidos.")
    v.require(not inv["dynamic"] or rights.text(doc.get("dynamic_notes")), "Justifica las cargas dinámicas.")
    inventory = dict(inv["assets"])
    for key in dynamic:
        inventory.setdefault(key, dict(sha256=tc.sha(key.encode()), origins=[dict(origin="runtime")]))
    v.require(set(inventory) == set(doc["assets"]), "Faltan fichas o hay recursos ajenos a esta versión.")
    for key, item in inventory.items():
        row = doc["assets"][key]
        error = rights.check_row(key, row, item, inventory)
        v.require(not error, f"{key} · {error}")
        if any(o["origin"] in v.AUTHOR_ORIGINS for o in item["origins"]):
            v.require(row["license"] in ("AI", "contract"), "Falta documentar la licencia del proveedor · " + key)
    return inventory


def report(folder, state, inv):
    key = gp.digest(inv)
    stamp = state.get("licenses", {}).get(key)
    entries = inv["assets"]
    if stamp:
        path = v.file(folder, stamp, ".json")
        doc = v.read_json(path, LIMIT)
        v.require(tc.file_sha(path) == stamp, "El registro de permisos cambió.")
        entries = validate(inv, doc)
    # Las identidades, enlaces de prueba y documentos privados no se copian a la entrega.
    assets = {name: dict(row, license=doc["assets"][name]["license"] if stamp else "pending")
              for name,row in entries.items()}
    return dict(inv, assets=assets, inventory_sha256=key, registry_sha256=stamp,
                status="declared" if stamp else "pending", approved=False, published=False)


def run(folder, state, args):
    v.require(args.slot in state["slots"] and not (args.init and args.register)
              and bool(args.register) == args.reviewed, "Usa una versión existente y --reviewed solo con --register.")
    item = state["slots"][args.slot]
    inv = inventory(state, v.content(folder, item["sha256"]), item.get("selection", {}),
                    "a" if args.slot == "final" else args.slot)
    key = gp.digest(inv)
    if args.register:
        doc = v.read_json(args.register, LIMIT)
        validate(inv, doc)
        data = gp.encode(doc).encode()
        v.require(len(data) <= LIMIT, "Registro demasiado grande.")
        state.setdefault("licenses", {})[key] = v.store(folder, data, ".json")
        v.save(folder, state)
    result = report(folder, state, inv)
    if args.init:
        path = gp.local(folder, "licenses/" + key + "/Registro.json")
        if not path.exists():
            tc.write(path, gp.encode(draft(inv)).encode())
        result["template"] = v.location(path)
    return result
