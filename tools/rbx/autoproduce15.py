"""Una entrega local comprobable, con evidencias separadas de los insumos del juego."""
from argparse import SUPPRESS
import json
import os
from pathlib import Path
import tempfile
import time
from zipfile import ZipFile

from . import (audioplan as ap, audioreview, gameplan as gp, gameproduction, govern15,
               jobqueue, meter14, observe15, orchestration15, pages15, perf14,
               produce13, production, quality, release, stream15, toolchain as tc, workflow)

LAUNCH = b'@echo off\r\nsetlocal\r\ncd /d "%~dp0" || exit /b 1\r\nif not exist "Juego.rbxlx" exit /b 2\r\nstart "" "Juego.rbxlx"\r\n'


def register(sub):
    p = sub.add_parser("autoproduce", help="Compilar, verificar y entregar un juego con informes locales")
    produce13.options(p)
    p.add_argument("--power", choices=(*perf14.PROFILES,"auto"), default=SUPPRESS)
    p.add_argument("--private", action="store_true", help="Impedir cualquier envío de esta producción")
    p.set_defaults(handler=cli, measure=True)


def ensure(condition, text):
    if not condition:
        raise ValueError(text)


def source(args):
    if not args.design:
        return gp.digest(args.query)
    file = args.design.replace(chr(92),"/")
    return tc.file_sha(ap.local_file(file, ".md" if file.lower().endswith(".md") else ".json"))


def verify_base():
    release.invoke(tc.ROOT,"verify")
    data = gp.read(gp.local(tc.ROOT,"build/verification.json"))
    sims = data["simulations"]
    ensure(data["code"]==quality.fingerprint() and data["place"]==tc.file_sha(quality.PLACE)
           and len(sims)==3 and {r["game"] for r in sims}=={"cooperativo","obby","creativo"}
           and all(r["passed"] is True and r["cached"] is False and r["rounds"]==100 for r in sims),
           "Falta una verificación completa y nueva del proyecto.")
    return dict(code=data["code"], tests=data["lune"], simulations=sims, utc=data["utc"])


def recompile(game):
    """Verificar el juego exportado, además de la suite de la propia plantilla."""
    digest = game.get("place_sha256",game.get("sha256"))
    root = gp.local(tc.ROOT,game["place"]).parent
    ensure(root.is_relative_to(tc.ROOT/"build") and game["typechecked"] is True and
           game["sales"] is False and game["published"] is False and game["billing"] is False,
           "Se requiere una compilación profesional local sin cobros.")
    files = workflow.inventory(root)
    meta = gp.read(gp.local(root,"checkpoint.json"))
    ensure(files==meta["files"] and digest==files["game.rbxlx"]
           and meta["seal"]==gp.digest([meta["binding"],files,meta["result"]]),"Cambió la entrega.")
    with tempfile.TemporaryDirectory(prefix="rbx-final-") as work:
        dest = Path(work).resolve()
        for name, sha in files.items():
            if name.startswith("audio/") or name=="game.rbxlx":
                continue
            stream15.copy(gp.local(root,name),gp.local(dest,name),sha)
        if "venue" in game:
            result = produce13.validate(dest,True)
            checked = result["place_sha256"]
            config = gp.read(dest/"config.json")
            from . import market13
            ensure(market13.economy(dest,config)==game["balance"], "Cambió la economía de la partida.")
        else:
            gameproduction.analyze(dest)
            results = production.compile_game(dest, dict(tests=[t for t in game["tests"] if t.startswith("WORLD-")],
                                                         mechanics=game["mechanics"]))
            ensure(sorted(results["tests"])==sorted(game["tests"]),"Cambió el conjunto de casos de campaña.")
            checked = results["sha256"]
        ensure(checked==digest, "La recompilación de la entrega produjo otro lugar.")
    audio = game["audio"]
    report = audioreview.check(audio["id"],audio["take"])
    ensure(report["passed"] and report["take_sha256"]==audio["sha256"], "Falló la validación final de audio.")
    return digest


def reconcile(game, digest):
    qa = game["virtual_qa"]
    ensure(qa["place_sha256"]==digest and qa["purchases"]==0, "Los perfiles corresponden a otro lugar.")
    tasks = list(dict.fromkeys([*game["scope"]["tasks"], *game.get("warnings",[])]))
    blockers = list(game["commercial_blockers"])
    if game["studio"]!="observed":
        blockers.append("Falta una prueba válida del lugar en Studio.")
    if qa["passed"] is not True or qa["blockers"] or game["studio"]=="failed":
        state = "failed"
        blockers.append("Hay fallos técnicos pendientes.")
    elif tasks:
        state = "incomplete"
        blockers.append("Cerrar requisitos y advertencias de diseño.")
    else:
        state = "review" if game["studio"]=="observed" else "ready"
    return dict(status=state, tasks=tasks, commercial_blockers=list(dict.fromkeys(blockers)),
                commercial_candidate=game.get("commercial_candidate") is True and not blockers and state=="review")


