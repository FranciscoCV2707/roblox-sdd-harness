"""Vista previa de la geometría del decorado en Blender. Usa únicamente primitivas locales."""
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from math import radians

path=Path(sys.argv[-1])
scene=bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene.render.engine='CYCLES'
scene.cycles.samples=14
scene.cycles.use_denoising=False
scene.render.resolution_x=scene.render.resolution_y=480
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.075,.10,.14,1)
materials={}
for p in json.loads((path/'shape.json').read_text(encoding='utf8')):
    x,y,z=p["pos"]
    w,h,d=p["size"]
    rot=radians(p["angle"])
    if p["kind"]=="cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.5,depth=1)
        dims=(h,d,w)
    else:
        if p["kind"]=="ball":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.5)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1)
        dims=(w,d,h)
    obj=bpy.context.active_object
    obj.name=p["name"]
    obj.location=(x,-z,y)
    obj.scale=dims
    obj.rotation_euler=(0, radians(90)-rot if p["kind"]=="cylinder" else -rot,0)
    k=p['color']+p['material']
    if k not in materials:
        mat=bpy.data.materials.new(k)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get("Principled BSDF")
        color=tuple((int(k[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
        shader.inputs["Base Color"].default_value=color
        shader.inputs["Metallic"].default_value=.28 if p['material']=="Metal" else .04
        materials[k]=mat
    obj.data.materials.append(materials[k])
bpy.ops.mesh.primitive_plane_add(size=200)
floor=bpy.context.object
floor.data.materials.append(bpy.data.materials.new("Suelo"))
floor.data.materials[0].diffuse_color=(.115,.147,.19,1)
def look(o):
    o.rotation_euler=(Vector((0,0,3.2))-o.location).to_track_quat('-Z','Y').to_euler()
for loc,warm,power in [((-5,-6,10),(1,.86,.69),1500),((7,-5,6),(.67,.84,1),1050),((1,6,9),(.85,.94,1),1800)]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    light=bpy.context.object
    light.data.energy=power
    light.data.size=6
    light.data.color=warm
    look(light)
bpy.ops.object.camera_add()
scene.camera=cam=bpy.context.object
cam.data.type="ORTHO"
cam.data.ortho_scale=9.45
for i,loc in enumerate(((0,-15,4),(8,-12,8),(-8,13,10))):
    cam.location=loc
    look(cam)
    scene.render.filepath=str(path/f'view{i}.png')
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(path/'model.blend'))
