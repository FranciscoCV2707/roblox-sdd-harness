"""Mediciones por fase y por árbol sin instalar un servicio de monitorización."""
from contextlib import contextmanager
import ctypes as c
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from . import toolchain as tc

U32, U64, SIZE = c.c_uint32, c.c_uint64, c.c_size_t
_PHASES = None


class _Io(c.Structure):
    _fields_ = [(s, U64) for s in ("reads", "writes", "other", "received", "sent", "extra")]


class _Basic(c.Structure):
    _fields_ = [("proc", U64), ("job", U64), ("flags", U32), ("min", SIZE), ("max", SIZE),
                ("active", U32), ("affinity", SIZE), ("priority", U32), ("sched", U32)]


class _Extended(c.Structure):
    _fields_ = [("basic", _Basic), ("io", _Io), ("proc", SIZE), ("job", SIZE),
                ("peak_process", SIZE), ("peak_job", SIZE)]


class _Accounting(c.Structure):
    _fields_ = [("user", U64), ("kernel", U64), ("lastuser", U64), ("lastkernel", U64),
                ("faults", U32), ("total", U32), ("active", U32), ("dead", U32), ("io", _Io)]


def windows(kernel):
    # NULL consulta el Job inmediato del proceso, incluso tras cerrar el handle de creación.
    query = kernel.QueryInformationJobObject
    query.argtypes = [c.c_void_p, c.c_int, c.c_void_p, U32, c.c_void_p]
    query.restype = c.c_int
    rates, limits = _Accounting(), _Extended()
    if not query(None, 8, c.byref(rates), c.sizeof(rates), None):
        return {}
    measured = dict(scope="job", cpu_s=(rates.user + rates.kernel) / 1e7,
                    read_bytes=rates.io.received, write_bytes=rates.io.sent, processes=rates.total)
    if query(None, 9, c.byref(limits), c.sizeof(limits), None):
        measured["peak_commit_mib"] = limits.peak_job / 2**20
    return measured


def counters():
    try:
        if sys.platform == "win32":
            return windows(c.WinDLL("kernel32"))
        if sys.platform.startswith("linux"):
            import resource
            end = resource.getrusage(resource.RUSAGE_CHILDREN)
            fields = dict(row.split(": ") for row in Path("/proc/self/io").read_text().splitlines())
            return dict(scope="process+reaped", cpu_s=time.process_time()+end.ru_utime+end.ru_stime,
                        read_bytes=int(fields["read_bytes"]), write_bytes=int(fields["write_bytes"]),
                        coordinator_peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    except (AttributeError, OSError, KeyError, ValueError):
        pass
    return {}


def delta(start, end):
    if not start or start.get("scope") != end.get("scope"):
        return {}
    data = dict(end)
    for key in ("cpu_s", "read_bytes", "write_bytes"):
        data[key] = max(0, end[key]-start[key])
    return data


def snapshot():
    from . import budget13, diagnostics
    info = diagnostics.resources()
    info["gpu"] = [{k: v for k, v in d.items() if k != "name"} for d in budget13._gpu()]
    return info


@contextmanager
def session(enabled):
    global _PHASES
    if not enabled:
        yield {}
        return
    prev = _PHASES
    _PHASES = []
    try:
        yield dict(phases=_PHASES, initial=counters(), host=snapshot(), version=tc.VERSION)
    finally:
        _PHASES = prev


@contextmanager
def phase(name):
    if _PHASES is None:
        yield
        return
    start, stamp, ok = counters(), time.perf_counter(), False
    try:
        yield
        ok = True
    finally:
        _PHASES.append(dict(stage=name, seconds=time.perf_counter()-stamp, success=ok,
                            counters=delta(start, counters())))


def finish(data):
    return dict(data, counters=delta(data.pop("initial"), counters()))


def remember(report):
    from . import perf14
    # Un anillo de 32 entradas, sin argumentos ni nombres de proyecto.
    # Los relojes de Windows pueden tener varios bits inferiores siempre en cero.
    folder = perf14.local("build/performance/history")
    files = [folder / f"{n:02}.json" for n in range(32)]
    slot = next((p for p in files if not p.exists()), None)
    if slot is None:
        slot = min(files, key=lambda p: p.stat().st_mtime_ns)
    perf14.save(perf14.local("build/performance/history/"+slot.name), report)


def history():
    from . import perf14
    rows = []
    for index in range(32):
        path = perf14.local(f"build/performance/history/{index:02}.json")
        if path.is_file():
            data = json.loads(path.read_bytes())
            rows.append({k:data.get(k) for k in ("at_ns","version","command","profile","success","seconds","counters")})
    return sorted(rows, key=lambda x:x["at_ns"], reverse=True)


def benchmark(args):
    """Aislar compilación nueva y repetida del juego, sin cargar datos de sesiones reales."""
    from . import scaffold, release, perf14, jobqueue
    rows = []
    with jobqueue.exclusive("power-bench.lock"), tempfile.TemporaryDirectory() as tmp:
        folder = scaffold.create(Path(tmp).resolve()/"Juego", "Prueba local")
        release.reuse_tools(folder)
        for mode in ("cold", "warm"):
            cmd = [sys.executable, "-X","utf8","harness.py","--power",args.name or perf14.selected(),
                   "--measure","produce","--design",f"examples/venues/{args.example}.json",
                   "--no-extra-cost","--commercial","--professional"]
            if args.render:
                cmd.append("--render")
            process = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=900)
            if process.returncode:
                raise ValueError(process.stderr.decode("utf8", "replace")[-500:])
            result = json.loads(process.stdout)
            metrics = json.loads((folder/"build/performance/latest.json").read_bytes())
            if (result["cached"] != (mode=="warm") or not result["typechecked"] or not metrics["success"]
                    or result["sales"] or result["published"] or result["balance"]["sessions"] != 1024):
                raise ValueError("El benchmark no reprodujo el escenario solicitado.")
            rows.append(dict(mode=mode,place=result["place_sha256"],metrics=metrics))
        if rows[0]["place"] != rows[1]["place"]:
            raise ValueError("Cambió el lugar al reutilizarlo.")
    report = dict(example=args.example, results=rows, render=args.render)
    perf14.save(perf14.local("build/performance/game.json"), report)
    return report
