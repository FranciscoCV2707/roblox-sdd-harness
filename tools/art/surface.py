"""Operaciones UV y de materiales sobre una copia de trabajo aislada."""
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atelier


def static_objects(path):
    objects = atelier.load(path)
    if bpy.data.actions or bpy.data.armatures or any(o.data.shape_keys for o in objects):
        raise ValueError("Este tratamiento requiere una escena estática sin formas animadas.")
    return objects


def quadrangulate(mesh):
    """Conservar las discontinuidades de UV, material, costuras y aristas marcadas."""
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.normal_update()
        before = len(bm.faces)
        if before != len(mesh.polygons):
            return 0
        bmesh.ops.join_triangles(bm, faces=[f for f in bm.faces if len(f.verts) == 3],
                                 cmp_seam=True, cmp_sharp=True, cmp_uvs=True, cmp_vcols=True,
                                 cmp_materials=True, angle_face_threshold=math.radians(.2),
                                 angle_shape_threshold=math.radians(38))
        joined = before - len(bm.faces)
        if joined:
            probe = mesh.copy()
            try:
                bm.to_mesh(probe)
                if probe.validate(clean_customdata=False):
                    return 0
            finally:
                bpy.data.meshes.remove(probe)
            bm.to_mesh(mesh)
            mesh.update()
        return joined
    finally:
        bm.free()


def unwrap(objects):
    """Desplegar juntas las mallas nuevas. Nunca deshacer un mapa UV existente."""
    fresh = [o for o in objects if not o.data.uv_layers]
    if not fresh:
        return 0
    project(fresh)
    return len(fresh)


def project(fresh, margin=.02):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in fresh:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = fresh[0]
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.mesh.select_all(action="SELECT")
        result = bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=margin,
                                          correct_aspect=False, scale_to_bounds=True)
        if "FINISHED" not in result:
            raise ValueError("No se pudo generar el atlas UV.")
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in fresh:
        uv = obj.data.uv_layers.active
        if not uv or not all(math.isfinite(x) and -.0001 <= x <= 1.0001 for t in uv.data for x in t.uv):
            raise ValueError("Coordenadas UV nuevas incorrectas.")


