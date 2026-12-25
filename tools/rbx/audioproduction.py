"""Ciclo local de composición, escucha y diagnóstico. Las aprobaciones se hacen por separado."""
import os

from . import (audioplan as ap, audioplayer, audioreview, audiorights, audiostudio, audiotake as at,
               derived15, gameplan as gp, toolchain as tc)


def register(cmds):
    cmd = cmds.add_parser("production", help="Componer, medir, corregir y preparar la sala de escucha local")
    ap.options(cmd)
    at.options(cmd)
    cmd.add_argument("--studio", action="store_true", help="Incluir el mezclador de prueba de Rojo")
    cmd.add_argument("--fresh", action="store_true", help="Repetir análisis y reconstruir derivados")
    listen = cmds.add_parser("listen", help="Construir la sala de escucha de una toma")
    listen.add_argument("id")
    listen.add_argument("--take", default="main")
    for parser in (cmd, listen):
        parser.add_argument("--external", action="store_true", help="Seleccionar los WAV locales al escuchar")


def listen(name, take, external=False, fresh=True):
    root, doc = at.load(name, take)
    marker = derived15.Marker(root, doc, "player", ["player.html"], [external, audioplayer.LIMIT])
    cached = marker.hit(fresh)
    if not cached:
        audioplayer.write(root, doc, external)
        marker.complete()
    return dict(player=(root / "player.html").relative_to(tc.ROOT).as_posix(),
                player_cached=cached, take=take, uploaded=False, approved=False)


def technical(name, take, fresh):
    root, doc = at.load(name, take)
    marker = derived15.Marker(root, doc, "qa", ["qa.json"])
    if marker.hit(fresh):
        result = gp.read(gp.local(root, "qa.json"))
        if (result["passed"] is True and result["take_sha256"] == gp.digest(doc)
                and not result["blockers"] and result["listening"] == result["studio"] == "pending"):
            return result, True
        raise ValueError("El informe técnico no corresponde a la toma.")
    result = audioreview.check(name, take)
    if result["passed"] and result["take_sha256"] == gp.digest(doc):
        marker.complete()
    return result, False


def run(args):
    external = getattr(args, "external", False) or os.getenv("RBX_ACTIVE_PROFILE") == "ultraeco"
    if args.audio_cmd == "listen":
        return listen(args.id, args.take, external)
    design = ap.prepare(args)
    name, take = args.id, args.take
    rendered = at.render(name, take, args.variation, args.score, args.groove, args.variants, args.surface)
    fresh = getattr(args, "fresh", False)
    report, cached = technical(name, take, fresh)
    corrected = False
    if not report["passed"]:
        # Una sola pasada. No altera la toma de entrada ni oculta los errores irrecuperables.
        target = "fix-" + rendered["sha256"][:16]
        repair = audioreview.repair(name, take, target)
        if repair["changed"]:
            take, rendered, corrected = target, repair["result"], True
            report = repair
    root, doc = at.load(name, take)
    if gp.digest(doc) != rendered["sha256"] or report["take_sha256"] != rendered["sha256"]:
        raise ValueError("La toma cambió durante el análisis.")
    response = dict(id=name, take=take, plan=design["path"], technical=report["passed"], qa_cached=cached,
                    passed=report["passed"], corrected=corrected, report=rendered["directory"]+"/qa.json",
                    blockers=report["blockers"], warnings=report["warnings"], render=rendered,
                    agents_sent=False, studio="pending", published=False, commercial="pending",
                    next=f"audio rights {name} --take {take} --init")
    if report["passed"]:
        response.update(listen(name, take, external, fresh))
        if args.studio:
            response["rehearsal"] = audiostudio.build(root, doc, reuse=not fresh)
        if audiorights.path(name, take).is_file():
            response["next"] = f"audio rights {name} --take {take} --before-upload"
    ap.save(root / "production.json", response)
    return response
