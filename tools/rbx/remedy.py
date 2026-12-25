"""Candidatos reproducibles de reparación. Nunca modifica ni publica el original."""
import json
import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tools.rbx import remedy
    remedy.worker(sys.argv[1])
    raise SystemExit

from . import (audioplan as ap, crew, director, diagnostics, gameplan as gp, gameproduction, jobqueue,
               native_client, playtest, productionaudit, toolchain as tc, worldart, worldqa)

AGENTS=("codex","claude")
FIXES=("contrast","light","hud","rebuild")


def context(name):
    outcome=productionaudit.run(SimpleNamespace(base=name,init=False,commercial=False))
    root=gp.local(tc.ROOT,name.replace(chr(92),"/").rstrip("/"))
    spec=gp.read(gp.local(root,"design.json"))
    report=gp.read(gp.local(root,"full.json"))
    fingerprint=gp.digest([spec,tc.VERSION,report["warnings"],report["commercial_requested"],
                           report["repairs"],report["parameters"]])
    if (director.normalize(spec)!=spec or root.parent.name!=spec["id"] or fingerprint!=report["identity"]
            or report["version"]!=tc.VERSION or not root.name.endswith("-"+fingerprint[:12])):
        raise ValueError("La receta o la versión no corresponden al informe.")
    fixes, tasks=[],[]
    if worldart.inspect(spec)["issues"]:
        fixes.append("contrast")
    if outcome.get("studio")=="failed":
        for reason in worldqa.evidence(gp.local(root,"qa"))["errors"]:
            if re.fullmatch(r"Cliente [0-9]+ · (?:FPS insuficientes|excede memoryMb|excede worstFrameMs)\.", reason):
                if spec.get("detail")!="light":
                    fixes.append("light")
                else:
                    tasks.append("perf")
            else:
                tasks.append("logic")
    if not outcome["technical"] and "studio" not in outcome:
        fixes.append("rebuild")
    if outcome.get("technical"):
        for profile in playtest.PROFILES:
            path=gp.local(root,"pilot/"+profile+".json")
            if path.exists():
                result=gp.read(path)
                if result["profile"]!=profile or result["place_sha256"]!=outcome["place_sha256"]:
                    raise ValueError("El recorrido no corresponde al lugar.")
                if result["studio"]=="failed":
                    tasks.append("controls-"+profile)
                    if profile=="mobile" and spec.get("hud")!="none":
                        fixes.append("hud")
    locked=bool(report["warnings"] or report["parameters"]["groove"] or report["parameters"]["export"])
    if locked:
        tasks.append("design-or-audio")
    data=dict(fixes=sorted(set(fixes)), tasks=sorted(set(tasks)), locked=locked,
              identity=fingerprint, steps=len(spec["goals"]), players=spec["players"])
    return root, spec, report, data


def ticket_dir(ticket):
    if not re.fullmatch("[a-f0-9]{24}",ticket):
        raise ValueError("Ticket de reparación inválido.")
    return gp.local(tc.ROOT,"build/repair/"+ticket)


def vote(raw, choices):
    decision=raw.strip()
    if decision not in [*choices,"stop"]:
        raise ValueError("El revisor no eligió una acción permitida.")
    return decision


def worker(ticket):
    root=ticket_dir(ticket)
    spec=gp.read(gp.local(root,"request.json"))
    if ticket!=gp.digest(spec)[:24] or not time.time()<spec["expires"]<=time.time()+180:
        raise ValueError("Ticket de reparación cambiado o vencido.")
    gp.local(root,"sent").touch(exist_ok=False)
    gp.require(tc.ROOT)
    data=context(spec["base"])[3]
    if spec["context"]!=gp.digest(data) or data["locked"] or spec["agent"] not in AGENTS:
        raise ValueError("Cambió la evidencia.")
    role="diagnóstico" if spec["agent"]=="codex" else "revisión de riesgo"
    prompt=("Desde "+role+" elige el primer arreglo seguro. Devuelve únicamente una palabra de fixes o stop. "
            "contrast ajusta legibilidad, light reduce decoración, hud usa diseño simple, rebuild regenera "
            "una copia intacta. Sin herramientas. "+gp.encode(data))
    result=native_client.send(spec["agent"],prompt)
    used=result["input_tokens"]+result["output_tokens"]
    if not 0<used<=spec["budget"]:
        raise ValueError("Cuota de revisión excedida.")
    ap.save(root/"answer.json",dict(ticket=ticket,decision=vote(result["text"],data["fixes"]),used=used))


