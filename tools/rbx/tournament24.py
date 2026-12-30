"""Torneo de 3 a 6 variantes. El estado persistente no concede autorización para enviar encargos."""
import argparse
import os
import re
import secrets
import sys
import tempfile
import time
from pathlib import Path

from . import (authors23, evaluation25, fusion16, gameplan as gp, govern15, intake24, intent15, jobqueue, local24,
               native_client, perf14, policy25, privacy19, relay25, scope27, studio24, summary24, synthesis24, toolchain as tc, variants16 as v)


MODES = ("autonomous", "diversity")
PHASES = ("planned", "waiting", "building", "built", "merging", "done")
STATUS = ("pending", "sending", "waiting", "ready", "local")
AUTHORS = (*authors23.AUTHORS, "local")
ALL_AUTHORS = (*AUTHORS, "antigravity")
OPTIONAL = ("Parte opcional de la entrega. Describe tus decisiones con la carpeta SDD24Behavior "
            "en ReplicatedStorage y un StringValue por campo. Para mapa elige compact o spacious, "
            "para mecanicas streak, rescue, relay, pulse, rhythm o reserve, "
            "para interfaz contrast, compact o touch. Usa solo valores que reflejen tu propuesta.\n")


def home(key):
    return gp.local(tc.ROOT, ".agent-team/tournaments/" + v.home(key).name)


def save(folder, state):
    raw = gp.encode(dict(state, seal=gp.digest(state))).encode()
    v.require(len(raw) <= 262144, "Estado demasiado grande.")
    tc.write(gp.local(folder, "state.json"), raw)


def load(folder):
    plan = v.read_json(gp.local(folder, "state.json"), 262144)
    seal = plan.pop("seal", None)
    jobs = plan.get("jobs", {})
    v.require(seal == gp.digest(plan) and plan["schema"] == 1 and plan["id"] == folder.name
              and plan["phase"] in PHASES and plan["mode"] in MODES and type(plan["private"]) is bool
              and 3 <= len(jobs) <= 6 and tuple(jobs) == v.ALL_SLOTS[:len(jobs)]
              and all(j["author"] in ALL_AUTHORS and j["status"] in STATUS
                      and re.fullmatch("[0-9a-f]{32}", j["request"]) for j in jobs.values())
              and len({j["request"] for j in jobs.values()}) == len(jobs), "Registro de torneo alterado.")
    return plan


def brief(plan, slot):
    v.require(not plan["private"] and plan["common"] and slot in plan["jobs"],
              "Falta un objetivo público autorizado.")
    privacy19.allow(tc.ROOT)
    text = OPTIONAL + authors23._prompt(plan, slot)
    privacy19.check(tc.ROOT, text)
    return text


def _jobs(args, private):
    active, _ = v.active_slots(args)
    diversity = args.mode == "diversity"
    order = authors23.AUTHORS[-len(active):] if diversity else authors23.AUTHORS
    slots = dict(zip(active, order))
    used = set()
    for pair in args.author:
        key, _, val = pair.partition("=")
        v.require(key in slots and val in AUTHORS and key not in used, "Usa --author a=codex una vez por plaza.")
        slots[key] = val
        used.add(key)
    requested = [a for a in slots.values() if a != "local"]
    v.require(len(set(requested)) == len(requested), "Solo se admite un encargo por proveedor y torneo.")
    jobs = {}
    for slot, agent in slots.items():
        job = dict(author=agent, request=secrets.token_hex(16), status="local", sent=False,
                   allowance=args.actions if agent == "ropilot" else 0)
        if private or not args.brief or agent == "local":
            job["reason"] = "confidential" if private else "local_only"
        elif agent in ("codex", "claude") and args.native:
            job["status"] = "pending"
        elif agent in ("opencode", "promptblox", "ropilot", "rebirth") and diversity:
            job["status"] = "waiting"
        else:
            job["reason"] = "assistance_required" if agent not in ("codex", "claude") else "native_off"
        jobs[slot] = job
    return jobs


