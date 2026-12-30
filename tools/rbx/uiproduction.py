"""Generar propuestas aisladas, compararlas y entregar una copia revisable con recibos."""
from html import escape
from pathlib import Path
import re
import subprocess
import tempfile
from types import SimpleNamespace
from zipfile import ZipFile, ZIP_DEFLATED

from . import (art, gameplan as gp, jobqueue, rights, toolchain as tc, ui, uiblind, uiclient,
               uicompose, uidirection, uiexternal, uikit, uipreview, uiqa, uirefine, uispec, uistates,
               uiteam, uitour)


def source(args):
    key=uispec.identifier(args.id)
    if not (args.prompt or args.from_plan or args.source or args.screens or ui.source(key).exists()):
        args.screens=["menu","hud","inventory","quests","settings"]
    if ui.source(key).exists():
        if any([args.source,args.screens,args.layout,args.theme,args.title]):
            raise ValueError("Usa otro ID con --source para modificar la composición inicial.")
        base=ui.read(key)
        explicit=bool(args.from_plan or args.prompt or args.family)
        if not explicit and "style" in base:
            direction=uidirection.direction(family=base["style"]["family"],references=args.reference)
            style=base["style"].copy()
            if args.reference:
                for field in ("gap", "density"):
                    style[field]=direction["style"][field]
            direction["style"]=style
            direction["digest"]=gp.digest({k:v for k,v in direction.items() if k!="digest"})
        else:
            direction=uidirection.resolve(args)
        if explicit or base["schema"]==1 or args.reference:
            if not explicit and base["schema"]==2:
                keep={p["id"]:p["layout"] for p in base["screens"]
                      if p["id"]!="menu" or not direction.get("preferredLayout")}
                return uicompose.arrange(base,direction,layouts=keep),direction
            base=uicompose.arrange(base,direction)
        return base,direction
    return uicompose.make(args,key)


def binding(spec, direction, args, memory):
    # Las capturas y los análisis visuales se verifican aparte y nunca se reutilizan por caché.
    versions={p.name:art.fingerprint(p) for p in sorted(Path(__file__).parent.glob("ui*"))
              if p.suffix in (".py",".html")}
    versions["look26.py"]=art.fingerprint(Path(__file__).with_name("look26.py"))
    tools={}
    for name in ("rojo","lune"):
        binary=tc.resolve(name)
        tools[name]=art.fingerprint(Path(binary)) if binary else None
    return gp.digest([spec,direction,args.variants,args.quality,args.rounds,args.screen,args.herdr,
                      args.studio,args.budget,args.execute and args.herdr,versions,tc.VERSION,memory,tools,gp.digest(art.plan())])


def validated_build(data, spec, studio):
    # Verifica las salidas contra el compilador actual antes de recuperar una etapa interrumpida.
    try:
        directory=art.local(data["board"]).parent
        if (directory.parent!=art.local("build/ui/"+spec["id"]) or not directory.name.startswith("run-")
                or gp.read(gp.local(directory,"report.json"))!=data or data["digest"]!=gp.digest(spec)):
            return False
        names=dict(board="index.html",client="UI_"+spec["id"]+".client.luau",audit="audit.json",
                   states="UIStates.luau",requests="UIRequests.luau")
        if studio:
            names.update(place="demo.rbxlx",model="ui.rbxmx")
        allowed={*names.values(),"design.json"}
        if studio:
            allowed.update(("default.project.json","model.project.json"))
        if set(data["sha256"])!=allowed or any(data[k]!=ui.relative(directory/v) for k,v in names.items()):
            return False
        if any(art.fingerprint(gp.local(directory,n))!=sha for n,sha in data["sha256"].items()):
            return False
        r=uiqa.audit(spec)
        if (gp.read(directory/"design.json")!=spec or gp.read(directory/"audit.json")!=r or
                data["passed"]!=r["passed"]):
            return False
        expected={names["client"]:uiclient.render(spec),names["board"]:uipreview.render(spec,r),
                  names["states"]:uistates.render(spec),names["requests"]:uistates.LEDGER}
        return all(data["sha256"][n]==tc.sha(v.encode()) for n,v in expected.items())
    except (TypeError, KeyError, OSError, ValueError, AttributeError):
        return False


