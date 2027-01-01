"""Límites de una ejecución. Nunca almacenamos autorización para el siguiente inicio."""
from datetime import datetime
import re
import subprocess
import sys
import time

from . import dispatch27, gameplan as gp, observe15, toolchain as tc
from .variants16 import require

GUIDE = """
Organiza tareas independientes por módulo. Declara en depends_on solo prerrequisitos reales
de implementación, no el orden del documento. Define los contratos de datos, eventos y tipos
compartidos antes de los consumidores. Separa servidor, interfaz, arte y pruebas si no escriben
los mismos archivos. Conserva integración y pruebas finales tras sus dependencias necesarias.
"""


def options(p):
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--minutes", type=int, help="Presupuesto de esta ejecución en minutos, de 1 a 1440.")
    mode.add_argument("--continuous", action="store_true", help="Trabajar hasta una pausa, bloqueo o 24 horas.")
    p.add_argument("--window", metavar="HH:MM-HH:MM", help="Horario local permitido. Puede cruzar medianoche.")
    p.add_argument("--idle-minutes", type=int, default=15, help="Pausar la espera sin recibos tras N minutos.")
    p.add_argument("--hibernate", action="store_true",
                   help="Hibernar este equipo al vencer el tiempo, solo en Windows o Linux sin encargos pendientes.")


def seconds_left(window, now):
    match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)", window)
    require(match, "Indica un horario local HH:MM-HH:MM.")
    a, b, c, d = map(int, match.groups())
    start, end = a*3600+b*60, c*3600+d*60
    require(start != end, "El horario debe tener inicio y fin diferentes.")
    current = now.hour*3600 + now.minute*60 + now.second
    return (end-current) % 86400 if (current-start) % 86400 < (end-start) % 86400 else 0


def validate(args):
    if not hasattr(args, "minutes"):
        return
    require(args.minutes is None or 1 <= args.minutes <= 1440, "Usa de 1 a 1440 minutos.")
    require(1 <= args.idle_minutes <= 1440, "Revisa el límite de inactividad.")
    require(not (args.poll and (args.continuous or args.minutes)), "Usa una pasada o una sesión con duración.")
    if args.window:
        seconds_left(args.window, datetime.now())
    if args.hibernate:
        require(sys.platform in ("win32", "linux") and (args.minutes or args.window)
                and not args.studio_qa and not args.poll,
                "Hibernación explícita solo con minutos u horario, sin Studio, en Windows o Linux.")


class Session:
    def __init__(self, args):
        self.start = time.monotonic()
        self.start_wall = time.time()
        self.counters = observe15.counters()
        self.window = getattr(args, "window", None)
        self.limit = (args.minutes or 0)*60 if hasattr(args, "minutes") else 0
        if not self.limit and (getattr(args, "continuous", False) or self.window):
            self.limit = 86400
        self.idle = getattr(args, "idle_minutes", 15)*60
        self.expired = False
        self.phases = {}

    def remaining(self):
        remaining = self.limit - (time.monotonic() - self.start) if self.limit else 86400
        if self.window:
            remaining = min(seconds_left(self.window, datetime.now()), remaining)
        return max(0, int(remaining))

    def pause(self, state):
        if not self.limit or self.remaining() > 0:
            return False
        self.expired = True
        state.update(status="waiting", waiting={"time": "session_limit"},
                     notices=["Sesión pausada. Usa game resume con el mismo ID en el siguiente horario."])
        return True

    def record(self, state):
        data = state.setdefault("sessions", [])
        data.append(dict(started=self.start_wall, elapsed=round(time.monotonic()-self.start, 3),
                         limit=self.limit, window=self.window, expired=self.expired, status=state["status"],
                         seconds={k: round(v, 3) for k, v in self.phases.items()},
                         resources=observe15.delta(self.counters, observe15.counters())))
        del data[:-32]


