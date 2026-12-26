"""Planificación local y registro de intervenciones. Nunca reenvía una petición incierta."""
import re
import secrets
import time

from . import audioplan as ap, budget13, gameplan as gp, jobqueue, native_client, perf14, privacy19, toolchain as tc

NATIVE = ("codex", "claude")
ROLES = {"codex": "propuesta", "claude": "revisión independiente",
         "opencode": "pruebas auxiliares", "antigravity": "inspección visual",
         "kilo": "correcciones locales", "omniroute": "configuración de rutas"}
FORMAT = 2


def capacity(available):
    """Un panel activo como máximo si el perfil limita el trabajo a una plaza."""
    workers = perf14.workers()
    slots = min(available, workers, len(NATIVE))
    if slots < max(1, min(workers, len(NATIVE))):
        raise ValueError("Faltan plazas libres para el equipo. Revisa los recursos o usa Eco.")
    return slots


def plan(requested="local", *, execute=False, sensitive=False, budget=4000, resources=None):
    """Recomendación sin abrir sesiones. Un plan nunca autoriza un envío."""
    if type(budget) is not int or not 2000 <= budget <= 16000:
        raise ValueError("Se admiten de 2000 a 16000 tokens por intervención.")
    if not isinstance(requested, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", requested):
        raise ValueError("Equipo desconocido.")
    if type(execute) is not bool or type(sensitive) is not bool:
        raise ValueError("Opciones inválidas del equipo.")
    sensitive = sensitive or privacy19.policy(tc.ROOT)[0]
    resources = budget13.plan() if resources is None else resources
    stations = resources["workstations"]
    slots = max(0, min(perf14.workers(), resources["parallelism"], len(NATIVE)))
    candidates = {}
    for name, role in ROLES.items():
        item = stations.get(name, {})
        left = item.get("remaining_percent")
        eligible = (not sensitive and name in NATIVE and item.get("installed") is True
                    and item.get("quota") == "included"
                    and (left is None or type(left) is int and 0 < left <= 100))
        candidates[name] = dict(installed=item.get("installed") is True, role=role,
                                eligible=eligible, proposal_only=name not in NATIVE)
    mode = "local"
    if sensitive:
        reason = "private"
    elif requested == "local":
        reason = "local"
    elif requested not in ("auto", "herdr"):
        reason = "proposal_only"
    elif not execute:
        reason = "preview"
    elif slots < min(perf14.workers(), len(NATIVE)):
        reason = "capacity"
    elif stations.get("herdr", {}).get("installed") is not True:
        reason = "missing_herdr"
    elif not all(candidates[name]["eligible"] for name in NATIVE):
        reason = "subscription_unavailable"
    else:
        # Una lectura observada del saldo no equivale a la declaración local
        # de cuota y política que se vuelve a exigir en cada worker.
        try:
            for agent in NATIVE:
                native_client._admit(agent)
        except native_client.ERRORS:
            reason = "subscription_unconfirmed"
        else:
            mode, reason = "herdr", "check_before_dispatch"
    return dict(mode=mode, requested=requested, reason=reason, slots=slots, sequential=slots == 1,
                candidates=candidates, roles=dict(ROLES), budget=budget, sent=False, billing=False)


def read(path, limit):
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Registro anterior ausente o demasiado grande.")
    row = gp.read(path)
    if not isinstance(row, dict):
        raise ValueError("Formato inválido del registro anterior.")
    return row


class Journal:
    """Bajo la exclusión del flujo. Guarda el ticket antes de lanzar cada worker."""

    def __init__(self, path, identity, budget, folder, maximum):
        self.path, self.folder = path, folder
        self.identity, self.budget, self.maximum = identity, budget, maximum
        self.records = []
        self.used_this_run = 0
        self.new = set()
        # Si el usuario limpia build, la reserva sobrevive y previene un segundo envío.
        self.marker = gp.local(jobqueue.folder(), "orders/" + gp.digest(identity) + ".reserved")
        if self.marker.exists() and not path.exists():
            raise ValueError("Falta el registro anterior de la reserva. Recupera su copia antes de continuar.")
        if path.exists():
            saved = read(path, 8192)
            self.records = saved.get("records")
            if (not isinstance(self.records, list) or not 1 <= len(self.records) <= maximum
                    or saved != self._document()):
                raise ValueError("Revisa el registro anterior, el presupuesto o el diseño.")
            seen = set()
            for entry in self.records:
                if (not isinstance(entry, dict) or set(entry) != {"ticket", "status"}
                        or not isinstance(entry["ticket"], str) or entry["ticket"] in seen):
                    raise ValueError("Registro anterior de paneles inconsistente.")
                folder(entry["ticket"])
                seen.add(entry["ticket"])

    def _document(self):
        data = dict(version=FORMAT, identity=self.identity, budget=self.budget, records=self.records)
        return dict(data, seal=gp.digest(data))

    def start(self, index, payload, launch):
        if not 0 <= index <= len(self.records) or index >= self.maximum:
            raise ValueError("Secuencia de intervenciones inválida.")
        if index < len(self.records):
            ticket = self.records[index]["ticket"]
            previous = read(gp.local(self.folder(ticket), "request.json"), 131072)
            if (gp.digest(previous)[:24] != ticket
                    or {k:v for k,v in previous.items() if k not in ("nonce", "expires")} != payload):
                raise ValueError("El encargo anterior no corresponde a esta ronda.")
            return ticket
        record = dict(payload, expires=int(time.time()) + 180, nonce=secrets.token_hex(12))
        ticket = gp.digest(record)[:24]
        base = self.folder(ticket)
        base.mkdir(parents=True)
        ap.save(base / "request.json", record)
        self.records.append(dict(ticket=ticket, status=None))
        ap.save(self.path, self._document())
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        self.marker.touch(exist_ok=True)
        self.new.add(ticket)
        launch(ticket)
        return ticket

    def status(self, index, timeout, limit):
        entry = self.records[index]
        ticket = entry["ticket"]
        base = self.folder(ticket)
        path = gp.local(base, "status.json")
        if ticket in self.new:
            deadline = time.monotonic() + timeout
            while not path.exists() and time.monotonic() < deadline:
                time.sleep(.5)
        if not path.is_file() or not gp.local(base, "sent").is_file():
            raise ValueError("Envío anterior incierto. Revisa el ticket " + ticket + " antes de continuar.")
        result = read(gp.local(base, "status.json"), limit)
        if (result.get("ticket") != ticket or result.get("failed")
                or type(result.get("used")) is not int or not 0 < result["used"] <= self.budget
                or entry["status"] not in (None, gp.digest(result))):
            raise ValueError("Revisa la respuesta anterior y su cuota. Ticket " + ticket)
        if entry["status"] is None:
            entry["status"] = gp.digest(result)
            ap.save(self.path, self._document())
            if ticket in self.new:
                self.used_this_run += result["used"]
        return result


def audio_review(base, sha256, opts, run):
    """El coordinador de audio concilia sus propios tickets de formato 2."""
    result = gp.local(base, "panels.json")
    job = gp.local(base, "requested.json")
    legacy = dict(audio=sha256, budget=opts.budget)
    plan_file = gp.local(tc.ROOT, gp.PLAN)
    request = dict(legacy, version=FORMAT, plan=gp.digest(gp.read(plan_file) if plan_file.exists() else {}))
    if job.exists():
        recorded = read(job, 8192)
        if result.is_file():
            saved = read(result, 16384)
            if recorded == legacy or recorded == dict(request, receipt=gp.digest(saved)):
                return dict(saved, cached=True, used_this_run=0, sent=False, approved=False)
            # Un corte entre las dos escrituras finales deja la reserva inicial.
            # El diario conserva todos los tickets para reconstruir el resultado.
            if recorded != request:
                raise ValueError("El resultado anterior de audio no corresponde a la reserva.")
        if recorded != request:
            raise ValueError("Revisa el envío anterior. Se evita consumir la cuota dos veces.")
    else:
        if result.exists():
            raise ValueError("Revisa la reserva anterior de audio.")
        ap.save(job, request)
    outcome = dict(mode="herdr", **run(opts))
    ap.save(result, outcome)
    ap.save(job, dict(request, receipt=gp.digest(outcome)))
    return outcome


def preview(args):
    import json
    with perf14.environment({"RBX_ACTIVE_PROFILE":perf14.selected()}):
        data = plan(args.team, execute=args.check_quota, sensitive=args.private, budget=args.budget)
    print(json.dumps(data, indent=2, ensure_ascii=False))


def register(sub):
    parser = sub.add_parser("agent-plan", help="Simular el reparto sin enviar solicitudes")
    parser.add_argument("--team", default="auto", choices=("local","herdr","auto",*ROLES))
    parser.add_argument("--check-quota",action="store_true")
    parser.add_argument("--private",action="store_true")
    parser.add_argument("--budget",type=int,default=4000)
    parser.set_defaults(handler=preview)
