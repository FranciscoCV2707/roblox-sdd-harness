"""Entorno opcional de game create. Solo se emiten valores validados y llamadas locales."""
import math
from pathlib import Path
import re

from .variants16 import require

SERVER = "src/server/Environment.server.luau"
CLIENT = "src/client/Environment.client.luau"
TEMPLATES = Path(__file__).resolve().parents[1] / "environment29"

GUIDE = """Si el diseño lo pide, declara environment con solo las piezas necesarias. Ejemplo:
{"world":{"biome":"meadow","size":[96,112],"seed":42},"lighting":"sunset","daySeconds":600,
"paths":[[[-24,0.5,8],[0,0.5,0],[9,0.5,-32]]],"lamps":[[5,0.5,-8]],"wind":[4,0,-13],
"banners":[{"at":[0,11,-14],"count":7,"yaw":0}],"particles":[{"at":[5,4,-10],"kind":"fireflies"}]}.
world crea suelo en Y=0.5 centrado en Spawn. Biomas meadow/dunes/snow/plaza, size XZ de 32 a 1024.
Luz day/sunset/moonlight/mist. Ciclo opcional 60..86400 s. Caminos de 6 studs, pendiente máxima 50 %.
Coordenadas XYZ. Viento horizontal, yaw en grados. Hasta 12 faroles, 24 banderines y 8 efectos
fireflies/dust/snow. palette opcional de 3 colores #RRGGBB para camino, follaje y acento.
Reserva Environment.server.luau y Environment.client.luau. Usa Workspace/GameEnvironment con Ground,
Path1, Lamp1, Banner1 o Effect1 según el plan. No dupliques estos sistemas en el código del autor."""

BIOMES = ("meadow", "dunes", "snow", "plaza")
LIGHTS = {"day": 13, "sunset": 17.8, "moonlight": 23, "mist": 7}
EMITTERS = ("fireflies", "dust", "snow")


def _vector(value, size=3, low=-10000, high=10000):
    return isinstance(value, list) and len(value) == size and all(
        type(n) in (float, int) and low <= n <= high for n in value)


def validate(plan, assets=None):
    require(isinstance(plan, dict), "Se requiere un plan para el entorno.")
    env = plan.get("environment")
    if env is None:
        return {}
    require(isinstance(env, dict) and env and set(env) <= {
        "world", "lighting", "daySeconds", "paths", "lamps", "wind", "banners", "particles", "palette"
    }, "Revisa los campos de environment.")
    if "world" in env:
        w = env["world"]
        require(isinstance(w, dict) and set(w) <= {"biome", "size", "seed"} and w.get("biome") in BIOMES
                and _vector(w.get("size"), 2, 32, 1024)
                and type(w.get("seed", 0)) is int and 0 <= w.get("seed", 0) < 2**31,
                "Usa world con biome, size [ancho, fondo] y seed entero opcional.")
    if "lighting" in env:
        require(env["lighting"] in tuple(LIGHTS), "Usa lighting day, sunset, moonlight o mist.")
    if "daySeconds" in env:
        require("lighting" in env and type(env["daySeconds"]) in (int, float) and 60 <= env["daySeconds"] <= 86400,
                "El ciclo requiere lighting y daySeconds entre 60 y 86400.")
    if "wind" in env:
        require(_vector(env["wind"], 3, -60, 60) and env["wind"][1] == 0, "Usa viento horizontal [X,0,Z].")
    if "palette" in env:
        require(isinstance(env["palette"], list) and len(env["palette"]) == 3
                and all(isinstance(c, str) and re.fullmatch("#[0-9a-fA-F]{6}", c) for c in env["palette"])
                and any(env.get(k) for k in ("world", "paths", "lamps", "banners", "particles")),
                "Usa palette con tres colores #RRGGBB para los objetos del entorno.")
    for key, limit in (("paths", 8), ("lamps", 12), ("banners", 6), ("particles", 8)):
        if key in env:
            require(isinstance(env[key], list) and 1 <= len(env[key]) <= limit,
                    f"Usa de 1 a {limit} elementos en environment.{key} u omite el campo.")
    segments = 0
    for path in env.get("paths", []):
        require(isinstance(path, list) and 2 <= len(path) <= 16 and all(_vector(v) for v in path),
                "Cada camino necesita de 2 a 16 puntos XYZ.")
        segments += len(path)-1
        for a, b in zip(path, path[1:]):
            span = math.hypot(b[0] - a[0], b[2] - a[2])
            require(1 <= span <= 512 and abs(b[1] - a[1]) <= .5 * span,
                    "Tramo intransitable. Usa 1..512 studs horizontales y pendiente máxima del 50 %.")
    require(segments <= 48, "Usa hasta 48 tramos de camino.")
    require(all(_vector(v) for v in env.get("lamps", [])), "Indica las bases XYZ de los faroles.")
    flags = 0
    for row in env.get("banners", []):
        require(isinstance(row, dict) and set(row) <= {"at", "count", "yaw"} and _vector(row.get("at"))
                and type(row.get("count")) is int and 1 <= row["count"] <= 8
                and type(row.get("yaw", 0)) in (int, float) and -360 <= row.get("yaw", 0) <= 360,
                "Cada cuerda requiere centro XYZ, de 1 a 8 banderines y yaw opcional en grados.")
        flags += row["count"]
    require(flags <= 24, "Usa hasta 24 banderines en total.")
    for row in env.get("particles", []):
        require(isinstance(row, dict) and set(row) == {"at", "kind"}
                and _vector(row["at"]) and row["kind"] in EMITTERS,
                "Cada efecto requiere at XYZ y kind fireflies, dust o snow.")
    return env


