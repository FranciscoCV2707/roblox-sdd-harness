"""Generate a flat playable corridor and reserved lateral parcels in Roblox studs."""
from math import dist, sin
import re

from .skill_router import normalize

LAYOUTS = ("auto", "classic", "circuit", "district", "trail", "citadel")
DEFAULTS = {"grove":"trail", "harbor":"district", "orbit":"circuit", "dusk":"citadel"}
CIRCUIT = ((0,26),(32,25),(59,44),(65,73),(42,95),(10,94),(-18,80),(-38,58),
           (-68,74),(-60,105),(-30,122),(0,142))
FORT = ((0,26),(-28,26),(-56,26),(-56,54),(-28,54),(0,54),(28,54),(56,54),
        (56,82),(28,82),(0,82))


def _layout(spec):
    chosen = spec.get("layout","auto")
    if chosen not in LAYOUTS:
        raise ValueError("Distribución desconocida.")
    if chosen != "auto":
        return chosen
    text = normalize(spec["genre"]+" "+spec.get("brief",""))
    for k,pattern in (("circuit","carreras?|karts?|racing|coches?|circuito"),
                      ("district","tycoon|industrial|ciudad|taller|comercio|fabrica"),
                      ("citadel","tower defense|defensa|terror|hospital|mazmorra|horror|rpg"),
                      ("trail","exploracion|bosque|supervivencia|survival|forest|granja")):
        if re.search(r"\b(?:"+pattern+r")\b",text):
            return k
    return DEFAULTS[spec["theme"]]


def generate(spec):
    layout = _layout(spec)
    seed = spec["seed"]
    cycle = spec.get("cycle_seconds",0)
    weather = spec.get("weather","auto")
    if type(cycle) is not int or cycle != 0 and not 60<=cycle<=86400:
        raise ValueError("Ciclo solar fuera de rango.")
    if weather not in ("auto","clear","mist","overcast"):
        raise ValueError("Clima desconocido.")
    if weather == "auto":
        weather = {"orbit":"clear","grove":"overcast","dusk":"mist","harbor":"clear"}[spec["theme"]]
    # Local stream. Avoid interpreter hash randomization and any global RNG.
    state = seed % 2147483646 + 1
    def choose(n):
        nonlocal state
        state = state*48271 % 2147483647
        return state % n

    sign = (-1,1)[choose(2)]
    step = 27+choose(6)
    points = []
    for i in range(len(spec["goals"])):
        if layout == "classic":
            row, col = divmod(i,6)
            x, z = 24*(5-col if row%2 else col), 24*(row+1)
        elif layout == "district":
            row, col = divmod(i,4)
            x = sign*((3-col if row%2 else col)-1)*step
            z = (row+1)*(step+3)
        elif layout == "trail":
            row, col = divmod(i,2)
            bend = round(37*sin(row*.81+(seed%93)*.08))
            x = bend + sign*(1 if row%2==col else -1)*(13+choose(5))
            z = 26+row*26+choose(4)
        else:
            pattern, stride = (CIRCUIT,148) if layout=="circuit" else (FORT,90)
            row,col = divmod(i,len(pattern))
            dx,dz = pattern[col]
            x = dx*sign + choose(5)-2
            z = row*stride+dz+choose(5)-2
        points.append([x,-z])
    depth = -min(z for _,z in points)
    classic = layout=="classic"
    left,right = (-22,142) if classic else (-111,111)
    sites = []
    if not classic:
        count = min(16,(depth-20)//38+1)
        for side in (-1,1):
            for i in range(count):
                x = side*(92+choose(5))
                z = -20-round(i*(depth-20)/max(count-1,1))
                kind = ("pavilion","spire","ridge")[(i+int(side>0))%3]
                sites.append(dict(x=x,z=z,kind=kind,h=12+choose(11)))
    data = dict(layout=layout,weather=weather,cycle=cycle,left=left,right=right,depth=depth,points=points,sites=sites)
    check(data)
    return data


def _clearance(a,b,point):
    dx,dz = b[0]-a[0], b[1]-a[1]
    fraction = ((point[0]-a[0])*dx+(point[1]-a[1])*dz)/(dx*dx+dz*dz)
    t = min(1,max(fraction,0))
    return dist(point,(a[0]+t*dx,a[1]+t*dz))


def check(data):
    """The entire corridor rests on one continuous slab. Check swept strips, not just endpoints."""
    points = [[0,0], *data["points"]]
    if not 1<=len(data["points"])<=128 or not 24<=data["depth"]<=1900:
        raise ValueError("Longitud fuera del presupuesto.")
    if data["right"]>150 or data["left"]> -12 or data["right"]<70:
        raise ValueError("El suelo invade las salas o deja vacíos los accesos.")
    for i, (x,z) in enumerate(points[1:],1):
        if not data["left"]+12<=x<=data["right"]-12 or not -data["depth"]<=z<=-20:
            raise ValueError("Estación fuera del tablero.")
        if dist((x,z),points[i-1])>72 or any(dist((x,z),prev)<21 for prev in points[:i]):
            raise ValueError("Salto excesivo o colisión entre estaciones.")
    for i,site in enumerate(data["sites"]):
        x,z=site["x"],site["z"]
        if not data["left"]+14<=x<=data["right"]-14 or not -data["depth"]<=z<=-17:
            raise ValueError("Parcela fuera del suelo.")
        if (any(dist((x,z),(prev["x"],prev["z"]))<30 for prev in data["sites"][:i])
                or any(_clearance(a,b,(x,z))<21 for a,b in zip(points,points[1:]))):
            raise ValueError("Una parcela obstruye otra o invade el camino.")
