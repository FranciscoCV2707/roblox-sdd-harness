"""Mediciones por pieza en Blender. El validador de reglas se puede usar desde Python."""
import math


def validate(rules):
    def name(value):
        return isinstance(value, str) and value.strip() and value.isprintable() and len(value) <= 256

    def measure(value):
        return type(value) in (int, float) and 0 <= value <= 1e9 and math.isfinite(value)

    fields = {"attachments", "proportions", "closed"}
    if (not isinstance(rules, dict) or set(rules) - fields
            or any(not isinstance(seq, list) or len(seq) > 64 for seq in rules.values())):
        raise ValueError("Usa hasta 64 comprobaciones por categoría de geometría.")
    if not all(name(n) for n in rules.get("closed", [])):
        raise ValueError("Indica las piezas que deben ser cerradas por nombre.")
    for r in rules.get("attachments", []):
        if (not isinstance(r, dict) or set(r) != {"part", "support", "max_gap"}
                or not name(r["part"]) or not name(r["support"]) or r["part"] == r["support"]
                or not measure(r["max_gap"])):
            raise ValueError("Anclaje inválido. Revisa part, support y max_gap.")
    for r in rules.get("proportions", []):
        if (not isinstance(r, dict) or set(r) != {"part", "reference", "axis", "reference_axis", "ratio", "tolerance"}
                or not name(r["part"]) or not name(r["reference"])
                or any(r[k] not in ("x", "y", "z") for k in ("axis", "reference_axis"))
                or not measure(r["ratio"]) or not r["ratio"]
                or not measure(r["tolerance"]) or r["tolerance"] >= 1):
            raise ValueError("Proporción inválida. Usa ejes x, y o z, ratio positivo y tolerancia relativa menor a uno.")
    return rules


def _measure(obj):
    import numpy as np

    mesh = obj.data
    mesh.calc_loop_triangles()
    if not mesh.loop_triangles:
        raise ValueError(f"{obj.name} no tiene caras.")
    verts = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", verts.ravel())
    transform = np.asarray(obj.matrix_world)
    world = verts @ transform[:3, :3].T + transform[:3, 3]
    if not np.isfinite(world).all():
        raise ValueError(f"Coordenadas no finitas en {obj.name}")
    triangles = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles.ravel())
    # Ignorar vértices huérfanos al medir el tamaño de la pieza visible.
    used = np.bincount(triangles.ravel(), minlength=len(verts)) > 0
    visible = world[used]
    lo, hi = visible.min(axis=0), visible.max(axis=0)
    center, size = (lo + hi) / 2, hi - lo
    scale = float(np.linalg.norm(size))
    count, examples = 0, []
    for start in range(0, len(triangles), 65536):
        batch = triangles[start:start+65536]
        a, b, c = world[batch].transpose(1, 0, 2)
        areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        tiny = np.flatnonzero(areas <= scale**2 * 1e-12)
        count += len(tiny)
        for i in tiny[:8-len(examples)]:
            face = mesh.loop_triangles[start + int(i)]
            examples.append(dict(triangle=face.index, polygon=face.polygon_index,
                                 vertices=list(face.vertices), area=float(areas[i])))
    # Las costuras de UV y normales duplican posiciones al exportar. Contar aristas
    # coincidentes sin alterar la malla ni unir dos objetos independientes.
    ids = np.unique(verts, axis=0, return_inverse=True)[1].ravel()
    u, v, w = ids[triangles].T
    x, y = np.concatenate((u, v, w)), np.concatenate((v, w, u))
    edges = np.minimum(x, y) * len(verts) + np.maximum(x, y)
    order = np.argsort(edges)
    _, first, freq = np.unique(edges[order], return_index=True, return_counts=True)
    pairs = first[freq == 2]
    forward = (x < y)[order]
    inconsistent = int(np.count_nonzero(forward[pairs] == forward[pairs+1]))
    # Bordes y puntos aislados se cuentan sobre los índices originales.
    loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("edge_index", loops)
    edge_verts = np.empty((len(mesh.edges), 2), dtype=np.int32)
    mesh.edges.foreach_get("vertices", edge_verts.ravel())
    row = dict(name=obj.name, mesh=mesh.name, vertices=len(verts), triangles=len(triangles),
               center=[float(center[0]), float(center[2]), -float(center[1])],
               size=[float(size[0]), float(size[2]), float(size[1])],
               materials=sorted({slot.material.name for slot in obj.material_slots if slot.material}),
               uv_layers=[layer.name for layer in mesh.uv_layers],
               mirrored=bool(np.linalg.det(transform[:3, :3]) < 0),
               open_edges=int(np.count_nonzero(freq == 1)),
               nonmanifold_edges=int(np.count_nonzero(freq > 2)),
               inconsistent_edges=inconsistent, loose_edges=len(mesh.edges)-len(np.unique(loops)),
               loose_vertices=len(verts)-len(np.unique(edge_verts)), near_degenerate=count, faces=examples)
    return row, visible, world, triangles


