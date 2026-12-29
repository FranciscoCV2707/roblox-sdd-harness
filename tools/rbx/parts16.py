"""Componentes de Roblox por ruta. Las referencias se enlazan por identidad lógica, nunca por el ID de otro archivo."""
from collections import Counter, defaultdict
from io import BytesIO
from xml.etree import ElementTree as ET

from . import gameplan as gp, rebirthxml as xml, styling16, toolchain as tc

PROTECTED = {"RemoteEvent", "RemoteFunction", "UnreliableRemoteEvent", "BindableEvent",
             "BindableFunction", "PackageLink", "ServerScriptService", "ServerStorage"}


def _sensitive(item, path):
    kind = item.get("class")
    if kind in PROTECTED:
        return True
    if not kind.endswith("Script"):
        return False
    props = {p.get("name"): p for p in item.findall("Properties/*")}
    return not (kind == "LocalScript" and path == "StarterGui/" + styling16.PANEL + "/Mostrar"
                and "Source" in props and props["Source"].text == styling16.WELCOME
                and not len(props["Source"]) and "LinkedSource" not in props)


NULL = {"", "nil", "null"}
MAX_DONORS = 5


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _identity(name):
    return (bool(name) and name.isprintable() and name.strip() == name and name not in (".", "..")
            and "/" not in name and "\\" not in name)


class _Place:
    def __init__(self, raw):
        self.root, size = xml._tree(raw)
        self.named, self.keys, self.ids, self.shared = {}, {}, {}, {}
        self.occupied, self.links, self.direct, self.rows = set(), {}, {}, {}
        for entry in self.root.findall("SharedStrings/SharedString"):
            key = entry.get("md5")
            _need(key and key not in self.shared and not len(entry), "Tabla SharedStrings ambigua.")
            self.shared[key] = tc.sha("".join((entry.text or "").split()).encode())
        self._walk(self.root, "", True)
        _need(len(self.keys) == size, "Hay instancias ajenas a la jerarquía.")
        # Los destinos pueden aparecer más adelante en el documento.
        records, unique = {}, set()
        for item in reversed(self.keys):
            path = self.keys[item]
            props = {}
            for prop in item.findall("Properties/*"):
                if prop.tag == "UniqueId" and prop.get("name") == "UniqueId":
                    value = (prop.text or "").strip().casefold()
                    if value.strip("0"):
                        _need(value not in unique, "Dos instancias comparten un UniqueId de Studio.")
                        unique.add(value)
                props[prop.get("name")] = self._shape(prop)
            attrs = {k: v for k, v in item.attrib.items() if k != "referent"}
            self.direct[path] = gp.digest([attrs, props])
            children = [records[child] for child in item.findall("Item")]
            row = {"class": item.get("class"), "direct_sha256": self.direct[path],
                   "instances": 1 + sum(r["instances"] for r in children),
                   "sensitive": _sensitive(item, path) or any(r["sensitive"] for r in children),
                   "scripts": int(item.get("class") in xml.SCRIPTS) + sum(r["scripts"] for r in children),
                   "sha256": gp.digest([self.direct[path], [r["sha256"] for r in children]])}
            records[item] = row
            if path in self.named:
                self.rows[path] = row

    def _walk(self, parent, prefix, safe):
        children = [(node, xml._item(node)[1]) for node in parent.findall("Item")]
        counts = Counter(name.casefold() for _, name in children)
        for ordinal, (node, name) in enumerate(children):
            addressable = safe and counts[name.casefold()] == 1 and _identity(name)
            if safe:
                self.occupied.add((prefix + name).casefold())
            # NUL no puede aparecer en un XML válido. Los duplicados tienen identidad
            # interna para preservar referencias dentro de una pieza indivisible.
            path = prefix + (name if addressable else "\0" + str(ordinal))
            _need(len(path) <= 1024, "Ruta de instancia demasiado larga.")
            self.keys[node] = path
            if addressable:
                self.named[path] = node
            ref = node.get("referent")
            if ref is not None:
                _need(ref.strip() == ref and ref not in NULL and len(ref) <= 256 and ref not in self.ids,
                      "Referent ausente, reservado o repetido.")
                self.ids[ref] = node
            self._walk(node, path + "/", addressable)

    def _shape(self, node):
        value = node.text or ""
        if node.tag in ("Ref", "Object", "object"):
            _need(not len(node), "Referencia de Roblox compuesta no reconocida.")
            ref = value.strip()
            if ref in NULL:
                value = None
            else:
                _need(ref in self.ids, "Un Ref no tiene destino local.")
                target = self.links[node] = self.ids[ref]
                value = gp.digest([self.keys[target], target.get("class")])
        elif node.tag == "SharedString":
            key = value.strip()
            _need(key in self.shared, "Falta una entrada de SharedStrings.")
            value = [key, self.shared[key]]
        elif len(node) and not value.strip():
            value = ""
        tag = "string" if node.tag == "ProtectedString" and node.get("name") == "Source" else node.tag
        return [tag, node.attrib, value, [self._shape(child) for child in node]]


