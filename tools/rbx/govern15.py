"""Presupuesto cooperativo por usuario. Nunca interrumpe Studio ni mata procesos."""
from contextlib import contextmanager
import ctypes as c
import os
from pathlib import Path
import sys
import time

RAM = {"ultraeco":1024, "eco":2048, "balanceado":4096, "rendimiento":8192}


def automatic(info=None):
    from . import budget13
    info = info or budget13._resources()
    free, cpu = info["free_ram_mib"], info["cpu_percent"]
    if free is None or free < 3072 or cpu is None or cpu >= 80:
        return "ultraeco"
    if free < 6144 or cpu >= 55 or info["cores"] < 4:
        return "eco"
    if free < 12288 or cpu >= 20 or info["cores"] < 8:
        return "balanceado"
    return "rendimiento"


def qos(kernel=None):
    if kernel is None and sys.platform != "win32":
        return None
    try:
        kernel = kernel or c.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = c.c_void_p
        setinfo = kernel.SetProcessInformation
        setinfo.argtypes = [c.c_void_p, c.c_int, c.c_void_p, c.c_uint32]
        state = (c.c_uint32*3)(1,1,1)
        return bool(setinfo(kernel.GetCurrentProcess(), 4, c.byref(state), c.sizeof(state)))
    except (OSError, AttributeError):
        return False


def commit_free():
    if sys.platform != "win32":
        return None
    class Performance(c.Structure):
        _fields_ = [("size", c.c_uint32), ("total", c.c_size_t), ("limit", c.c_size_t),
                    ("others", c.c_size_t*7), ("page", c.c_size_t), ("counts", c.c_uint32*3)]
    value = Performance()
    value.size = c.sizeof(value)
    try:
        if c.windll.psapi.GetPerformanceInfo(c.byref(value), value.size):
            return (value.limit-value.total)*value.page//2**20
    except (OSError, AttributeError):
        pass
    return None


@contextmanager
def pool(folder=None, timeout=30):
    """Una operación pesada por usuario. Los hijos comparten la reserva del coordinador."""
    if folder is None:
        if sys.platform != "win32" or os.getenv("RBX_POOL_OWNER"):
            yield False
            return
        folder = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "RobloxSDDHarness"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "production.lock"
    if path.is_symlink() or path.resolve().parent != folder.resolve():
        raise ValueError("Ruta de reserva inválida.")
    with path.open("a+b") as handle:
        if not handle.tell():
            handle.write(b"1")
            handle.flush()
        handle.seek(0)
        deadline = time.monotonic()+timeout
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_NB|fcntl.LOCK_EX)
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise ValueError("Hay otra generación activa en este usuario. Repite al finalizar.") from exc
                time.sleep(.25)
        yield True


def ready(stage, *, attempts=3):
    """Umbrales de admisión flexibles. Nunca se usa el pico histórico para matar un proceso."""
    from . import diagnostics, perf14, observe15
    active = os.getenv("RBX_ACTIVE_PROFILE")
    if not active or active not in RAM:
        return
    estimate = {"render":1536,"studio":1536,"audio":256,"compile":384,"package":128}.get(stage,128)
    for retry in range(attempts):
        info = diagnostics.resources()
        free, commit = info["free_ram_mib"], commit_free()
        peak = observe15.counters().get("peak_commit_mib",0)
        if peak > RAM[active] or (free is not None and free < RAM[active]+1024):
            os.environ["RBX_ACTIVE_PROFILE"] = "ultraeco"
            for k in perf14.THREADS:
                os.environ[k] = "1"
        if ((free is None or free >= estimate+512) and (commit is None or commit >= estimate+256)
                and info["free_disk_mib"] >= 256):
            return
        if retry+1 < attempts:
            time.sleep(1 << retry)
    perf14.save(perf14.local("build/performance/paused.json"),
                dict(stage=stage, free_ram_mib=free, commit_free_mib=commit, at_ns=time.time_ns()))
    raise ValueError(f"Recursos insuficientes para {stage}. Cierra tareas pesadas y repite la orden para reanudar.")
