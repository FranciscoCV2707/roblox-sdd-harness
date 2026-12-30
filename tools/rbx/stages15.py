"""Puntos de recuperación independientes, separados del ZIP y de la evidencia de publicación."""
from pathlib import Path
import shutil

from . import (audioplan as ap, career13, fix13, gallery13, gameplan as gp, govern15,
               market13, observe15, stream15, toolchain as tc, workflow)


def stamp(*inputs):
    hashes = {}
    for pattern in (*inputs, "tools/rbx/stages15.py", "tools/rbx/tools.lock.json"):
        found = sorted(tc.ROOT.glob(pattern))
        if not found:
            raise ValueError("Falta una dependencia de la compilación · "+pattern)
        for path in found:
            name = path.relative_to(tc.ROOT).as_posix()
            hashes[name] = tc.file_sha(gp.local(tc.ROOT, name))
    return gp.digest([tc.VERSION, hashes])


def stage(root, name, binding, build, out, repair, journal):
    area = gp.local(root, "phases/"+name)
    with observe15.phase(name):
        def run(folder):
            govern15.ready(name)
            return build(folder)
        path, data, cached, changes = fix13.stage(area,binding,run,repair)
        seal = gp.read(gp.local(path,"checkpoint.json"))
        # No confiar en rutas de un marcador ni escribir a través de enlaces.
        files = workflow.inventory(path)
        if files != seal["files"]:
            raise ValueError("La fase cambió durante la preparación.")
        for file,digest in files.items():
            stream15.copy(gp.local(path,file), gp.local(out,file), digest)
        journal.append(dict(stage=name, cached=cached, seal=seal["seal"], repairs=changes))
        return data


def assemble(root, out, plan, cfg, args, audio, journal):
    from . import produce13, sound13
    def part(name, binding, producer):
        return stage(root, name, binding, producer, out, args.auto_repair, journal)

    def scripts(dest):
        produce13.generate(dest,plan,cfg)
        return career13.install(plan["spec"], cfg, dest)

    setup = stamp("tools/venue/*.luau","tools/commercekit/*.luau","tools/worldkit/*.luau",
                  "tools/rbx/hud17.py","tools/rbx/hud26.py",
                  "tools/rbx/produce13.py","tools/rbx/career13.py","tools/rbx/commerce*.py",
                  "tools/rbx/worldkit.py","tools/rbx/market13.py","tools/rbx/recipe13.py",
                  "selene.toml","roblox_harness.yml")
    services = part("scripts",[setup, plan, cfg],scripts)
    project = gp.read(out/"default.project.json")

    def models(dest):
        ap.save(dest/"default.project.json",project)
        return gallery13.install(dest,cfg)

    art = part("models",[stamp("tools/rbx/gallery13.py"),project,gallery13.forms(cfg),cfg["lite"]],models)
    if args.render:
        def render(dest):
            stream15.copy(out/"art/shape.json",dest/"art/shape.json")
            return gallery13.render(dest)
        blender = shutil.which("blender")
        if not blender:
            raise ValueError("Se necesita Blender para las vistas solicitadas.")
        views = part("render",[stamp("tools/venue/render.py","tools/rbx/gallery13.py","tools/rbx/eyes.py"),
                               tc.file_sha(Path(blender)),art["geometry"]],render)
        art = dict(art, views=views)

    sources = {k:v for k,v in workflow.inventory(out).items()
               if k.startswith("src/") or k in ("default.project.json","art/Set.rbxmx","selene.toml","roblox_harness.yml")}
    def validate(dest):
        # Los temporales de Rojo nunca se reutilizan con otro juego.
        values = produce13.validate(out,args.quality=="professional")
        for file in ("game.rbxlx","check.luau"):
            stream15.copy(out/file,dest/file)
        return values
    tools = stamp("tools/rbx/produce13.py","tools/rbx/gameproduction.py","tools/rbx/hybrid14.py",
                  "tools/rbx/toolchain.py","tools/venue/check.luau")
    report = part("compile",[tools, sources, args.quality],validate)

    def simulate(dest):
        data = market13.economy(out,cfg)
        for file in ("balance.luau","balance.json"):
            stream15.copy(out/file,dest/file)
        return data
    balance = part("balance",[stamp("tools/rbx/market13.py","tools/venue/Balance.luau"),
                              sources["src/server/Rules.luau"],cfg["seed"],cfg["venue"],
                              cfg["target"],cfg["difficulty"]],simulate)
    sound13.export(out,audio)
    result = dict(report,art=art,audio=audio,services=services,store=market13.catalog(plan["spec"]) or {},
                  balance=balance,id=cfg["id"],venue=cfg["venue"],version=tc.VERSION)
    ap.save(out/"build.json",result)
    return result