def bake_color(objects, out, size):
    """Hornear el albedo en UV nuevas sobre otra copia, sin alterar la exportación principal."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    name = "HarnessAtlas"
    image = bpy.data.images.new("Albedo", width=size, height=size, alpha=True)
    image.generated_color = (0, 0, 0, 0)
    originals = {}
    for obj in objects:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        uv = obj.data.uv_layers
        if name in uv or not uv.active or len(uv) >= 8:
            raise ValueError("Hace falta espacio para una capa UV HarnessAtlas.")
        if any(not slot.material for slot in obj.material_slots) or not obj.material_slots:
            raise ValueError("Asigna un material con color base antes de hornear.")
        for slot in obj.material_slots:
            mat = slot.material
            if mat in originals and originals[mat] != uv.active.name:
                raise ValueError("Uniforma los nombres de las UV de origen en materiales compartidos.")
            originals[mat] = uv.active.name
        uv.active = uv.new(name=name)
        uv.active.active_render = True
    project(objects, max(.003, 2.5/size))
    restore = []
    for mat, old_uv in originals.items():
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
        if not shader or not output or not output.inputs["Surface"].is_linked:
            raise ValueError("El horneado de color necesita Principled BSDF.")
        source = nodes.new("ShaderNodeUVMap")
        source.uv_map = old_uv
        source.location = (shader.location.x - 1300, shader.location.y)
        for tex in list(nodes):
            if tex.type == "TEX_IMAGE" and not tex.inputs["Vector"].is_linked:
                links.new(source.outputs["UV"], tex.inputs["Vector"])
        # Emisión temporal para transferir el color sin sombras ni reflejos, incluso en metales.
        color = shader.inputs["Base Color"]
        emissive = nodes.new("ShaderNodeEmission")
        if color.is_linked:
            links.new(color.links[0].from_socket, emissive.inputs["Color"])
        else:
            emissive.inputs["Color"].default_value = color.default_value
        dst = output.inputs["Surface"]
        target = nodes.new("ShaderNodeTexImage")
        target.image = image
        target.location = (shader.location.x - 460, shader.location.y + 380)
        nodes.active = target
        restore.append((nodes, links, dst, dst.links[0].from_socket, emissive, color, target))
        links.new(emissive.outputs[0], dst)
    result = bpy.ops.object.bake(type="EMIT", margin=max(1, size//256), use_clear=True, uv_layer=name)
    sample = np.empty(size * size * 4, dtype=np.float32)
    image.pixels.foreach_get(sample)
    if "FINISHED" not in result or not sample[3::4].any():
        raise ValueError("No se pudo hornear el albedo.")
    for nodes, links, dst, old, temp, color, target in restore:
        nodes.remove(temp)
        links.new(old, dst)
        links.new(target.outputs["Color"], color)
    image.filepath_raw = str(out / "albedo.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "atlas.blend"), compress=True)


def linear(x):
    c = x / 255
    return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4


def apply(mat, patch, root):
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

    def constant(socket, value):
        dst = shader.inputs[socket]
        for link in list(dst.links):
            links.remove(link)
        dst.default_value = value

    def image(field, y):
        img = bpy.data.images.load(str(root / patch[field]), check_existing=False)
        img.colorspace_settings.name = "sRGB" if field == "color_map" else "Non-Color"
        img.pack()
        t = nodes.new("ShaderNodeTexImage")
        t.image = img
        t.location = (shader.location.x - 780, shader.location.y + y)
        return t.outputs["Color"]

    if "color" in patch:
        constant("Base Color", [linear(x) for x in bytes.fromhex(patch["color"][1:])] + [1])
    for key in ("metallic", "roughness"):
        if key in patch:
            constant(key.title(), patch[key])
    if "color_map" in patch:
        links.new(image("color_map", 180), shader.inputs["Base Color"])
    if "normal_map" in patch:
        normal = nodes.new("ShaderNodeNormalMap")
        normal.location = (shader.location.x - 280, shader.location.y - 420)
        links.new(image("normal_map", -460), normal.inputs["Color"])
        links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    if "mr_map" in patch:
        split = nodes.new("ShaderNodeSeparateColor")
        split.location = (shader.location.x - 280, shader.location.y - 50)
        links.new(image("mr_map", -120), split.inputs[0])
        links.new(split.outputs[1], shader.inputs["Roughness"])
        links.new(split.outputs[2], shader.inputs["Metallic"])


def export(out, worker, animated=False):
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / (worker + ".blend")), compress=True)
    dest = out / (worker + ".glb")
    opts = dict(export_frame_range=True, export_force_sampling=True,
                export_animation_mode="ACTIVE_ACTIONS") if animated else {}
    if "FINISHED" not in bpy.ops.export_scene.gltf(filepath=str(dest), export_format="GLB",
                                                     export_animations=animated, export_lights=False,
                                                     export_cameras=False, **opts):
        raise ValueError("Falló la exportación GLB.")
    return atelier.load(dest)


def main(root):
    cfg = json.loads((root / "settings.json").read_text(encoding="utf8"))
    out = root / "output"
    objects = static_objects(root / "source.glb")
    before = atelier.measured(objects)
    unique = list({obj.data: obj for obj in objects}.values())
    materials = {s.material.name: s.material for o in objects for s in o.material_slots if s.material}
    if set(cfg["materials"]) - set(materials):
        raise ValueError("Revisa los nombres. Materiales disponibles " + ", ".join(materials)[:360])
    for name, patch in cfg["materials"].items():
        apply(materials[name], patch, root)
    joined = sum(quadrangulate(obj.data) for obj in unique) if cfg["quads"] else 0
    generated = unwrap(unique)
    result = export(out, "surface")
    after = atelier.measured(result)
    if (after["triangles"] != before["triangles"] or after["uv_meshes"] != after["meshes"]
            or after["materials"] < before["materials"]):
        raise ValueError("Revisa triangulación, materiales o UV tras convertir.")
    if cfg.get("bake_color"):
        bake_color(result, out, cfg["bake_color"])
    report = dict(atlas_size=cfg.get("bake_color"), blender=bpy.app.version_string, before=before, after=after, generated_uv=generated,
                  preserved_uv=len(unique)-generated, joined_pairs=joined, materials=sorted(materials),
                  edited=sorted(cfg["materials"]))
    (out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[-1]))
