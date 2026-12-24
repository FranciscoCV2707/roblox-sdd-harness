"""Cola local duradera. La selección no abre un cliente ni concede autorizaciones."""
from contextlib import contextmanager
import json
import os
from pathlib import PurePosixPath
import secrets
import time

from . import diagnostics, gameplan as gp, preflight, quality, skill_cli, team, toolchain as tc


def folder():
    return gp.local(tc.ROOT, ".agent-team/native")


@contextmanager
def exclusive(filename="worker.lock"):
    """El SO libera el bloqueo si el coordinador termina abruptamente."""
    folder().mkdir(parents=True, exist_ok=True)
    with gp.local(folder(), filename).open("a+b") as lock:
        if not lock.tell():
            lock.write(b"1")
            lock.flush()
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("Otro coordinador nativo ya tiene la cola.") from exc
        yield


def conflicts(a, b):
    return any(x == y or x in y.parents or y in x.parents
               for x in map(PurePosixPath, (s.casefold() for s in a))
               for y in map(PurePosixPath, (s.casefold() for s in b)))


def record_path(row):
    return gp.local(folder(), row["name"] + ".json")


def load(row):
    path = record_path(row)
    if not path.exists():
        return dict(status="new", used=0, failures=[], attempts=0)
    data = gp.read(path)
    if data.get("status") not in ("running", "paused", "accepted", "studio", "retry"):
        raise ValueError("Estado inválido. Revisa la reserva de " + row["name"])
    return data


def save(row, record):
    tc.write(record_path(row), gp.encode(record).encode())


def start(row, agent, revision, budget):
    previous = load(row)
    if previous["status"] not in ("new", "retry"):
        raise ValueError("Existe una ronda anterior. Revisa queue show.")
    if previous["used"] >= budget or previous["used"] < 0:
        raise ValueError("Presupuesto agotado para " + row["name"])
    if previous.get("agent", agent) != agent and previous.get("scope") == team.binding(row):
        raise ValueError("Mantén al escritor original para conservar la independencia del revisor.")
    record = dict(previous, status="running", ticket=secrets.token_hex(12), revision=revision,
                  agent=agent, scope=team.binding(row), at=int(time.time()), budget=budget,
                  attempts=previous["attempts"] + 1, phase="preparing", note="")
    save(row, record)
    return record


def pause(row, record, note):
    marker = tc.sha(note.encode())
    repeated = marker in record["failures"]
    record.update(status="paused", note=note[:450], repeated=repeated,
                  failures=[*record["failures"], marker][-8:])
    save(row, record)
    return repeated


def recover(row, ticket):
    data = load(row)
    if data["status"] not in ("running", "paused", "studio", "accepted") or data.get("ticket") != ticket:
        raise ValueError("Reserva ausente o identificador incorrecto.")
    if data["status"] in ("accepted", "studio") and data["scope"] == team.binding(row):
        raise ValueError("Esta revisión ya se integró. No repitas la implementación.")
    merged = False
    if data.get("phase") == "merging":
        head = team.version()
        if not head or head not in (data.get("candidate"), data["revision"]):
            raise ValueError("Comprueba la integración en Git antes de reabrir este trabajo.")
        merged = head == data.get("candidate")
    if row["status"] == "done" and not merged:
        raise ValueError("Tarea terminada.")
    gate = gp.local(folder().parent, "task-" + row["name"] + ".lock")
    marker = gp.local(gate, "native-ticket")
    if marker.is_file() and marker.read_text(encoding="utf-8") == ticket:
        marker.unlink()
        gate.rmdir()
    if merged:
        data.update(status="accepted" if row["status"] == "done" else "studio", phase="integrated")
        save(row, data)
        return data
    if data.get("phase") == "sending":
        # No volver a llamar al proveedor sin contabilizar el caso desconocido.
        data["used"] = data["budget"]
    data.update(status="retry", note="Reanudación explícita", ticket=None)
    save(row, data)
    return data


