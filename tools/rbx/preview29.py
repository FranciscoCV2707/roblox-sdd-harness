"""Compilación local de recetas de escena, separada de los proyectos que usan agentes."""
import math
from pathlib import Path

from . import (design27, forge27, gameplan as gp, jobqueue, kit32, models28, stages29,
               toolchain as tc, variants16 as v)


def create(key, scene=None, assets=None, blender=False, kit=None):
    v.home(key)
    path = Path(__file__).with_name("patio29.json")
    plan = design27.parse(design27.raw_file(scene).decode("utf-8-sig") if scene else path.read_text(encoding="utf8"))
    v.require(isinstance(plan, dict) and set(plan) <= {"models", "model_profile", *stages29.KEYS, stages29.KIT}
              and (stages29.active(plan) or plan.get("models")), "Usa solo datos de los talleres en la escena.")
    models28.validate(plan)
    media = design27.assets(assets)
    text = kit32.load(kit, media) if kit else None
    if kit and not scene:
        rows = kit32.models(media)
        step = 4 + max(max(row["size"]) for row in rows.values())
        side = math.ceil(len(rows) ** .5)
        plan = dict(kitstage=dict(places=[
            dict(id="Exhibit" + str(n+1), model=name,
                 at=[round((n % side - (side-1)/2)*step, 3), 0, round(-8-(n//side+.5)*step, 3)])
            for n, name in enumerate(sorted(rows))]))
    if kit:
        kit32.validate(plan, media)
    for name in stages29.active(plan):
        stages29.module(name).validate(plan, media)
    # Los identificadores normales del coordinador no pueden incluir un guion bajo.
    project = "preview_" + key
    identity = gp.digest(dict(scene=plan, media=media, blender=blender, version=tc.VERSION))
    state = dict(id=project, schema=7, assets=media, plan=plan, blender=blender, accepted={}, approval=identity, kit_text=text)
    with jobqueue.exclusive("preview-" + key + ".lock"):
        marker, _ = forge27.package(state, None)
        cache = gp.local(tc.ROOT, "build/previews/" + key + "/" + marker + ".json")
        if cache.exists():
            record = gp.read(cache)
            v.require(gp.digest(record["build"]) == record["digest"], "Cambió el índice de la vista previa.")
            state["builds"] = {marker: record["build"]}
        elif cache.parent.is_dir():
            # Solo una ventana acotada de vistas previas del mismo ID.
            candidates = [p for p in cache.parent.glob("*.json") if not p.is_symlink() and p.is_file()]
            for path in sorted(candidates, key=lambda p: p.stat().st_mtime_ns)[-8:]:
                try:
                    if path.is_symlink() or path.stat().st_size > 4*1024**2:
                        continue
                    record = gp.read(path)
                    if gp.digest(record["build"]) == record["digest"] and record["build"]["marker"] == path.stem:
                        state.setdefault("builds", {})[path.stem] = record["build"]
                except (OSError, ValueError, KeyError, TypeError, RecursionError):
                    continue
        build = forge27.build(state, None)
        if not cache.exists():
            tc.write(cache, gp.encode(dict(build=build, digest=gp.digest(build))).encode())
        return dict(id=key, status="preview", ready=False, published=False, studio="pending", turns=0,
                    place=build["root"]+"/Juego.rbxlx", place_sha256=build["place_sha256"],
                    workshops=list(build.get("workshops", {})), models=(build.get("models") or {}).get("count", 0),
                    kit=build.get("workshops", {}).get("kitstage"), blender=blender,
                    media_cache={k: build["media_cache"][k] for k in ("reused", "generated", "rechecked")
                                 if build.get("media_cache")})


def cli(args):
    print(gp.encode(create(args.id, args.scene, args.assets, args.blender, args.kit)), end="")


def register(cmds):
    p = cmds.add_parser("preview", help="Construir una escena de prueba sin agentes ni cuentas.")
    p.add_argument("id")
    p.add_argument("--scene", help="Receta JSON local. Sin esta opción se usa el patio de ejemplo.")
    p.add_argument("--assets")
    p.add_argument("--kit", metavar="CARPETA", help="Modelos importados con su permiso comprobado.")
    p.add_argument("--blender", action="store_true")
    p.set_defaults(handler=cli)
