"""Proceso de Blender para medir y tratar la copia efímera del encargo."""
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atelier
import puppet
import surface


def texels(objects, resolution, scale, target):
    """Densidad por área en coordenadas transformadas. Ponderar por superficie, no por triángulo."""
    samples = []
    graph = bpy.context.evaluated_depsgraph_get()
    for source in objects:
        obj = source.evaluated_get(graph)
        mesh = obj.data
        mesh.calc_loop_triangles()
        indices = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", indices.ravel())
        a, b, c = puppet.positions(obj)[indices].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b-a, c-a), axis=1) * .5 * scale**2
        pixels = np.zeros(len(area))
        if mesh.uv_layers.active:
            uv = np.empty((len(mesh.loops), 2), dtype=np.float32)
            mesh.uv_layers.active.uv.foreach_get("vector", uv.ravel())
            mesh.loop_triangles.foreach_get("loops", indices.ravel())
            p, q, r = uv.astype(float)[indices].transpose(1, 0, 2)
            x, y = (q-p).T
            u, v = (r-p).T
            pixels = np.abs(x*v - y*u) * .5 * resolution**2
        samples.append(np.column_stack((area, pixels)))
    area, pixels = np.concatenate(samples).T
    if not np.isfinite(pixels).all() or not area.sum() > 0:
        raise ValueError("Comprueba las coordenadas UV y el área del modelo.")
    valid = (area > 0) & (pixels > 0)
    density = np.sqrt(pixels[valid] / area[valid])
    weights = area[valid] / area.sum()
    order = np.argsort(density)
    percentiles = {}
    if len(order):
        cumulative = np.cumsum(weights[order])
        for pct in (10, 50, 90):
            idx = np.searchsorted(cumulative, pct / 100 * cumulative[-1])
            percentiles["p" + str(pct)] = round(float(density[order[idx]]), 3)
    pct = None
    if target:
        pct = round(float(weights[np.abs(density-target) <= target*.25].sum()) * 100, 4)
    return dict(resolution=resolution, mapped_pct=round(float(weights.sum()) * 100, 4),
                px_per_stud=percentiles, on_target_pct=pct, target=target)


def bake(objects, out, size):
    # El albedo ya crea HarnessAtlas sin sobrescribir las UV de lectura.
    bpy.context.preferences.filepaths.save_version = 0
    # Un mapa tangente existente debe seguir usando la base de las UV originales.
    for obj in objects:
        for slot in obj.material_slots:
            if slot.material and slot.material.node_tree:
                for node in slot.material.node_tree.nodes:
                    if node.type == "NORMAL_MAP" and not node.uv_map:
                        node.uv_map = obj.data.uv_layers.active.name
    surface.bake_color(objects, out, size)
    scene = bpy.context.scene
    scene.cycles.samples = 8
    materials = {slot.material for obj in objects for slot in obj.material_slots}
    for kind in ("NORMAL", "AO"):
        image = bpy.data.images.new(kind, width=size, height=size, alpha=True, is_data=True)
        image.generated_color = (0, 0, 0, 0)
        for mat in materials:
            nodes = mat.node_tree.nodes
            target = nodes.new("ShaderNodeTexImage")
            target.image = image
            target.location = (-1200, 800 if kind == "NORMAL" else 480)
            nodes.active = target
        result = bpy.ops.object.bake(type=kind, normal_space="TANGENT", margin=max(1, size//256),
                                     use_clear=True, uv_layer="HarnessAtlas")
        data = np.empty(size * size * 4, dtype=np.float32)
        image.pixels.foreach_get(data)
        if "FINISHED" not in result or not np.isfinite(data).all() or not data[3::4].any():
            raise ValueError("Falló el horneado de " + kind)
        image.filepath_raw = str(out / (kind.lower() + ".png"))
        image.file_format = "PNG"
        image.save()
        image.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "atlas.blend"), compress=True)


def materials(objects):
    profiles = set()
    for material in {s.material for obj in objects for s in obj.material_slots if s.material}:
        nodes = material.node_tree.nodes if material.node_tree else []
        shader = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        if shader:
            def value(name):
                socket = shader.inputs[name]
                return "map" if socket.is_linked else f"{socket.default_value:.2f}"
            profiles.add((value("Metallic"), value("Roughness"), bool(shader.inputs["Normal"].is_linked)))
    return sorted(profiles)


def views(out, label, bounds):
    studio = atelier.setup(bounds)
    bpy.context.scene.cycles.samples = 4
    for name, direction in (("front", (0, -1, 0)), ("side", (1, 0, 0))):
        atelier.render(studio, out / f"{label}-{name}.png", 128, direction, .85)


