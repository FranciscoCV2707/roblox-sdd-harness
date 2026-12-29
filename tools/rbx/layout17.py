"""Planos de juego. Se usa el mismo plano para medir, colocar y acercarse a cada estación."""
from collections import deque
from math import ceil, dist, floor

from . import scenery, worldkit

VENUE = "src/server/Scenery.luau"
CAMPAIGN = "src/server/Art.luau"

# X y Z en studs. Las mesas y sus hornos se emparejan en orden, igual que los
# puestos de instalación. El técnico y el panel conservan su identidad lógica.
MENUS = {
    "restaurant": (
        ("Comedor central", [(-13,-7), (13,-7), (-13,8), (13,8)], [(-13,-21), (13,-21), (-5,-21), (5,-21)]),
        ("Cocinas laterales", [(-10,-8), (10,-8), (-10,7), (10,7)], [(-20,-9), (20,-9), (-24,3), (24,3)]),
        ("Terraza escalonada", [(-21,0), (21,0), (-7,6), (7,6)], [(-14,-15), (14,-15), (-6,-15), (6,-15)]),
        ("Isla de servicio", [(-22,-3), (-8,-3), (8,-3), (22,-3)], [(-13,-17), (-4,-17), (4,-17), (13,-17)]),
        ("Cocina central", [(-15,-10), (15,-10), (-15,4), (15,4)], [(-5,-14), (5,-14), (-5,0), (5,0)]),
        ("Pase diagonal", [(-19,-5), (-6,-5), (7,1), (20,1)], [(-12,-20), (-3,-20), (6,-16), (15,-11)]),
    ),
    "tycoon": (
        ("Naves paralelas", [(-12,-13), (12,-13), (-12,0), (12,0), (-12,13), (12,13)], [(-4,-22), (4,-22)]),
        ("Dos líneas de montaje", [(-14,-10), (0,-10), (14,-10), (14,4), (0,4), (-14,4)], [(-8,-21), (8,-21)]),
        ("Galería perimetral", [(-22,3), (-18,-9), (-6,-12), (6,-12), (18,-9), (22,3)], [(-13,-22), (13,-22)]),
        ("Espina central", [(-9,3), (9,3), (18,-6), (9,-13), (-9,-13), (-18,-6)], [(0,-22), (0,-6)]),
        ("Sala en abanico", [(-22,-3), (-11,-10), (0,-14), (11,-10), (22,-3), (0,1)], [(-11,3), (11,3)]),
        ("Taller en herradura", [(-12,-17), (-12,-3), (-12,11), (12,11), (12,-3), (12,-17)], [(0,-16), (0,-2)]),
    ),
    # Reservar el carril de patrulla (x=±20, z=±16). Los paneles deslizantes
    # y las mamparas dejan libre tanto la entrada como la salida de cada pasillo.
    "horror": (
        ("Galerías gemelas", [(-25,3), (0,-21), (25,3)], [(11,21), (0,23)], [(-12,0,11), (12,0,11)]),
        ("Pasos alternos", [(-25,-8), (6,-21), (25,3)], [(-13,21), (0,23)], [(-9,-4,9), (9,4,9)]),
        ("Refugio exterior", [(-25,3), (-6,-21), (25,-8)], [(13,21), (0,23)], [(-14,5,8), (14,-5,8)]),
        ("Cámara interior", [(-25,1), (0,-8), (25,1)], [(-13,21), (0,23)], [(-10,3,10), (10,3,10)]),
        ("Puesto de vigilancia", [(-25,-6), (0,1), (25,-6)], [(12,21), (0,23)], [(-12,-6,7), (12,-6,7)]),
        ("Cruce de contrapesos", [(0,-22), (-25,2), (25,-7)], [(-11,21), (0,23)], [(-10,6,7), (10,-6,7)]),
    ),
}


def _replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError("El generador de escenarios cambió. Vuelve a compilar el diseño.")
    return source.replace(old, new)


