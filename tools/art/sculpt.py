"""Escultura paramétrica sin dependencias. Receta JSON → malla GLB autocontenida."""
import argparse
import json
import math
from pathlib import Path
import re
import struct
import tempfile
import zlib

SHAPES = {"lathe", "loft", "block", "sweep", "wedge"}
ZERO = [0, 0, 0]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def numbers(row, *sizes):
    check(isinstance(row, list) and len(row) in sizes and
          all(type(x) in (int, float) and -10000 <= x <= 10000 for x in row),
          f"Se esperan números finitos, tamaños admitidos {sizes}.")
    return row


def count(number, low, high):
    check(type(number) is int and low <= number <= high, f"Se espera un entero de {low} a {high}.")
    return number


def difference(a, b):
    return tuple(x-y for x, y in zip(a, b))


def cross(a, b):
    return tuple(a[i-2]*b[i-1] - a[i-1]*b[i-2] for i in range(3))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def unit(v):
    length = math.hypot(*v)
    check(length > 1e-10, "Segmento, giro o triángulo degenerado.")
    return tuple(x/length for x in v)


def rotate(point, angles):
    x, y, z = point
    for angle in angles:
        sine, cosine = math.sin(angle), math.cos(angle)
        x, y, z = y*cosine-z*sine, y*sine+z*cosine, x
    return x, y, z


def sweep(path, sides):
    """Transporta un marco local a lo largo del recorrido sin alinear cada anillo a un eje fijo."""
    for row in path:
        numbers(row, 4)
        check(row[3] > 0, "Radio de barrido inválido.")
    edges = [unit(difference(b[:3], a[:3])) for a, b in zip(path, path[1:])]
    along = min([(1, 0, 0), (0, 1, 0), (0, 0, 1)], key=lambda v: abs(dot(v, edges[0])))
    for i, row in enumerate(path):
        before, after = edges[max(0, i-1)], edges[min(i, len(edges)-1)]
        normal = unit([a+b for a, b in zip(before, after)])
        across = unit(cross(normal, along))
        along = cross(across, normal)
        ring = []
        for j in range(sides):
            t = math.tau*j/sides
            ring.append(tuple(x+row[3]*(a*math.cos(t)+b*math.sin(t))
                              for x, a, b in zip(row, along, across)))
        yield ring


def section(row, shape, sides):
    if shape == "lathe":
        numbers(row, 2, 3, 5)
        y, rx = row[:2]
        rz = row[2] if len(row) >= 3 else rx
        x, z = row[3:] or (0, 0)
        check(min(rx, rz) > 0, "Radio de perfil inválido.")
        return [(x+rx*math.sin(math.tau*j/sides), y, z+rz*math.cos(math.tau*j/sides))
                for j in range(sides)]
    numbers(row, 4, 6)
    y, width, depth, radius = row[:4]
    x, z = row[4:] or (0, 0)
    check(0 < radius < min(width, depth)/2, "Radio de esquina inválido.")
    result = []
    for turn, (a, b) in enumerate(((1, 1), (1, -1), (-1, -1), (-1, 1))):
        for j in range(sides+1):
            t = (turn+j/sides)*math.pi/2
            result.append((x+a*(width/2-radius)+radius*math.sin(t), y,
                           z+b*(depth/2-radius)+radius*math.cos(t)))
    return result


def profiles(p):
    keys = SHAPES.intersection(p)
    check(len(keys) == 1, "Usa exactamente una forma por pieza.")
    shape = keys.pop()
    rows = p[shape]
    if shape == "wedge":
        w, h, d = numbers(rows, 3)
        check(min(w, h, d) > 0, "Usa tres medidas positivas para la cuña.")
        # Secciones triangulares sobre X. El extremo alto queda en +Z, como en Studio.
        return [[(x, -h/2, -d/2), (x, h/2, d/2), (x, -h/2, d/2)] for x in (-w/2, w/2)]
    if shape == "block":
        w, h, d, r = numbers(rows, 4)
        check(0 < r < min(w, h, d)/2, "Bisel fuera de la pieza.")
        rows = [[sign*(h/2-inset), w-2*cut, d-2*cut, r*portion]
                for sign, inset, cut, portion in
                ((-1, 0, r*.75, .25), (-1, r, 0, 1), (1, r, 0, 1), (1, 0, r*.75, .25))]
    check(isinstance(rows, list) and 2 <= len(rows) <= 96, "Usa de 2 a 96 secciones.")
    if shape == "sweep":
        return list(sweep(rows, count(p.get("segments", 8), 3, 32)))
    sides = count(p.get("segments", 16), 3, 64) if shape == "lathe" else count(p.get("segments", 2), 1, 8)
    rings = [section(row, shape, sides) for row in rows]
    check(all(a[0] < b[0] for a, b in zip(rows, rows[1:])), "Ordena los perfiles por altura creciente.")
    return rings


