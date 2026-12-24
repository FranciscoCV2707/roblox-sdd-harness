"""Un plano en studs con obstáculos nativos y comprobación conservadora de paso."""
from collections import deque
import math
import re

from . import art, uiexternal

SHAPES = ("Block", "Ball", "Cylinder")
MATERIALS = ("SmoothPlastic", "Wood", "Metal", "Neon", "Grass", "Slate")
KEYS = {"schema", "width", "depth", "start", "targets", "props"}


def whole(n, low, high):
    return type(n) is int and low <= n <= high


def coordinates(item):
    if any(type(n) not in (int, float) or not -128 <= n <= 128 or round(n, 3) != n
           for n in (item["x"], item["z"])):
        raise ValueError("Las coordenadas admiten hasta tres decimales dentro del terreno.")
    return item["x"], item["z"]


def paths(scene):
    # Cuadrícula ortogonal de 1 stud. Se reserva un radio de 2 y medio stud por redondeo.
    w = math.floor(scene["width"]/2 - 3)
    d = math.floor(scene["depth"]/2 - 3)
    blocked = set()
    for part in scene["props"]:
        if part["solid"]:
            for x in range(math.ceil(part["x"]-part["w"]/2-2.5), math.floor(part["x"]+part["w"]/2+2.5)+1):
                for z in range(math.ceil(part["z"]-part["d"]/2-2.5), math.floor(part["z"]+part["d"]/2+2.5)+1):
                    blocked.add((x, z))
    def cell(item):
        return round(item["x"]), round(item["z"])
    start = cell(scene["start"])
    frontier = deque([start])
    distances = {start: 0}
    goals = {cell(p) for p in scene["targets"]}
    while frontier and goals:
        x, z = frontier.popleft()
        goals.discard((x, z))
        for nx, nz in ((x+1,z), (x-1,z), (x,z+1), (x,z-1)):
            if abs(nx) > w or abs(nz) > d or (nx, nz) in blocked or (nx, nz) in distances:
                continue
            distances[nx, nz] = distances[x, z] + 1
            frontier.append((nx, nz))
    if goals:
        missed = [p["index"] for p in scene["targets"] if cell(p) in goals]
        raise ValueError(f"Sin paso a pie desde la salida hacia {missed}. Abre un corredor entre los sólidos.")
    return [distances[cell(p)] for p in scene["targets"]]


def validate(scene, count=None):
    if (not isinstance(scene, dict) or set(scene) != KEYS or not whole(scene["schema"], 1, 1)
            or not all(whole(scene[k], 64, 256) for k in ("width", "depth"))
            or not isinstance(scene["targets"], list) or not 3 <= len(scene["targets"]) <= 16
            or not isinstance(scene["props"], list) or len(scene["props"]) > 80):
        raise ValueError("Plano inválido. Usa versión 1, lados de 64 a 256, de 3 a 16 placas y hasta 80 objetos.")
    if count is not None and count != len(scene["targets"]):
        raise ValueError("El mapa debe contener una placa por objetivo.")
    points = []
    for i, obj in enumerate([scene["start"], *scene["targets"]]):
        if (not isinstance(obj, dict) or set(obj) != ({"x", "z", "index"} if i else {"x", "z"})
                or i and not whole(obj["index"], i, i)):
            raise ValueError("El mapa necesita una salida y placas consecutivas desde el índice 1.")
        x, z = coordinates(obj)
        if (abs(x)+10 > scene["width"]/2 or abs(z)+10 > scene["depth"]/2
                or any(math.dist((x,z), p) < 14 for p in points)):
            raise ValueError(f"Deja 10 studs al borde y 14 entre centros en la posición {i}.")
        points.append((x,z))
    boxes = []
    for i, p in enumerate(scene["props"], 1):
        if (not isinstance(p, dict) or set(p) != {"x","z","w","h","d","shape","material","solid","color"}
                or not all(whole(p[k],1,32) for k in ("w","h","d"))
                or p["shape"] not in SHAPES or p["material"] not in MATERIALS
                or type(p["solid"]) is not bool or not isinstance(p["color"], str)
                or not re.fullmatch("#[a-fA-F0-9]{6}", p["color"])
                or p["shape"] != "Block" and p["w"] != p["d"]
                or p["shape"] == "Ball" and p["w"] != p["h"]):
            raise ValueError(f"Revisa forma, medidas, material y color del objeto {i}.")
        x,z = coordinates(p)
        a,b = p["w"]/2,p["d"]/2
        if abs(x)+a+1 > scene["width"]/2 or abs(z)+b+1 > scene["depth"]/2:
            raise ValueError(f"Objeto {i} fuera del perímetro.")
        for j,(px,pz) in enumerate(points):
            gap = 6 if j else 8
            if abs(x-px) < a+gap and abs(z-pz) < b+gap:
                raise ValueError(f"El objeto {i} invade la posición {j}.")
        if any(abs(x-ox) < a+oa and abs(z-oz) < b+ob for ox,oz,oa,ob in boxes):
            raise ValueError(f"El objeto {i} se solapa con otro.")
        boxes.append((x,z,a,b))
    return dict(separation=round(min(math.dist(a,b) for i,a in enumerate(points) for b in points[i+1:]), 3),
                walkFromStart=paths(scene))


def load(relative):
    path = art.local(relative)
    if path.stat().st_size > 131072:
        raise ValueError("El archivo de escena excede 128 KiB.")
    scene = uiexternal.document(path)
    validate(scene)
    return scene


def extract(world):
    return dict(schema=1, props=world.get("props", []),
                **{k:world[k] for k in ("width","depth","start","targets")})
