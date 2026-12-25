"""Mezcla local por identidad de banda sonora. Sin derechos verificados se escucha fuera de Studio."""
from . import audioplan as ap, audiorights, audiotake, gameplan as gp, gameproduction, toolchain as tc


def prepare(spec,args,root):
    if args.execute_team and not args.herdr:
        raise ValueError("Usa --team herdr y un plan aprobado para activar los paneles.")
    if args.herdr and not 2000<=args.budget<=16000:
        raise ValueError("Presupuesto fuera de rango.")
    groove=None
    if args.groove:
        args.groove=args.groove.replace(chr(92),"/")
        groove=tc.sha(ap.local_file(args.groove,".wav",1100000).read_bytes())
    music={k:spec[k] for k in ("id","title","genre","music","seed","theme")}
    music["brief"]=spec["brief"][:1800]
    key=gp.digest([music,args.quality,groove,ap.slug(args.run)])[:16]
    response=gameproduction.soundtrack(music,key,args,groove)
    side=gp.local(root,"reviews/"+key)
    side.mkdir(parents=True,exist_ok=True)
    team=gameproduction.team(response,args,side)
    return ({k:response[k] for k in ("id","take","sha256","silent","export_sha256","credits","bars","effects","corrected")},team)


def verified(audio):
    if audio["silent"]:
        return dict(music=0,action=0,win=0,lose=0)
    _,_,review=audiorights.examine(audio["id"],audio["take"])
    if not review["passed"] or review["export_sha256"]!=audio["export_sha256"]:
        raise ValueError("Cambió la evidencia de la toma.")
    ids=review["ids"]
    required=dict(music="base",action="lead",win="victory",lose="warning")
    if not set(required.values()).issubset(ids):
        raise ValueError("Faltan pistas autorizadas.")
    result={target:int(ids[k].split("//")[-1]) for target,k in required.items()}
    if not all(0<x<2**53 for x in result.values()):
        raise ValueError("ID fuera de la precisión de Luau.")
    return result


def export(out,audio):
    root,doc=audiotake.load(audio["id"],audio["take"])
    if gp.digest(doc)!=audio["sha256"]:
        raise ValueError("La toma cambió durante el empaquetado.")
    for file,sha in doc["files"].items():
        data=gp.local(root,file).read_bytes()
        if tc.sha(data)!=sha:
            raise ValueError("Cambió el audio · "+file)
        tc.write(out/"audio"/file,data)
    ap.save(out/"audio"/"credits.json",audio)