def _gap(left, right, tolerance):
    """Las cajas solo descartan uniones. El contacto requiere muestras de la superficie."""
    import numpy as np
    from mathutils.bvhtree import BVHTree

    (a, _, fa), (b, _, fb) = left, right
    sep = np.maximum(a.min(axis=0)-b.max(axis=0), b.min(axis=0)-a.max(axis=0))
    lower = float(np.linalg.norm(np.maximum(sep, 0)))
    if lower > tolerance:
        return lower, "lower_bound", False
    if len(fa) + len(fb) > 200000:
        return None, "manual", False
    trees = [BVHTree.FromPolygons(vertices, faces, all_triangles=True)
             for _, vertices, faces in (left, right)]
    best = math.inf
    for source, target in ((a, trees[1]), (b, trees[0])):
        for point in source:
            distance = target.find_nearest(point)[3]
            if distance is not None:
                best = min(best, distance)
            if best == 0:
                return 0.0, "vertex", True
    if best <= tolerance:
        return best, "upper_bound", True
    # Intersecciones entre superficies con vértices alejados. No crear listas
    # de solapes de tamaño cuadrático para pares de alta densidad.
    if len(fa) * len(fb) <= 1000000 and trees[0].overlap(trees[1]):
        return 0.0, "overlap", True
    return best if math.isfinite(best) else None, "unconfirmed", False


def analyze(objects, rules=None):
    import bpy

    rules = validate({} if rules is None else rules)
    graph = bpy.context.evaluated_depsgraph_get()
    pieces, surfaces = {}, {}
    warnings, issues, measurements = [], [], []
    joins = rules.get("attachments", [])
    need = {r[k] for r in joins for k in ("part", "support")}
    for original in objects:
        obj = original.evaluated_get(graph)
        row, visible, vertices, faces = _measure(obj)
        key = row["name"]
        if key in pieces:
            raise ValueError(f"Nombre de pieza ambiguo · {key}")
        pieces[key] = row
        if key in need:
            surfaces[key] = visible, vertices, faces
        for prop, label in (("open_edges", "bordes abiertos"), ("loose_edges", "aristas sueltas"),
                            ("loose_vertices", "vértices aislados"), ("nonmanifold_edges", "aristas con más de dos caras"),
                            ("inconsistent_edges", "aristas con orientación discontinua"),
                            ("near_degenerate", "triángulos de área mínima"), ("mirrored", "transformación reflejada")):
            if row[prop]:
                warnings.append(f"{key} · {label} ({int(row[prop])})")
    if not pieces:
        raise ValueError("Se necesita al menos una malla.")
    for key in rules.get("closed", []):
        row = pieces.get(key)
        if not row or any(row[k] for k in ("open_edges", "nonmanifold_edges", "inconsistent_edges",
                                           "near_degenerate", "loose_edges", "loose_vertices")):
            issues.append(f"{key} · falta un volumen cerrado con orientación consistente.")
    for r in joins:
        key, support = r["part"], r["support"]
        if key not in pieces or support not in pieces:
            issues.append(f"Anclaje sin pieza · {key} / {support}")
            continue
        scale = max(pieces[key]["size"] + pieces[support]["size"])
        gap, method, passed = _gap(surfaces[key], surfaces[support], r["max_gap"] + scale * 1e-7)
        measurements.append(dict(**r, gap=gap, method=method, passed=passed))
        if not passed:
            reason = f"separación mínima {gap:.6g}" if method == "lower_bound" else "contacto sin confirmar"
            issues.append(f"{key} / {support} · {reason}. Revisa el apoyo.")
    for r in rules.get("proportions", []):
        key, ref = r["part"], r["reference"]
        if key not in pieces or ref not in pieces:
            issues.append(f"Proporción sin pieza · {key} / {ref}")
            continue
        length = pieces[key]["size"]["xyz".index(r["axis"])]
        base = pieces[ref]["size"]["xyz".index(r["reference_axis"])]
        ratio = length/base if base else None
        passed = ratio is not None and math.isclose(ratio/r["ratio"], 1.0, rel_tol=0, abs_tol=r["tolerance"]+1e-7)
        measurements.append(dict(**r, observed=ratio, passed=passed))
        if not passed:
            issues.append(f"{key} / {ref} · proporción fuera de tolerancia o referencia plana.")
    return dict(objects=list(pieces.values()), warnings=warnings, issues=issues, measurements=measurements)