def create(folder, args):
    v.require(not folder.exists() and not v.home(args.id).exists(),
              "El ID ya existe. Usa tournament resume o un ID nuevo.")
    v.require(0 <= args.actions <= 100000 and len(args.accept) <= 12 and (not args.accept or args.brief),
              "Usa hasta doce criterios con --brief y una cantidad de Actions válida.")
    private = args.private or privacy19.policy(tc.ROOT)[0]
    common = None
    if args.brief and not private:
        common = dict(objective=authors23._line(args.brief, False),
                      criteria=[authors23._line(c, False) for c in args.accept])
    cfg = policy25.options(args)
    jobs = relay25.jobs(args, cfg, private) if cfg else _jobs(args, private)
    plan = dict(schema=1, id=args.id, run_id=secrets.token_hex(16), phase="planned", jobs=jobs,
                mode=args.mode, private=private, common=common, git=args.git, clients=args.clients,
                auto_collect=args.auto_collect, auto_merge=args.auto_merge, auto_fix=args.auto_fix,
                authorized_extra_cents=0)
    if cfg:
        plan["herdr"] = cfg
    if common:
        for slot in jobs:
            brief(plan, slot)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)
        plan["source"] = local24.source(stage, args.design, args.query)
        if cfg:
            relay25.shared(stage, plan)
        # Verificar la receta local antes de emitir o reservar el primer turno.
        design, query = local24.inputs(stage, plan["source"])
        check = plan["readiness"] = local24.readiness(plan["source"], intent15.review(design, query))
        if check["unsupported"] or check["unmapped"]:
            plan["common"] = None
            plan.pop("herdr", None)
            for job in jobs.values():
                job.pop("turn", None)
                job.update(status="local", reason="scope_pending")
            if check["unsupported"]:
                # No persistir un torneo imposible ni ocupar su ID.
                return dict(plan, phase="blocked")
        save(stage, plan)
        stage.rename(folder)
    return plan


def status(plan):
    jobs = plan["jobs"]
    return dict(id=plan["id"], mode=plan["mode"], private=plan["private"], phase=plan["phase"],
                comparison_done=plan["phase"] == "done", readiness=scope27.readiness(plan.get("readiness")),
                count=len(jobs), jobs=jobs, waiting=relay25.waiting(plan),
                orchestrator="herdr" if "herdr" in plan else "local", herdr=plan.get("herdr"),
                review_count=sum(j.get("review", {}).get("phase") == "received" for j in jobs.values()),
                local_count=sum(j["status"] == "local" for j in jobs.values()),
                donor_count=sum(j["status"] == "ready" for j in jobs.values()),
                result=plan.get("result"), authorized_extra_cents=0, published=False, approved=False)


def _advance(folder, plan, phase):
    if plan["phase"] != phase:
        plan["phase"] = phase
        save(folder, plan)


def audit(folder, plan):
    v.require(plan["phase"] == "done", "Falta terminar el torneo.")
    local24.inputs(folder, plan["source"])
    result = plan["result"]
    if "summary" in result:
        v.require(tc.file_sha(gp.local(tc.ROOT, result["summary"])) == result["summary_sha256"],
                  "El resumen del torneo cambió.")
    report = gp.local(folder, "synthesis/" + result["report_sha256"] + ".json")
    v.require(tc.file_sha(report) == result["report_sha256"], "El informe cambió.")
    doc = v.read_json(report)
    if "readiness" in doc:
        v.require(doc["readiness"] == scope27.readiness(plan.get("readiness")),
                  "El estado del diseño no coincide con el informe de síntesis.")
    expected = {s: j["receipt"]["sha256"] for s,j in plan["jobs"].items() if j["status"] == "ready"}
    v.require(expected == {s: row["place_sha256"] for s,row in doc["donors"].items()},
              "Cambió el conjunto de entregas.")
    for slot, digest in expected.items():
        v.content(folder, digest)
        if "review" in doc["donors"][slot]:
            review = synthesis24._contract(folder, slot, digest, "reviews")
            v.require(review == doc["donors"][slot]["review"], "Cambió la revisión cruzada.")
    if "visual" in doc.get("comparison", {}):
        v.require(evaluation25.compare_donors(folder, doc["donors"]) == doc["comparison"]["visual"],
                  "Cambió la evidencia visual.")
    if result.get("studio") == "captured":
        verify_visual(result["visual"])
    with jobqueue.exclusive("variants-" + plan["id"] + ".lock"):
        state = local24.checked(folder, plan)
        verified = fusion16.audit(v.home(plan["id"]), state)
        v.require(verified["place_sha256"] == result["sha256"] == doc["merge"]["sha256"]
                  and result["selection"] == state["slots"]["final"]["selection"] == doc["selection"]
                  and result["bundle_sha256"] == state["slots"]["final"]["bundle_sha256"],
                  "La revisión final ya no coincide con el torneo.")
    return dict(verified, experiment=plan["id"], donor_count=len(expected), published=False,
                comparison_done=True, readiness=scope27.readiness(plan.get("readiness")))