def motion(objects, cfg, scale):
    scene = bpy.context.scene
    rigs = [o for o in scene.objects if o.type == "ARMATURE"]
    if len(rigs) != 1 or not bpy.data.actions:
        raise ValueError("Se necesita un solo esqueleto con acción.")
    bones = [dict(name=b.name, parent=b.parent.name if b.parent else None) for b in rigs[0].data.bones]
    counts, influences = puppet.check_weights(objects, dict(bones=bones))
    start = min(a.frame_range[0] for a in bpy.data.actions)
    end = max(a.frame_range[1] for a in bpy.data.actions)
    seconds = (end-start) * scene.render.fps_base / scene.render.fps
    steps = max(1, math.ceil(seconds * cfg["fps"] - .00001))
    total = sum(len(o.data.vertices) for o in objects)
    if not 0 < seconds or steps > 240 or total * (steps + 1) > 8000000:
        raise ValueError("Divide el clip. Límite de 240 intervalos y 8 millones de vértices evaluados.")

    def seek(frame):
        scene.frame_set(math.floor(frame), subframe=frame-math.floor(frame))

    seek(start)
    edges, rest = [], []
    for obj in objects:
        points = puppet.positions(obj)
        ids = np.empty((len(obj.data.edges), 2), dtype=np.int32)
        obj.data.edges.foreach_get("vertices", ids.ravel())
        lengths = np.linalg.norm(points[ids[:, 0]] - points[ids[:, 1]], axis=1)
        valid = lengths > 1e-6 * cfg["width"] / scale
        edges.append(ids[valid])
        rest.append(lengths[valid])
    samples, bad = [], []
    initial = []
    for i in range(steps+1):
        t = min(i/cfg["fps"], seconds) if i < steps else seconds
        seek(start + t * (end-start) / seconds)
        graph = bpy.context.evaluated_depsgraph_get()
        displacement, minimum, maximum = 0., 1., 1.
        suspects = set()
        for j, obj in enumerate(objects):
            current = puppet.positions(obj.evaluated_get(graph))
            if not np.isfinite(current).all():
                raise ValueError("Vértices no finitos en la muestra " + str(i))
            if not i:
                initial.append(current)
            displacement = max(displacement, float(np.linalg.norm(current-initial[j], axis=1).max()))
            if not len(edges[j]):
                continue
            a, b = edges[j].T
            ratio = np.linalg.norm(current[a]-current[b], axis=1) / rest[j]
            minimum = min(minimum, float(ratio.min()))
            maximum = max(maximum, float(ratio.max()))
            for index in (ratio.argmin(), ratio.argmax()):
                if not .55 <= ratio[index] <= 1.5:
                    for vertex in edges[j][index]:
                        for group in obj.data.vertices[int(vertex)].groups:
                            if group.weight >= .1:
                                suspects.add(obj.vertex_groups[group.group].name)
        samples.append(dict(sample=i, seconds=round(t, 6), displacement_studs=displacement*scale,
                            min_edge_ratio=minimum, max_edge_ratio=maximum))
        if minimum < .55 or maximum > 1.5:
            bad.append(dict(sample=i, bones=sorted(suspects)))
    seek(start)
    return dict(samples=samples, fps=cfg["fps"], max_influences=influences, vertices_by_bone=counts,
                bad_frames=bad, travel_studs=max(s["displacement_studs"] for s in samples),
                closure_studs=samples[-1]["displacement_studs"])


def main(root):
    if bpy.app.version < (4, 3, 0):
        raise ValueError("Selecciona Blender 4.3 o posterior para esta revisión.")
    cfg = json.loads((root / "settings.json").read_bytes())
    out = root / "output"
    src = root / "source.glb"
    transform = cfg["quads"] or cfg["atlas"]
    objects = atelier.load(src)
    before = atelier.measured(objects)
    if before["bounds"]["size"][0] <= 0:
        raise ValueError("El plano frontal del modelo debe tener ancho.")
    scale = cfg["width"] / before["bounds"]["size"][0]
    report = dict(blender=bpy.app.version_string, before=before, joined_pairs=0)
    if transform:
        views(out, "source", before["bounds"])
        objects = surface.static_objects(src)
        if cfg["ratio"]:
            atelier.reduce_meshes(objects, cfg["ratio"])
        unique = list({o.data: o for o in objects}.values())
        if cfg["quads"]:
            report["joined_pairs"] = sum(surface.quadrangulate(o.data) for o in unique)
        surface.unwrap(unique)
        objects = surface.export(out, "candidate")
    if cfg["animated"]:
        report["motion"] = motion(objects, cfg, scale)
    report["after"] = atelier.measured(objects)
    report["materials"] = materials(objects)
    report["texels"] = texels(objects, cfg["resolution"], scale, cfg["density"])
    if cfg["atlas"]:
        report["original_texels"] = report["texels"]
        bake(objects, out, cfg["atlas"])
        report["texels"] = texels(objects, cfg["atlas"], scale, cfg["density"])
        objects = atelier.load(out / "candidate.glb")
    if transform or cfg["family"]:
        views(out, "result", before["bounds"])
    if cfg["family"]:
        family = atelier.load(root / "family.glb")
        report["family_materials"] = materials(family)
        views(out, "family", atelier.measured(family)["bounds"])
    (out / "report.json").write_text(json.dumps(report, allow_nan=False), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[-1]))