def solid(p, pivot):
    check(not set(p).difference(SHAPES, {"at", "rotate", "scale", "radial", "mirror", "segments",
                                          "material", "bands", "name", "crease"}),
          "Campo desconocido en pieza.")
    rings = profiles(p)
    n = len(rings[0])
    mat = p.get("material")
    bands = p.get("bands", [mat]*(len(rings)-1))
    check(isinstance(bands, list) and len(bands) == len(rings)-1,
          "Se necesita un material por intervalo.")
    radial = count(p.get("radial", 1), 1, 48)
    mirror = p.get("mirror")
    check(mirror in (None, "x", "y", "z"), "Eje de simetría inválido.")
    angles = list(map(math.radians, numbers(p.get("rotate", ZERO), 3)))
    scale = numbers(p.get("scale", [1, 1, 1]), 3)
    check(min(scale) > 0, "La escala debe ser positiva.")
    at = numbers(p.get("at", ZERO), 3)
    verts = [v for ring in rings for v in ring]
    faces = []
    for row, band in enumerate(bands):
        for i in range(n):
            a, b = row*n+i, row*n+(i+1) % n
            faces.extend([((a, b, b+n), band), ((a, b+n, a+n), band)])
    for i in range(1, n-1):
        top = len(verts)-n
        faces.extend([((0, i+1, i), mat), ((top, top+i, top+i+1), mat)])
    for k in range(radial):
        points = []
        for v in verts:
            rotated = rotate([s*x for s, x in zip(scale, v)], angles)
            shifted = [x+d for x, d in zip(rotated, at)]
            points.append(rotate(shifted, (0, k*math.tau/radial, 0)))
        yield [difference(v, pivot) for v in points], faces
        if mirror:
            reflected = [tuple(-x if axis == mirror else x for axis, x in zip("xyz", v)) for v in points]
            yield [difference(v, pivot) for v in reflected], [(f[::-1], m) for f, m in faces]