def _footprints(plan, goals):
    """Suelo y tamaños de World.spawn. Reservar las puertas de Hub y el giro completo del vehículo."""
    from .gameplay import AVAILABLE
    # El suelo está centrado en -depth/2 y mide depth+44. Cada zona de
    # actividad independiente comienza en x >= 230-60.
    left, right, depth = plan["left"], plan["right"], plan["depth"]
    if len(plan["points"]) != len(goals) or right >= 170 or max(depth+44, right-left) > 2048:
        raise ValueError("Las dimensiones del terreno no admiten la ruta.")
    areas = []

    def reserve(x, z, w, d):
        if not (left+w <= x <= right-w and -depth-22+d <= z <= 22-d):
            raise ValueError("Parte del recorrido quedaría fuera del suelo.")
        if any(abs(x-a) < w+u and abs(z-b) < d+v for a,b,u,v in areas):
            raise ValueError("El recorrido ocupa otra estación, puerta o parcela.")
        areas.append((x,z,w,d))

    reserve(0, 0, 5, 5)
    for i in range(len(AVAILABLE)):
        reserve(9*i, 13, 2.5, 2.5)
    for site in plan["sites"]:
        reserve(site["x"], site["z"], 10, 10)
    returns = []
    for (x,z), goal in zip(plan["points"], goals):
        span = 9 if goal.get("kind") == "drive" else 4
        reserve(x, z, span, span)
        if goal.get("kind") == "race":
            reserve(x, z+10, 3, 1.5)
            returns.append([x,z+10])
    return dict(ground=[left, -depth-22, right, 22], race_returns=returns,
                reserved_gates=len(AVAILABLE), checked_areas=len(areas))


# El periodo incluye el paso al próximo grupo. Se deja libre el giro de vehículos
# y el retorno de carreras incluso con 128 objetivos y parcelas a ambos lados.
ROUTES = {
    "kites": (95, ((-14,25), (-38,40), (-22,63), (7,62), (34,45), (51,69), (27,88), (0,91))),
    "switchbacks": (104, ((0,38), (28,49), (50,73), (21,86), (-7,74), (-38,88),
                          (-52,113), (-26,124), (0,114))),
}


def _campaign(slot, source, spec):
    layout, name = (("district", "Barrio en cuadrícula"), ("circuit", "Circuito panorámico"),
                    ("citadel", "Bastiones enlazados"), ("trail", "Sendero entre miradores"),
                    ("kites", "Cometas enlazadas"), ("switchbacks", "Andenes en zigzag"))[slot]
    plan = scenery.generate(dict(spec, layout="district" if layout in ROUTES else layout))
    # Una entrada reconocible incluso con un solo objetivo. Los desplazamientos
    # se aplican al plano completo para mantener las distancias entre estaciones.
    # El primer mirador queda fuera de las entradas de circuito y bastión.
    # Desplazar el sendero entero conserva las curvas y la distancia entre puntos.
    first = plan["points"][0][0]
    shift = (1 if first >= 0 else -1) * max(0, 16 - abs(first))
    for i, point in enumerate(plan["points"]):
        if layout in ROUTES:
            stride, pattern = ROUTES[layout]
            row, col = divmod(i, len(pattern))
            x, depth = pattern[col]
            point[:] = [x if spec["seed"] % 2 else -x, -row * stride - depth]
        elif layout == "district":
            point[1] -= 3
        elif layout == "trail":
            point[0] += shift
        else:
            point[0] += 1 if layout == "circuit" else 10
    plan["depth"] = -min(p[1] for p in plan["points"])
    if layout in ROUTES:
        plan["layout"] = layout
        plan["sites"] = [site for site in plan["sites"] if site["z"] >= -plan["depth"]]
    scenery.check(plan)
    start, end = "Art.land = ", "\nlocal theme = "
    head, separator, tail = source.partition(start)
    current, marker, rest = tail.partition(end)
    if not separator or not marker or not current.startswith("{") or not current.endswith("}"):
        raise ValueError("Falta la definición del terreno generado.")
    updated = head + start + worldkit._literal(plan) + end + rest
    nodes = [[0, 0], *plan["points"]]
    legs = [dist(a, b) for a, b in zip(nodes, nodes[1:])]
    spacing = min(dist(a, b) for i, a in enumerate(nodes) for b in nodes[:i])
    # La zona de activación tiene radio 8. Reservar más espacio para grupos,
    # sin premiar viajes excesivamente largos ni aumentar la carga de parcelas.
    goal = 24 + min(8, spec.get("players", 1) - 1)
    average = sum(legs) / len(legs)
    score = (100 - abs(average - goal) * 1.5 - max(0, max(legs) - 38) * .6
             - max(0, goal - spacing) - len(plan["sites"]) * .25)
    stats = dict(layout=layout, stations=len(legs), points=plan["points"], connected=True,
                 route_studs=round(sum(legs), 2), longest_leg=round(max(legs), 2),
                 closest_pair=round(spacing, 2), sites=len(plan["sites"]), target_leg=goal,
                 **_footprints(plan, spec["goals"]))
    reasons = [f"{len(legs)} tramos sobre suelo continuo. Distancia media de {average:.1f} studs.",
               f"Separación mínima de {spacing:.1f} studs. Se comprobaron {len(plan['sites'])} parcelas."]
    return updated, dict(name=name, score=round(max(0, score), 2), metrics=stats, reasons=reasons)


