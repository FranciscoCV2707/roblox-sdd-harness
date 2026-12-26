"""Intercambio por plantilla pública. Ningún nodo del lugar de origen se serializa al preparar."""
from xml.etree import ElementTree as ET

from . import parts16, privacy19, rebirthxml as xml, styling16

SERVICES = {"ServerScriptService", "ReplicatedStorage", "StarterGui", "Lighting", "Workspace",
            "StarterPlayer", "ReplicatedFirst", "SoundService"}
KINDS = SERVICES | xml.SCRIPTS | {
    "Model", "Folder", "Part", "MeshPart", "ScreenGui", "Frame", "TextLabel", "TextButton",
    "CanvasGroup", "ImageLabel", "ImageButton", "StarterPlayerScripts", "StarterCharacterScripts",
    "ScrollingFrame", "SurfaceGui", "BillboardGui", "Sky", "Atmosphere", "ColorCorrectionEffect",
}
# Nombres convencionales del contrato público del generador. Todo nombre propio recibe un alias.
KNOWN = {
    "ServerScriptService/Server", "StarterPlayer/StarterPlayerScripts",
    "StarterPlayer/StarterPlayerScripts/Client", "StarterGui/EntradaVariantes",
    "ServerScriptService/Server/Rules", "ServerScriptService/Server/Scenery",
    "ServerScriptService/Server/Art", "StarterPlayer/StarterPlayerScripts/Client/Interface",
    "StarterPlayer/StarterPlayerScripts/Client/HUD",
}
HINTS = {
    "Scenery": "build, station, queue, stage, hunter",
    "Art": "decorate",
    "Rules": "new, act, variantRule. Pide al responsable las firmas públicas de su modalidad.",
}
REDACT = {"Name", "Source", "LinkedSource", "ScriptGuid", "UniqueId", "HistoryId", "Tags",
          "Attributes", "AttributesSerialize", "SourceAssetId", "Capabilities", "DefinesCapabilities"}


def _require(value):
    if not value:
        raise ValueError("Objetivo ausente, protegido, no compatible o ambiguo. Revisa el contrato local.")


def _skeleton(raw, targets):
    _require(isinstance(targets, list) and 1 <= len(targets) <= 48)
    source = parts16._Place(raw)
    root = ET.Element("roblox", version="4")
    nodes, aliases = {"": root}, {"": ""}
    for path in targets:
        _require(isinstance(path, str) and path and path.split("/")[0] in SERVICES
                 and (path in source.rows or path in SERVICES)
                 and (path not in SERVICES or path in {"Lighting", "StarterGui", "Workspace", "SoundService"}))
        _require(sum((other + "/").casefold().startswith((path + "/").casefold()) for other in targets) == 1)
        key = ""
        for name in path.split("/"):
            parent = key
            key = f"{parent}/{name}" if parent else name
            if key in nodes:
                continue
            kind = source.rows[key]["class"] if key in source.rows else key
            _require(kind in KINDS and (parent or name == kind))
            label = name if not parent or key in KNOWN else f"Pieza{len(nodes)}"
            node = ET.SubElement(nodes[parent], "Item", {"class": kind, "referent": f"RBX{len(nodes):032X}"})
            styling16.prop(node, "string", "Name", label)
            nodes[key] = node
            aliases[key] = f"{aliases[parent]}/{label}" if parent else label
        kind = nodes[path].get("class")
        if kind in xml.SCRIPTS:
            hint = HINTS.get(path.split("/")[-1], "") if path in KNOWN else ""
            body = "-- Plantilla aislada. Escribe aquí la nueva propuesta. " + hint + "\n"
            styling16.prop(nodes[path], "string", "Source", body + ("return {}\n" if kind == "ModuleScript" else ""))
        elif kind == "Lighting":
            styling16.prop(nodes[path], "float", "Brightness", 2.2)
    return ET.tostring(root, encoding="utf-8"), {key: aliases[key] for key in targets}