def stats(state, rows):
    """Duración observada entre reserva y lectura, incluyendo espera fuera de sesión."""
    agents, spans = {}, []
    for row in rows.values():
        for attempt in row["declined"]:
            user = agents.setdefault(attempt["agent"], dict(ready=0, refused=0, seconds=0, prompt_bytes=0))
            user["refused"] += 1
            user["seconds"] += attempt.get("seconds", 0)
        if row["status"] == "quota":
            continue
        user = agents.setdefault(row["agent"], dict(ready=0, refused=0, seconds=0, prompt_bytes=0))
        user["ready"] += int(row["status"] == "ready")
        user["prompt_bytes"] += row.get("prompt_bytes", 0)
        if "started_at" in row and "finished_at" in row:
            start, end = row["started_at"], row["finished_at"]
            user["seconds"] += max(0, end-start)
            if end > start:
                spans.extend(((start, 1), (end, -1)))
    concurrent = peak = 0
    for _, delta in sorted(spans):
        concurrent += delta
        peak = max(peak, concurrent)
    for usage in agents.values():
        usage["seconds"] = round(usage["seconds"], 3)
    return dict(agents=agents, peak_observed=peak, last_sessions=state.get("sessions", [])[-5:])


def queue(state):
    plan = state.get("plan") or {}
    done, proposed = set(state["accepted"]), set(state["candidates"])
    available, blocked = [], []
    for feature in plan.get("features", ()):
        slug = feature["slug"]
        if slug not in done | proposed:
            open_job = (slug not in state["paused"] and state["attempts"].get(slug, 0) <= state["round_cap"]
                        and set(feature["depends_on"]) <= done)
            (available if open_job else blocked).append(slug)
    sessions = state.get("sessions", [])
    durations = [sum(r["seconds"].get(k, 0) for k in ("herdr", "luau")) for r in sessions]
    # Estimación de programación basada en progreso observado en este proyecto.
    remaining = len(proposed)+len(available)+len(blocked)
    comparable = (2 <= len(done) and 0 < sum(durations) and len(sessions) < 32 and remaining
                  and (available or proposed) and not state["paused"] and state["approval"]
                  and state["status"] not in ("blocked", "turn_limit", "quota_required", "repair_limit"))
    eta = max(1, round(sum(durations)*remaining/len(done))) if comparable else None
    return dict(implementation=available, review=sorted(proposed), blocked=blocked,
                requested_workers=state["cfg"]["workers"], remaining_tasks=remaining,
                estimated_coding_seconds=eta, min_turns_before_receipts=2*(len(available)+len(blocked))+len(proposed))


def monitor(state, folder=None):
    timing = dict(state.get("timing", {}))
    if folder:
        root = gp.local(folder, "dispatch27")
        records = dispatch27._load(root) if root.exists() else {}
        timing = stats(state, records)
        timing["pending"] = {r["id"]: r["agent"] for r in records.values()
                             if r["status"] in ("opening", "pending")}
    timing["last_sessions"] = state.get("sessions", [])[-5:]
    timing.setdefault("peak_observed", 0)
    timing.setdefault("agents", {})
    return dict(timing=timing, queue=queue(state))


def hibernate_if_idle(folder, session):
    """Opt-in por invocación. Ningún proceso de un agente se termina por la fuerza."""
    if not session.expired or time.monotonic()-session.start < 1:
        return "sin vencimiento activo"
    for parent in ("games", "kit-work"):
        root = gp.local(tc.ROOT, ".agent-team/" + parent)
        for path in root.glob("*/dispatch27"):
            rows = dispatch27._load(gp.local(root, path.relative_to(root)))
            if any(r["status"] in ("pending", "opening") or
                   r.get("meta") and not r.get("closed") for r in rows.values()):
                return "quedan paneles de Herdr sin confirmar"
    if sys.platform == "win32":
        import ctypes
        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
        require(0 < length < len(buffer), "Falta la ruta de Windows.")
        command = [buffer.value + "\\shutdown.exe", "/h"]
    elif sys.platform == "linux":
        command = ["/usr/bin/systemctl", "hibernate"]
    else:
        return "plataforma sin hibernación compatible"
    subprocess.run(command, stdin=subprocess.DEVNULL, check=True, timeout=60)
    return "solicitada"
