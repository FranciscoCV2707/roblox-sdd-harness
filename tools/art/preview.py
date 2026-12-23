"""Ejecutar en Blender desde build.py --blender. No requiere complementos externos."""

import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector

options = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
folder = Path(options[0]) if options else Path(__file__).resolve().parents[2] / "assets/pc-beige"
draft = "--draft" in options
palette = json.loads((folder / "model.json").read_text(encoding="utf-8"))["palette"]


def linear(hexcode):
    def channel(n):
        v = n / 255
        return v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return tuple(channel(n) for n in bytes.fromhex(hexcode[1:])) + (1.0,)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def softbox(location, size, power, color):
    bpy.ops.object.light_add(type="AREA", location=location)
    obj = bpy.context.object
    obj.data.energy = power
    obj.data.color = color
    obj.data.shape = "DISK"
    obj.data.size = size
    look_at(obj, (0, 0, 1.4))


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(folder / "pc.obj"))
pc = bpy.context.object
for material in pc.data.materials:
    material.use_nodes = True
    color = linear(palette[material.name])
    inputs = material.node_tree.nodes.get("Principled BSDF").inputs
    inputs["Base Color"].default_value = color
    inputs["Roughness"].default_value = 0.24 if material.name == "glass" else 0.58
    if material.name == "phosphor":
        inputs["Emission Color"].default_value = color
        inputs["Emission Strength"].default_value = 1.45

# Exportar solo la computadora, antes de montar el estudio fotográfico.
result = bpy.ops.export_scene.gltf(filepath=str(folder / "pc.glb"), export_format="GLB",
                                   use_selection=True, export_yup=True)
if "FINISHED" not in result:
    raise RuntimeError("Falló la exportación GLB.")

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 16 if draft else 80
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 3
scene.render.resolution_x = 840
scene.render.resolution_y = 680
scene.render.resolution_percentage = 50 if draft else 100
scene.world = bpy.data.worlds.new("Ambient")
scene.world.color = (0.18, 0.24, 0.34)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.006))
floor = bpy.data.materials.new("Floor")
floor.diffuse_color = linear("#336779")
bpy.context.object.data.materials.append(floor)
softbox((-4.5, -4.5, 7.5), 4.5, 860, (1.0, 0.87, 0.70))
softbox((4.8, -3, 3.5), 4.0, 300, (0.78, 0.88, 1.0))
softbox((0, 3.3, 5.0), 3.0, 920, (0.52, 1.0, 0.95))
bpy.ops.object.camera_add(location=(6.2, -12.3, 6.3))
camera = bpy.context.object
camera.data.type = "ORTHO"
camera.data.ortho_scale = 6.3
look_at(camera, (0, -0.69, 1.44))
scene.camera = camera
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(folder / "preview.png")
bpy.ops.render.render(write_still=True)
