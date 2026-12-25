"""Recomendar carga local sin reservar cuotas, iniciar agentes ni enviar datos."""
import csv
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from . import diagnostics, native_client, team, toolchain as tc


def _linux_times(stat):
    # guest y guest_nice ya están incluidos en user y nice.
    fields = stat.splitlines()[0].split()
    if fields[0] != "cpu":
        raise ValueError("Falta la medida global de CPU.")
    ticks = [int(x) for x in fields[1:9]]
    return sum(ticks), ticks[3] + ticks[4]


def _times():
    if sys.platform == "win32":
        idle, kernel, user = (ctypes.c_uint64() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle),ctypes.byref(kernel),ctypes.byref(user)):
            raise OSError("GetSystemTimes")
        # El tiempo inactivo está incluido en kernel.
        return kernel.value + user.value, idle.value
    return _linux_times(Path("/proc/stat").read_text(encoding="ascii"))


def _cpu():
    try:
        total, idle = _times()
        time.sleep(0.15)
        end, inactive = _times()
        if end > total and 0 <= inactive - idle <= end - total:
            return round(100 * (1 - (inactive-idle)/(end-total)), 1)
    except (OSError, ValueError, IndexError, AttributeError):
        pass
    return None


def _cap(folder, cores, ram):
    # Respeta los límites de cgroup v2 incluso cuando /proc informa toda la máquina.
    try:
        quota, period = (int(x) for x in (folder/"cpu.max").read_text().split())
        if quota > 0 and period > 0:
            cores = min(cores, max(1, quota//period))
    except (OSError, ValueError):
        pass
    try:
        limit = int((folder/"memory.max").read_text())
        used = int((folder/"memory.current").read_text())
        if limit > 0 and used >= 0 and ram is not None:
            ram = min(ram, max(0,limit-used)//2**20)
    except (OSError, ValueError):
        pass
    return cores, ram


def _monitor():
    # Nunca usar un nvidia-smi desde el proyecto ni scripts .cmd/.bat del PATH.
    if sys.platform == "win32":
        candidates = [Path(os.environ[k])/suffix/"nvidia-smi.exe"
                      for k,suffix in (("SystemRoot","System32"),("ProgramFiles","NVIDIA Corporation/NVSMI"))
                      if os.environ.get(k)]
    else:
        candidates = [Path(name) for name in ("/usr/bin/nvidia-smi", "/usr/lib/wsl/lib/nvidia-smi",
                                               "/usr/local/bin/nvidia-smi")]
    for path in candidates:
        if path.is_absolute() and path.is_file() and not path.resolve().is_relative_to(tc.ROOT):
            return path.resolve()
    return None


def _gpu():
    devices = []
    try:
        monitor = _monitor()
        if not monitor:
            return []
        result = subprocess.run([str(monitor), "--query-gpu=index,name,memory.total,memory.free,utilization.gpu",
                                 "--format=csv,noheader,nounits"], cwd=monitor.parent, timeout=3, check=True,
                                stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
        for row in csv.reader(result.stdout.splitlines(), skipinitialspace=True):
            if len(row) != 5 or not row[0].isdigit():
                continue
            index, name = row[:2]
            total, free, load = (int(x) if x.isdigit() else None for x in row[2:])
            if total is None or free is not None and free > total:
                free = None
            devices.append(dict(index=int(index),name=name[:96],total_mib=total,free_mib=free,
                                usage_percent=load if load is not None and load<=100 else None))
    except (OSError, ValueError, csv.Error, subprocess.SubprocessError):
        return []
    return devices


def _resources():
    res = diagnostics.resources()
    cores, ram = res["cores"] or 1, res["free_ram_mib"]
    if sys.platform == "linux":
        try:
            cores = min(cores, max(1,len(os.sched_getaffinity(0))))
        except (AttributeError,OSError):
            pass
        cores, ram = _cap(Path("/sys/fs/cgroup"),cores,ram)
    gpus = _gpu()
    # Cada render debe caber en una sola GPU disponible.
    free = max((g["free_mib"] for g in gpus if g["free_mib"] is not None
                and (g["usage_percent"] or 0)<85), default=None)
    return dict(res, cores=cores,free_ram_mib=ram,cpu_percent=_cpu(),gpus=gpus,free_vram_mib=free)


def _installed(name):
    try:
        if name in ("codex","claude","herdr"):
            return bool(native_client.executable(name))
        program = shutil.which(name)
        return bool(program and Path(program).is_absolute() and not Path(program).resolve().is_relative_to(tc.ROOT))
    except (ValueError, OSError, RuntimeError):
        return False


def _workstations():
    now = int(time.time())
    result = {}
    for name in (*team.AGENTS, "herdr", "omniroute", "kilo", "ollama", "blender"):
        agent = name in team.AGENTS
        quota = dict(state="unknown",left=None)
        if agent:
            try:
                quota = team.availability(tc.ROOT/".agent-team",name,now)
            except native_client.ERRORS:
                pass
        result[name] = dict(installed=_installed("agy" if name=="antigravity" else name),
                            approval_required=name!="blender",quota=quota["state"] if agent else None,
                            remaining_percent=quota["left"],native=name in ("codex","claude"))
    for name, present in zip(("studio","studio_mcp"), diagnostics.studio_paths()):
        result[name] = dict(installed=present,approval_required=True,quota=None,remaining_percent=None,native=False)
    return result


def plan():
    """Valores orientativos de esta máquina. La autorización y la sesión se revisan al ejecutar."""
    res = _resources()
    stations = _workstations()
    warnings = []
    ram,disk,cpu = res["free_ram_mib"],res["free_disk_mib"],res["cpu_percent"]
    for issue, text in ((ram is None or ram<2048,"No se confirmaron 2 GiB de RAM libre."),
                        (disk<2304,"Reserva 2304 MiB libres en disco para el equipo."),
                        (cpu is not None and cpu>=90,"CPU ocupada. Aplaza el trabajo en paralelo.")):
        if issue:
            warnings.append(text)
    slots = 0 if warnings else 1
    if slots and cpu is not None and cpu<65 and ram>=6144 and disk>=4608 and res["cores"]>=4:
        slots = 2
    if cpu is None:
        warnings.append("Sin lectura de CPU. Evita simultanear tareas intensivas.")
    allow = bool(slots and stations["blender"]["installed"] and ram>=4096 and cpu is not None and cpu<75)
    render = "paused"
    if allow:
        render = "gpu" if (res["free_vram_mib"] or 0)>=2048 else "cpu"
        if render=="cpu":
            warnings.append("Sin 2 GiB de VRAM NVIDIA libre comprobada. Renderiza por CPU en serie.")
    if not stations["studio"]["installed"] or not stations["studio_mcp"]["installed"]:
        warnings.append("Falta Studio o su conexión MCP local para observar partidas.")
    for name in ("codex","claude"):
        if stations[name]["installed"] and stations[name]["quota"]!="included":
            warnings.append(f"{name} sin cuota incluida confirmada. Conserva la ejecución local.")
    return dict(resources=res, parallelism=slots, allow_blender=allow, render_mode=render,
                warnings=warnings,workstations=stations,approved_workers=0,billing=False)


def register(sub):
    cmd = sub.add_parser("budget13",help="Consultar los recursos y las cuotas declaradas sin iniciar agentes")
    cmd.set_defaults(handler=lambda _: print(json.dumps(plan(),ensure_ascii=False,indent=2)))