def palette(colors):
    check(isinstance(colors, dict) and 1 <= len(colors) <= 64, "Elige de 1 a 64 colores.")
    maps = [[], [], []]
    uv = {}
    for i, (name, value) in enumerate(colors.items()):
        check(isinstance(name, str) and name.strip(), "Nombre de material inválido.")
        row = [value] if isinstance(value, str) else value
        check(isinstance(row, list) and len(row) in (1, 4) and isinstance(row[0], str)
              and re.fullmatch(r"#[a-fA-F0-9]{6}", row[0]), "Color inválido.")
        rgb = bytes.fromhex(row[0][1:])
        rough, metal, glow = numbers(row[1:] or [.72, 0, 0], 3)
        check(0 <= min(rough, metal, glow) and max(rough, metal, glow) <= 1, "Material fuera de rango.")
        maps[0].append(rgb)
        maps[1].append(bytes([255, round(rough*255), round(metal*255)]))
        maps[2].append(bytes(round(v*glow) for v in rgb))
        uv[name] = ((i % 8+.5)/8, (i//8+.5)/(8 if len(colors) > 32 else 4))
    return maps, uv


def png(colors):
    def chunk(name, data):
        return struct.pack(">I", len(data))+name+data+struct.pack(">I", zlib.crc32(name+data))
    slots = 64 if len(colors) > 32 else 32
    cells = colors+[bytes(3)]*(slots-len(colors))
    pixels = b"".join((b"\0"+b"".join(c*16 for c in cells[i:i+8]))*16 for i in range(0, slots, 8))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB", 128, slots*2, 8, 2, 0, 0, 0))
            +chunk(b"IDAT", zlib.compress(pixels))+chunk(b"IEND", b""))


def corners(points, faces, crease):
    """Normales por esquina. Un mismo borde puede ser suave en el fuste y duro en las tapas."""
    links = [[] for _ in points]
    normals = []
    volume = 0
    for face, _ in faces:
        a, b, c = (points[i] for i in face)
        vector = cross(difference(b, a), difference(c, a))
        normal = unit(vector)
        volume += dot(a, vector)
        normals.append(normal)
        for j, i in enumerate(face):
            u = unit(difference(points[face[j-1]], points[i]))
            v = unit(difference(points[face[(j+1) % 3]], points[i]))
            weight = math.acos(min(1, max(-1, dot(u, v))))
            links[i].append((normal, weight))
    check(volume > 0, "Se detectó volumen no positivo.")
    limit = math.cos(math.radians(crease))
    for normal, (face, mat) in zip(normals, faces):
        for i in face:
            selected = [(d, weight) for d, weight in links[i] if dot(d, normal) >= limit-1e-8]
            smooth = unit([sum(d[k]*weight for d, weight in selected) for k in range(3)])
            yield points[i], tuple(round(x, 7) for x in smooth), mat


def glb(name, vertices, indices, maps):
    blob = bytearray()
    views, accessors = [], []

    def view(payload):
        blob.extend(bytes(-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(payload)})
        blob.extend(payload)
        return len(views)-1

    def array(rows, kind, fmt):
        fields = struct.Struct("<"+fmt)
        raw = b"".join(fields.pack(*row) for row in rows)
        acc = {"bufferView": view(raw), "componentType": 5125 if fmt == "I" else 5126,
               "count": len(rows), "type": kind}
        if not accessors:
            acc.update(min=list(map(min, zip(*rows))), max=list(map(max, zip(*rows))))
        accessors.append(acc)
        return len(accessors)-1

    pos, normals, coords = zip(*vertices)
    attrs = {"POSITION": array(pos, "VEC3", "fff"), "NORMAL": array(normals, "VEC3", "fff"),
             "TEXCOORD_0": array(coords, "VEC2", "ff")}
    primitive = {"attributes": attrs, "material": 0, "indices": array([(i,) for i in indices], "SCALAR", "I")}
    images = [{"bufferView": view(png(colors)), "mimeType": "image/png", "name": label}
              for colors, label in zip(maps, ("Color", "ORM", "Emission"))]
    material = {"name": name, "emissiveTexture": {"index": 2}, "emissiveFactor": [1, 1, 1],
                "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 1}}}
    doc = {"asset": {"version": "2.0", "generator": "Roblox SDD Sculpt"},
           "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
           "meshes": [{"name": name, "primitives": [primitive]}], "materials": [material],
           "textures": [{"source": i, "sampler": 0} for i in range(3)], "images": images,
           "samplers": [{"magFilter": 9728, "minFilter": 9728}], "accessors": accessors,
           "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    header = json.dumps(doc, ensure_ascii=True, separators=(",", ":")).encode()
    header += b" "*(-len(header) % 4)
    blob.extend(bytes(-len(blob) % 4))
    raw = struct.pack("<I4s", len(header), b"JSON")+header+struct.pack("<I4s", len(blob), b"BIN\0")+blob
    return struct.pack("<4sII", b"glTF", 2, 12+len(raw))+raw, [accessors[0]["min"], accessors[0]["max"]]


def generate(model):
    check(isinstance(model, dict) and not set(model).difference(
        {"name", "pivot", "budget", "palette", "parts", "forms"}), "Campos de receta inválidos.")
    name = model.get("name")
    check(isinstance(name, str) and re.fullmatch("[a-zA-Z0-9_-]{1,64}", name), "Nombre inválido.")
    pivot = numbers(model.get("pivot", ZERO), 3)
    budget = count(model.get("budget", 10000), 1, 30000)
    maps, uv = palette(model.get("palette"))
    parts, forms = model.get("parts"), model.get("forms", {})
    check(isinstance(parts, list) and 1 <= len(parts) <= 512 and isinstance(forms, dict),
          "Revisa las piezas y formas.")
    vertices, indices, solids = {}, [], 0
    for i, p in enumerate(parts):
        try:
            check(isinstance(p, dict), "Pieza inválida.")
            if "use" in p:
                base = forms.get(p["use"]) if isinstance(p["use"], str) else None
                check(isinstance(base, dict), "Forma no registrada.")
                p = {**base, **p}
                p.pop("use")
            crease, = numbers([p.get("crease", 42)], 1)
            check(0 <= crease <= 85, "Ángulo inválido.")
            for points, faces in solid(p, pivot):
                check(len(indices)//3+len(faces) <= budget, "Presupuesto de triángulos superado.")
                solids += 1
                # Comprueba la malla con la misma precisión que tendrá en el GLB.
                points = [struct.unpack("<fff", struct.pack("<fff", *v)) for v in points]
                for v, normal, mat in corners(points, faces, crease):
                    check(isinstance(mat, str) and mat in uv, "Material sin definir.")
                    indices.append(vertices.setdefault((v, normal, uv[mat]), len(vertices)))
        except ValueError as exc:
            raise ValueError(f"parts[{i}] {exc}") from exc
    data, bounds = glb(name, vertices, indices, maps)
    return data, dict(name=name, triangles=len(indices)//3, solids=solids, materials=1, bounds=bounds)


def build(recipe_path, output_path):
    src, dst = Path(recipe_path), Path(output_path)
    check(src.suffix.lower() == ".json" and src.stat().st_size <= 1024*1024, "Receta inválida o muy grande.")
    check(dst.suffix.lower() == ".glb", "Usa un destino .glb.")
    try:
        data, info = generate(json.loads(src.read_text(encoding="utf-8-sig")))
    except RecursionError as exc:
        raise ValueError("Receta demasiado anidada.") from exc
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(data)
    try:
        temp.replace(dst)
    finally:
        temp.unlink(missing_ok=True)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.recipe, args.output)))
    except (ValueError, OSError) as err:
        parser.error(str(err))