def _route(blocks, stops, order):
    """Cuadrícula conservadora de un stud para un agente de radio dos, sin saltar."""
    blocked = set()
    for i, (x, z, w, d) in enumerate(blocks):
        if abs(x)+w >= 31.5 or abs(z)+d >= 25.5 or any(
                abs(x-a) < w+u and abs(z-b) < d+v for a,b,u,v in blocks[:i]):
            raise ValueError("Obstáculos solapados o fuera del terreno.")
        for a in range(ceil(x-w-2), floor(x+w+2)+1):
            for b in range(ceil(z-d-2), floor(z+d+2)+1):
                blocked.add((a, b))
    free = {(x,z) for x in range(-29,30) for z in range(-23,24)} - blocked
    spawn = (0, 13)
    spawn_area = {(round(x),z) for x in (-5.1,-1.7,1.7,5.1) for z in (13,17)}
    targets = set(stops.values()) | spawn_area | {spawn}
    if not targets <= free:
        raise ValueError("Una estación o punto de reaparición está bloqueado.")

    def distances(origin):
        pending = deque([origin])
        found = {origin: 0}
        while pending:
            x,z = pending.popleft()
            for point in ((x-1,z),(x+1,z),(x,z-1),(x,z+1)):
                if point in free and point not in found:
                    pending.append(point)
                    found[point] = found[x,z] + 1
        return found

    reach = distances(spawn)
    if not targets <= reach.keys():
        raise ValueError("Hay estaciones aisladas de la zona de aparición.")
    legs, last = [], spawn
    for key in order:
        point = stops[key]
        legs.append((reach if last == spawn else distances(last))[point])
        last = point
    return dict(connected=True, accessible_cells=len(reach), route_studs=sum(legs),
                longest_leg=max(legs), farthest_stud=max(reach[point] for point in targets))


def _clearance(positions, stops):
    """Evitar que la tecla de acción active otro puesto desde el destino de PilotClient."""
    prompts = {**stops, **positions}
    margin = min(dist(point, target) - (7 if other in positions else 8)
                 for name, point in stops.items() for other, target in prompts.items() if name != other)
    if margin < 1:
        raise ValueError("Un control de proximidad se confunde con el de otro puesto.")
    return round(margin, 2)


