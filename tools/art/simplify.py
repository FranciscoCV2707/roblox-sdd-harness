"""Ejecutar solo dentro de Blender, desde tools/rbx/optimize.py."""
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector


def strip(mesh):
    """Eliminar componentes desconectados estrictamente dentro de una envoltura convexa opaca."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    try:
        bm.normal_update()
        pending = set(bm.verts)
        groups = []
        while pending:
            component = set()
            stack = [pending.pop()]
            while stack:
                point = stack.pop()
                component.add(point)
                for edge in point.link_edges:
                    other = edge.other_vert(point)
                    if other in pending:
                        pending.remove(other)
                        stack.append(other)
            groups.append(component)
        # No intentar el análisis cuadrático sobre objetos complejos.
        if len(groups) < 2 or len(bm.faces) * len(bm.verts) > 5_000_000:
            return 0
        hidden = set()
        for group in groups:
            if len(group) < 4 or not all(e.is_manifold and e.is_contiguous for v in group for e in v.link_edges):
                continue
            faces = {face for v in group for face in v.link_faces}
            planes = [(f.verts[0].co, f.normal) for f in faces]
            if not planes or any((v.co - pt).dot(n) > 1e-6 for v in group for pt, n in planes):
                continue
            for other in groups:
                if other is not group and all((v.co - pt).dot(n) < -1e-6 for v in other for pt, n in planes):
                    hidden.update(other)
        if hidden:
            bmesh.ops.delete(bm, geom=list(hidden), context="VERTS")
            bm.to_mesh(mesh)
        return len(hidden)
    finally:
        bm.free()


def bounds(objects):
    corners = [obj.matrix_world @ Vector(point) for obj in objects for point in obj.bound_box]
    low = Vector(min(v[i] for v in corners) for i in range(3))
    high = Vector(max(v[i] for v in corners) for i in range(3))
    size, center = high-low, (high+low)/2
    if not all(math.isfinite(n) for n in (*size, *center)) or size.length < 1e-6:
        raise ValueError("Dimensiones inválidas.")
    # Blender usa Z vertical. El archivo GLB usa Y vertical.
    return center, size, dict(center=[center.x, center.z, -center.y], size=[size.x, size.z, size.y])


def camera(scene, center, size):
    d = size.length
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.render.resolution_x = scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.world = bpy.data.worlds.new("Ambient")
    scene.world.color = (0.25, 0.25, 0.25)
    bpy.ops.object.light_add(type="AREA", location=center + Vector((0.6, -1.3, 1.7))*d)
    light = bpy.context.object
    light.data.size = d
    light.data.energy = 40*d*d
    light.rotation_euler = (center-light.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add(location=center + Vector((1, -2, 0.8))*d)
    camera = bpy.context.object
    camera.rotation_euler = (center-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = d*1.05
    camera.data.clip_start = d*0.001
    camera.data.clip_end = d*10
    scene.camera = camera


def render(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def export(objects, path):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    result = bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB",
                                      export_yup=True, export_animations=False)
    if "FINISHED" not in result:
        raise ValueError("Falló la exportación de la malla.")


def triangles(objects):
    return sum(len(obj.data.loop_triangles) for obj in objects)


def reduce_to(objects, unique, budget):
    # Cada instancia usa los mismos datos. Aplicar una sola vez a la malla compartida.
    for _ in range(4):
        current = triangles(objects)
        if current <= budget:
            return
        for obj in unique:
            if len(obj.data.loop_triangles) <= 4:
                continue
            modifier = obj.modifiers.new("Budget", "DECIMATE")
            modifier.ratio = max(4/len(obj.data.loop_triangles), budget/current * 0.98)
            modifier.use_collapse_triangulate = True
            graph = bpy.context.evaluated_depsgraph_get()
            simplified = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
            obj.modifiers.remove(modifier)
            if len(simplified.polygons) and len(simplified.loop_triangles) < len(obj.data.loop_triangles):
                obj.data.user_remap(simplified)
        bpy.context.view_layer.update()
        if triangles(objects) >= current:
            break
    if triangles(objects) > budget:
        raise ValueError(f"No se pudo reducir a {budget} triángulos. Revisa la cantidad de piezas.")


def main(root):
    dest = root / "result"
    cfg = json.loads((root / "options.json").read_bytes())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(root / "source.glb"))
    scene = bpy.context.scene
    objects = [obj for obj in scene.objects if obj.type == "MESH"]
    if not objects:
        raise ValueError("El archivo no contiene mallas en la escena.")
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    unique = list({obj.data: obj for obj in objects}.values())
    center, size, box = bounds(objects)
    if cfg["preview"]:
        camera(scene, center, size)
        render(scene, dest / "before.png")
    for image in bpy.data.images:
        if image.source != "FILE":
            continue
        w, h = image.size
        if min(w, h) < 1:
            raise ValueError("No se pudo leer una textura.")
        scale = cfg["resolution"]/max(w, h)
        if scale < 1:
            image.scale(max(1, int(w*scale)), max(1, int(h*scale)))
            # El exportador reutiliza el JPEG/PNG original si no detecta píxeles modificados.
            image.pixels[0] = image.pixels[0]
            image.update()
    removed = sum(strip(obj.data) for obj in unique) if cfg["strip_interior"] else 0
    report = dict(blender=bpy.app.version_string, bounds=box, interior_vertices_removed=removed, levels=[])
    budget = cfg["budget"]
    for i in range(2 if cfg["lod"] else 1):
        if i:
            budget = max(12, triangles(objects)//2)
            if budget >= triangles(objects):
                raise ValueError("El modelo ya es demasiado simple para otro LOD.")
        reduce_to(objects, unique, budget)
        file = f"lod{i}.glb"
        export(objects, dest / file)
        report["levels"].append(dict(file=file, budget=budget, bounds=bounds(objects)[2]))
        if i == 0 and cfg["preview"]:
            render(scene, dest / "after.png")
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    collider = bpy.context.object
    collider.name = "CollisionProxy"
    collider.dimensions = [max(side, size.length*0.001) for side in size]
    bpy.context.view_layer.update()
    export([collider], dest / "collision.glb")
    (dest / "report.json").write_text(json.dumps(report, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
