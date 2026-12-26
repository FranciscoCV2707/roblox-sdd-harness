"""Comparación local de exportaciones XML de Studio. Nunca ejecuta Luau ni resuelve enlaces."""
from collections import Counter
import re
import xml.etree.ElementTree as ET

from . import gameplan as gp, toolchain as tc

MAX_BYTES = 32 * 1024**2
MAX_INSTANCES = 20_000
MAX_NODES = 250_000
MAX_DEPTH = 64
MAX_CHANGES = 200
MAX_PROPERTIES = 48
SCRIPTS = {"LocalScript", "Script", "ModuleScript"}


def _need(condition, message):
    if not condition:
        raise ValueError(message)


class _Builder(ET.TreeBuilder):
    """Limitar el árbol durante el análisis, antes de construir un documento excesivo."""
    def __init__(self):
        super().__init__()
        self.depth = self.nodes = self.instances = 0

    def start(self, tag, attrs):
        self.depth += 1
        self.nodes += 1
        self.instances += tag == "Item"
        _need(self.depth <= MAX_DEPTH and self.nodes <= MAX_NODES and self.instances <= MAX_INSTANCES,
              "XML demasiado profundo o con demasiados elementos o instancias.")
        _need(len(tag) <= 100 and len(attrs) <= 32 and not tag.startswith("{"), "Etiqueta XML no admitida.")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)

    def doctype(self, *args):
        raise ValueError("No se admiten DTD ni entidades en el XML.")

    def pi(self, *args):
        raise ValueError("No se admiten instrucciones en el XML.")


def _tree(raw):
    _need(isinstance(raw, bytes) and 0 < len(raw) <= MAX_BYTES and b"\0" not in raw,
          "Usa XML UTF-8 de Roblox de hasta 32 MiB (.rbxlx o .rbxmx).")
    builder = _Builder()
    try:
        root = ET.fromstring(raw.decode("utf-8-sig"), parser=ET.XMLParser(target=builder))
    except (UnicodeError, ET.ParseError, LookupError) as exc:
        raise ValueError("XML de Roblox inválido.") from exc
    _need(root.tag == "roblox" and root.get("version") == "4" and builder.instances,
          "Se requiere un lugar o modelo XML de Roblox versión 4 con instancias.")
    return root, builder.instances


def _shape(node):
    # Orden y sangría de Properties pueden cambiar entre Rojo y Studio.
    text = node.text or ""
    tag = "string" if node.tag == "ProtectedString" and node.get("name") == "Source" else node.tag
    return [tag, node.attrib, "" if len(node) and not text.strip() else text,
            [_shape(child) for child in node]]


def _item(item):
    kind = item.get("class", "")
    _need(re.fullmatch("[A-Za-z_][A-Za-z_0-9]{0,95}", kind)
          and all(c.tag in ("Properties", "Item") for c in item)
          and len(item.findall("Properties")) <= 1, "Instancia o propiedades inválidas.")
    props = {}
    for prop in item.findall("Properties/*"):
        key = prop.get("name", "")
        _need(key.isprintable() and 0 < len(key) <= 100 and key not in props, "Propiedad inválida o duplicada.")
        props[key] = prop
    name = props.get("Name")
    _need(name is None or (name.tag == "string" and not len(name)), "Nombre de instancia inválido.")
    label = (name.text or "") if name is not None else kind
    _need(len(label) <= 256, "Nombre de instancia demasiado largo.")
    return kind, label, props


def _label(name):
    # No confundir una barra literal o el sufijo de un duplicado con una ruta jerárquica.
    return "".join(c if c.isprintable() and c not in "%/#" else f"%{ord(c):02X}" for c in name) or "%00"


