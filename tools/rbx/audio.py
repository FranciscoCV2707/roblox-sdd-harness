"""Audio local. Sin instalación, envíos, compras ni publicación implícitos."""
import json
import os
from pathlib import Path
import platform
import shutil
import sys

from . import (audioace, audioexternal, audioimport, audioplan, audioproduction, audioreview,
               audiorights, audiostudio, audiotake, audioteam, diagnostics, toolchain as tc)

def doctor():
    tools = {key: bool(shutil.which(key)) for key in (
        "ffmpeg", "ffprobe", "fluidsynth", "herdr", "codex", "claude", "opencode", "acestep-api")}
    optional = {}
    for name in ("music-skill", "sfx-skill", "music-production", "sound-effects"):
        optional[name] = any((Path.home()/folder/"skills"/name/"SKILL.md").is_file()
                             for folder in (".agents", ".claude", ".codex"))
    return dict(platform=tc.host_key(), python=platform.python_version(),
                cpu_threads=os.cpu_count(), free_ram_mib=diagnostics.resources()["free_ram_mib"],
                free_mib=shutil.disk_usage(tc.ROOT).free // 1048576,
                native_ready=sys.version_info >= (3, 10), gpu_required=False,
                optional=tools, local_guides=optional, network=False, installed=False,
                cost_policy="Solo CPU local por defecto. No se contratan servicios ni se descargan modelos.",
                next="Usa Python 3.10 o superior. Las herramientas opcionales se detectan sin ejecutarlas.")


def parser(sub):
    cmd = sub.add_parser("audio", help="Música, efectos y derechos de audio")
    cmds = cmd.add_subparsers(dest="audio_cmd", required=True)
    cmds.add_parser("doctor", help="Verificar entorno local de sonido")
    audioexternal.register(cmds)
    audioplan.options(cmds.add_parser("plan", help="Preparar tempo, estilo, capas y estados de juego"))
    render = cmds.add_parser("render", help="Generar música y MIDI para una toma o variación")
    render.add_argument("id")
    audiotake.options(render)
    audioace.register(cmds)
    audioimport.register(cmds)
    studio = cmds.add_parser("studio", help="Preparar el mezclador de prueba sin IDs ni cargas")
    studio.add_argument("id")
    studio.add_argument("--take", default="main")
    for name, title in (("check", "Medir pistas, uniones y mezcla"), ("repair", "Corregir en una copia y volver a medir")):
        review = cmds.add_parser(name, help=title)
        review.add_argument("id")
        review.add_argument("--take", default="main")
        if name == "repair":
            review.add_argument("--to", required=True)
    audiorights.register(cmds)
    audioproduction.register(cmds)
    audioteam.register(cmds)
    cmd.set_defaults(handler=run)


def run(args):
    if args.audio_cmd == "doctor":
        result = doctor()
    elif args.audio_cmd == "bridge":
        result = audioexternal.run(args)
    elif args.audio_cmd == "plan":
        result = audioplan.prepare(args)
    elif args.audio_cmd == "render":
        result = audiotake.render(args.id, args.take, args.variation, args.score, args.groove, args.variants, args.surface)
    elif args.audio_cmd == "ace":
        result = audioace.run(args)
    elif args.audio_cmd == "import":
        result = audioimport.run(args)
    elif args.audio_cmd == "studio":
        result = audiostudio.build(*audiotake.load(args.id, args.take))
    elif args.audio_cmd == "check":
        result = audioreview.check(args.id, args.take)
    elif args.audio_cmd == "repair":
        result = audioreview.repair(args.id, args.take, args.to)
    elif args.audio_cmd in ("rights", "export"):
        result = audiorights.run(args)
    elif args.audio_cmd in ("production", "listen"):
        result = audioproduction.run(args)
    elif args.audio_cmd == "team":
        result = audioteam.run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("passed") is False:
        raise SystemExit(1)