def allocation(rows, state, records, resources, work):
    done = {r["name"] for r in rows if r["status"] == "done"}
    active = [r for r in rows if r["status"] == "in_progress" or records[r["name"]]["status"] == "running"]
    waiting, ready = [], []
    for row in sorted(rows, key=lambda r: (r.get("priority", "P1"), r["id"])):
        name, paths = row["name"], row.get("files_affected", [])
        rec = records[name]
        if row["status"] == "done":
            continue
        issues = []
        if not (state.get("applied") and state.get("approved") and not state.get("gaps")):
            issues.append("plan pendiente")
        if row["status"] != "spec_ready":
            issues.append("requiere spec_ready")
        if rec["status"] not in ("new", "retry"):
            issues.append("reserva " + rec["status"])
        if any((work / key).exists() for key in ("manual-"+name+".json", "state/"+name, "launch-"+name)):
            issues.append("ocupada en otro coordinador")
        if set(row.get("depends_on", ())) - done:
            issues.append("dependencias")
        if not paths or any(conflicts(paths, r["files_affected"]) for r in active if r != row):
            issues.append("sin alcance o con conflicto de archivos")
        if not issues:
            try:
                quality.validate_approval(gp.local(tc.ROOT, "specs/" + name + "/requirements.md"))
            except (ValueError, OSError):
                issues.append("aprobación de especificación")
        if issues:
            waiting.append({"task": name, "reasons": issues})
        else:
            ready.append(name)
    blockers = []
    if any(r["status"] == "running" for r in records.values()):
        blockers.append("Ronda interrumpida o activa. Comprueba el proceso antes de recuperar.")
    if resources["free_disk_mib"] < 2304 or (resources["free_ram_mib"] is not None
                                              and resources["free_ram_mib"] < 2048):
        blockers.append("Reserva insuficiente de RAM o disco.")
    return dict(ready=ready, blocked=waiting, blockers=blockers, resources=resources, parallel=1,
                next=ready[0] if ready and not blockers else None)


def snapshot():
    rows = quality.backlog()
    records = {r["name"]: load(r) for r in rows}
    plan = gp.dashboard()
    report = allocation(rows, plan, records, diagnostics.resources(), folder().parent)
    report["plan"] = {k: plan.get(k) for k in ("percent", "applied", "approved", "gaps")}
    report["records"] = {k: v for k, v in records.items() if v["status"] != "new"}
    return report


def prepare(row, agent, budget):
    gp.require(tc.ROOT, row)
    report = preflight.inspect(row)
    if not report["ok"]:
        return {"ok": False, "preflight": report}
    packet = skill_cli.brief(row["name"], agent, role="implement", offline=True, budget=budget)
    return {"ok": True, "preflight": report, "brief": packet}


def run(args):
    if args.action == "show":
        result = snapshot()
    elif args.action == "recover":
        with exclusive():
            result = recover(skill_cli.task(args.id), args.ticket)
    else:
        data = snapshot()
        if not data["next"]:
            raise ValueError("Sin tareas disponibles. Revisa queue show.")
        result = prepare(skill_cli.task(data["next"]), args.agent, args.budget)
    print(gp.encode(result), end="")
    if not result.get("ok", True):
        raise SystemExit(1)


def commands(sub):
    entry = sub.add_parser("queue", help="Inspeccionar, preparar o recuperar la cola nativa")
    actions = entry.add_subparsers(dest="action", required=True)
    entry.set_defaults(handler=run)
    actions.add_parser("show")
    ready = actions.add_parser("prepare")
    ready.add_argument("--agent", choices=team.AGENTS, default="codex")
    ready.add_argument("--budget", type=int, default=800)
    reset = actions.add_parser("recover", help="Solo tras confirmar que el cliente anterior se detuvo")
    reset.add_argument("id")
    reset.add_argument("--ticket", required=True)
