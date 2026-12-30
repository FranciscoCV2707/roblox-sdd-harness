"""Revisión explicable y acotada. El resultado numérico solo mide controles automáticos."""
from copy import deepcopy

from . import art, gameplan as gp, toolchain as tc, skill_state, ui, uicompose, uidirection, uiexternal, uiqa, uispec


def evaluate(spec):
    report = uiqa.audit(spec)
    blockers = list(report["issues"])
    concerns = []
    for warning in report["warnings"]:
        if "acción para volver" in warning:
            blockers.append(warning)
        else:
            concerns.append(warning)
    penalties={}
    for page in spec["screens"]:
        pid=page["id"]
        data=report["estimates"][pid]
        costs={f["rule"]:f["penalty"] for f in report["mobile"]["findings"] if f["screen"] == pid}
        if pid=="menu" and max(d["overflow"] for d in data.values())>0:
            costs["menu_scroll"]=min(12,round(max(d["overflow"] for d in data.values())/80)+1)
        if any(d.get("first_action_visible") is False for d in data.values()):
            costs["first_action"]=8
        if len(report["paths"][pid])>3:
            costs["depth"]=4
        if costs:
            penalties[pid]=costs
    count = len(spec["screens"])
    repeated = count>=4 and len({p["layout"] for p in spec["screens"]})==1
    if repeated:
        concerns.append("Todas las tareas comparten distribución.")
    loss = sum(sum(v.values()) for v in penalties.values())+min(9,len(concerns))+(14 if repeated else 0)
    return dict(digest=report["digest"],composition=uicompose.composition(spec),
                technical_score=max(0,100-loss) if not blockers else 0,blockers=blockers,
                mobile=report["mobile"],concerns=concerns,penalties=penalties,repeated=repeated,studio="pending",visual="pending")


def repair(spec, review, level):
    new=deepcopy(spec)
    style=new["style"]
    if any("Contraste" in b for b in review["blockers"]):
        family=style["family"]
        new["theme"]=uispec.THEMES[uidirection.FAMILIES[family][0]].copy()
    for p in new["screens"]:
        costs=review["penalties"].get(p["id"],{})
        if review["repeated"] and p["id"] in uicompose.CHOICES:
            p["layout"]=uicompose.choices(p,style["family"])[0]
        if "competing" in costs:
            # Conservar prioridad según el orden definido. Nunca inventar acciones.
            featured = [i for i in p["items"] if i.get("primary")]
            for item in featured[1:]:
                item.pop("primary")
        if "flat" in costs and p["id"] == "menu":
            for item in p["items"]:
                if item.get("to") == "hud":
                    item["primary"] = True
                    break
        if costs.keys() & {"menu_scroll", "first_action", "long_action", "hud_action", "occlusion"}:
            if level==1:
                style.update(gap=4,density="compact")
            else:
                if "occlusion" in costs or "hud_action" in costs:
                    p["layout"]="hud"
                elif "menu_scroll" in costs or "first_action" in costs:
                    p["layout"]="rail" if len(p["items"])<=4 else "panel"
    if uicompose.contract(new)!=uicompose.contract(spec):
        raise ValueError("Una corrección intentó cambiar la partida.")
    return uispec.validate(new)


def refine(spec, rounds=2):
    if spec["schema"]!=2 or type(rounds) is not int or not 0<=rounds<=2:
        raise ValueError("Se necesita formato 2 y un máximo de dos rondas.")
    best=spec
    top=evaluate(best)
    log=[dict(top,kept=True)]
    for number in range(1,rounds+1):
        if not (top["penalties"] or top["blockers"] or top["repeated"]):
            break
        patch=repair(best,top,number)
        if patch==best:
            continue
        candidate=evaluate(patch)
        # Un acierto de puntuación no compensa un impedimento nuevo en otra pantalla.
        keep=(not (set(candidate["blockers"])-set(top["blockers"]))
              and all(set(p)<=set(top["penalties"].get(k,{})) for k,p in candidate["penalties"].items())
              and (len(candidate["blockers"]),-candidate["technical_score"]) <
                  (len(top["blockers"]),-top["technical_score"]))
        log.append(dict(candidate,kept=keep))
        if keep:
            best,top=patch,candidate
    return best,dict(review=top,history=log,approved=False,changed=spec!=best)


def memory(spec):
    path=art.local("ui/"+spec["id"]+"/preferences.json")
    if not path.exists():
        return {}
    data=uiexternal.document(path)
    if data.get("contract")!=uicompose.contract(spec) or data.get("project")!=gp.digest(art.plan()):
        return {}
    rows=data.get("choices")
    if not isinstance(rows,dict) or len(rows)>200:
        raise ValueError("Revisa las preferencias guardadas.")
    for row in rows.values():
        if not isinstance(row,dict) or row.get("decision") not in ("prefer","avoid"):
            raise ValueError("Decisión de diseño inválida.")
    return rows


def remember(args):
    path=art.local("ui/"+uispec.identifier(args.id)+"/preferences.json")
    spec=uispec.validate(uiexternal.document(art.local(args.design))) if args.design else ui.read(args.id)
    if spec["id"]!=args.id or not 3<=len(args.note.strip())<=300 or not args.note.isprintable() or skill_state.SENSITIVE.search(args.note):
        raise ValueError("Usa el mismo juego y una explicación breve sin información privada.")
    signature=uicompose.composition(spec)
    with gp.exclusive(tc.ROOT):
        choices=memory(spec)
        if path.exists() and not choices and not args.reset:
            raise ValueError("El plan o contrato cambió. Conserva la memoria anterior o reinicia con --reset.")
        if args.reset:
            choices={}
        if signature not in choices and len(choices)>=200:
            raise ValueError("Revisa el historial antes de guardar más opciones.")
        choices[signature]=dict(decision=args.decision,note=args.note,digest=gp.digest(spec))
        art.save(path,dict(project=gp.digest(art.plan()),contract=uicompose.contract(spec),choices=choices))
    return dict(file=ui.relative(path),decision=args.decision,signature=signature,approved=False)


def run(args):
    spec=ui.read(args.id)
    best,result=refine(spec,args.rounds)
    build=ui.build(best,args.studio)
    file=art.local(build["board"]).with_name("refinement.json")
    result.update(board=build["board"],report=ui.relative(file),design=ui.relative(file.with_name("design.json")),
                  passed=not result["review"]["blockers"])
    art.save(file,result)
    return result


def options(command):
    p=command("refine","Corregir una copia sin modificar la original",run)
    p.add_argument("--rounds",type=int,choices=(0,1,2),default=2)
    p.add_argument("--studio",action="store_true")
    p=command("remember","Guardar una preferencia sobre la composición de un juego",remember)
    p.add_argument("--design")
    p.add_argument("--decision",required=True,choices=("prefer","avoid"))
    p.add_argument("--note",required=True)
    p.add_argument("--reset",action="store_true")