def index(raw: bytes) -> dict[str, dict]:
    """Inventario sin código ni rutas ambiguas. La huella incluye los descendientes en su orden."""
    return _Place(raw).rows


class _Output(BytesIO):
    def write(self, data):
        data = data.replace(b"\r", b"&#13;")
        _need(self.tell() + len(data) <= xml.MAX_BYTES, "La fusión excede el límite de XML.")
        return super().write(data)


def _plan(base, picks):
    _need(isinstance(picks, dict) and len(picks) <= xml.MAX_INSTANCES and
          all(isinstance(k, str) and k and len(k) <= 1024 for k in picks), "Selección inválida.")
    paths = {path.casefold() for path in picks}
    _need(len(paths) == len(picks), "Colisión de nombres entre componentes.")
    donors = defaultdict(list)
    for path in sorted(picks):
        choice = picks[path]
        _need(isinstance(choice, tuple) and len(choice) == 2 and isinstance(choice[0], bytes)
              and len(choice[0]) <= xml.MAX_BYTES, "Se requiere XML y huella de componente.")
        parent = path.rpartition("/")[0]
        _need(not parent or parent in base.named, "Padre inexistente o ambiguo · " + path)
        while parent:
            _need(parent.casefold() not in paths, "Solapamiento de componentes · " + path)
            parent = parent.rpartition("/")[0]
        _need(path in base.named or path.casefold() not in base.occupied, "Ruta ambigua o repetida · " + path)
        donors[choice[0]].append(path)
    return donors


def merge(base: bytes, picks: dict[str, tuple[bytes, str]]) -> bytes:
    """Sustituir o agregar subárboles completos. No ejecuta Luau ni altera el lugar de origen."""
    original = _Place(base)
    donors = _plan(original, picks)
    _need(len(donors.keys() - {base}) <= MAX_DONORS, "Se admiten hasta cinco donantes por fusión.")
    keep = dict(original.direct)
    final = dict(original.named)
    replacing, adding, pending = {}, defaultdict(list), []
    taken = set(original.ids)
    serial = 0
    for raw, paths in donors.items():
        donor = _Place(raw)
        for path in paths:
            _need(path in donor.rows and donor.rows[path]["sha256"] == picks[path][1],
                  "Componente ausente, ambiguo o modificado · " + path)
            if original.rows.get(path) == donor.rows[path]:
                continue
            prefix = path.rpartition("/")[0]
            parent = original.named[prefix] if prefix else original.root
            if prefix:
                _need(parent.get("class") == donor.named[prefix].get("class"), "Padre incompatible · " + path)
            source = donor.named[path]
            if path in original.named:
                old = original.named[path]
                replacing[old] = source
                for node in old.iter("Item"):
                    key = original.keys[node]
                    keep.pop(key)
                    final.pop(key, None)
            else:
                adding[parent].append(source)
            for node in source.iter("Item"):
                key = donor.keys[node]
                if key in donor.named:
                    final[key] = node
                old = original.named.get(key)
                _need(old is None or old.get("class") == node.get("class"), "Cambio de clase · " + key)
                if old is not None and "referent" in old.attrib:
                    node.set("referent", old.get("referent"))
                elif "referent" in node.attrib:
                    serial += 1
                    while f"RBX{serial:032X}" in taken:
                        serial += 1
                    node.set("referent", f"RBX{serial:032X}")
            for node in source.iter():
                if node.tag == "SharedString":
                    key = (node.text or "").strip()
                    _need(key in original.shared and donor.shared[key] == original.shared[key],
                          "SharedString no disponible en la base · " + path)
                if node in donor.links:
                    target = donor.links[node]
                    key = donor.keys[target]
                    if key == path or key.startswith(path + "/"):
                        node.text = target.get("referent")
                    else:
                        _need(key in donor.named, "Referencia externa ambigua · " + path)
                        pending.append((node, key, target.get("class")))
        del donor

    if not replacing and not adding:
        return base
    for ref, key, kind in pending:
        target = final.get(key)
        _need(target is not None and target.get("class") == kind and target.get("referent"),
              "Falta un destino externo compatible con referent · " + key)
        ref.text = target.get("referent")
    # Las otras piezas conservan sus nodos, orden y referents originales.
    parents = {original.named[p.rpartition("/")[0]] if "/" in p else original.root for p in picks}
    for parent in parents:
        parent[:] = [replacing.get(node, node) for node in parent] + adding[parent]
    _need(sum(1 for _ in original.root.iter()) <= xml.MAX_NODES, "Demasiados nodos al fusionar.")
    stream = _Output()
    ET.ElementTree(original.root).write(stream, encoding="utf-8")
    result = stream.getvalue()
    checked = _Place(result)
    _need(all(checked.direct.get(key) == sha for key, sha in keep.items()),
          "Una instancia externa cambió o perdió su referencia.")
    _need(all(checked.rows.get(path, {}).get("sha256") == expected for path, (_, expected) in picks.items()),
          "La fusión alteró un componente seleccionado.")
    return result
