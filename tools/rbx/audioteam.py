"""Dos paneles opcionales de Herdr para proponer pruebas a partir de métricas locales."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.rbx import audioteam
    audioteam.worker(sys.argv[1])
    raise SystemExit

from . import audioplan as ap, audioreview, audiotake, autopilot, crew, diagnostics, orchestration15 as orch, perf14
from . import gameplan as gp, jobqueue, metrics, native_client, skill_router, skill_state, toolchain as tc

ROLES = {"codex": ("director", "composer", "arranger", "designer"),
         "claude": ("engineer", "critic", "rights", "developer")}
ORIGINS = {"ai", "ace-step", "synth", "edited", "licensed", "recording"}


def summary(root, doc):
    """Sólo valores conocidos y métricas. Las etiquetas del usuario nunca salen del proyecto."""
    audit = audioreview.audit(root, doc)
    plan = doc["plan"]
    data = {k: plan[k] for k in ("style", "key", "mode", "bpm", "bars")}
    data["capas"] = {
        k: {metric: audit["tracks"][k][metric] for metric in
            ("seconds", "peak_dbfs", "rms_dbfs", "seam_jump", "silent", "clipped_samples")}
        for k in ap.STEMS if k in audit["tracks"]}
    data["efectos"] = dict(Counter(plan["effects"][k] for k in audit["tracks"] if k not in ap.STEMS))
    data["origenes"] = dict(Counter(s["origin"] if s["origin"] in ORIGINS else "otro"
                                     for s in doc["sources"].values()))
    peaks = audit["peak_bounds"]
    data["estados"] = len(peaks)
    data["rango_pico_lineal"] = [min(peaks.values()), max(peaks.values())]
    data["mezclas"] = {k: plan["states"][k] for k in ap.STATES if k in plan["states"]}
    data["bloqueos"] = len(audit["blockers"])
    data["avisos"] = len(audit["warnings"])
    return data


def task(agent, data, budget):
    if agent not in ROLES or type(budget) is not int or not 2000 <= budget <= 16000:
        raise ValueError("Usa Codex y Claude con 2000–16000 tokens por panel.")
    goals = {r: ap.ROLES[r] for r in ROLES[agent]}
    prompt = ("Propón pruebas para audio original de Roblox. Solo tienes mediciones técnicas. "
              "No afirmes haber oído audio ni verificado permisos. No uses herramientas, enlaces, código "
              "o aprobaciones. Devuelve solo un objeto JSON plano con exactamente un campo por rol. "
              "Cada valor será una recomendación concreta en español de 12 a 180 caracteres, "
              "sin comandos ni formato. Usa una métrica si corresponde. Roles y medidas "
              + json.dumps([goals, data], ensure_ascii=False, separators=(",", ":")))
    estimate = skill_router.tokens(prompt)
    if skill_state.SENSITIVE.search(prompt) or estimate + 768 > budget:
        raise ValueError("Encargo demasiado extenso o sensible.")
    return dict(agent=agent, roles=list(goals), prompt=prompt, estimate=estimate)


def unpack(agent, raw):
    if not isinstance(raw, str) or len(raw.encode()) > 4096:
        raise ValueError("Respuesta del panel demasiado larga.")
    try:
        notes = json.loads(raw, object_pairs_hook=metrics.unique)
    except (ValueError, RecursionError):
        raise ValueError("El panel debe devolver un único objeto JSON.") from None
    if not isinstance(notes, dict) or set(notes) != set(ROLES[agent]):
        raise ValueError("Se requiere exactamente una recomendación por rol.")
    for note in notes.values():
        if (not skill_state.valid(note) or not 12 <= len(note.strip()) <= 180
                or not re.fullmatch(r"[a-zA-ZáéíóúüÁÉÍÓÚÜñÑ0-9 .,%¿?¡!+–-]+", note)
                or re.search(r"(?i)\b(?:aprobad\w*|aprobación|apruebo|approved|autorizad\w*|"
                             r"publica\w*|upload\w*|ejecuta\w*|cmd|powershell|bash|python\w*|"
                             r"script|sudo|curl|wget|git|https?|www)\b", note)):
            raise ValueError("Se admiten únicamente sugerencias breves en texto plano.")
    return notes


def folder(ticket):
    if not re.fullmatch(r"[0-9a-f]{24}", ticket):
        raise ValueError("Identificador de panel inválido.")
    return gp.local(tc.ROOT, "build/audio/team/" + ticket)


def binding(doc):
    path = gp.local(tc.ROOT, gp.PLAN)
    return gp.digest([doc, gp.read(path) if path.exists() else {}])


def worker(ticket):
    base = folder(ticket)
    record = gp.read(gp.local(base, "request.json"))
    if gp.digest(record)[:24] != ticket or not time.time() < record["expires"] <= time.time()+180:
        raise ValueError("Reserva de audio vencida o alterada.")
    gp.local(base, "sent").touch(exist_ok=False)
    status = gp.local(base, "status.json")
    try:
        gp.require(tc.ROOT)
        root, doc = audiotake.load(record["id"], record["take"])
        if record["binding"] != binding(doc):
            raise ValueError("El plan o la toma han cambiado.")
        agent, budget = record["agent"], record["budget"]
        job = task(agent, summary(root, doc), budget)
        if record["prompt_sha256"] != gp.digest(job["prompt"]) or time.time() >= record["expires"]:
            raise ValueError("El encargo ha cambiado o vencido.")
        result = native_client.send(agent, job["prompt"])
        spent = [result["input_tokens"], result["output_tokens"]]
        if not all(type(x) is int and x > 0 for x in spent) or sum(spent) > budget:
            raise ValueError("La sesión excedió el presupuesto.")
        used = sum(spent)
        comments = unpack(agent, result["text"])
        gp.require(tc.ROOT)
        ap.save(status, dict(ticket=ticket, comments=comments, used=used))
    except Exception:
        ap.save(status, dict(ticket=ticket, failed=True))
        raise


def launch(args, ticket, panes, key):
    if key not in panes:
        info = json.loads(crew.herdr(args.session, "workspace", "create", "--cwd", str(tc.ROOT),
                                     "--label", "Audio-" + ticket[:8], "--no-focus"))
        pane = info["result"]["root_pane"]["pane_id"]
        if not isinstance(pane, str) or not pane or pane.startswith("-"):
            raise ValueError("Panel de Herdr no identificado.")
        panes[key] = pane
    python = "python" if os.name == "nt" else "python3"
    crew.herdr(args.session, "pane", "run", panes[key], f"{python} -I -B tools/rbx/audioteam.py {ticket}")


def register(cmds):
    cmd = cmds.add_parser("team", help="Preparar dos paneles de revisión de audio por suscripción")
    cmd.add_argument("id")
    cmd.add_argument("--take", default="main")
    cmd.add_argument("--session", default="roblox")
    cmd.add_argument("--budget", type=int, default=4000, help="Presupuesto de tokens por panel")
    cmd.add_argument("--execute", action="store_true", help="Enviar solo métricas mediante Herdr")


def run(args):
    root, doc = audiotake.load(args.id, args.take)
    data = summary(root, doc)
    jobs = [task(agent, data, args.budget) for agent in ROLES]
    slots = min(crew.limit(diagnostics.resources()), perf14.workers(), len(ROLES))
    if not args.execute:
        return dict(jobs=jobs, slots=slots, budget=args.budget, approved=False, sent=False)
    gp.require(tc.ROOT)
    fingerprint = binding(doc)
    identity = gp.digest([args.id, args.take, fingerprint])
    path = gp.local(tc.ROOT, "build/audio/team/logs/" + identity[:24] + ".json")
    if (autopilot.git(tc.ROOT, "ls-files", "--", ".agent-team", "build/audio")
            or not autopilot.git(tc.ROOT, "check-ignore", "build/audio/team/demo/status.json")
            or not autopilot.git(tc.ROOT, "check-ignore", ".agent-team/native/audio.lock")):
        raise ValueError("Se requieren registros privados fuera de Git.")
    with jobqueue.exclusive("audio.lock"):
        journal = orch.Journal(path, identity, args.budget, folder, len(jobs))
        panes, tickets, comments, costs = {}, [], {}, []

        def start(index):
            job = jobs[index]
            payload = dict(agent=job["agent"], id=args.id, take=args.take, binding=fingerprint,
                           budget=args.budget, prompt_sha256=gp.digest(job["prompt"]))
            key = "serial" if slots == 1 else job["agent"]
            tickets.append(journal.start(index, payload, lambda t: launch(args, t, panes, key)))

        def collect(index):
            row = journal.status(index, timeout=250, limit=8192)
            comments.update(unpack(jobs[index]["agent"], json.dumps(row["comments"], ensure_ascii=False)))
            costs.append(row["used"])

        # Ningún envío nuevo antes de conciliar los anteriores, incluso tras una caída.
        ready = len(journal.records)
        for i in range(ready):
            start(i)
            collect(i)
        if ready < len(jobs):
            orch.capacity(slots)
            for job in jobs[ready:]:
                native_client.check(job["agent"])
            crew.herdr(args.session, "workspace", "list")
            for i in range(ready, len(jobs)):
                start(i)
                if slots == 1:
                    collect(i)
            if slots > 1:
                for i in range(ready, len(jobs)):
                    collect(i)
        gp.require(tc.ROOT)
        if binding(audiotake.load(args.id, args.take)[1]) != fingerprint:
            raise ValueError("El proyecto cambió durante la revisión.")
        return dict(comments=comments, tickets=tickets, used=sum(costs), used_this_run=journal.used_this_run,
                    sent=bool(journal.new), cached=not journal.new, approved=False)
