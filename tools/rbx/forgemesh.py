"""Medidas de las caras de un GLB ya validado. No abre Blender ni ejecuta el modelo."""
import json
import math
import struct

from . import toolchain as tc

MAX_FACES = 8192
MAX_ITEMS = 32768
MAX_JSON = 2 * 1024**2
FORMATS = {5121: "<B", 5123: "<H", 5125: "<I", 5126: "<fff"}


def _parts(doc):
    """Cada malla activa una sola vez, aunque el escenario repita sus instancias."""
    pending = list(doc["scenes"][doc.get("scene", 0)]["nodes"])
    seen, meshes, parts = set(), set(), []
    while pending:
        node_id = pending.pop()
        if node_id in seen or len(seen) >= MAX_ITEMS:
            return None
        seen.add(node_id)
        node = doc["nodes"][node_id]
        pending.extend(node.get("children", []))
        if "mesh" not in node or node["mesh"] in meshes:
            continue
        meshes.add(node["mesh"])
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            if len(parts) >= MAX_ITEMS:
                return None
            accessor = p.get("indices", p["attributes"]["POSITION"])
            parts.append((p, doc["accessors"][accessor]["count"] // 3))
    return parts


def _reader(doc, blob, index):
    attr = doc["accessors"][index]
    view = doc["bufferViews"][attr["bufferView"]]
    fmt = struct.Struct(FORMATS[attr["componentType"]])
    start = view.get("byteOffset", 0) + attr.get("byteOffset", 0)
    stride = view.get("byteStride", fmt.size)
    return lambda i: fmt.unpack_from(blob, start+i*stride)


def _triangles(doc, blob, parts, total, count):
    # Centros de intervalos uniformes en la lista completa, sin expandir índices ni vértices.
    faces = ((2*i+1)*total // (2*count) for i in range(count))
    face = next(faces)
    start = 0
    for p, size in parts:
        end = start + size
        if face < end:
            position = _reader(doc, blob, p["attributes"]["POSITION"])
            indices = _reader(doc, blob, p["indices"]) if "indices" in p else None
            while face < end:
                first = 3 * (face-start)
                yield tuple(position(indices(i)[0] if indices else i) for i in range(first, first+3))
                face = next(faces, total)
        start = end


def evaluate(raw: bytes, mesh: dict) -> dict:
    """Requiere el dict de meshcheck.inspect(raw) para los mismos bytes."""
    if mesh.get("sha256") != tc.sha(raw):
        raise ValueError("El resultado de meshcheck no corresponde al GLB.")
    metrics = dict(space="mesh_local", sampled_triangles=0)
    findings = ["Revisar en Studio. Medición local sin transformaciones, deformación ni oclusión."]
    report = dict(status="review", findings=findings, metrics=metrics)
    length = struct.unpack_from("<I", raw, 12)[0]
    parts = None
    if length <= MAX_JSON:
        doc = json.loads(raw[20:20+length].decode("utf8"))
        parts = _parts(doc)
    if not parts:
        findings.append("Se omitió el muestreo por el tamaño de los metadatos o de la escena.")
        return report

    total = sum(size for _, size in parts)
    count = min(total, MAX_FACES)
    blob = memoryview(raw)[28+length:]
    degenerate = 0
    surface = 0.0
    projected = [0.0, 0.0, 0.0]
    for face in _triangles(doc, blob, parts, total, count):
        # Un float32 es múltiplo de 2⁻¹⁴⁹. Escalar a enteros evita falsos ceros por
        # cancelación entre coordenadas grandes y pequeñas. La escala se cancela en los porcentajes.
        a, b, c = [tuple(int(math.ldexp(t, 149)) for t in vertex) for vertex in face]
        x, y, z = (b[i]-a[i] for i in range(3))
        u, v, w = (c[i]-a[i] for i in range(3))
        # Cada componente absoluta es el doble del área proyectada sobre el plano respectivo.
        normal = abs(x*v-y*u), abs(x*w-z*u), abs(y*w-z*v)
        area = math.hypot(*normal)
        if area == 0:
            degenerate += 1
        else:
            surface += area
            for i in range(3):
                projected[i] += normal[i]

    ratios = {plane: round(100*value/surface, 3) if surface else None
              for plane, value in zip(("xy", "xz", "yz"), projected)}
    metrics.update(unique_triangles=total, sampled_triangles=count, degenerate_triangles=degenerate,
                   degenerate_percent=round(100*degenerate/count, 3), projected_area_percent=ratios)
    if count < total:
        findings.append("Muestra parcial de las caras de las mallas activas.")
    if degenerate:
        findings.append(f"{degenerate} de {count} caras analizadas tienen área nula.")
        if degenerate == total and not mesh["skinned"] and not any(p.get("targets") for p, _ in parts):
            report["status"] = "reject"
    if surface and min(ratios.values()) < 1:
        findings.append("Proyección inferior al 1 % sobre algún plano. Comprueba la orientación.")
    return report
