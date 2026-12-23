"""Escenarios locales con piezas nativas de Roblox, sin recursos externos ni scripts."""
import json
import math
from pathlib import Path
import random
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET

PALETTE = {
    "floor": "#242944", "wall": "#394368", "frame": "#17182F",
    "surface": "#E2B885", "case": "#F5DEB3", "screen": "#182930",
    "signal": "#5DF4BF", "accent": "#FF885E",
}
MATERIALS = {"SmoothPlastic": 272, "Neon": 288}
LAYOUTS = ("cafe", "server", "arcade")


def infer(name):
    words = unicodedata.normalize("NFKD", name.casefold()).encode("ascii", "ignore").decode()
    if re.search(r"servidor|server|data ?cent|rack|centro de datos", words):
        return "server"
    if re.search(r"arcade|recreativa|maquinita", words):
        return "arcade"
    return "cafe"


def _cafe(add, rng):
    for i, x in enumerate((-2.6, 2.6)):
        add(f"Support{i}", "frame", (x, 1.275, 0), (.26, 2.55, 2.6), True)
    add("Desk", "surface", (0, 2.7, 0), (6, .3, 3), True)
    add("Monitor", "case", (-.6, 4, -.5), (3.1, 2.3, 1.5), True)
    add("Display", "screen", (-.6, 4, .27), (2.8, 1.9, .08))
    for line in range(3):
        length = rng.choice((.65, 1.05, 1.55))
        add(f"Text{line}", "signal", (-1.75 + length / 2, 4.5 - .32 * line, .335),
            (length, .1, .05))
    add("Keyboard", "case", (-.6, 2.94, .95), (2.8, .18, .73))
    add("Mouse", "frame", (1.24, 2.97, .98), (.38, .24, .6))
    add("Tower", "case", (2.16, 4.15, -.34), (1.17, 2.6, 2.2), True)
    add("Drive", "frame", (2.16, 4.94, .8), (.92, .2, .08))
    add("Power", "accent", (2.47, 3.26, .8), (.16, .16, .08))
    add("Pedestal", "frame", (-.6, .81, 2.8), (.56, 1.62, .56), True)
    add("Seat", "accent", (-.6, 1.8, 2.8), (2.25, .36, 2.16), True)
    add("Back", "frame", (-.6, 2.77, 3.77), (2.25, 1.58, .22), True)


def _server(add, rng):
    add("Rack", "frame", (0, 4, 0), (4, 8, 3.8), True)
    for slot in range(8):
        y = 1 + slot * .86
        add(f"Blade{slot}", "wall", (0, y, 2), (3.56, .76, .2))
        add(f"Vent{slot}", "screen", (-.42, y, 2.15), (2.4, .24, .1))
        add(f"Led{slot}", rng.choice(("accent", "signal", "signal")), (1.36, y, 2.15),
            (.22, .18, .1))
    add("Header", "signal", (0, 7.46, 1.96), (3.56, .16, .12))


def _arcade(add, rng):
    add("Cabinet", "frame", (0, 3.42, 0), (4.1, 6.84, 3), True)
    add("Display", "screen", (0, 4.75, 1.56), (3.62, 2.42, .12))
    add("Marquee", "accent", (0, 6.48, 1.63), (4.1, .72, .26))
    add("Panel", "surface", (0, 3.22, 1.95), (4.1, .38, .9), True)
    add("Joystick", "case", (-1, 3.71, 1.94), (.24, .6, .24))
    add("Coin", "accent", (0, 2, 1.55), (.32, .58, .1))
    for i in range(3):
        add(f"Button{i}", "signal", (.38 + i * .55, 3.49, 1.94), (.29, .16, .29))
        add(f"Pixel{i}", "signal", ((i - 1) * .72, rng.choice((4.3, 4.8, 5.3)), 1.68),
            (.48, .48, .12))


