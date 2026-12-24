"""Crítica separada de las medidas. Ninguna salida de un modelo acredita una aprobación."""
import json

from tools.art import pixels
from . import art, artstage, eyes, gameplan as gp


def silhouette(a, b):
    w, h, x = pixels.load(a)
    u, v, y = pixels.load(b)
    if (w, h) != (u, v):
        raise ValueError("El LOD requiere el mismo encuadre.")
    p, q = x[3::4], y[3::4]
    union = sum(i >= 128 or j >= 128 for i, j in zip(p, q))
    overlap = sum(i >= 128 and j >= 128 for i, j in zip(p, q))
    return round(overlap / union, 5) if union else 0


def paths(path):
    return {v: gp.local(path, v + ".png") for v in artstage.VIEWS + artstage.EXTRA
            if v in artstage.VIEWS or gp.local(path, v + ".png").is_file()}


def inspect(path, info):
    report, mesh = info["report"], info["mesh"]
    result = eyes.inspect_views(paths(path))
    result["issues"].extend(info["issues"])
    target = info.get("direction", {}).get("brief", {}).get("target")
    if target:
        from . import artmatch
        result["target"] = artmatch.evaluate(path, target)
        if not result["target"]["passed"]:
            result["issues"].append("La silueta se desvía de la guía. Ejecuta art match.")
    result["warnings"].extend(mesh["warnings"] + report["warnings"])
    if report["lod"]:
        ratio = silhouette(path / "three.png", path / "lod.png")
        result["lod_iou"] = ratio
        if ratio < .90:
            result["warnings"].append("El contorno del LOD cambia demasiado. Prueba un ratio mayor o un LOD manual.")
    return result


def prompt(info):
    d = info["direction"]
    mesh = info["mesh"]
    return json.dumps(dict(brief=d["brief"], checks=d["checks"], width_height_depth=info["studs"],
                           triangles=mesh["triangles"], visible=mesh["total_visible"],
                           materials=mesh["materials"], textures=mesh["textures"]), ensure_ascii=False)


def review(args):
    path, info = artstage.current(args.id)
    result = inspect(path, info)
    result.update(revision=path.name, approval="pending", vision=None)
    if args.vision:
        views = paths(path)
        for i, ref in enumerate(info["direction"]["refs"]):
            views["reference-" + str(i+1)] = art.local(ref)
        critique = eyes.critique(views, prompt(info), args.vision)
        result["vision"] = dict(model=args.vision, total=sum(critique["scores"].values()), **critique)
        art.save(gp.local(path, "vision.json"), result["vision"])
    art.save(gp.local(path, "inspection.json"), result)
    return result


def options(command):
    p = command("review", "Inspección visual y crítica opcional en Ollama local", review)
    p.add_argument("--vision", metavar="MODELO:ETIQUETA")
