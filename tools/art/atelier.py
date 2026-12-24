"""Estudio de revisión sin interfaz. El coordinador valida y aísla el GLB antes de iniciar Blender."""
import argparse
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
import numpy as np


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(path), disable_bone_shape=True):
        raise ValueError("No se pudo leer la escena.")
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    bpy.context.view_layer.update()
    return [obj for obj in scene.objects if obj.type == "MESH"]


def measured(objects):
    """Medir la pose visible, incluidas las transformaciones de cada instancia."""
    graph = bpy.context.evaluated_depsgraph_get()
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    triangles = degenerate = reversed_count = 0
    for original in objects:
        obj = original.evaluated_get(graph)
        mesh = obj.data
        mesh.calc_loop_triangles()
        count = len(mesh.loop_triangles)
        if not count:
            raise ValueError("Malla sin caras.")
        triangles += count
        vertices = np.empty((len(mesh.vertices), 3), dtype=np.float32)
        mesh.vertices.foreach_get("co", vertices.ravel())
        transform = np.asarray(obj.matrix_world)
        world = vertices @ transform[:3, :3].T + transform[:3, 3]
        a, b = world.min(axis=0), world.max(axis=0)
        low, high = np.minimum(low, a), np.maximum(high, b)
        world -= (a + b) / 2
        faces = np.empty((count, 3), dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", faces.ravel())
        volume = 0
        for start in range(0, count, 65536):
            p, q, r = world[faces[start:start+65536]].transpose(1, 0, 2)
            normals = np.cross(q - p, r - p)
            degenerate += int(np.count_nonzero(np.all(normals == 0, axis=1)))
            volume += np.einsum("ij,ij->", p, normals)
        # El volumen firmado solo permite inferir la orientación de superficies cerradas.
        # Un vértice de glTF puede estar duplicado por las costuras UV o las normales.
        if volume * np.linalg.det(transform[:3, :3]) < 0:
            weld = np.unique(vertices, axis=0, return_inverse=True)[1].ravel()
            u, v, w = weld[faces].T
            x, y = np.concatenate((u, v, w)), np.concatenate((v, w, u))
            n = len(vertices)
            if np.array_equal(np.sort(x*n+y), np.sort(y*n+x)):
                reversed_count += 1
    size = high - low
    if not np.isfinite(size).all() or not 1e-6 < size.max() < 1e9:
        raise ValueError("Escena sin geometría visible o dimensiones inválidas.")
    center = (high + low) / 2
    bounds = dict(center=[center[0], center[2], -center[1]], size=[size[0], size[2], size[1]])
    materials = {slot.material for obj in objects for slot in obj.material_slots if slot.material}
    return dict(bounds=bounds, meshes=len(objects), triangles=triangles, degenerate=degenerate,
                reversed=reversed_count, materials=len(materials),
                uv_meshes=sum(bool(obj.data.uv_layers) for obj in objects))


def setup(bounds):
    x, y, z = bounds["center"]
    w, h, depth = bounds["size"]
    center = Vector((x, -z, y))
    span = Vector((w, depth, h))
    d = span.length
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 28
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = False
    scene.cycles.seed = 17
    scene.render.film_transparent = True
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.world = bpy.data.worlds.new("Ambiente")
    scene.world.color = (0.28, 0.31, 0.36)
    for direction, width, power, rgb in (
        ((-0.85, -1.2, 1.3), 1.00, 52, (1, 0.91, 0.81)),
        ((1.3, -0.6, 0.6), 1.15, 24, (0.79, 0.90, 1)),
        ((0.6, 1.05, 1.1), 0.7, 63, (0.90, 0.97, 1)),
    ):
        bpy.ops.object.light_add(type="AREA", location=center + d * Vector(direction))
        lamp = bpy.context.object
        lamp.data.shape = "DISK"
        lamp.data.size = width * d
        lamp.data.energy = power * d**2
        lamp.data.color = rgb
        lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.clip_start = d * 0.001
    cam.data.clip_end = d * 10
    scene.camera = cam
    return center, span


def render(stage, path, size, direction, coverage, perspective=False):
    center, span = stage
    scene = bpy.context.scene
    scene.render.resolution_x = scene.render.resolution_y = size
    cam = scene.camera
    cam.location = center + 3 * span.length * Vector(direction).normalized()
    rotation = (center - cam.location).to_track_quat("-Z", "Y")
    cam.rotation_euler = rotation.to_euler()
    # Ajustar la proyección de la caja a cada vista sin recortar objetos altos o anchos.
    projection = np.abs(np.asarray(rotation.to_matrix()).T) @ np.array(span)
    cam.data.ortho_scale = max(projection[:2]) / coverage
    cam.data.type = "PERSP" if perspective else "ORTHO"
    if perspective:
        cam.data.lens = 50
        distance = projection[2] / 2 + cam.data.ortho_scale * cam.data.lens / cam.data.sensor_width
        cam.location = center + float(distance) * Vector(direction).normalized()
    scene.render.filepath = str(path)
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise ValueError("Falló el render de revisión.")


def reduce_meshes(objects, ratio):
    for mesh, obj in {obj.data: obj for obj in objects}.items():
        if len(mesh.loop_triangles) < 24:
            continue
        # Una costura de sombreado de glTF suele separar las caras del mismo sólido.
        # Soldar posiciones coincidentes solo para la copia que se exportará como LOD.
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-8)
            if len(bm.faces) == len(mesh.polygons):
                bm.to_mesh(mesh)
        finally:
            bm.free()
        materials = {p.material_index for p in mesh.polygons}
        modifier = obj.modifiers.new("Fondo", "DECIMATE")
        modifier.use_collapse_triangulate = True
        # Si el ratio pedido elimina un material, probar una reducción menos agresiva.
        for fraction in (ratio, (1 + ratio) / 2, (3 + ratio) / 4):
            modifier.ratio = fraction
            graph = bpy.context.evaluated_depsgraph_get()
            candidate = bpy.data.meshes.new_from_object(obj.evaluated_get(graph),
                                                        preserve_all_data_layers=True, depsgraph=graph)
            if (len(candidate.uv_layers) >= len(mesh.uv_layers) and len(candidate.polygons)
                    and {p.material_index for p in candidate.polygons} == materials):
                mesh.user_remap(candidate)
                break
            bpy.data.meshes.remove(candidate)
        obj.modifiers.remove(modifier)
    bpy.context.view_layer.update()