def export(game, summary):
    parent = gp.local(tc.ROOT,"build/autoproduce/"+ap.slug(game["id"]))
    parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as work:
        folder=Path(work).resolve()/"files"
        folder.mkdir()
        stream15.copy(gp.local(tc.ROOT,game["place"]),folder/"Juego.rbxlx",summary["place_sha256"])
        stream15.copy(gp.local(tc.ROOT,game["package"]),folder/"Proyecto.zip",game["package_sha256"])
        with ZipFile(folder/"Proyecto.zip") as z:
            ensure(z.testzip() is None, "El proyecto ZIP no pasó la verificación CRC.")
            member = "game.rbxlx" if "venue" in game else "world/game.rbxlx"
            with z.open(member) as src:
                stream15.transfer(src, expected=summary["place_sha256"])
        tc.write(folder/"ABRIR-JUEGO.cmd",LAUNCH)
        ap.save(folder/"Pruebas.json",summary)
        pages15.write(folder,summary)
        inventory=workflow.inventory(folder)
        ap.save(folder/"Archivos.json",inventory)
        final=gp.local(parent, f"v-{summary['place_sha256'][:12]}-{time.time_ns()}")
        folder.rename(final)
    return {key:production.relative(final/name) for key,name in (
        ("place","Juego.rbxlx"),("package","Proyecto.zip"),("launcher","ABRIR-JUEGO.cmd"),
        ("report","Informe.html"),("tests","Pruebas.json"),("pending","Pendientes.md"))}


def interventions(route, game):
    """Informar envíos reales sin copiar mensajes, respuestas ni credenciales al ZIP."""
    details = {}
    for name, key in (("missions", "authors"), ("audio", "team")):
        result = game.get(key, {})
        details[name] = {k:result[k] for k in ("mode", "sent", "used", "used_this_run", "cached")
                         if k in result}
    return dict(route, sent=any(row.get("sent") is True for row in details.values()),
                used_this_run=sum(row.get("used_this_run", 0) for row in details.values()),
                interventions=details)


def run(args):
    ensure(args.quality=="professional","autoproduce requiere calidad profesional.")
    ensure(not args.execute_team or args.herdr or args.team=="herdr","Activa --team herdr al solicitar el envío.")
    raw = source(args)
    start, counters = time.perf_counter(), observe15.counters()
    with jobqueue.exclusive("autoproduce.lock"):
        with observe15.phase("plan"):
            route = orchestration15.plan("herdr" if args.herdr else args.team, execute=args.execute_team,
                                          sensitive=args.private, budget=args.budget)
            ensure(not args.execute_team or route["mode"]=="herdr",
                   "El equipo no recibió datos. Motivo · "+route["reason"])
            if args.private:
                args.herdr, args.team = False,"local"
        with observe15.phase("production"):
            game = produce13.produce(args)
        with observe15.phase("verify"):
            govern15.ready("compile")
            base = verify_base()
            digest = recompile(game)
            ensure(source(args)==raw, "El diseño cambió durante la generación.")
        gate = reconcile(game,digest)
        if args.render and "venue" not in game:
            gate.update(status="incomplete",commercial_candidate=False)
            gate["tasks"].append("Completar las vistas de Blender de la campaña.")
            gate["commercial_blockers"].append("Vistas de campaña pendientes.")
        metrics = dict(profile=perf14.selected(), workers=perf14.workers(), seconds=time.perf_counter()-start,
                       counters=observe15.delta(counters,observe15.counters()),host=observe15.snapshot(),
                       phases=list(observe15._PHASES or []), limits=getattr(args,"runtime_limits",{}),
                       **meter14.summary(os.getenv("RBX_MEASURE_FILE","")))
        summary = dict(gate,title=game["scope"]["title"],version=tc.VERSION,source_sha256=raw,
                       place_sha256=digest, package_sha256=game["package_sha256"],
                       studio=game["studio"], sales=False,published=False,billing=False,
                       scope=game["scope"], qa=game["virtual_qa"], verification=base, recompiled=True,
                       phases=game.get("phases",[]), metrics=metrics, audio=game["audio"], art=game.get("art",{}),
                       store=game.get("store",{}), repairs=game.get("repairs",[]), team=interventions(route, game),
                       balance=game.get("balance",{}), tests=game.get("tests",[]))
        with observe15.phase("delivery"):
            paths=export(game,summary)
        return dict(paths, **gate, version=tc.VERSION, place_sha256=digest, studio=game["studio"],
                    sessions=summary["qa"]["sessions"], coverage=game["scope"]["coverage"],
                    billing=False,sales=False,published=False, original=game["base"])


def cli(args):
    result = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if (result["status"]=="failed" or args.require_commercial and not result["commercial_candidate"]
            or args.studio_test and result["studio"]!="observed"):
        raise SystemExit(1)
    if args.open and os.name=="nt":
        os.startfile(str(gp.local(tc.ROOT,result["place"])))
