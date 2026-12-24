"""Asociar geometría a huesos y verificar la deformación de la copia reimportada."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atelier
import surface


def skeleton(bounds, bones):
    center, size = np.array(bounds["center"]), np.array(bounds["size"])

    def point(coords):
        x, y, z = center + size * (np.array(coords) - .5)
        return x, -z, y

    rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Skeleton"))
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    rig.show_in_front = True
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        edits = rig.data.edit_bones
        for spec in bones:
            b = edits.new(spec["name"])
            b.head = point(spec["head"])
            b.tail = point(spec["tail"])
            if b.length <= 1e-5:
                raise ValueError("Hueso demasiado corto para la malla · " + spec["name"])
            if "parent" in spec:
                b.parent = edits[spec["parent"]]
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def components(mesh):
    """Solo para clasificar las piezas, tratar las costuras coincidentes como uniones."""
    parents = list(range(len(mesh.vertices)))

    def find(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    same = {}
    for v in mesh.vertices:
        parents[v.index] = same.setdefault(tuple(v.co), v.index)
    for e in mesh.edges:
        a, b = map(find, e.vertices)
        parents[a] = b
    groups = {}
    for i in range(len(parents)):
        groups.setdefault(find(i), []).append(i)
    return groups.values()


def positions(obj):
    coords = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get("co", coords.ravel())
    transform = np.asarray(obj.matrix_world)
    return coords @ transform[:3, :3].T + transform[:3, 3]


def rigid(obj, bones, groups, bounds):
    xyz = positions(obj)[:, [0, 2, 1]]
    xyz[:, 2] *= -1
    uvw = .5 + (xyz - bounds["center"]) / np.maximum(bounds["size"], 1e-12)
    for ids in components(obj.data):
        pts = uvw[ids]
        center = (pts.min(axis=0)+pts.max(axis=0))/2
        idx = 0
        for i, b in enumerate(bones[1:], 1):
            low, high = b["region"]
            if all(lo <= x <= hi for lo, x, hi in zip(low, center, high)):
                idx = i
                break
        groups[idx].add(ids, 1., "REPLACE")


def smooth(obj, rig, groups, scale):
    """Distancia a los segmentos en reposo. Limitar la mezcla a cuatro influencias."""
    points = positions(obj)
    for start in range(0, len(points), 8192):
        pts = points[start:start+8192]
        distances = []
        for g in groups:
            b = rig.data.bones[g.name]
            d = np.array(b.tail_local - b.head_local)
            rel = pts - np.array(b.head_local)
            t = np.clip((rel*d).sum(axis=1)/(d@d), 0, 1)
            distances.append(((rel - t[:, None]*d)**2).sum(axis=1))
        dist = np.stack(distances, axis=1)
        nearest = np.argsort(dist, axis=1)[:, :4]
        w = 1 / (np.take_along_axis(dist, nearest, axis=1) + (.01*scale)**2)
        w[w < .001*w.max(axis=1, keepdims=True)] = 0
        w /= w.sum(axis=1, keepdims=True)
        for i, (indices, weights) in enumerate(zip(nearest, w)):
            for ix, weight in zip(indices, weights):
                if weight > 0:
                    groups[ix].add([start+i], weight, "REPLACE")


def bind(objects, rig, bounds, cfg):
    if sum(len(obj.data.vertices) for obj in objects) > 200000:
        raise ValueError("Reduce el modelo a un máximo de 200 000 vértices.")
    transforms = [obj.matrix_world.copy() for obj in objects]
    for obj, mat in zip(objects, transforms):
        if mat.to_3x3().determinant() <= 0:
            raise ValueError("Aplica las escalas negativas antes de asociar los huesos.")
        obj.data = obj.data.copy()
        obj.data.transform(mat)
        obj.parent = rig
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_world = Matrix.Identity(4)
        groups = [obj.vertex_groups.new(name=b["name"]) for b in cfg["bones"]]
        if cfg["binding"] == "rigid":
            rigid(obj, cfg["bones"], groups, bounds)
        else:
            smooth(obj, rig, groups, max(bounds["size"]))
        obj.modifiers.new("Rig", "ARMATURE").object = rig


def animate(rig, cfg):
    scene = bpy.context.scene
    scene.render.fps = cfg["fps"]
    scene.frame_start, scene.frame_end = 1, cfg["poses"][-1]["frame"]
    for p in cfg["poses"]:
        for b in rig.pose.bones:
            b.rotation_mode = "XYZ"
            b.rotation_euler = tuple(map(math.radians, p["angles"].get(b.name, [0, 0, 0])))
            b.keyframe_insert(data_path="rotation_euler", frame=p["frame"])
    rig.animation_data.action.name = "Gesture"
    scene.frame_set(1)


def check_weights(objects, cfg):
    rigs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    counts = {b["name"]: 0 for b in cfg["bones"]}
    if len(rigs) != 1 or set(rigs[0].data.bones.keys()) != set(counts) or not bpy.data.actions:
        raise ValueError("El GLB reimportado perdió huesos o movimiento.")
    for spec in cfg["bones"]:
        parent = rigs[0].data.bones[spec["name"]].parent
        if spec.get("parent") != (parent.name if parent else None):
            raise ValueError("La jerarquía exportada cambió · " + spec["name"])
    maximum = 0
    for obj in objects:
        if not any(m.type == "ARMATURE" and m.object == rigs[0] for m in obj.modifiers):
            raise ValueError("Malla suelta tras la exportación · " + obj.name)
        for v in obj.data.vertices:
            weights = [g for g in v.groups if g.weight > 0]
            maximum = max(maximum, len(weights))
            if maximum > 4 or abs(sum(g.weight for g in weights)-1) > .001:
                raise ValueError("Revisa pesos en el GLB · " + obj.name)
            for g in weights:
                counts[obj.vertex_groups[g.group].name] += 1
    return counts, maximum


def previews(objects, cfg, out, size):
    # El importador adapta los tiempos en segundos del GLB al reloj de una escena nueva.
    scene = bpy.context.scene
    start, end = bpy.data.actions[0].frame_range
    factor = scene.render.fps / (scene.render.fps_base * cfg["fps"])
    if abs((end-start) - factor*(cfg["poses"][-1]["frame"]-1)) > .01:
        raise ValueError("Duración de la animación alterada al reimportar.")

    def seek(frame):
        pos = start + (frame-1) * factor
        scene.frame_set(math.floor(pos), subframe=pos-math.floor(pos))

    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    poses = []
    for i, p in enumerate(cfg["poses"], 1):
        seek(p["frame"])
        stats = atelier.measured(objects)
        if stats["degenerate"] or stats["reversed"]:
            raise ValueError("Geometría incorrecta en pose " + str(i))
        if i == 1:
            after = stats
        graph = bpy.context.evaluated_depsgraph_get()
        points = np.concatenate([positions(obj.evaluated_get(graph)) for obj in objects])
        if i == 1:
            rest = points
        shift = float(np.linalg.norm(points-rest, axis=1).max())
        poses.append(dict(frame=p["frame"], file=f"pose-{i:02}.png", displacement=shift))
        bounds = stats["bounds"]
        half = np.array(bounds["size"])/2
        low = np.minimum(low, bounds["center"] - half)
        high = np.maximum(high, bounds["center"] + half)
    if max(p["displacement"] for p in poses) < 1e-5 * max(high-low):
        raise ValueError("Las poses no mueven la geometría. Revisa el ajuste de los huesos.")
    stage = atelier.setup(dict(center=(high+low)/2, size=high-low))
    for p in poses:
        seek(p["frame"])
        atelier.render(stage, out / p["file"], size, (.24, -1, .18), .92)
    return after, poses


def main(root):
    settings = json.loads((root / "settings.json").read_text(encoding="utf8"))
    cfg = settings["rig"]
    out = root / "output"
    objects = surface.static_objects(root / "source.glb")
    before = atelier.measured(objects)
    rig = skeleton(before["bounds"], cfg["bones"])
    bind(objects, rig, before["bounds"], cfg)
    animate(rig, cfg)
    result = surface.export(out, "puppet", animated=True)
    counts, maximum = check_weights(result, cfg)
    after, poses = previews(result, cfg, out, settings["size"])
    if (before["triangles"] != after["triangles"] or before["materials"] > after["materials"]
            or before["uv_meshes"] > after["uv_meshes"]
            or max(math.dist(before["bounds"][k], after["bounds"][k]) for k in ("size", "center"))
            > max(before["bounds"]["size"]) * .001):
        raise ValueError("Cambió la geometría, el material o el reposo.")
    report = dict(blender=bpy.app.version_string, before=before, after=after, binding=cfg["binding"],
                  vertices_by_bone=counts, unweighted_bones=[n for n, c in counts.items() if not c],
                  max_influences=maximum, fps=cfg["fps"], poses=poses)
    (out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[-1]))