def team_phase(spec,args,previous,save):
    if previous.get("phase")=="contacting":
        raise ValueError("Ronda de Herdr interrumpida. Revisa build/ui/team. No se repitieron solicitudes.")
    if previous.get("team"):
        saved=previous["team"]
        if (not isinstance(saved,dict) or saved.get("mode") not in ("local","preview","herdr")
                or not isinstance(saved.get("offers",[]),list) or len(saved.get("offers",[]))>2):
            raise ValueError("Registro de equipo inválido.")
        for offer in saved.get("offers",[]):
            uiteam.apply(spec,offer,args.screen)
        return saved
    if not args.herdr:
        return dict(mode="local",sent=False)
    if not args.execute:
        return dict(mode="preview",sent=False,notice="Herdr requiere --execute. Se generan alternativas locales.")
    previous.update(phase="contacting")
    save()
    try:
        result=uiteam.round_start(spec,args.session,args.budget,args.screen,True)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        # Un panel podría haber consumido cuota antes de fallar. No reintentar ni cambiar de proveedor.
        return dict(mode="local",sent=None,notice="Revisa cuotas, sesiones y registros de Herdr. Se continuó en local sin reintentos.")
    return dict(mode="herdr",**result)


def evaluate(variants, args, memory):
    rows=[]
    for n,item in enumerate(variants):
        final,review=uirefine.refine(item,args.rounds)
        initial,patch=uicompose.composition(item),uicompose.composition(final)
        # No fusionar propuestas distintas al reparar una de ellas.
        if patch!=initial and (patch in {uicompose.composition(v) for v in variants}
                              or patch in {v[0]["composition"] for v in rows}
                              or memory.get(patch,{}).get("decision")=="avoid"):
            final,review=uirefine.refine(item,0)
        decision=memory.get(uicompose.composition(final),{}).get("decision")
        result=review["review"]
        row=dict(label="ABC"[n],**result,decision=decision,history=review["history"],
                 eligible=not result["blockers"] and decision!="avoid",
                 met=result["technical_score"]>=args.quality and not result["blockers"] and decision!="avoid")
        rows.append((row,final))
    return rows


def rank(rows):
    # Una preferencia nunca rehabilita un diseño bloqueado o un rechazo explícito.
    eligible=[r for r,_ in rows if r["eligible"]]
    if not eligible:
        return None
    return max(eligible,key=lambda r:(r["met"],r["decision"]=="prefer",r["technical_score"]))


def gallery(record, direction):
    cards=[]
    for row in record["candidates"]:
        title="Opción "+row["label"]
        selected=record["selected"]==row["label"]
        problems=row["blockers"]+row["concerns"]
        remarks="".join("<li>"+escape(s)+"</li>" for s in problems)
        status="Rechazada" if not row["eligible"] else "Recomendada para probar" if selected else "Alternativa"
        mobile = row["mobile"]
        details = "".join(f'<p>HUD · mediana {m["median_pct"]} % · máximo {m["peak_pct"]} %</p>'
                          for m in mobile["hud"])
        cards.append(f'<section><small>{status}</small><h2>{title}</h2><strong>{row["technical_score"]} / 100</strong>'
                     f'<p>Puntuación técnica local · {mobile["devices"]} perfiles</p>{details}<a href="{row["label"]}/index.html">Abrir editor ↗</a>'
                     f'<ul>{remarks}</ul></section>')
    return """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Revisión de interfaces</title><style>
body{max-width:1040px;margin:4vh auto;background:#13231f;color:#f5eedb;padding:20px;font:16px/1.55 system-ui}
h1{font:normal clamp(30px,6vw,55px) Georgia,serif;margin:22px 0}h2{margin:10px 0}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(248px,1fr));gap:15px;margin:30px 0}
section{padding:22px;background:#f3ecd7;color:#182b26;border-radius:6px}small{font:700 13px monospace;text-transform:uppercase}
strong{font-size:25px}a{display:inline-block;background:#215446;color:white;padding:11px 15px;text-decoration:none}
li{margin-top:10px}ul{padding-left:17px;font-size:14px}p{max-width:74ch}</style><body>
<small>Roblox SDD Harness · Propuestas locales</small><h1>"""+escape(record["title"])+"""</h1>
<p>"""+escape(direction["intent"])+"""</p><p>Prueba la misma tarea en cada editor. Cambia de dispositivo, navega con el teclado y compara la legibilidad en grises.</p>
<main>"""+"".join(cards)+"""</main><h2>Antes de integrar</h2><p>La puntuación describe riesgos de navegación y espacio. El diseño visual, la lógica de servidor, el rendimiento en dispositivos y los permisos de uso requieren comprobación aparte. El informe JSON recoge los resultados disponibles.</p>
<a style="color:#b5efcc" href="report.json">Consultar informe</a></body></html>"""


