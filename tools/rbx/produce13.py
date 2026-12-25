"""Entrega local reproducible. Nunca publica lugares ni modifica la cuenta."""
import json
import xml.etree.ElementTree as ET

from . import (audioplan as ap, create12, diagnostics, gameplan as gp, gameproduction,
               gallery13, fix13, sound13, market13, career13, jobqueue, production, recipe13, toolchain as tc, venue13, workflow, worldkit)

TEMPLATES = tc.ROOT / "tools/venue"
SCRIPTS = {"server": ("Rules", "Scenery", "World.server"), "client": ("Controls.client", "Interface.client")}


def register(sub):
    cmd = sub.add_parser("produce", help="Generar un lugar de juego continuo o una campaña desde un diseño")
    gameproduction.options(cmd)
    cmd.add_argument("--professional", dest="quality",action="store_const",const="professional")
    cmd.add_argument("--audience", choices=("16+","all"),default="16+")
    cmd.add_argument("--studio-test",action="store_true",help="Probar una copia local con Studio y MCP")
    cmd.add_argument("--mobile",action="store_true",help="Añadir el recorrido táctil al de escritorio")
    cmd.add_argument("--render",action="store_true",help="Incluir .blend y tres vistas renderizadas con Blender")
    cmd.add_argument("--team", choices=("local","herdr"),default="local")
    cmd.add_argument("--auto-fix",dest="auto_repair",action="store_true")
    cmd.set_defaults(handler=cli, autonomous=True, quality="professional", no_extra_cost=True)


def config_for(spec):
    cfg = {k:spec[k] for k in ("id","title","venue","specialty","menu","target","seed","lang",
                               "difficulty","players","cooperative","palette","monetization")}
    cfg["lite"]=False
    cfg["winReward"] = {"easy":10,"normal":15,"hard":25}[spec["difficulty"]]
    cfg["audio"] = dict(music=0, action=0, win=0, lose=0)
    return cfg


def generate(out, plan, cfg):
    spec = plan["spec"]
    for role, names in SCRIPTS.items():
        for name in names:
            file = name+".luau"
            tc.write(out/"src"/role/file,gp.local(TEMPLATES,file).read_bytes())
    if spec.get("missions"):
        tc.write(out/"src/server/Generated.luau",recipe13.compile_steps(spec["missions"]).encode())
        tc.write(out/"src/server/Errands.server.luau",(TEMPLATES/"Errands.server.luau").read_bytes())
    ap.save(out/"default.project.json",dict(worldkit.PROJECT,name=spec["id"]))
    ap.save(out/"config.json",cfg)
    ap.save(out/"design.json",spec)
    ap.save(out/"contract.json",plan["contract"])
    tc.write(out/"src/shared/Config.luau",("--!strict\nreturn "+worldkit._literal(cfg)+"\n").encode())


def validate(out, professional=True):
    check=(TEMPLATES/"check.luau").read_text(encoding="utf-8").replace('require("./Rules")','require("./src/server/Rules")')
    tc.write(out/"check.luau",check.encode())
    log=tc.run("lune","run",str(out/"check.luau"),capture=True,timeout=30)
    if not log.strip().startswith("ok - venue"):
        raise ValueError("Prueba de reglas incompleta.")
    if professional:
        gameproduction.analyze(out)
    place=out/"game.rbxlx"
    tc.run("rojo","build",str(out/"default.project.json"),"-o",str(place),capture=True)
    tree=ET.parse(place)
    for script in (out/"src").rglob("*.luau"):
        name=script.name.split(".")[0]
        kind=("Script" if ".server." in script.name else "LocalScript" if ".client." in script.name else "ModuleScript")
        found=[item for item in tree.findall(f".//Item[@class='{kind}']")
               if item.findtext("./Properties/string[@name='Name']")==name]
        if len(found)!=1 or found[0].findtext("./Properties/*[@name='Source']")!=script.read_text(encoding="utf-8"):
            raise ValueError("Rojo no integró el módulo esperado · "+name)
    return dict(place_sha256=tc.sha(place.read_bytes()),typechecked=professional,rules=log.strip(),
                scripts=len(list((out/"src").rglob("*.luau"))),studio="pending",sales=False,published=False)


def assemble(out,plan,cfg,args,audio):
    sound13.export(out,audio)
    generate(out,plan,cfg)
    services=career13.install(plan["spec"],cfg,out)
    art=gallery13.install(out,cfg)
    if args.render:
        art["views"]=gallery13.render(out)
    report=validate(out,args.quality=="professional")
    report.update(art=art,audio=audio,services=services,store=market13.catalog(plan["spec"]) or {},
                  balance=market13.economy(out,cfg))
    report.update(id=cfg["id"],venue=cfg["venue"],version=tc.VERSION)
    ap.save(out/"build.json",report)
    return report


def templates():
    return gp.digest({p.relative_to(tc.ROOT).as_posix():tc.sha(p.read_bytes())
            for folder,suffix in [("venue","*.luau"),("venue","*.py"),("commercekit","*.luau"),("worldkit","*.luau"),("rbx","*.py")]
            for p in sorted((tc.ROOT/"tools"/folder).glob(suffix))})


def produce(args):
    request=venue13.source(args.design,args.query)
    args.herdr=args.herdr or args.team=="herdr"
    if request is None:
        result=create12.create(args)
        if args.studio_test:
            result["warnings"].append("Campaña clásica. Ejecuta playtest en la copia de controles.")
            result["studio"]="pending"
        return result
    plan=venue13.plan(request,args.commercial)
    spec,fixes=fix13.palette(plan["spec"],args.auto_repair)
    if fixes:
        plan=venue13.plan(spec,args.commercial)
    info=diagnostics.resources()
    if info["free_disk_mib"]<256:
        raise ValueError("Libera al menos 256 MiB de espacio local.")
    root=gp.local(tc.ROOT,"build/produce/"+spec["id"])
    with jobqueue.exclusive("produce.lock"):
        audio,team=sound13.prepare(spec,args,root)
        cfg=config_for(spec)
        cfg["audio"]=sound13.verified(audio)
        stamp=templates()
        def build(settings):
            inputs=[tc.VERSION,stamp,plan,settings,audio,args.quality,args.render,ap.slug(args.run)]
            return fix13.stage(root,inputs,lambda path:assemble(path,plan,settings,args,audio),args.auto_repair)
        out,report,cached,changes,profiles=fix13.attempt(build,cfg,args.studio_test,args.mobile,args.auto_repair)
        report=dict(report,studio=fix13.status(profiles),profiles=profiles,repairs=fixes+changes)
        return dict(report,place=production.relative(out/"game.rbxlx"),base=production.relative(out),
                    cached=cached,team=team,contract=plan["contract"],warnings=plan["warnings"],billing=False,
                    status="review",**market13.assess(out,plan,report,args))


def cli(args):
    result=produce(args)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    if args.studio_test and result.get("studio")!="observed":
        raise SystemExit(1)