def background(objects, report, dest, ratio, size, designed=None):
    warnings = report["warnings"]
    if report["skinned"] or bpy.data.actions or any(obj.data.shape_keys for obj in objects):
        warnings.append("Prepara el LOD a mano para conservar el rig y la animación.")
        return None
    if report["degenerate"] or report["reversed"]:
        warnings.append("Corrige primero las caras degeneradas o la orientación.")
        return None
    path = dest / "lod.glb"
    if designed:
        path.write_bytes(designed.read_bytes())
    else:
        reduce_meshes(objects, ratio)
        if "FINISHED" not in bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB",
                                                        export_animations=False, export_lights=False,
                                                        export_cameras=False):
            raise ValueError("No se pudo exportar el LOD.")
    # Comparar la geometría realmente reimportada en lugar de confiar en el ratio solicitado.
    stats = measured(load(path))
    original = report["bounds"]
    max_delta = max(math.dist(stats["bounds"][key], original[key]) for key in ("center", "size"))
    if (stats["triangles"] >= report["triangles"] or stats["degenerate"] or stats["reversed"]
            or max_delta > 0.05 * max(original["size"])
            or any(stats[k] < report[k] for k in ("meshes", "uv_meshes", "materials"))):
        path.unlink()
        warnings.append("Reducción descartada. Revisa la silueta y crea un LOD manual.")
        return None
    render(setup(original), dest / "lod.png", size, (0.68, -1, 0.48), 0.85, True)
    return dict(file=path.name, triangles=stats["triangles"], bounds=stats["bounds"],
                method="profiles" if designed else "decimate")


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--size", type=int, default=384)
    parser.add_argument("--ratio", type=float, default=0.45)
    parser.add_argument("--designed", type=Path)
    parser.add_argument("--rules", type=Path)
    args = parser.parse_args(argv)
    if not (64 <= args.size <= 1024 and 0 <= args.ratio < 1):
        parser.error("Usa 64..1024 px y 0 <= ratio < 1.")
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise FileExistsError("Se necesita un directorio vacío.")
    objects = load(args.input.resolve())
    report = measured(objects)
    report.update(blender=bpy.app.version_string, warnings=[], lod=None, views=[],
                  skinned=any(obj.type == "ARMATURE" for obj in bpy.context.scene.objects))
    if any(obj.matrix_world.to_3x3().determinant() < 0 for obj in objects):
        report["warnings"].append("Hay instancias reflejadas. Revisa las normales al importar.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import geometry
    rules = json.loads(args.rules.read_text(encoding="utf8")) if args.rules else {}
    report["geometry"] = geometry.analyze(objects, rules)
    report["warnings"].extend(report["geometry"]["warnings"])
    stage = setup(report["bounds"])
    for name, direction in (("front", (0, -1, 0)), ("three", (0.68, -1, 0.48)),
                            ("side", (1, 0, 0)), ("mobile", (-0.46, -1, 0.62)),
                            ("back", (0, 1, 0)), ("top", (0, 0, 1)),
                            ("other", (-0.85, -1, 0.25)), ("rear", (0.75, 1, 0.55)),
                            ("clay", (0.68, -1, 0.48))):
        path = dest / (name + ".png")
        mobile = name == "mobile"
        if name == "clay":
            clay = bpy.data.materials.new("Arcilla neutra")
            clay.diffuse_color = (0.53, 0.53, 0.53, 1)
            clay.roughness = 0.8
            bpy.context.view_layer.material_override = clay
        render(stage, path, max(64, args.size // 2) if mobile else args.size,
               direction, 0.41 if mobile else 0.85, name not in ("front", "back", "side", "top"))
        report["views"].append(path.name)
    bpy.context.view_layer.material_override = None
    if args.ratio:
        report["lod"] = background(objects, report, dest, args.ratio, args.size, args.designed)
    (dest / "report.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