def package(dest,record,direction,rows,kit):
    # Únicamente salidas del compilador. No incluye notas del plan, prompts o rutas absolutas del equipo.
    for row,spec in rows:
        folder=dest/row["label"]
        data=row["build"]
        root=art.local(data["board"]).parent
        for name,sha in data["sha256"].items():
            body=gp.local(root,name).read_bytes()
            if tc.sha(body)!=sha:
                raise ValueError("Cambió un entregable de la interfaz.")
            tc.write(gp.local(folder,name),body)
    if kit:
        root=art.local(kit["output"])
        for name,sha in kit["sha256"].items():
            body=gp.local(root,name).read_bytes()
            if tc.sha(body)!=sha:
                raise ValueError("Cambió el atlas de iconos.")
            tc.write(gp.local(dest,"kit/"+name),body)
        art.save(gp.local(dest,"kit/kit.json"),kit)
    tc.write(gp.local(dest,"index.html"),gallery(record,direction).encode())
    art.save(gp.local(dest,"report.json"),record)
    files=["index.html","report.json"]
    for row,_ in rows:
        files.extend(row["label"]+"/"+name for name in row["build"]["sha256"])
    if kit:
        files.extend("kit/"+name for name in [*kit["sha256"],"kit.json"])
    with ZipFile(gp.local(dest,"delivery.zip"),"w",ZIP_DEFLATED) as archive:
        for f in files:
            archive.write(gp.local(dest,f),f)
    with ZipFile(dest/"delivery.zip") as z:
        if z.testzip() is not None:
            raise ValueError("No se pudo verificar el paquete.")


def run(args):
    if args.vision and not args.studio_id:
        raise ValueError("Para crítica visual desde production se necesita una demo abierta y --studio-id.")
    if args.studio_id and (not args.execute or not args.studio):
        raise ValueError("Añade --studio --execute para probar la copia aislada en la ventana indicada.")
    if not 1<=args.quality<=100 or (args.herdr and args.variants<3):
        raise ValueError("Elige una meta de 1 a 100 y tres propuestas para Herdr.")
    with jobqueue.exclusive("ui-production.lock"):
        spec,direction=source(args)
        for provider in ("forgegui", "rebirth"):
            pairs = getattr(args, provider + "_icon", None)
            if pairs:
                from . import forgeui
                spec = forgeui.attach(spec, pairs, provider)
        key=spec["id"]
        if args.studio:
            tc.need("rojo")
        memory=uirefine.memory(spec)
        token=binding(spec,direction,args,memory)
        base=art.local("build/ui/"+key)
        base.mkdir(parents=True, exist_ok=True)
        if args.resume:
            path=art.local(args.resume)
            if (path.parent.parent!=base or not re.fullmatch("production-[a-z0-9_-]+",path.parent.name)
                    or path.name!="checkpoint.json"):
                raise ValueError("La reanudación requiere el checkpoint de este diseño.")
            state=uiexternal.document(path)
            if state.get("binding")!=token:
                raise ValueError("Cambió la fuente, el entorno o el equipo. Inicia otra producción.")
        else:
            path=Path(tempfile.mkdtemp(prefix="production-",dir=base))/"checkpoint.json"
            state=dict(binding=token,phase="started",builds={})
        def save():
            art.save(path,state)
        save()
        team=team_phase(spec,args,state,save)
        state.update(phase="compiling",team=team)
        save()
        variants=uiteam.distinct(spec,args.variants,team.get("offers",()),args.screen)
        rows=evaluate(variants,args,memory)
        # Cada ejecución de la selección vuelve a evaluar reglas y preferencias del proyecto.
        chosen=rank(rows)
        simulation=None
        if args.autonomous and tc.resolve("lune"):
            simulation=uistates.simulate(next((design for row,design in rows if row is chosen),spec))
        reused=0
        for rec,design in rows:
            old=state["builds"].get(rec["digest"])
            if old and not args.studio and validated_build(old,design,args.studio):
                build=old
                reused+=1
            else:
                # Nunca restaurar un archivo ejecutable de Studio de un registro editable.
                build=ui.build(design,args.studio)
                state["builds"][rec["digest"]]=build
                save()
            rec.update(build=build)
        external=rights.audit()
        result=dict(version=tc.VERSION, id=key, title=spec["title"], binding=token,
                    selected=chosen["label"] if chosen else None, quality=args.quality,
                    contract=uicompose.contract(spec),direction=direction["digest"],references=direction["references"],
                    team={k:v for k,v in team.items() if k in ("mode","sent","notice")},
                    devices=list(uiqa.DEVICES),reused=reused,simulated=simulation,
                    candidates=[r for r,_ in rows], approved=False, published=False, installed=False,
                    gameplay="pending",studio="pending",visual="pending",rights="pending",
                    project_rights=dict(ready=external["ready"],digest=external["digest"],
                                        blockers=len(external["blockers"])),
                    passed=bool(chosen and chosen["met"]),checkpoint=ui.relative(path))
        for provider in ("forgegui", "rebirth"):
            icons = {k: item for k, item in spec.get("forgeIcons", {}).items()
                     if item.get("provider", "forgegui") == provider}
            if icons:
                result[provider] = dict(icons=icons, sent=False, rights="pending")
        kit=None
        if chosen:
            best=next(data for rec,data in rows if rec is chosen)
            kit=uikit.export(best,args.studio)
            result["kit"]=kit["output"]
            design=ui.relative(art.local(chosen["build"]["board"]).with_name("design.json"))
            result.update(design=design,client=chosen["build"]["client"],place=chosen["build"].get("place"))
            if args.studio_id:
                params=SimpleNamespace(id=key,design=design,execute=True,input=args.input,light=args.light,
                                       baseline=None,delay=4,tolerance=12,max_percent=2,steps=args.steps,studio_id=args.studio_id)
                tour=uitour.tour(params)
                result.update(studio=tour["studio"],tour=tour["report"])
                result["passed"] &= tour["passed"]
                if tour["passed"] and args.vision:
                    review=uiblind.blind(SimpleNamespace(id=key,tour=[tour["report"]],vision=args.vision,quality=args.quality))
                    result.update(visual=review["report"])
                    result["passed"] &= review["passed"]
            else:
                result["next"]="ui tour "+key+" --design "+design+" --input "+args.input
        # Los archivos históricos no se modifican al reanudar.
        dest=Path(tempfile.mkdtemp(prefix="delivery-",dir=path.parent))
        result.update(board=ui.relative(dest/"index.html"),archive=ui.relative(dest/"delivery.zip"),
                      report=ui.relative(dest/"report.json"))
        package(dest,result,direction,rows,kit)
        state.update(phase="complete",report=result["report"])
        save()
        return {k:v for k,v in result.items() if k not in ("candidates","references")} | {
            "candidates":[{k:v for k,v in rec.items() if k in ("label","technical_score","met","eligible","blockers","mobile")}
                          for rec,_ in rows]}


