"""Audio local. Sin instalación, envíos, compras ni publicación implícitos."""
import json
import os
from pathlib import Path
import platform
import shutil
import sys

from . import audioexternal, toolchain as tc


def doctor():
    tools = {key: bool(shutil.which(key)) for key in (
        "ffmpeg", "ffprobe", "fluidsynth", "herdr", "codex", "claude", "opencode", "acestep-api")}
    optional = {}
    for name in ("music-skill", "sfx-skill"):
        optional[name] = any((Path.home()/folder/"skills"/name/"SKILL.md").is_file()
                             for folder in (".agents", ".claude", ".codex"))
    return dict(platform=tc.host_key(), python=platform.python_version(),
                cpu_threads=os.cpu_count(), free_mib=shutil.disk_usage(tc.ROOT).free // 1048576,
                native_ready=sys.version_info >= (3, 10), gpu_required=False,
                optional=tools, local_guides=optional, network=False, installed=False,
                cost_policy="Solo CPU local por defecto. No se contratan servicios ni se descargan modelos.",
                next="Usa Python 3.10 o superior. Las herramientas opcionales se detectan sin ejecutarlas.")


def parser(sub):
    cmd = sub.add_parser("audio", help="Música, efectos y derechos de audio")
    cmds = cmd.add_subparsers(dest="audio_cmd", required=True)
    cmds.add_parser("doctor", help="Verificar entorno local de sonido")
    audioexternal.register(cmds)
    cmd.set_defaults(handler=run)


def run(args):
    if args.audio_cmd == "doctor":
        result = doctor()
    elif args.audio_cmd == "bridge":
        result = audioexternal.run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
