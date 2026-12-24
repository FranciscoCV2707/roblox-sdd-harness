"""Inventario por perfil. Nunca abre Studio, consulta sesiones ni inicia WSL."""
import ctypes
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile

from . import native_client, toolchain as tc


def resources():
    free = None
    try:
        if os.name == "nt":
            class Memory(ctypes.Structure):
                _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32),
                            ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                            ("rest", ctypes.c_uint64 * 5)]
            info = Memory()
            info.size = ctypes.sizeof(info)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
                free = info.available // 2**20
        elif Path("/proc/meminfo").exists():
            lines = Path("/proc/meminfo").read_text().splitlines()
            free = next(int(line.split()[1]) // 1024 for line in lines if line.startswith("MemAvailable:"))
    except (OSError, StopIteration, ValueError, AttributeError):
        pass
    return dict(free_ram_mib=free, free_disk_mib=shutil.disk_usage(tc.ROOT).free // 2**20,
                cores=os.cpu_count())


def studio_paths():
    paths = [Path(os.environ[k]) / "Roblox" for k in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)")
             if os.environ.get(k)]
    editor = any(any(p.glob("Versions/*/RobloxStudioBeta.exe")) for p in paths)
    bridge = bool(os.environ.get("LOCALAPPDATA") and
                  (Path(os.environ["LOCALAPPDATA"]) / "Roblox/mcp.bat").is_file())
    if sys.platform == "darwin":
        mac = Path("/Applications/RobloxStudio.app")
        editor, bridge = mac.is_dir(), (mac / "Contents/MacOS/StudioMCP").is_file()
    return editor, bridge


def report(profile="base"):
    rows = []
    def add(key, found, tip, groups=("base",)):
        required = "base" in groups or profile in groups or (profile == "all" and bool(groups))
        rows.append(dict(name=key, required=required, ok=bool(found), action="" if found else tip))

    py = "py -3" if os.name == "nt" else "python3"
    install = py + " harness.py setup"
    add("Python 3.10+", sys.version_info >= (3, 10), "Instala Python 3.10 o superior.")
    for name in tc.BINARIES:
        try:
            tc.need(name)
            ok = True
        except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile):
            ok = False
        add(name + " " + tc.LOCK[name]["version"], ok, install)
    add("Tipos de Roblox", tc.types_ready(), install)
    editor, bridge = studio_paths()
    add("Roblox Studio", editor, "Abre Studio en Windows o macOS y comprueba la instalación.", ("studio",))
    add("Studio MCP", bridge, "Activa el servidor local y prueba studio-mcp list.", ("studio",))
    for name in ("git", "bash", "gh", "wsl", "herdr", "codex", "claude", "opencode", "agy", "kilo", "omniroute", "ollama", "blender", "bob", "rustc"):
        if name in ("codex", "claude"):
            try:
                native_client.executable(name)
                add(name, True, "", ("team",))
            except (OSError, ValueError) as exc:
                add(name, False, str(exc), ("team",))
        else:
            add(name, shutil.which(name), "Instala o revisa PATH si lo vas a utilizar.",
                ("team",) if name == "git" else ())
    if profile in ("team", "all"):
        try:
            committed = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=tc.ROOT, timeout=8,
                                       capture_output=True).returncode == 0
        except (OSError, subprocess.SubprocessError):
            committed = False
        add("Git HEAD", committed, "Usa el repositorio del juego con un primer commit.", ("team",))
    res = resources()
    add("Reserva de disco", res["free_disk_mib"] >= 2304, "Libera al menos 2304 MiB para el equipo.", ("team",))
    if res["free_ram_mib"] is not None:
        add("Reserva de RAM", res["free_ram_mib"] >= 2048, "Libera al menos 2 GiB de RAM.", ("team",))
    return dict(version=tc.VERSION, profile=profile, system=tc.host_key(), python=platform.python_version(),
                resources=res, checks=rows, ready=all(c["ok"] or not c["required"] for c in rows),
                manual=["Validar plan y aprobaciones", "Probar Play y MCP en Studio",
                        "Confirmar sesiones, cuotas incluidas y revisión independiente"])


def run(args):
    result = report(args.profile)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["system"], "·", result["profile"], "· Python", result["python"])
        for c in result["checks"]:
            print("OK" if c["ok"] else "FALTA" if c["required"] else "Opcional", c["name"], c["action"])
        print("Recursos", result["resources"])
        print("Pendiente de comprobación manual ·", " · ".join(result["manual"]))
    if not result["ready"]:
        raise SystemExit(1)


def commands(sub):
    p = sub.add_parser("doctor", help="Diagnosticar requisitos y mostrar cómo resolver faltantes")
    p.add_argument("--profile", choices=["base", "studio", "team", "all"], default="base")
    p.add_argument("--json", action="store_true")
    p.set_defaults(handler=run)
