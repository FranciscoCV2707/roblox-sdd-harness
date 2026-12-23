"""Contrato de los GLB exportados por los dos generadores locales, no un importador universal."""
from collections import Counter
import json
import math
import struct

from .build import parts, require


def _array(doc, blob, index, positions=False):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    require(view["buffer"] == 0 and "sparse" not in accessor, "Accesor externo o disperso.")
    if positions:
        require(accessor["type"] == "VEC3" and accessor["componentType"] == 5126, "Vértices inválidos.")
        fmt = "<fff"
    else:
        require(accessor["type"] == "SCALAR", "Se esperaba un índice escalar.")
        fmt = {5121: "<B", 5123: "<H", 5125: "<I"}[accessor["componentType"]]
    size, count = struct.calcsize(fmt), accessor["count"]
    offset = accessor.get("byteOffset", 0)
    begin = view.get("byteOffset", 0) + offset
    end = begin + size * count
    require(0 <= offset and 0 <= begin < end <= len(blob)
            and offset + size*count <= view["byteLength"]
            and view.get("byteStride", size) == size, "Bloque GLB inválido.")
    return list(struct.iter_unpack(fmt, blob[begin:end]))


def _face(material, points):
    # Mantener el sentido de la cara aunque el exportador rote su primer vértice.
    points = tuple(tuple(round(x, 6) for x in v) for v in points)
    return material, min(points[i:] + points[:i] for i in range(3))


def _rgb(color):
    channels = (v / 255 for v in bytes.fromhex(color[1:]))
    return [c/12.92 if c < 0.04045 else ((c+0.055)/1.055)**2.4 for c in channels]


def _bounds(points):
    axes = list(zip(*points))
    low, high = [min(a) for a in axes], [max(a) for a in axes]
    require(len(low) == 3 and all(math.isfinite(x) and -100 < x < 100 for v in points for x in v),
            "Coordenadas no válidas.")
    require(abs(low[1]) < 0.00001 and low[0] < 0 < high[0] and low[2] < 0 < high[2],
            "El pivote de apoyo no está al nivel del suelo.")
    return [round(b-a, 5) for a, b in zip(low, high)]


def inspect(path, *, model=None, ports=6):
    try:
        return _inspect(path, model, ports)
    except (KeyError, TypeError, IndexError, struct.error, OverflowError) as exc:
        raise ValueError(f"No se puede interpretar {path.name}.") from exc


def _inspect(path, model, ports):
    require(path.stat().st_size <= 10 * 1024 * 1024, "GLB demasiado grande.")
    raw = path.read_bytes()
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    require((magic, version, size, kind) == (b"glTF", 2, len(raw), b"JSON"), "Cabecera GLB inválida.")
    doc = json.loads(raw[20:20+length])
    n, kind = struct.unpack_from("<I4s", raw, 20+length)
    blob = raw[28+length:]
    require(n == len(blob) and kind == b"BIN\0" and len(doc["buffers"]) == 1
            and 0 <= n-doc["buffers"][0]["byteLength"] <= 3
            and "uri" not in doc["buffers"][0] and not doc.get("images"), "Recursos externos o truncados.")
    points, materials, faces, nodes = [], set(), Counter(), {}
    budget = model["budget"] if model else 1000 + 100 * max(0, ports-6)
    for i in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        node = doc["nodes"][i]
        if "mesh" not in node:
            continue
        rotation = node.get("rotation", [0, 0, 0, 1])
        rotated = math.dist(rotation, [2**-0.5, 0, 0, 2**-0.5]) < 0.00001
        require((rotation == [0, 0, 0, 1] or (rotated and model))
                and not set(node).intersection({"matrix", "translation", "scale", "children"}),
                "Transformación de malla inesperada.")
        vertices = nodes.setdefault(node["name"], [])
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            require(p.get("mode", 4) == 4, "Se esperaban triángulos.")
            material = p["material"]
            require(0 <= material < len(doc["materials"]), "Material fuera de rango.")
            materials.add(material)
            name = doc["materials"][material]["name"]
            if model:
                rgb = doc["materials"][material]["pbrMetallicRoughness"]["baseColorFactor"][:3]
                require(math.dist(_rgb(model["palette"][name]), rgb) < 1e-5,
                        f"Color de material desactualizado en {name}.")
            positions = _array(doc, blob, p["attributes"]["POSITION"], True)
            if rotated:
                positions = [(x, -z, y) for x, y, z in positions]
            indices = [v[0] for v in _array(doc, blob, p["indices"])]
            require(len(indices) % 3 == 0 and sum(faces.values()) + len(indices)//3 <= budget,
                    "Se superó el presupuesto de triángulos.")
            vertices.extend(positions)
            points.extend(positions)
            for start in range(0, len(indices), 3):
                faces[_face(name, (positions[j] for j in indices[start:start+3]))] += 1
    dimensions = _bounds(points)
    if model:
        expected = Counter(_face(mat, (vertices[j] for j in face))
                           for mat, (vertices, triangles) in parts(model) for face in triangles)
        require(faces == expected, "La geometría, orientación o asignación de materiales no coincide con el modelo.")
        require(len(materials) == len({m for m, _ in expected}) <= 16, "Revisa la paleta de la PC.")
    else:
        require(dimensions == [round(ports*0.029 + 0.092, 5), 0.0604, 0.1221]
                and min(z for x, y, z in nodes["sockets"]) > 0, "Revisa dimensiones y frente del switch.")
        require(len(materials) == 9, "Revisa los materiales del switch.")
    return {"size_xyz": dimensions, "pivot": "ground", "front": "+Z", "up": "+Y",
            "triangles": sum(faces.values()), "budget": budget, "materials": len(materials)}
