"""Métricas locales opcionales, sin sondeo ni registro de órdenes o salidas.

En Linux wait4 incluye CPU de descendientes recogidos y el mayor RSS individual.
Windows mide el proceso directo. Evita sumar tiempos de padres e hijos. Los
valores que el sistema no puede proporcionar se registran como null.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time


_NAMES = frozenset({
    "python", "lune", "luau", "luau-analyze", "luau-lsp", "rojo", "blender",
    "stylua", "selene", "wally", "rokit", "lute", "git", "node", "other",
})


def _tool(args):
    # Nunca registrar una ruta, interpretar una orden ni consumir un iterador.
    raw = args[0] if isinstance(args, (list, tuple)) and args else args
    if not isinstance(raw, (str, bytes, os.PathLike)):
        return "other"
    name = os.fsdecode(raw).replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe")
    if re.fullmatch(r"py(?:thon)?(?:\d+(?:\.\d+)?t?)?", name):
        return "python"
    return name if name in _NAMES else "other"


class _Process(subprocess.Popen):
    cpu = peak = None

    def _try_wait(self, wait_flags):
        # CPython mantiene el bloqueo de waitpid. Se recoge solo este PID para
        # que las pruebas concurrentes no se atribuyan el consumo de otras.
        if not sys.platform.startswith("linux") or not hasattr(os, "wait4"):
            return super()._try_wait(wait_flags)
        try:
            pid, status, usage = os.wait4(self.pid, wait_flags)
        except OSError:
            return super()._try_wait(wait_flags)
        if pid:
            self.cpu = usage.ru_utime + usage.ru_stime
            self.peak = usage.ru_maxrss / 1024
        return pid, status


def _windows(handle, kernel=None):
    import ctypes as ct

    class Counters(ct.Structure):
        _fields_ = [
            ("cb", ct.c_uint32), ("PageFaultCount", ct.c_uint32),
            ("PeakWorkingSetSize", ct.c_size_t), ("remaining", ct.c_size_t * 7),
        ]

    if kernel is None:
        kernel = ct.WinDLL("kernel32", use_last_error=True)
    times = kernel.GetProcessTimes
    times.argtypes = [ct.c_void_p] + [ct.POINTER(ct.c_uint64)] * 4
    times.restype = ct.c_int
    values = [ct.c_uint64() for _ in range(4)]
    cpu = peak = None
    if times(handle, *(ct.byref(value) for value in values)):
        cpu = (values[2].value + values[3].value) / 10_000_000
    memory = kernel.K32GetProcessMemoryInfo
    memory.argtypes = [ct.c_void_p, ct.POINTER(Counters), ct.c_uint32]
    memory.restype = ct.c_int
    counters = Counters(cb=ct.sizeof(Counters))
    if memory(handle, ct.byref(counters), counters.cb) and counters.PeakWorkingSetSize:
        peak = counters.PeakWorkingSetSize / 1048576
    return cpu, peak


def _windows_append(fd, line):
    # El O_APPEND del CRT puede separar la búsqueda del final y la escritura.
    # En un descriptor síncrono WriteFile admite EOF en ambos offsets.
    import ctypes as ct
    import msvcrt

    class Overlapped(ct.Structure):
        _fields_ = [("internal", ct.c_size_t * 2), ("offset", ct.c_uint32),
                    ("offset_high", ct.c_uint32), ("event", ct.c_void_p)]

    write = ct.WinDLL("kernel32", use_last_error=True).WriteFile
    write.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_uint32, ct.POINTER(ct.c_uint32), ct.POINTER(Overlapped)]
    write.restype = ct.c_int
    end = Overlapped(offset=0xffffffff, offset_high=0xffffffff)
    written = ct.c_uint32()
    if not write(msvcrt.get_osfhandle(fd), line, len(line), ct.byref(written), ct.byref(end)):
        raise ct.WinError(ct.get_last_error())


def _record(filename, args, process, status, elapsed):
    path = Path(filename)
    if path.suffix != ".jsonl" or path.is_symlink() or (path.exists() and not path.is_file()):
        return
    cpu = peak = None
    if process is not None:
        cpu, peak = process.cpu, process.peak
        if sys.platform == "win32":
            try:
                cpu, peak = _windows(int(process._handle))
            except (AttributeError, OSError, ValueError):
                pass
    cores = os.cpu_count() or 1
    sample = dict(tool=_tool(args), pid=getattr(process, "pid", None), parent_pid=os.getpid(),
                  seconds=elapsed, cpu_seconds=cpu, peak_mib=peak, cores=cores,
                  cpu_percent=100 * cpu / elapsed / cores if cpu is not None and elapsed else None,
                  returncode=getattr(process, "returncode", None), status=status)
    line = (json.dumps(sample, separators=(",", ":")) + "\n").encode("ascii")
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    try:
        if sys.platform == "win32":
            _windows_append(fd, line)
        else:
            os.write(fd, line)
    finally:
        os.close(fd)


def run(*args, **kwargs):
    """Equivale a subprocess.run. RBX_MEASURE_FILE elige un registro .jsonl local."""
    dest = os.environ.get("RBX_MEASURE_FILE")
    if not dest:
        return subprocess.run(*args, **kwargs)
    return _measured(dest, *args, **kwargs)


def _measured(dest, *popenargs, input=None, capture_output=False, timeout=None, check=False, **kwargs):
    if input is not None:
        if kwargs.get("stdin") is not None:
            raise ValueError("stdin and input arguments may not both be used.")
        kwargs["stdin"] = subprocess.PIPE
    if capture_output:
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError("stdout and stderr arguments may not be used with capture_output.")
        kwargs["stdout"] = kwargs["stderr"] = subprocess.PIPE
    args = popenargs[0] if popenargs else kwargs.get("args")
    started = time.perf_counter()
    process, status = None, "error"
    try:
        with _Process(*popenargs, **kwargs) as process:
            try:
                out, err = process.communicate(input, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                status = "timeout"
                process.kill()
                if sys.platform == "win32":
                    exc.stdout, exc.stderr = process.communicate()
                else:
                    process.wait()
                raise
            except BaseException:
                process.kill()
                raise
            code = process.returncode
            status = "failed" if code else "ok"
            if check and code:
                raise subprocess.CalledProcessError(code, process.args, output=out, stderr=err)
        return subprocess.CompletedProcess(process.args, code, out, err)
    finally:
        try:
            _record(dest, args, process, status, time.perf_counter() - started)
        except (OSError, TypeError, ValueError):
            pass  # La pérdida del diagnóstico no debe ocultar el resultado.


def _number(value):
    return type(value) in (float, int) and 0 <= value < math.inf


def summary(path):
    """Agrupa llamadas, tiempo de CPU, su porcentaje ponderado por duración y pico de RAM."""
    groups, measured_time = {}, {}
    result = {"calls": 0, "tools": groups}
    try:
        stream = Path(path).open("rb")
    except OSError:
        return result
    with stream:
        for line in stream:
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(row, dict) or not _number(row.get("seconds")):
                continue
            tool = row.get("tool")
            if not isinstance(tool, str) or tool not in _NAMES or row.get("status") not in ("ok", "failed", "timeout", "error"):
                continue
            group = groups.setdefault(tool, dict(calls=0, failures=0, seconds=0, measured=0,
                                                  cpu_seconds=None, cpu_percent=None, peak_mib=None))
            result["calls"] += 1
            group["calls"] += 1
            group["failures"] += row["status"] != "ok"
            elapsed = row["seconds"]
            group["seconds"] += elapsed
            if _number(row.get("peak_mib")):
                group["peak_mib"] = max(group["peak_mib"] or 0, row["peak_mib"])
            if _number(row.get("cpu_seconds")) and _number(row.get("cpu_percent")) and elapsed:
                group["measured"] += 1
                group["cpu_seconds"] = (group["cpu_seconds"] or 0) + row["cpu_seconds"]
                measured_time[tool] = measured_time.get(tool, 0) + elapsed
                group["cpu_percent"] = (group["cpu_percent"] or 0) + elapsed * row["cpu_percent"]
    for tool, duration in measured_time.items():
        groups[tool]["cpu_percent"] /= duration
    return result