def _finish(folder, plan, merge):
    if plan["phase"] not in ("built", "merging"):
        _advance(folder, plan, "building")
    local24.generate(folder, plan)
    if not (plan["auto_merge"] or merge or plan["phase"] == "merging"):
        _advance(folder, plan, "built")
        return
    _advance(folder, plan, "merging")
    donors = {s:v.file(folder, j["receipt"]["sha256"]) for s,j in plan["jobs"].items() if j["status"] == "ready"}
    result = synthesis24.integrate(folder, plan["id"], donors, auto_fix=plan["auto_fix"])
    v.require(result["audit"]["passed"], "La auditoría encontró una regresión. Revisa variants audit.")
    merged = result["merge"]
    plan["readiness"] = scope27.readiness(result.get("readiness"))
    plan["result"] = {k:merged[k] for k in ("sha256", "export", "archive", "board", "bundle",
                                           "bundle_sha256", "selection")}
    plan["result"].update(report=result["report"], report_sha256=result["report_sha256"],
                          reproducible=result["audit"]["reproducible"], studio="pending",
                          multiplayer=bool(merged.get("multiplayer")), external_material=False)
    plan["result"].update(summary24.write(plan, result))
    _advance(folder, plan, "done")


def verify_visual(info):
    for key in ("report", "sheet"):
        v.require(tc.file_sha(gp.local(tc.ROOT, info[key])) == info[key + "_sha256"],
                  "Cambió la evidencia de Studio.")
    report = v.read_json(gp.local(tc.ROOT, info["report"]), 16 * 1024**2)
    v.require(report["completed"] and report["visual"] == evaluation25.compare_studio(report),
              "Las imágenes de Studio cambiaron.")


def studio_qa(folder, plan):
    from . import visual24
    result = plan["result"]
    if result["studio"] != "pending":
        return
    result["studio"] = "started"
    save(folder, plan)
    try:
        options = argparse.Namespace(slots=None, execute=True, open=True, seconds=4, camera=[30,40,30,0,0,0])
        with jobqueue.exclusive("variants-" + plan["id"] + ".lock"):
            doc = visual24.run(folder, plan, options)
        info = {key: doc[key] for key in ("sheet", "sheet_sha256", "report")}
        info["report_sha256"] = tc.file_sha(gp.local(tc.ROOT, doc["report"]))
        verify_visual(info)
        result.update(studio="captured", visual=info)
    except native_client.ERRORS:
        result["studio"] = "incomplete"
        print("Studio no completó las dos vistas. Revisa las ventanas antes de usar tournament visual.",
              file=sys.stderr)
    save(folder, plan)


def step(folder, args, initial, fallback):
    action = args.action
    fresh = initial and action == "run"
    plan = create(folder, args) if fresh else load(folder)
    if plan["phase"] == "blocked":
        return status(plan)
    if action == "task":
        local24.inputs(folder, plan["source"])
        return intake24.manual(folder, plan, args)
    if action == "audit":
        return audit(folder, plan)
    if plan["phase"] == "done":
        v.require(not (initial and getattr(args, "finish", None)), "El torneo ya terminó.")
        if getattr(args, "studio_qa", False):
            studio_qa(folder, plan)
        return status(plan)
    if initial:
        local24.inputs(folder, plan["source"])
    if initial and getattr(args, "finish", None):
        studio24.save_draft(folder, args.finish, args.studio_id)
    collect = plan["auto_collect"] or getattr(args, "collect", False)
    if "herdr" in plan and plan["phase"] in ("planned", "waiting"):
        relay25.tick(folder, plan, args, fallback=fallback, collect=collect)
    for slot, job in plan["jobs"].items():
        if "turn" in job:
            continue
        if job["status"] == "waiting" and job["author"] in ("ropilot", "rebirth"):
            if not privacy19.policy(tc.ROOT)[0] and not gp.local(folder, f"studio/{slot}.json").exists():
                studio24.prepare(folder, slot)
        if job["status"] in ("pending", "sending"):
            if (fresh and job["status"] == "pending" and args.native and args.included and args.no_overage):
                intake24.send_once(folder, plan, slot)
            else:
                job.update(status="local", reason="never_resend" if not fresh else "unconfirmed_quota")
            save(folder, plan)
    intake24.collect(folder, plan, enabled=collect, fallback=fallback)
    if relay25.waiting(plan):
        _advance(folder, plan, "waiting")
    elif plan["phase"] != "built" or getattr(args, "merge", False):
        with govern15.pool() as owned:
            with perf14.environment({"RBX_POOL_OWNER":str(os.getpid())} if owned else {}):
                _finish(folder, plan, getattr(args, "merge", False))
        if plan["phase"] == "done" and getattr(args, "studio_qa", False):
            studio_qa(folder, plan)
    return status(plan)


