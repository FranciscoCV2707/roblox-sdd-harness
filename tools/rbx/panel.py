"""Adaptador local de lectura para el panel Rust. Sin sesiones ni peticiones de IA."""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from . import gameplan, quality, skill_state, team, toolchain as tc


def resources():
    result = dict(cores=os.cpu_count(), free_gib=round(shutil.disk_usage(tc.ROOT).free / 2**30, 1),
                  cpu_pct=None, available_mib=None)
    try:
        if sys.platform.startswith("linux"):
            info = Path("/proc/meminfo").read_text().splitlines()
            result["available_mib"] = next(int(x.split()[1]) // 1024 for x in info if x.startswith("MemAvailable:"))

            def ticks():
                with open("/proc/stat") as stream:
                    counters = list(map(int, stream.readline().split()[1:9]))
                return counters[3] + counters[4], sum(counters)
        elif os.name == "nt":
            lib = ctypes.windll.kernel32
            buf = (ctypes.c_uint64 * 8)()
            buf[0] = ctypes.sizeof(buf)
            if lib.GlobalMemoryStatusEx(ctypes.byref(buf)):
                result["available_mib"] = buf[2] // 2**20

            def ticks():
                a, b, c = (ctypes.c_uint64() for _ in range(3))
                if not lib.GetSystemTimes(ctypes.byref(a), ctypes.byref(b), ctypes.byref(c)):
                    raise OSError
                return a.value, b.value + c.value
        else:
            if hasattr(os, "getloadavg"):
                result["load_1m"] = round(os.getloadavg()[0], 2)
            return result
        idle, total = ticks()
        time.sleep(.12)
        idle2, total2 = ticks()
        if total2 > total:
            result["cpu_pct"] = max(0, min(100, round(100 * (1 - (idle2-idle)/(total2-total)))))
    except (OSError, ValueError, IndexError, StopIteration, AttributeError):
        pass
    return result


def snapshot():
    root = skill_state.directory().parent.parent
    work = root / ".agent-team"
    if work.resolve() != work:
        raise ValueError("Carpeta de equipo enlazada.")
    rows = quality.backlog()
    warnings = []
    agents = []
    for agent in team.AGENTS:
        try:
            data = team.availability(work, agent, int(time.time()))
        except (ValueError, KeyError, TypeError, OSError):
            data = dict(agent=agent, state="unknown", left=None, source="registro inválido")
            warnings.append("Cuota ilegible de " + agent)
        agents.append(data)
    billing = None
    if (work / "usage/rounds.tsv").is_file():
        proc = subprocess.run([sys.executable, "-I", "lib/harness/dashboard.py", "billing"],
                              capture_output=True, cwd=root, timeout=8)
        if proc.returncode:
            warnings.append("Revisar recibos de rondas")
        else:
            totals = json.loads(proc.stdout)
            billing = {k: totals[k] for k in ("confirmed_tokens", "pending", "reserved_tokens", "confirmed")}
    tasks = []
    for row in rows:
        slug = row["name"]
        item = dict(id=row.get("external_id", str(row["id"])), task=slug, state=row["status"], agent="-")
        state = work / "state" / slug
        manual = work / ("manual-" + slug + ".json")
        try:
            if state.exists():
                if state.resolve() != state or state.stat().st_size > 32768:
                    raise ValueError
                kv = dict(line.split("=", 1) for line in state.read_text(encoding="utf-8").splitlines() if "=" in line)
                item["agent"] = kv.get("agent", "-")
                item["state"] = ("atención" if kv.get("attention") else "pausa" if kv.get("stopped")
                                 else "asignada")
            elif manual.exists():
                handoff = team.read(manual)
                item["state"] = handoff["status"]
                item["agent"] = handoff.get("agent", "-")
        except (OSError, TypeError, ValueError, KeyError):
            warnings.append("Estado ilegible de " + slug)
        tasks.append(item)
    for path in sorted((tc.ROOT / ".harness-logs").glob("*.log")):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 32768))
            if any(l.lstrip().lower().startswith((b"error", b"fail", b"not ok", b"traceback"))
                   for l in stream.read().splitlines()):
                warnings.append("Revisar " + path.name)
    return dict(plan=gameplan.dashboard(), resources=resources(), agents=agents, billing=billing, warnings=warnings, tasks=tasks,
                completed=sum(r["status"] == "done" for r in rows), total=len(rows))


def wire(data):
    def line(*args):
        return "\t".join("?" if a is None else "".join(c for c in str(a) if c.isprintable())[:100]
                         for a in args)
    r = data["resources"]
    yield line("load", r["cpu_pct"], r["cores"], r["available_mib"], r["free_gib"],
               data["completed"], data["total"], r.get("load_1m"))
    b = data["billing"]
    if b:
        yield line("tokens", b["confirmed_tokens"], b["reserved_tokens"], b["pending"], b["confirmed"])
    for a in data["agents"]:
        yield line("agent", a["agent"], a["state"], a["left"], a["source"])
    for t in data["tasks"]:
        yield line("task", t["id"], t["task"], t["state"], t["agent"])
    for w in data["warnings"]:
        yield line("warning", w)


def run(args):
    if args.html:
        from . import desk
        desk.export(args.scene)
        return
    if args.scene:
        raise ValueError("--scene requiere panel --html")
    if args.json or args.wire:
        data = snapshot()
        print("\n".join(wire(data)) if args.wire else json.dumps(data, ensure_ascii=False, indent=2))
        return
    rustc = shutil.which("rustc")
    if not rustc:
        raise ValueError("Necesitas rustc para la TUI. La vista panel --json funciona sin Rust.")
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / tc.executable("rbx-panel")
        subprocess.run([rustc, "--edition=2021", "tui/main.rs", "-o", str(binary)], cwd=tc.ROOT,
                       check=True, timeout=90)
        command = [str(binary), sys.executable, str(args.seconds)]
        if args.once or not sys.stdout.isatty():
            command.append("--once")
        subprocess.run(command, cwd=tc.ROOT, check=True)


def commands(sub):
    import argparse
    p = sub.add_parser("panel", help="Seguimiento local de solo lectura")
    p.set_defaults(handler=run)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true")
    group.add_argument("--wire", action="store_true", help=argparse.SUPPRESS)
    group.add_argument("--once", action="store_true")
    group.add_argument("--html", action="store_true", help="Generar el panel local en build/panel.html")
    p.add_argument("--scene", type=Path, help="Carpeta de la escena que se mostrará en el panel HTML")
    p.add_argument("--seconds", type=int, choices=range(2, 61), default=5, metavar="2..60")