def options(command):
    p=command("production","Generar, comparar, reparar y empaquetar interfaces locales",run,False)
    p.add_argument("id",nargs="?",default="interfaz")
    uicompose.flags(p)
    uiteam.flags(p)
    p.add_argument("--rebirth-icon", action="append", metavar="ICONO=MODULO",
                   help="Usar un PNG ya enlazado por rebirth bind, sin consumir créditos")
    p.add_argument("--forgegui-icon", action="append", metavar="ICONO=MODULO",
                   help="Usar un PNG ya enlazado por forgegui bind, sin consumir créditos")
    p.add_argument("--variants",type=int,choices=(1,2,3),default=3)
    p.add_argument("--rounds",type=int,choices=(0,1,2),default=2)
    p.add_argument("--quality",type=int,default=90)
    p.add_argument("--autonomous",action="store_true",help="Añadir prueba de estados si está instalado Lune")
    p.add_argument("--all-devices",action="store_true",help="Compatibilidad explícita. Siempre se simulan los doce tamaños.")
    p.add_argument("--no-extra-cost",action="store_true",help="Política predeterminada. Nunca hay cambio automático a API.")
    p.add_argument("--herdr",action="store_true")
    p.add_argument("--execute",action="store_true",help="Permitir sesiones de Herdr solicitadas o controlar la demo indicada")
    p.add_argument("--studio",action="store_true",help="Construir copias locales con Rojo")
    p.add_argument("--studio-id")
    p.add_argument("--input",choices=("keyboard","mouse"),default="keyboard")
    p.add_argument("--light",choices=("default","day","night"),default="default")
    p.add_argument("--steps",nargs="+")
    p.add_argument("--vision",help="Modelo local opcional para la captura de la demo")
    p.add_argument("--resume",metavar="CHECKPOINT.json")
