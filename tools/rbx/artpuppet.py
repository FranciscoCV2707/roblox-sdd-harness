"""Plan de animación declarativo para esqueletos de proporciones arbitrarias."""
import re

from . import artsurface


def vector(value, lo=0, hi=1):
    return (isinstance(value, list) and len(value) == 3
            and all(type(x) in (int, float) and lo <= x <= hi for x in value))


def validate(plan):
    if (not isinstance(plan, dict) or set(plan) != {"binding", "bones", "fps", "poses"}
            or plan["binding"] not in ("rigid", "smooth") or type(plan["fps"]) is not int
            or not 1 <= plan["fps"] <= 60):
        raise ValueError("Indica binding rigid o smooth, bones, fps de 1 a 60 y poses.")
    bones = plan["bones"]
    if not isinstance(bones, list) or not 1 <= len(bones) <= 48:
        raise ValueError("Declara entre 1 y 48 huesos.")
    names = set()
    for b in bones:
        fields = {"name", "head", "tail"}
        if names:
            fields.add("parent")
        if (not isinstance(b, dict) or not fields <= set(b) <= fields | {"region"}
                or not isinstance(b["name"], str) or not re.fullmatch("[A-Za-z][A-Za-z_0-9.-]{0,39}", b["name"])
                or b["name"] in names or not vector(b["head"]) or not vector(b["tail"])
                or b["head"] == b["tail"]):
            raise ValueError("Revisa nombres únicos y extremos distintos normalizados de cada hueso.")
        if names and (not isinstance(b["parent"], str) or b["parent"] not in names):
            raise ValueError("Cada padre debe aparecer antes que su hijo.")
        if "region" in b:
            r = b["region"]
            if (not names or plan["binding"] != "rigid" or not isinstance(r, list) or len(r) != 2
                    or not all(vector(v) for v in r) or any(a >= c for a, c in zip(*r))):
                raise ValueError("Usa regiones [mínimo, máximo] solo en hijos rígidos.")
        elif names and plan["binding"] == "rigid":
            raise ValueError("Cada hijo rígido necesita una región.")
        names.add(b["name"])

    poses = plan["poses"]
    if not isinstance(poses, list) or not 2 <= len(poses) <= 12:
        raise ValueError("Indica de 2 a 12 poses.")
    previous = 0
    for p in poses:
        if (not isinstance(p, dict) or set(p) != {"frame", "angles"} or type(p["frame"]) is not int
                or not previous < p["frame"] <= 240 or not isinstance(p["angles"], dict)
                or not set(p["angles"]) <= names or any(not vector(v, -180, 180) for v in p["angles"].values())):
            raise ValueError("Revisa fotogramas crecientes hasta 240, huesos y ángulos entre -180 y 180°.")
        previous = p["frame"]
    if (poses[0] != {"frame": 1, "angles": {}}
            or not any(any(v) for p in poses for v in p["angles"].values())):
        raise ValueError("Empieza en reposo en el fotograma 1 y añade movimiento.")


def run(args):
    plan = artsurface.config_file(args.rig)
    validate(plan)
    if not 96 <= args.size <= 512:
        raise ValueError("Elige 96 a 512 píxeles por vista.")
    return artsurface.execute(args.id, "puppet", dict(rig=plan, size=args.size), {})


def options(command):
    p = command("puppet", "Ajustar un esqueleto, animar y renderizar poses del GLB reimportado", run)
    p.add_argument("rig", metavar="ESQUELETO.json")
    p.add_argument("--size", type=int, default=256)