def _read(raw):
    root, count = _tree(raw)
    index, sources, classes = {}, {}, Counter()
    duplicates = False

    def walk(parent, prefix="", safe=True):
        nonlocal duplicates
        children = [(child, *_item(child)) for child in parent.findall("Item")]
        names = Counter(name.casefold() for _, _, name, _ in children)
        seen = Counter()
        for child, kind, name, props in children:
            classes[kind] += 1
            seen[name] += 1
            unique = names[name.casefold()] == 1
            duplicates |= not unique
            path = prefix + _label(name) + (f"#{seen[name]}" if seen[name] > 1 else "")
            _need(len(path) <= 1024, "Ruta de instancia demasiado larga.")
            index[path] = (kind, {k: gp.digest(_shape(v)) for k, v in props.items()})
            valid = (safe and unique and "Name" in props and len(path) <= 220 and
                     re.fullmatch("[A-Za-z0-9_][A-Za-z0-9_-]{0,79}", name) and not gp.RESERVED.match(name))
            if valid and kind in SCRIPTS:
                source = props.get("Source")
                linked = props.get("LinkedSource")
                if (source is not None and source.tag in ("string", "ProtectedString") and not len(source)
                        and source.text and len(source.text.encode()) <= 2 * 1024**2
                        and (linked is None or not "".join(linked.itertext()).strip())):
                    sources[path] = source.text
            walk(child, path + "/", valid)

    walk(root)
    _need(len(index) == count, "Instancia fuera de la jerarquía de Roblox.")
    total = sum(classes[k] for k in SCRIPTS)
    warnings = []
    if duplicates:
        warnings.append("Hay nombres repetidos. Se comparan por orden y se omiten las rutas ambiguas al exportar.")
    if total > len(sources):
        warnings.append("Algunas fuentes faltan, son externas, excesivas o no tienen una ruta local inequívoca.")
    summary = dict(sha256=tc.sha(raw), instances=count, scripts=total, exportable=len(sources),
                   classes=dict(sorted(classes.items())), warnings=warnings)
    return summary, index, sources


def inspect(raw: bytes) -> dict:
    """Resumen sin valores de propiedades ni código."""
    return _read(raw)[0]


def scripts(raw: bytes) -> dict[str, str]:
    """Fuentes locales en texto, solo en rutas portables y sin ambigüedades."""
    return _read(raw)[2]


def compare(before: bytes, after: bytes) -> dict:
    """Conservar conteos completos y mostrar primero los cambios de scripts."""
    old, left, _ = _read(before)
    new, right, _ = _read(after)
    counts = dict(added=0, removed=0, changed=0)
    changes, notices = [], []
    script_changes = 0
    truncated = False
    for path in sorted(left.keys() | right.keys()):
        a, previous = left.get(path, (None, {}))
        b, current = right.get(path, (None, {}))
        keys = [k for k in previous.keys() | current.keys() if previous.get(k) != current.get(k)]
        if a and b and a != b:
            keys.append("@class")
        if a and b and not keys:
            continue
        action = "added" if not a else "removed" if not b else "changed"
        counts[action] += 1
        script = a in SCRIPTS or b in SCRIPTS
        script_changes += script
        target = notices if script else changes
        if len(target) < MAX_CHANGES:
            keys.sort(key=lambda k: (k != "Source", k))
            truncated |= len(keys) > MAX_PROPERTIES
            target.append({"path": path, "class": b or a, "action": action, "script": script,
                           "properties": keys[:MAX_PROPERTIES]})
    warnings = list(dict.fromkeys(old["warnings"] + new["warnings"]))
    if script_changes:
        warnings.append("Revisa los scripts nuevos, editados o eliminados antes de ejecutar la copia en Studio.")
    warnings.append("Comparación estática por ruta. Un traslado o cambio de nombre aparece como baja y alta. "
                    "No valida referencias externas, recursos compartidos ni comportamiento en Studio.")
    return dict(before=old, after=new, **counts, script_changes=script_changes,
                changes=(notices + changes)[:MAX_CHANGES],
                truncated=truncated or sum(counts.values()) > MAX_CHANGES, warnings=warnings)
