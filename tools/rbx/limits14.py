"""Presupuesto del CLI y sus hijos futuros. Aplicar una vez, antes de crear hilos.

No buscar procesos por nombre ni modificar sesiones abiertas de Studio. El Job
de Windows dura hasta que salgan sus procesos. En Linux la afinidad heredada
restringe las CPU disponibles, sin garantizar un porcentaje de tiempo de CPU.
"""
import ctypes
import os
from pathlib import Path
import sys


class _CpuRate(ctypes.Structure):
    # JOBOBJECT_CPU_RATE_CONTROL_INFORMATION (dos DWORD, también en Win64).
    _fields_ = [("ControlFlags", ctypes.c_uint32), ("CpuRate", ctypes.c_uint32)]


def _windows(report, eco):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle, dword, boolean = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int32

    def bind(name, result, *args):
        func = getattr(kernel, name)
        func.restype, func.argtypes = result, args
        return func

    def check(result, name):
        if not result:
            raise OSError(f"{name} (Win32 {ctypes.get_last_error()})")
        return result

    process = bind("GetCurrentProcess", handle)()
    create = bind("CreateJobObjectW", handle, handle, ctypes.c_wchar_p)
    configure = bind("SetInformationJobObject", boolean, handle, dword, handle, dword)
    assign = bind("AssignProcessToJobObject", boolean, handle, handle)
    close = bind("CloseHandle", boolean, handle)
    warnings = report["warnings"]
    try:
        job = check(create(None, None), "CreateJobObjectW")
        try:
            # JobObjectCpuRateControlInformation = 15, ENABLE | HARD_CAP.
            rate = _CpuRate(0x01 | 0x04, report["target_percent"] * 100)
            check(configure(job, 15, ctypes.byref(rate), ctypes.sizeof(rate)), "SetInformationJobObject")
            check(assign(job, process), "AssignProcessToJobObject")
            report.update(applied=True, hard_cap=True)
        finally:
            # Sin KILL_ON_JOB_CLOSE, el job persiste mientras tenga procesos.
            if not close(job):
                warnings.append(f"CloseHandle (Win32 {ctypes.get_last_error()})")
    except OSError as exc:
        warnings.append(f"No se pudo limitar la CPU del Job de Windows: {exc}")
    if eco:
        idle, below_normal = 0x40, 0x4000
        current = check(bind("GetPriorityClass", dword, handle)(process), "GetPriorityClass")
        if current not in (idle, below_normal):
            lower = bind("SetPriorityClass", boolean, handle, dword)
            check(lower(process, below_normal), "SetPriorityClass")
        report["priority"] = "idle" if current == idle else "below_normal"


def _quota(root=Path("/sys/fs/cgroup"), membership=Path("/proc/self/cgroup")):
    """Cuota en núcleos, tomando el mínimo de los grupos visibles y sus padres."""
    groups = [(root, "", True)]
    try:
        for line in membership.read_text().splitlines():
            _, controllers, path = line.split(":", 2)
            if ".." in Path(path).parts:
                continue
            if not controllers:
                groups.append((root, path.lstrip("/"), True))
            elif "cpu" in controllers.split(","):
                for name in ("cpu", "cpu,cpuacct", "cpuacct,cpu"):
                    if (root / name).is_dir():
                        groups.append((root / name, path.lstrip("/"), False))
    except (OSError, ValueError):
        pass

    ceilings = []
    visited = set()
    for mount, path, v2 in groups:
        folder = mount / path
        while folder not in visited:
            visited.add(folder)
            try:
                if v2:
                    quota, period = map(int, (folder / "cpu.max").read_text().split())
                else:
                    quota = int((folder / "cpu.cfs_quota_us").read_text())
                    period = int((folder / "cpu.cfs_period_us").read_text())
                if quota > 0 and period > 0:
                    ceilings.append(quota / period)
            except (OSError, ValueError, OverflowError):
                pass  # Grupo sin cuota, no disponible o «max».
            if folder == mount:
                break
            folder = folder.parent
    return min(ceilings, default=None)


def _linux(report, eco):
    warnings = report["warnings"]
    try:
        allowed = sorted(os.sched_getaffinity(0))
        quota = _quota()
        capacity = min(len(allowed), quota) if quota is not None else len(allowed)
        target = capacity * report["target_percent"] / 100
        count = max(1, int(target))
        report.update(cpus_before=len(allowed), quota_cpus=quota)
        if count < len(allowed):
            selected = set(allowed[:count])
            os.sched_setaffinity(0, selected)
            actual = os.sched_getaffinity(0)
            report.update(applied=bool(actual) and actual <= selected, cpus_after=len(actual))
            if not report["applied"]:
                warnings.append("No se pudo confirmar la afinidad solicitada.")
        else:
            report["cpus_after"] = len(allowed)
        if target < 1:
            warnings.append("La afinidad mínima es una CPU. No se garantiza el porcentaje solicitado.")
    except (AttributeError, OSError) as exc:
        warnings.append(f"No se pudo limitar la afinidad de CPU: {exc}")
    if eco:
        # Aumentar nice únicamente. Nunca elevar una prioridad ya reducida.
        current = os.nice(0)
        report["priority"] = f"nice={os.nice(10 - current) if current < 10 else current}"


def apply(percent: int, eco: bool) -> dict:
    """Devuelve un informe JSON. 'applied' solo indica una restricción de CPU confirmada."""
    if type(percent) is not int or not 1 <= percent <= 100 or type(eco) is not bool:
        raise ValueError("El porcentaje debe ser un entero de 1 a 100 y eco un booleano.")
    report = dict(target_percent=percent, applied=False, hard_cap=False,
                  method="none", priority="unchanged", warnings=[])
    try:
        if sys.platform == "win32":
            report["method"] = "windows_job"
            _windows(report, eco)
        elif sys.platform.startswith("linux"):
            report["method"] = "linux_affinity"
            _linux(report, eco)
        else:
            report["warnings"].append("Plataforma sin control local de CPU.")
    except (AttributeError, OSError) as exc:
        report["warnings"].append(f"No se pudo aplicar todo el perfil: {exc}")
    return report