def _xyz(v):
    return "Vector3.new(" + ", ".join(map(str, v)) + ")"


def _template(name, **values):
    src = (TEMPLATES / (name + ".luau")).read_text(encoding="utf-8")
    for k, v in values.items():
        src = src.replace("-- " + k + " --", str(v))
    return src


def sources(plan, assets=None):
    env = validate(plan, assets)
    if not env:
        return {}
    calls = []
    if "palette" in env:
        for key, color in zip(("road", "leaf", "accent"), env["palette"]):
            calls.append(f'{key} = Color3.fromHex("{color[1:]}")')
    if "world" in env:
        w = env["world"]
        x, z = w["size"]
        calls.append(f'build.world("{w["biome"]}", {x}, {z}, {w.get("seed", 0)})')
    if "lighting" in env:
        calls.append(f'build.light("{env["lighting"]}")')
    for i, path in enumerate(env.get("paths", []), 1):
        calls.append(f'build.path({i}, {{' + ", ".join(map(_xyz, path)) + '})')
    for i, pos in enumerate(env.get("lamps", []), 1):
        calls.append(f'build.lamp({i}, {_xyz(pos)})')
    for i, b in enumerate(env.get("banners", []), 1):
        calls.append(f'build.banner({i}, {_xyz(b["at"])}, {b["count"]}, {b.get("yaw", 0)})')
    for i, p in enumerate(env.get("particles", []), 1):
        calls.append(f'build.effect({i}, {_xyz(p["at"])}, "{p["kind"]}")')
    wind = env.get("wind", [4, 0, -13] if "banners" in env else None)
    return {
        SERVER: _template("server", SCENE="\n".join(calls)),
        CLIENT: _template("client", OPTIONS=(
            f'local speed = {_xyz(wind or [0, 0, 0])}\n'
            f'local setWind = {str(wind is not None).lower()}\n'
            f'local hour = {LIGHTS.get(env.get("lighting"), -1)}\n'
            f'local cycle = {env.get("daySeconds", 0)}\n'
            f'local effects = {str(bool(env.get("particles"))).lower()}'))
    }
