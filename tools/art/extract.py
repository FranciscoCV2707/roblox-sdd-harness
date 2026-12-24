"""Exporta una pieza estática desde una sesión desechable de Blender. Nunca guarda el proyecto de entrada."""
import json
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atelier
import geometry


def repair(obj):
    """Solo elimina retrocesos exactos de contorno en sólidos planos sin UV ni deformaciones."""
    data = obj.data
    if (data.users != 1 or data.uv_layers or data.shape_keys or obj.modifiers or
            data.color_attributes or data.has_custom_normals or len(data.polygons) > 20000):
        return False
    bm = bmesh.new()
    try:
        bm.from_mesh(data)
        if not all(e.is_manifold and e.is_contiguous for e in bm.edges):
            return False
        before = bm.calc_volume(signed=True)
        targets = {}
        for face in bm.faces:
            if not 5 <= len(face.verts) <= 256:
                continue
            for loop in face.loops:
                v = loop.vert
                a, b = loop.link_loop_prev.vert, loop.link_loop_next.vert
                d, e = a.co-v.co, b.co-v.co
                if d.dot(e) > 0 and d.cross(e).length <= 1e-7*d.length*e.length:
                    targets[v] = a if d.length < e.length else b
        if not targets or set(targets) & set(targets.values()):
            return False
        bmesh.ops.weld_verts(bm, targetmap=targets)
        bm.normal_update()
        if (not all(e.is_manifold and e.is_contiguous for e in bm.edges)
                or abs(bm.calc_volume(signed=True)-before) > abs(before)*1e-5):
            return False
        bm.to_mesh(data)
        data.update()
        return True
    finally:
        bm.free()


def run(out, fix):
    visible = [o for o in bpy.context.view_layer.objects if o.visible_get() and not o.hide_render]
    objects = [o for o in visible if o.type == "MESH"]
    if not objects or any(o.type not in ("MESH", "LIGHT", "CAMERA", "EMPTY") or o.is_instancer
                          or o.animation_data for o in visible) or any(
            o.data.shape_keys or o.find_armature() for o in objects):
        raise ValueError("Usa una copia estática con mallas visibles. Realiza las instancias antes de exportar.")
    initial = atelier.measured(objects)
    changed = [o.name for o in objects if repair(o)] if fix else []
    bpy.context.view_layer.update()
    before = atelier.measured(objects)
    source = geometry.analyze(objects, {})
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    if not all(o.select_get() for o in objects):
        raise ValueError("Faltan objetos seleccionables.")
    path = out / "candidate.glb"
    if "FINISHED" not in bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                                                     export_apply=True, export_animations=False):
        raise ValueError("No se pudo exportar.")
    imported = atelier.load(path)
    after = atelier.measured(imported)
    qa = geometry.analyze(imported, {})
    issues = list(qa["issues"])
    if before["triangles"] != after["triangles"]:
        issues.append("El número de triángulos cambió al reimportar.")
    if after["degenerate"] or after["reversed"]:
        issues.append("Hay triángulos degenerados o volúmenes invertidos tras exportar.")
    report = dict(initial=initial, changed=changed, evaluated=before, imported=after,
                  source_qa=source, exported_qa=qa, issues=issues)
    (out/"inspection.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False), encoding="utf8")


if __name__ == "__main__":
    dest, repair_flag = sys.argv[sys.argv.index("--")+1:]
    run(Path(dest), repair_flag == "repair")
