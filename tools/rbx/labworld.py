"""Construye una maqueta nativa de Roblox. El área de juego queda despejada."""
import json
import math
import random

from . import labmechanics, labscene
from .labrecipe import MODES

# fondo de panel, tinta, señal, suelo, bordes, vegetación/estructura, detalle, material, hora
STYLES = {
    "kitchen": ("FFF2D8","3A221A","A12E21","E1BD87","FFE7BD","80382B","568050","WoodPlanks",14),
    "terminal":("071F25","E8FFF4","76F6AA","26404A","125E56","1A303A","43CBA8","Metal",20),
    "tycoon":  ("11344C","F2FAFF","FFCD63","627988","E6EAF2","243345","F1822B","Concrete",13),
    "journal": ("212F28","FFF6D7","FFE086","8FA889","D4C59F","347260","BC6440","Grass",15),
    "orbit":   ("101D39","E4F6FF","6CF7F0","4C6480","283756","A8C8DD","FF8A62","Metal",18),
    "shadow":  ("251C35","FFF6E8","FFB779","564C67","362E4C","766582","BB86B5","Slate",19),
    "sport":   ("112E3C","F6FBFF","CEFF61","508987","EFFBF3","1E4B5C","FF7345","Concrete",13),
    "arcade":  ("321B54","FFF6FE","5AFFD3","8260B1","513389","FF77A8","FFD15E","SmoothPlastic",16),
    "classic": ("0D3647","F5FCFF","7AF5D7","BFA882","EAD6AF","208CA2","D45845","WoodPlanks",14),
}


def layout(spec):
    family, count = spec["family"], spec["count"]
    rng = random.Random(spec["seed"])
    colors = STYLES[family]
    palette = {k: "#" + v for k, v in zip(("panel","text","accent","floor","trim","tower","detail"), colors)}
    if "scene" in spec:
        scene = spec["scene"]
        metrics = labscene.validate(scene, count)
        return dict(**scene, **metrics, palette=palette, material=colors[-2], hour=colors[-1])
    if spec["layout"] == "ring":
        r = max(21, count * 3)
        step = rng.choice((-1, 1)) * math.tau / count
        coords = [(round(r * math.sin(step*i), 3), round(r * math.cos(step*i), 3)) for i in range(count)]
    else:
        cols = math.ceil(math.sqrt(count))
        direction = rng.choice((-1, 1))
        coords = []
        for i in range(count):
            row, col = divmod(i, cols)
            n = min(count-row*cols, cols)
            coords.append(((col - (n-1)/2)*20*direction*(-1)**row, -row*20))
        if spec["layout"] == "court":
            rng.shuffle(coords)
    top = min(z for x,z in coords)
    bottom = max(z for x,z in coords) + 18
    center = (top + bottom)/2
    start = dict(x=0, z=round(bottom-center, 3))
    targets = [dict(index=i, x=x, z=round(z-center, 3)) for i,(x,z) in enumerate(coords, 1)]
    width = math.ceil(max(32, max(abs(x) for x,z in coords)+17))*2
    depth = math.ceil(start["z"]+17)*2
    points = [(p["x"], p["z"]) for p in [start]+targets]
    separation = min(math.dist(a,b) for i,a in enumerate(points) for b in points[i+1:])
    if separation < 16 or any(abs(x)>width/2-16 or abs(z)>depth/2-16 for x,z in points):
        raise ValueError("Hay un objetivo fuera del área despejada o demasiado cerca de otro.")
    return dict(palette=palette, width=width, depth=depth, targets=targets, start=start,
                separation=round(separation,2), material=colors[-2], hour=colors[-1])


def goal(spec):
    if "mechanics" in spec:
        return "Cumplan los objetivos en equipo" if spec["mode"] == "team" else "Completa los objetivos"
    return MODES[spec["mode"]]


