"""Admisión limitada de GLB 2.0 autocontenidos antes de invocar Blender."""
import json
import math
import struct

from . import toolchain as tc


def require(ok, detail):
    if not ok:
        raise ValueError("GLB · " + detail)


def unique(items):
    data = {}
    for k, v in items:
        require(k not in data and k.lower() != "uri", "propiedad duplicada o URI externa")
        data[k] = v
    return data


def index(seq, n):
    require(type(n) is int and 0 <= n < len(seq), "índice fuera de rango")
    return seq[n]


def inspect(raw):
    try:
        return parse(raw)
    except (AttributeError, IndexError, KeyError, TypeError, RecursionError, OverflowError, struct.error) as exc:
        raise ValueError("GLB incoherente o truncado.") from exc


def parse(raw):
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    require((magic, version, size, kind) == (b"glTF", 2, len(raw), b"JSON") and length <= 8*1024**2
            and length % 4 == 0, "cabecera inválida")
    doc = json.loads(raw[20:20+length].decode("utf8"), object_pairs_hook=unique)
    n, kind = struct.unpack_from("<I4s", raw, 20+length)
    blob = memoryview(raw)[28+length:]
    require(doc["asset"]["version"] == "2.0" and kind == b"BIN\0" and n == len(blob)
            and len(doc["buffers"]) == 1 and 0 <= n-doc["buffers"][0]["byteLength"] <= 3,
            "se requiere un único búfer binario incrustado")
    require(not {"EXT_meshopt_compression", "KHR_draco_mesh_compression", "EXT_mesh_gpu_instancing"}
            .intersection(doc.get("extensionsUsed", [])), "exporta sin compresión ni instancias GPU")
    for v in doc["bufferViews"]:
        offset, count = v.get("byteOffset", 0), v["byteLength"]
        require(v["buffer"] == 0 and type(offset) is int and type(count) is int and
                0 <= offset < offset+count <= doc["buffers"][0]["byteLength"], "vista fuera del búfer")
    for img in doc.get("images", []):
        index(doc["bufferViews"], img["bufferView"])
        require(img["mimeType"] in ("image/png", "image/jpeg"), "textura PNG o JPEG requerida")
    require(sum(a["count"] for a in doc["accessors"]) <= 16000000 and
            all(type(a["count"]) is int and a["count"] > 0 and "sparse" not in a
                for a in doc["accessors"]), "accesores excesivos o dispersos")

    def values(i, position):
        a = index(doc["accessors"], i)
        v = index(doc["bufferViews"], a["bufferView"])
        if position:
            require(a["type"] == "VEC3" and a["componentType"] == 5126, "posición inválida")
            fmt = "<fff"
        else:
            require(a["type"] == "SCALAR", "índice inválido")
            fmt = {5121: "<B", 5123: "<H", 5125: "<I"}[a["componentType"]]
        width = struct.calcsize(fmt)
        stride, start = v.get("byteStride", width), a.get("byteOffset", 0)
        require(width <= stride <= 252 and 0 <= start and
                start + stride*(a["count"]-1) + width <= v["byteLength"], "accesor fuera de la vista")
        start += v.get("byteOffset", 0)
        for j in range(a["count"]):
            yield struct.unpack_from(fmt, blob, start+stride*j)

    checked, seen, warnings = {}, set(), set()

    def visit(i, depth=0):
        node = index(doc["nodes"], i)
        require(i not in seen and depth < 128, "jerarquía duplicada o circular")
        seen.add(i)
        total = sum(visit(c, depth+1) for c in node.get("children", []))
        if "mesh" not in node:
            return total
        mesh = index(doc["meshes"], node["mesh"])
        if node["mesh"] in checked:
            return total + checked[node["mesh"]]
        amount = 0
        for p in mesh["primitives"]:
            require(p.get("mode", 4) == 4, "triangula el modelo")
            attributes = p["attributes"]
            pos = attributes["POSITION"]
            count = index(doc["accessors"], pos)["count"]
            require(all(math.isfinite(x) for row in values(pos, True) for x in row), "posición no finita")
            if "indices" in p:
                count_i = index(doc["accessors"], p["indices"])["count"]
                require(all(k < count for k, in values(p["indices"], False)), "índice fuera de vértices")
            else:
                count_i = count
            require(count_i % 3 == 0, "triángulo incompleto")
            amount += count_i // 3
            if "material" in p:
                index(doc["materials"], p["material"])
            else:
                warnings.add("Hay superficies sin material asignado.")
            if "NORMAL" not in attributes:
                warnings.add("Faltan normales explícitas. Revisa aristas en luz rasante.")
            if doc.get("images") and "TEXCOORD_0" not in attributes:
                warnings.add("Hay superficies sin UV junto a texturas. Comprueba el mapeado.")
        checked[node["mesh"]] = amount
        return total + amount

    scene = index(doc["scenes"], doc.get("scene", 0))
    total = sum(visit(i) for i in scene["nodes"])
    require(0 < total <= 2000000, "escena vacía o superior a dos millones de triángulos")
    return dict(sha256=tc.sha(raw), triangles=total, meshes=len(checked), materials=len(doc.get("materials", [])),
                textures=len(doc.get("images", [])), animations=len(doc.get("animations", [])),
                skinned=bool(doc.get("skins")), warnings=sorted(warnings))
