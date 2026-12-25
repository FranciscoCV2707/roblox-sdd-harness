"""Recuperación limitada. No aceptar un reemplazo de rendimiento sin volver a jugarlo."""
from . import gameplan as gp, pilot13, production, workflow, worldart


def palette(spec, enabled):
    bad=[k for k in ("accent","secondary") if worldart.contrast(spec["palette"][k],spec["palette"]["ink"])<3]
    if not bad or not enabled:
        return spec,[]
    colors=dict(spec["palette"])
    colors["ink"]="102031"
    for k,base in (("accent","FFBF65"),("secondary","73D7D2")):
        if worldart.contrast(colors[k],colors["ink"])<3:
            colors[k]=base
    return dict(spec,palette=colors),[dict(action="contrast",fields=bad,previous=spec["palette"],result=colors)]


def stage(root,inputs,build,auto):
    key="p-"+gp.digest(inputs)[:20]
    current=gp.local(root,key)
    if not current.exists():
        return (*workflow.stage(root,key,inputs,build),[])
    try:
        return (*workflow.stage(root,key,inputs,build),[])
    except (ValueError, FileNotFoundError, KeyError, TypeError):
        if not auto:
            raise
        # Otra carpeta, sin manipular ni ejecutar los archivos alterados.
        rescue="r-"+gp.digest([inputs,workflow.inventory(current)])[:20]
        return (*workflow.stage(root,rescue,inputs,build),[dict(action="rebuild",preserved=key)])


def exercise(out,cfg,execute,mobile=False):
    place=out/"game.rbxlx"
    result={}
    for profile,n in [("desktop",cfg["players"]),("mobile",1)]:
        if profile=="mobile" and not mobile:
            continue
        kw=dict(players=n,mobile=profile=="mobile")
        if execute:
            trial=pilot13.run(place,cfg["venue"],True,**kw)
            if not trial["passed"]:
                result[profile]=trial
                break
        result[profile]=pilot13.evidence(place,cfg["venue"],**kw)
    return result


def status(profiles):
    if not profiles:
        return "pending"
    if any(x["studio"]=="failed" for x in profiles.values()):
        return "failed"
    if all(x["studio"]=="observed" and x["passed"] is True for x in profiles.values()):
        return "observed"
    return "pending"


def attempt(build,cfg,execute,mobile,repair):
    out,report,cached,changes=build(cfg)
    trials=exercise(out,cfg,execute,mobile)
    low_fps=any("por debajo de 24 FPS" in msg for item in trials.values() for msg in item.get("errors",[]))
    if execute and repair and status(trials)=="failed" and low_fps:
        candidate=dict(cfg,lite=True)
        path,next_report,reused,extra=build(candidate)
        repeat=exercise(path,candidate,True,mobile)
        accept=status(repeat)=="observed"
        changes.extend(extra)
        changes.append(dict(action="reduce_decoration",candidate=production.relative(path),before=report["place_sha256"],
                            accepted=accept,studio=status(repeat)))
        if accept:
            out,report,cached,trials=path,next_report,reused,repeat
    return out,report,cached,changes,trials