def config(spec, world):
    fields = {key: json.dumps(spec[key], ensure_ascii=False) for key in ("title","mode","count","family")}
    fields.update(resetSeconds="8", goal=json.dumps(goal(spec),ensure_ascii=False))
    if "mechanics" in spec:
        fields["mechanics"] = labmechanics.literal(spec["mechanics"], "\t")
    for key in ("accent","panel","text"):
        fields[key] = 'Color3.fromHex("' + world["palette"][key][1:] + '")'
    return ("--!strict\nreturn {\n"+"".join(f"\t{k} = {v},\n" for k,v in fields.items())+"}\n").encode()


def project(spec, world, marker):
    colors = {k: [round(x/255,6) for x in bytes.fromhex(v[1:])] for k,v in world["palette"].items()}
    w, d = world["width"], world["depth"]
    rng = random.Random(spec["seed"])
    family = spec["family"]
    def part(x, y, z, a, b, c, color, material="SmoothPlastic", *, shape="Block", solid=False, touch=False, spawn=False):
        mat = [1,0,0,0,1,0,0,0,1]
        if shape == "Cylinder":
            mat = [0,-1,0,1,0,0,0,0,1]
            a,b = b,a
        props = dict(Size=[a,b,c],CFrame=[x,y,z,*mat],Anchored=True,Color=colors[color],Material=material,
                     CanCollide=solid,CanTouch=touch,CastShadow=material!="Neon")
        if spawn:
            props.update(Neutral=True,Duration=0,Enabled=True,AllowTeamChangeOnTouch=False)
        else:
            props.update(Shape=shape)
        return {"$className":"SpawnLocation" if spawn else "Part","$properties":props}

    start = world["start"]
    plates = {"$className":"Folder"}
    scenery = {"$className":"Folder"}
    area = {"$className":"Folder","Targets":plates,"Scenery":scenery,
            "Ground":part(0,-1,0,w,2,d,"floor",world["material"],solid=True),
            "Start":part(start["x"],.5,start["z"],12,1,12,"trim",solid=True,touch=True,spawn=True)}
    for p in world["targets"]:
        x,z,i = p["x"],p["z"],p["index"]
        plate = part(x,.3,z,6,.6,6,"accent","Neon",solid=True,touch=True)
        plate["$attributes"] = {"Index":i}
        plates[f"N{i:02}"] = plate
        # Una base oscura fija el contraste de las placas incluso con sol directo.
        scenery[f"Rim{i:02}"] = part(x,.10,z,7,.20,7,"panel")
        for sign in (-1,1):
            scenery[f"Notch{i:02}_{sign}"] = part(x+sign*3.85,.08,z,.36,.16,2,"text")
    for sign in (-1,1):
        scenery[f"RailX{sign}"] = part(sign*(w-1)/2,1,0,1,2,d,"trim",solid=True)
        scenery[f"RailZ{sign}"] = part(0,1,sign*(d-1)/2,w-2,2,1,"trim",solid=True)

    def landmark(x,z,num):
        group = {"$className":"Model"}
        scenery[f"Mark{num:02}"] = group
        def put(y,a,b,c,color,material="SmoothPlastic",dx=0,dz=0,shape="Block"):
            group[f"P{len(group)}"] = part(x+dx,y,z+dz,a,b,c,color,material,shape=shape)
        h = rng.randint(6,11)
        if family == "kitchen":
            put(1.5, 6, 3, 3, "tower", "WoodPlanks")
            put(3.2, 6.5, .4, 3.5, "trim")
            for sign in (-1, 1):
                put(5, .4, 4, .4, "detail", "Wood", dx=2.6*sign)
            for i in range(7):
                put(7, 1, .65, 4, "trim" if i % 2 else "tower", "Fabric", dx=i-3)
        elif family == "terminal":
            put(3, 5, 6, 2, "tower", "Metal")
            put(4, 4.5, 3, .2, "panel", dx=0, dz=1)
            for i in range(3):
                put(4.9-i*.7, 3-i*.5, .18, .2, "accent", "Neon", dx=-i*.25, dz=1.2)
        elif family == "tycoon":
            for j in range(3):
                height = 3 + 2*j
                put(height/2, 2, height, 3, "tower", "Metal", dx=2*j-2)
                put(height+.25, 2, .5, 3, "accent" if j == 2 else "detail", dx=2*j-2)
        elif family == "journal":
            put(h/2,1.8,h,1.8,"detail","Wood",shape="Cylinder")
            for dx,dy,size,color in ((0,1,7,"tower"),(-2,-1,4,"tower"),(1.7,2.5,4,"floor")):
                put(h+dy,size,size,size,color,"Grass",dx=dx,shape="Ball")
            put(.6,4,1.2,4,"trim","Limestone",shape="Cylinder")
        elif family == "classic":
            for j in range(3):
                a = 5-j*.9
                put(1.5+j*3,a,3,a,"detail" if j%2 else "text",shape="Cylinder")
            put(9.25,4,.5,4,"panel",shape="Cylinder")
            put(10.5,2.6,2,2.6,"accent","Neon",shape="Cylinder")
            put(11.8,3.5,.6,3.5,"tower",shape="Cylinder")
        elif family == "arcade":
            for j in (-1,0,1):
                height = h-abs(j)*3
                put(height/2,2,height,2,"tower" if j else "trim",dx=j*2)
                put(height+.6,2,1.2,2,"detail" if j else "accent","Neon",dx=j*2)
        elif family == "sport":
            put(h/2,.5,h,.5,"tower","Metal")
            put(h-1,4,2,.4,"detail",dx=2.2)
            put(h-2.5,2,.7,.4,"accent",dx=1.2)
            put(.4,3,.8,3,"trim",shape="Cylinder")
        elif family == "shadow":
            put(h/2,.6,h,.6,"panel","Metal")
            put(h,4,.5,.6,"panel",dx=1.5)
            put(h-1.5,1.8,2.5,1.8,"accent","Neon",dx=3)
            put(h-.4,2.6,.4,2.6,"trim",dx=3)
            put(h-2.9,2,.35,2,"trim",dx=3)
        else:
            put(h/2,2,h,2,"tower","Metal",shape="Cylinder")
            put(h-1,4,.7,4,"panel",shape="Cylinder")
            put(h+2,.5,4,.5,"detail","Metal")
            for j in (0,1):
                put(h+.5+j*1.4,3-j,.4,3-j,"accent","Neon",shape="Cylinder")
    # El plano personalizado sustituye el decorado procedural para no solaparse con él.
    for i, prop in enumerate(world.get("props", []), 1):
        key = f"Prop{i:02}"
        colors[key] = [round(x/255, 6) for x in bytes.fromhex(prop["color"][1:])]
        scenery[key] = part(prop["x"], prop["h"]/2, prop["z"], prop["w"], prop["h"], prop["d"],
                            key, prop["material"], shape=prop["shape"], solid=prop["solid"])
    n = 0 if "props" in world else min(6, d//16)
    for j in range(n):
        for side in (-1,1):
            landmark(side*(w/2-6),round((j-(n-1)/2)*(d-16)/(n-1),2),2*j+(side+1)//2)
    tree = {"$className":"DataModel","Workspace":{"$className":"Workspace","LabWorld":area},
            "Lighting":{"$className":"Lighting","$properties":{"ClockTime":world["hour"],"Brightness":2,
                        "Ambient":[.34,.36,.46],"OutdoorAmbient":[.5,.52,.6]}},
            "ServerScriptService":{"$className":"ServerScriptService",marker:{"$className":"Folder"},
               "Game":{"$path":"Game.server.luau"},"Rules":{"$path":"Rules.luau"}},
            "ReplicatedStorage":{"$className":"ReplicatedStorage","LabConfig":{"$path":"LabConfig.luau"}},
            "StarterPlayer":{"$className":"StarterPlayer","StarterPlayerScripts":{
                "$className":"StarterPlayerScripts","HUD":{"$path":"HUD.client.luau"}}}}
    return {"name":spec["id"],"tree":tree}