def _plan(kind, slot, spec):
    name, main, aux, *walls = MENUS[kind][slot]
    if kind == "restaurant":
        keys = [f"Table{i}" for i in range(1,5)] + [f"Stove{i}" for i in range(1,5)]
        order = [key for i in range(4) for key in (keys[i], keys[i+4], keys[i])]
        # Incluir las dos bancas en el obstáculo de cada mesa.
        blocks = [(x,z,5.6,2.4) for x,z in main] + [(x,z,3.5,2.3) for x,z in aux]
    elif kind == "tycoon":
        keys = [f"Rack{i}" for i in range(1,7)] + ["Tech", "Upgrade"]
        order = keys[:2] + keys[6:] + keys[2:6]
        blocks = [(x,z,2.5,2.25) for x,z in main] + [(x,z,2,1.1) for x,z in aux]
    else:
        keys = order = ["Fuse1", "Fuse2", "Fuse3", "Panel", "Exit"]
        blocks = [(x,z,2,1.1) for x,z in [*main, aux[0]]] + [(0,23,4.6,1)]
        blocks.extend((x,z,1.2,d) for x,z,d in walls[0])
    positions = dict(zip(keys, main+aux, strict=True))
    stops = {k: (x, z+(-5 if k in ("Panel","Exit") else 5)) for k,(x,z) in positions.items()}
    for m in spec.get("missions", []):
        n = m.get("station", 1)
        stops[f"SideQuest{n}"] = (22 if n%2 == 0 else -22, -17 if n>2 else 17)
    stats = _route(blocks, stops, order)
    stats.update(prompt_clearance=_clearance(positions, stops),
                 stations=len(keys), points={k: list(p) for k,p in positions.items()},
                 approaches={k: list(p) for k,p in stops.items()}, route=order)
    # El recorrido de servicio pasa por todas las estaciones en el orden de la
    # receta. Valorar trayectos cortos y área de circulación libre en equipo.
    score = (100 - stats["route_studs"] / len(order) * .75
             - stats["farthest_stud"] / 5 - (1 - stats["accessible_cells"] / (59*47)) * 18)
    reasons = [f"{len(stops)} puestos accesibles. Ruta de referencia de {stats['route_studs']} studs.",
               f"{stats['accessible_cells']} celdas transitables desde el inicio con radio de dos studs."]
    return positions, walls, dict(name=name, score=round(max(0, score), 2), metrics=stats, reasons=reasons)


def _venue(slot, source, spec):
    kind = spec.get("venue")
    if kind not in MENUS:
        raise ValueError("Falta una familia de escenario compatible.")
    positions, walls, report = _plan(kind, slot, spec)
    anchors = ",\n".join(f"\t{k} = V({x}, 0, {z})" for k,(x,z) in positions.items())
    code = 'local anchors: { [string]: Vector3 } = {\n' + anchors + '\n}\n'
    code += '''local function entry(name: string): Vector3
    return anchors[name] + V(0, 0, if name == "Exit" or name == "Panel" then -5 else 5)
end
'''
    source = _replace(source, "local metal, neon, oak", code + "local metal, neon, oak")
    source = _replace(source, 'local b = box(\n\t\troom,', '''p = anchors[name] + V(0, p.Y, 0)
    approach = entry(name)
    local b = box(
        room,''')
    if kind == "restaurant":
        source = _replace(source, "for _, z in { -8, 8 } do\n\t\t\tlocal p = V(13 * s, 0, z)",
                          '''for i = 1, 4 do
            local p = anchors["Table" .. i]
            if p.X * s < 0 then
                continue
            end''')
    if kind == "horror":
        left, right = walls[0]
        source = _replace(source, "local p = V(s * 12, 0, 0)",
                          f"local p = if s < 0 then V({left[0]}, 0, {left[1]}) else V({right[0]}, 0, {right[1]})")
        source = _replace(source, "V(2, 9.2, 22)", f"V(2, 9.2, {left[2]*2})")
        source = _replace(source, "for z = -10, 10, 4 do", f"for z = {1-left[2]}, {left[2]-1}, 4 do")
    source = _replace(source, 'local spawn = Instance.new("SpawnLocation")',
                      '''for name in anchors do
        local p = entry(name)
        local tint = if horror then brass else accent
        disc(root, p + V(0, 0.105, 0), 1.55, 0.04, tint, metal)
        disc(root, p + V(0, 0.14, 0), 1.32, 0.03, beam, metal)
        local mark = box(root, "Access", p + V(0, 0.18, 0), V(0.38, 0.04, 1.42), tint, neon)
        mark.CFrame = CFrame.lookAt(mark.Position, anchors[name] + V(0, 0.18, 0))
    end
    local spawn = Instance.new("SpawnLocation")''')
    return source, report


def render(family, slot, sources, spec):
    if family not in ("venue","campaign") or slot not in ("a","b","c","d","e","f"):
        raise ValueError("Familia o variante de mapa desconocida.")
    path, build = (VENUE, _venue) if family == "venue" else (CAMPAIGN, _campaign)
    if path not in sources:
        raise ValueError("Falta el módulo del mapa en el juego base.")
    updated, report = build("abcdef".index(slot), sources[path].replace("\r\n", "\n"), spec)
    return {path: updated}, report