def choose(args,data):
    if not args.execute_team:
        return data["fixes"][0],[]
    gp.require(tc.ROOT)
    if crew.limit(diagnostics.resources())<2 or not 1000<=args.budget<=6000:
        raise ValueError("Se requieren dos plazas y entre 1000 y 6000 tokens por sesión.")
    for agent in AGENTS:
        native_client.check(agent)
    crew.herdr(args.session,"workspace","list")
    receipts=[]
    for agent in AGENTS:
        request=dict(base=args.base,agent=agent,context=gp.digest(data),budget=args.budget,expires=int(time.time())+180)
        key=gp.digest(request)[:24]
        root=ticket_dir(key)
        root.mkdir(parents=True)
        ap.save(root/"request.json",request)
        created=json.loads(crew.herdr(args.session,"workspace","create","--cwd",str(tc.ROOT),
                                      "--label","QA-"+key[:8],"--no-focus"))
        pane=created["result"]["root_pane"]["pane_id"]
        if not isinstance(pane,str) or not pane or pane.startswith("-"):
            raise ValueError("Herdr no identificó el panel.")
        program="python" if os.name=="nt" else "python3"
        crew.herdr(args.session,"pane","run",pane,program+" -I -B tools/rbx/remedy.py "+key)
        receipts.append(key)
    deadline=time.monotonic()+240
    votes=[]
    for ticket in receipts:
        answer=gp.local(ticket_dir(ticket),"answer.json")
        while not answer.exists() and time.monotonic()<deadline:
            time.sleep(0.5)
        if not answer.exists() or answer.stat().st_size>1000:
            raise ValueError("Revisión incompleta. Comprueba las sesiones antes de reanudar.")
        row=gp.read(answer)
        if row["ticket"]!=ticket or type(row["used"]) is not int or not 0<row["used"]<=args.budget:
            raise ValueError("Respuesta de otro panel o presupuesto excedido.")
        votes.append(vote(row["decision"],data["fixes"]))
    gp.require(tc.ROOT)
    return votes[0] if votes[0]==votes[1] else "stop",receipts


def apply(spec,decision):
    if decision not in FIXES:
        raise ValueError("Arreglo no previsto.")
    updated=worldart.correct(spec) if decision=="contrast" else dict(spec)
    if decision=="light":
        updated["detail"]="light"
    if decision=="hud":
        updated["hud"]="none"
    result=director.normalize(updated)
    if any(spec.get(k)!=result.get(k) for k in set(spec)|set(result) if k not in ("detail","hud","palette")):
        raise ValueError("El arreglo cambiaría las reglas del juego.")
    return result


def repair(args):
    root,spec,report,data=context(args.base)
    result=dict(**data,original=args.base,applied=False,sent=False,studio="pending",published=False,sales=False)
    if not args.apply or data["locked"] or not data["fixes"]:
        return result
    token=gp.digest(data)[:16]
    folder=gp.local(root,"repairs/"+token)
    receipt=gp.local(folder,"receipt.json")
    if receipt.exists():
        saved=gp.read(receipt)
        if saved["identity"]!=report["identity"]:
            raise ValueError("La evidencia de reparación cambió.")
        if saved.get("candidate"):
            check=productionaudit.run(SimpleNamespace(base=saved["candidate"],init=False,commercial=False))
            if not check["technical"]:
                raise ValueError("La copia reparada cambió.")
        return dict(saved,cached=True)
    if args.execute_team:
        folder.mkdir(parents=True,exist_ok=True)
        gp.local(folder,"requested").touch(exist_ok=False)
    decision,tickets=choose(args,data)
    if context(args.base)[3]!=data:
        raise ValueError("El informe cambió durante la revisión.")
    result.update(sent=bool(tickets),tickets=tickets,decision=decision)
    if decision!="stop":
        fixed=apply(spec,decision)
        path=gp.local(folder,"candidate.json")
        ap.save(path,fixed)
        options=SimpleNamespace(design=path.relative_to(tc.ROOT).as_posix(),query=None,
                                run="fix-"+token,quality=report["parameters"]["quality"],
                                commercial=report["commercial_requested"],autonomous=True,
                                auto_repair=False,herdr=False,execute_team=False,groove=None,use_reviewed_audio=False)
        candidate=gameproduction.run(options)
        valid=productionaudit.run(SimpleNamespace(base=candidate["base"],init=False,commercial=False))
        if not valid["technical"]:
            raise ValueError("La nueva copia no pasó la auditoría. Se conserva la anterior.")
        result.update(candidate=candidate["base"],place=candidate["place"],qa_dir=candidate["qa_dir"],
                      applied=True,technical=True,needs_replay=True)
    ap.save(receipt,result)
    return result


def register(sub):
    cmd=sub.add_parser("repair", help="Diagnosticar la entrega y recompilar una copia ante fallos conocidos")
    cmd.add_argument("base")
    cmd.add_argument("--apply",action="store_true")
    cmd.add_argument("--execute-team",action="store_true")
    cmd.add_argument("--session",default="roblox")
    cmd.add_argument("--budget",type=int,default=2000)
    cmd.set_defaults(handler=cli)


def cli(args):
    if args.execute_team and not args.apply:
        raise ValueError("Usa --apply para solicitar un arbitraje de Herdr.")
    with jobqueue.exclusive("repair.lock"):
        result=repair(args)
    print(gp.encode(result))