def generate(name, layout="auto", stations=6, seed=1):
    if not isinstance(name, str) or not name.strip() or len(name) > 64 or not name.isprintable():
        raise ValueError("Usa un título visible de 1 a 64 caracteres.")
    if type(stations) is not int or not 1 <= stations <= 48:
        raise ValueError("Usa entre 1 y 48 estaciones.")
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ValueError("La semilla debe ser un entero de 0 a 4294967295.")
    layout = infer(name) if layout == "auto" else layout
    if layout not in LAYOUTS:
        raise ValueError("Distribución desconocida.")
    rng = random.Random(seed)
    parts = []
    columns = 2 if stations <= 8 else 4 if stations <= 24 else 6
    rows = math.ceil(stations / columns)
    width, depth = columns * 8 + 10, rows * 11 + 8
    group, origin = "Room", (0, 0)

    def add(label, role, position, size, collidable=False):
        x, y, z = position
        position = [round(x + origin[0], 4), y, round(z + origin[1], 4)]
        parts.append(dict(name=label, group=group, role=role, position=position, size=list(size),
                          color=PALETTE[role], collidable=collidable, triangles=12,
                          material="Neon" if role == "signal" else "SmoothPlastic"))

    add("Floor", "floor", (0, -.25, 0), (width, .5, depth), True)
    add("North", "wall", (0, 5, .25 - depth / 2), (width, 10, .5), True)
    add("Band", "signal", (0, 8.96, .57 - depth / 2), (width - 1, .24, .14))
    for side, sign in (("West", -1), ("East", 1)):
        add(side, "wall", (sign * (width / 2 - .25), 5, .25), (.5, 10, depth - .5), True)
        add(f"Lane{side}", "signal", (sign * 3.4, .025, 0), (.14, .05, depth - 2))
        add(f"Gate{side}", "frame", (sign * (width + 6) / 4, 5, depth / 2 - .25),
            ((width - 10) / 2, 10, .5), True)
    add("Entrance", "accent", (0, 9.5, depth / 2 - .25), (8, 1, .5), True)
    build = {"cafe": _cafe, "server": _server, "arcade": _arcade}[layout]
    for i in range(stations):
        row, col = divmod(i, columns)
        # El primer par queda al centro y los pares siguientes se abren hacia los lados.
        x = (1 if col % 2 else -1) * (8 + 8 * (col // 2))
        origin = (x, row * 11 - depth / 2 + 6)
        group = f"Station{i + 1:02d}"
        build(add, rng)
    return dict(schema=1, name=name, layout=layout, seed=seed, stations=stations,
                palette=PALETTE.copy(), parts=parts)


def model(scene):
    """Serialización XML de Roblox v4. Los tipos de instancias y propiedades son fijos."""
    root = ET.Element("roblox", version="4")

    def item(container, kind, number, name):
        node = ET.SubElement(container, "Item", {"class": kind, "referent": f"RBX{number:032X}"})
        props = ET.SubElement(node, "Properties")
        ET.SubElement(props, "string", name="Name").text = name
        return node, props

    owner, _ = item(root, "Model", 0, scene["name"])
    groups = {}
    for i, p in enumerate(scene["parts"], 1):
        if p["group"] not in groups:
            groups[p["group"]] = item(owner, "Model", i * 2, p["group"])[0]
        _, props = item(groups[p["group"]], "Part", i * 2 + 1, p["name"])
        for key, value in (("Anchored", True), ("CanCollide", p["collidable"]), ("CanTouch", False)):
            ET.SubElement(props, "bool", name=key).text = str(value).lower()
        ET.SubElement(props, "token", name="Material").text = str(MATERIALS[p["material"]])
        ET.SubElement(props, "token", name="shape").text = "1"
        ET.SubElement(props, "Color3uint8", name="Color3uint8").text = str(
            0xFF000000 | int(p["color"][1:], 16))
        size = ET.SubElement(props, "Vector3", name="size")
        cframe = ET.SubElement(props, "CoordinateFrame", name="CFrame")
        for axis, length, coordinate in zip("XYZ", p["size"], p["position"]):
            ET.SubElement(size, axis).text = str(length)
            ET.SubElement(cframe, axis).text = str(coordinate)
        for a in range(3):
            for b in range(3):
                ET.SubElement(cframe, f"R{a}{b}").text = "1" if a == b else "0"
    return ET.tostring(root, encoding="utf-8")


def preview(scene):
    """Vista isométrica abierta al sur y al este para inspeccionar el mobiliario."""
    boxes, depths = [], {}
    for p in scene["parts"]:
        if p["group"] == "Room" and p["name"] in ("East", "Entrance", "GateWest", "GateEast"):
            continue
        x, y, z = p["position"]
        dx, dy, dz = (n / 2 for n in p["size"])
        corners = [(x + a * dx, y + b * dy, z + c * dz)
                   for b in (-1, 1) for c in (-1, 1) for a in (-1, 1)]
        projected = [(u - w, (u + w) * .5 - v * 1.25) for u, v, w in corners]
        # Primero la base y los muros, luego cada estación de atrás hacia adelante.
        order = {"Floor": -4, "North": -3, "West": -3, "Band": -2}.get(p["name"], -1)
        depth = depths.setdefault(p["group"], x + z)
        boxes.append(((order if p["group"] == "Room" else 0, depth), projected, p["color"]))
    xs, ys = zip(*(pt for _, points, _ in boxes for pt in points))
    view = (min(xs) - 2, min(ys) - 2, max(xs) - min(xs) + 4, max(ys) - min(ys) + 4)
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=" ".join(map(str, view)),
                     width="1100", height="720")
    ET.SubElement(svg, "title").text = scene["name"]
    ET.SubElement(svg, "rect", **dict(zip(("x", "y", "width", "height"), map(str, view))),
                  fill="#F0F3F8")
    for _, pts, color in sorted(boxes, key=lambda b: b[0]):
        for face, shade in (((1, 3, 7, 5), .66), ((2, 3, 7, 6), .9), ((4, 5, 7, 6), 1)):
            fill = "#" + "".join(f"{int(int(color[i:i+2], 16) * shade):02X}" for i in (1, 3, 5))
            points = " ".join("%.3f,%.3f" % pts[n] for n in face)
            ET.SubElement(svg, "polygon", points=points, fill=fill)
    return ET.tostring(svg, encoding="utf-8")


def save(scene, out):
    files = {
        "scene.json": (json.dumps(scene, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
        "scene.rbxmx": model(scene),
        "preview.svg": preview(scene),
    }
    out.mkdir(parents=True)
    try:
        for name, data in files.items():
            (out / name).write_bytes(data)
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    return {"directory": str(out), "files": list(files), "layout": scene["layout"],
            "parts": len(scene["parts"]), "stations": scene["stations"]}


def register(subparsers):
    actions = subparsers.add_parser("scene", help="Escenarios de Roblox").add_subparsers(
        dest="scene_action", required=True)
    create = actions.add_parser("create", help="Generar un modelo, plano y vista previa")
    create.add_argument("name")
    create.add_argument("--layout", choices=("auto", *LAYOUTS), default="auto")
    create.add_argument("--stations", type=int, default=6)
    create.add_argument("--seed", type=int, default=1)
    create.add_argument("--out", type=Path, default=Path("build/scene"))
    create.set_defaults(handler=run)


def run(args):
    scene = generate(args.name, args.layout, args.stations, args.seed)
    print(json.dumps(save(scene, args.out), indent=2, ensure_ascii=False))
    return 0