def run(args):
    folder = home(args.id)
    if args.action == "status":
        # La sustitución atómica del estado permite consultar también durante la compilación.
        return status(load(folder))
    if args.action == "resume":
        v.require(bool(args.finish) == bool(args.studio_id) == args.execute,
                  "Indica --finish con --studio-id y --execute para confirmar que ya terminó en Studio.")
    wait = getattr(args, "wait", 0)
    if wait is None:
        wait = 86400 if (args.orchestrator == "herdr" and args.auto_collect and relay25.authorized(args)) else 0
    v.require(0 <= wait <= 604800, "Elige una espera de hasta siete días en segundos.")
    deadline = time.monotonic() + wait
    first = True
    pending = None
    interval = 1
    while True:
        remaining = deadline - time.monotonic()
        try:
            with jobqueue.exclusive("tournament-" + args.id + ".lock"):
                result = step(folder, args, first, remaining <= 0 and getattr(args, "fallback", False))
            if not result.get("waiting") or remaining <= 0:
                return result
            if pending != result["waiting"]:
                pending = result["waiting"]
                jobs = ", ".join(s.upper() + " (" + result["jobs"][s]["author"] + ")" for s in pending)
                print(f"Torneo {args.id} · esperando {jobs}. Consulta tournament status {args.id}.",
                      file=sys.stderr, flush=True)
            first = False
        except ValueError as exc:
            if (str(exc) != "Otro coordinador nativo ya tiene la cola." or remaining <= 0
                    or first and args.action != "watch"):
                raise
        time.sleep(max(0, min(interval, deadline - time.monotonic())))
        interval = min(15, 2*interval)


def cli(args):
    print(gp.encode(run(args)), end="")


def register(sub):
    parser = sub.add_parser("tournament", allow_abbrev=False, help="Crear, recoger y fusionar de 3 a 6 versiones")
    actions = parser.add_subparsers(dest="action", required=True)

    def add(action, help_text):
        p = actions.add_parser(action, allow_abbrev=False, help=help_text)
        p.add_argument("id")
        p.set_defaults(handler=cli)
        return p

    p = add("run", "Comenzar un torneo nuevo")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--design")
    source.add_argument("--query")
    p.add_argument("--count", choices=("auto", "3", "4", "5", "6"), default="auto")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--mode", choices=MODES)
    for name in MODES:
        mode.add_argument("--"+name, action="store_const", const=name, dest="mode")
    mode.add_argument("--max-diversity", action="store_const", const="diversity", dest="mode")
    p.set_defaults(mode="autonomous")
    p.add_argument("--author", action="append", default=[], metavar="a=codex")
    p.add_argument("--clients", type=int, choices=range(2, 9))
    p.add_argument("--brief", help="Objetivo público separado del diseño privado")
    p.add_argument("--accept", action="append", default=[])
    p.add_argument("--actions", type=int, default=0)
    for flag in ("native", "included", "no-overage", "private", "git"):
        p.add_argument("--"+flag, action="store_true")
    for flag in ("auto-collect", "auto-merge", "auto-fix"):
        p.add_argument("--"+flag, action=argparse.BooleanOptionalAction, default=True)
    resume = add("resume", "Continuar sin emitir de nuevo solicitudes")
    resume.add_argument("--finish", choices=v.ALL_SLOTS)
    resume.add_argument("--studio-id")
    resume.add_argument("--execute", action="store_true")
    watch = add("watch", "Esperar entregas sin retener los bloqueos del proyecto")
    for cmd in (p, resume, watch):
        cmd.add_argument("--studio-qa", action="store_true",
                         help="Al terminar, abrir copias locales e iniciar Play en escritorio y teléfono simulado")
        cmd.add_argument("--no-extra-cost", action="store_true", default=True, help="Siempre activo")
        cmd.add_argument("--fallback", action="store_true", help="Completar en local al agotar la espera")
        if cmd is watch:
            cmd.add_argument("--seconds", type=int, dest="wait", default=3600)
        else:
            cmd.add_argument("--wait", type=int, default=None if cmd is p else 0, metavar="SEGUNDOS")
        if cmd is not p:
            cmd.add_argument("--collect", action="store_true")
            cmd.add_argument("--merge", action="store_true")
    relay25.register(p, resume, watch)
    task = add("task", "Reservar una consigna manual para Rebirth")
    task.add_argument("slot", choices=v.ALL_SLOTS)
    for flag in ("included", "no-overage", "execute"):
        task.add_argument("--"+flag, action="store_true")
    add("status", "Mostrar estado sin revelar el diseño")
    add("audit", "Comprobar la entrega y sus fuentes")
    from . import doctor25, visual24
    doctor25.register(actions)
    visual24.register(actions)
