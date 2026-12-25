"""Ciclo local de composición, escucha y diagnóstico. Las aprobaciones se hacen por separado."""
from . import (audioplan as ap, audioplayer, audioreview, audiorights, audiostudio, audiotake as at,
               toolchain as tc)


def register(cmds):
    cmd = cmds.add_parser("production", help="Componer, medir, corregir y preparar la sala de escucha local")
    ap.options(cmd)
    at.options(cmd)
    cmd.add_argument("--studio", action="store_true", help="Incluir el mezclador de prueba de Rojo")
    listen = cmds.add_parser("listen", help="Construir la sala de escucha de una toma")
    listen.add_argument("id")
    listen.add_argument("--take", default="main")


def listen(name, take):
    root, doc = at.load(name, take)
    return dict(player=audioplayer.write(root, doc).relative_to(tc.ROOT).as_posix(),
                take=take, uploaded=False, approved=False)


def run(args):
    if args.audio_cmd == "listen":
        return listen(args.id, args.take)
    design = ap.prepare(args)
    name, take = args.id, args.take
    rendered = at.render(name, take, args.variation, args.score, args.groove, args.variants, args.surface)
    report = audioreview.check(name, take)
    corrected = False
    if not report["passed"]:
        # Una sola pasada. No altera la toma de entrada ni oculta los errores irrecuperables.
        target = "fix-" + rendered["sha256"][:16]
        repair = audioreview.repair(name, take, target)
        if repair["changed"]:
            take, rendered, corrected = target, repair["result"], True
            report = repair
    root, doc = at.load(name, take)
    response = dict(id=name, take=take, plan=design["path"], technical=report["passed"],
                    passed=report["passed"], corrected=corrected, report=rendered["directory"]+"/qa.json",
                    blockers=report["blockers"], warnings=report["warnings"], render=rendered,
                    agents_sent=False, studio="pending", published=False, commercial="pending",
                    next=f"audio rights {name} --take {take} --init")
    if report["passed"]:
        response.update(listen(name, take))
        if args.studio:
            response["rehearsal"] = audiostudio.build(root, doc)
        if audiorights.path(name, take).is_file():
            response["next"] = f"audio rights {name} --take {take} --before-upload"
    ap.save(root / "production.json", response)
    return response