def prepare(root, raw, targets):
    components = {str(i): {"path": path} for i, path in enumerate(targets)}
    report = privacy19.report(root, raw, components)
    if report["secret_findings"]:
        raise ValueError("El lugar contiene posibles credenciales o datos personales. Revisa el informe local.")
    if any("protected" in row["reasons"] for row in report["components"].values()):
        raise ValueError("La política local protege el objetivo. Prepara un componente independiente.")
    template, aliases = _skeleton(raw, targets)
    privacy19.check(root, template.decode("utf-8"), template=True)
    paths = "\n".join("- " + path for path in aliases.values())
    notice = ("Edita solo los destinos de esta plantilla aislada. Conserva sus nombres y clases.\n"
              "En scripts reemplaza solo la fuente. En otros objetos añade hijos nuevos o ajusta propiedades.\n"
              + paths + "\n")
    return template, notice, report


def _properties(item):
    props = item.find("Properties")
    return props if props is not None else ET.SubElement(item, "Properties")


def _source(original, placeholder, returned):
    def read(item):
        source = xml._item(item)[2].get("Source")
        _require(source is not None and source.tag in {"string", "ProtectedString"}
                 and not len(source) and (source.text or "").strip())
        return source.text

    text = read(returned)
    if text == read(placeholder):
        return
    _require(not returned.findall("Item"))
    linked = xml._item(original)[2].get("LinkedSource")
    _require(linked is None or not "".join(linked.itertext()).strip())
    styling16.prop(original, "string", "Source", text)


def _visual(original, placeholder, returned):
    # Nombres y datos omitidos en la plantilla no se borran al recibir el resultado.
    initial = xml._item(placeholder)[2]
    existing = xml._item(original)[2]
    props = _properties(original)
    for key, prop in xml._item(returned)[2].items():
        if key in REDACT or key in initial and xml._shape(initial[key]) == xml._shape(prop):
            continue
        _require(not any(n.tag in ("Ref", "Object", "object", "SharedString") for n in prop.iter()))
        if key in existing:
            _require(prop.tag == existing[key].tag)
            props.remove(existing[key])
        props.append(prop)
    names = {xml._item(it)[1].casefold() for it in original.findall("Item")}
    for child in returned.findall("Item"):
        # Un hijo nuevo no puede pisar un elemento oculto ni enlazar objetos privados por referent.
        name = xml._item(child)[1].casefold()
        _require(name not in names and not any(
            n.tag in ("Ref", "Object", "object") and (n.text or "").strip() not in parts16.NULL or
            n.tag == "SharedString" for n in child.iter()))
        names.add(name)
        for item in child.iter("Item"):
            item.attrib.pop("referent", None)
        original.append(child)


def restore(original, raw, targets, digest):
    """Reproducir la plantilla desde la base verificada. Ignorar todo lo ajeno al encargo."""
    from . import toolchain as tc
    template, aliases = _skeleton(original, targets)
    _require(tc.sha(template) == digest)
    base, before, after = map(parts16._Place, (original, template, raw))
    for path, alias in aliases.items():
        _require(alias in after.rows and after.rows[alias]["class"] == before.rows[alias]["class"])
        if before.rows[alias] == after.rows[alias]:
            continue
        if path not in base.named:
            _require(path in SERVICES and path.casefold() not in base.occupied)
            base.named[path] = ET.SubElement(base.root, "Item", {"class": path})
            styling16.prop(base.named[path], "string", "Name", path)
        update = _source if before.rows[alias]["class"] in xml.SCRIPTS else _visual
        update(base.named[path], before.named[alias], after.named[alias])
    candidate = ET.tostring(base.root, encoding="utf-8").replace(b"\r", b"&#13;")
    rows = parts16.index(candidate)
    changed = [path for path in targets if rows.get(path) != base.rows.get(path)]
    if not changed:
        return original, []
    return parts16.merge(original, {p: (candidate, rows[p]["sha256"]) for p in changed}), sorted(changed)
