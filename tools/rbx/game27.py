"""Idea → contrato aprobado → ramas Luau → revisión → pruebas → candidato local."""
import argparse
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import math
import shutil
import subprocess
import time

from . import (catalog29, coverage30, memory30, semantic32, review29, routes, select30, stages29, design27 as design, dispatch27, forge27 as forge, gameplan as gp, interface27,
               inventory32, session33, jobqueue, kit32, knowledge31, learn31, recovery28 as recovery, report27, studio27, toolchain as tc, variants16 as v)

INVALID = (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError)


def home(key):
    v.home(key)
    return gp.local(tc.ROOT, ".agent-team/games/" + key)


def write(folder, name, value):
    tc.write(gp.local(folder, name), gp.encode(value).encode())


def persist(folder, state):
    write(folder, "run.json", {"digest": gp.digest(state), "state": state})


def scope(state):
    names = ("id", "source", "cfg", "assets", "rounds", "plan", "guides", "ui")
    if state["schema"] >= 2:
        names += ("blender",)
    if state["schema"] >= 3:
        names += ("production",)
    if state["schema"] >= 4:
        names += ("matrix", "reuse", "auto_repair")
    if state["schema"] >= 5:
        names += ("knowledge",)
    if state["schema"] >= 6:
        names += ("focus", "art_inventory")
    return gp.digest({k: state[k] for k in names})


def audit_qa(root, info, qa):
    v.require(qa.get("place_sha256") == info["place_sha256"] and qa.get("executed") is True
              and set(qa.get("captures", {})) == {"desktop", "mobile"}, "Evidencia de Studio incompleta.")
    shots = list(qa["captures"].values())
    for views in qa.get("interactions", {}).values():
        v.require(set(views) == {"desktop", "mobile"}, "Falta evidencia de una interacción.")
        shots.extend(views.values())
    for shot in shots:
        path = gp.local(root, shot["image"])
        v.require(path.is_relative_to(root/"studio27") and path.is_file() and tc.file_sha(path) == shot["image_sha256"],
                  "Cambió una captura de Studio.")


def read(folder, *, restoring=False):
    record = gp.read(gp.local(folder, "run.json"))
    state = record["state"]
    v.require(gp.digest(state) == record["digest"] and state["id"] == folder.name, "Estado alterado.")
    raw = gp.local(folder, "original.txt").read_bytes()
    v.require(tc.sha(raw) == state["source"], "Cambió el documento base.")
    if state.get("digest"):
        v.require(scope(state) == state["digest"] and gp.read(gp.local(folder, gp.PLAN)) == state["plan"],
                  "El contrato cambió. Usa game revise antes de aprobar o crea otro ID.")
    if state.get("approval"):
        v.require(state["approval"] == state["digest"], "La aprobación ya no corresponde al plan.")
    if state.get("build") and not restoring:
        root = forge.audit(state["build"])
        if (state["studio"] or {}).get("status") == "passed":
            audit_qa(root, state["build"], state["studio"])
    state.setdefault("legacy", state["schema"] == 1)
    recovery.init(state)
    recovery.sync(folder, state)
    return state, raw


def create(args, folder):
    v.require(not folder.exists(), "ID ocupado. Usa game status o game resume.")
    raw = design.raw_file(args.design) if args.design else (args.query or "").encode()
    sensitive = recovery.private(raw)
    design.inventory(raw)
    matrix = coverage30.prepare(args, raw)
    refs, groups = coverage30.inventory(raw, dict(matrix=matrix))
    reuse = memory30.source(folder, *read(home(args.reuse))) if args.reuse else None
    cfg = dispatch27.config(args.agents, args.session, args.opencode_model, args.workers, agent_turns=args.agent_turns)
    v.require(sum((a != "opencode" or bool(cfg["model"])) and cfg.get("agent_turns", {}).get(a, 1) > 0
                  for a in cfg["agents"]) >= 2, "Elige al menos dos clientes para la revisión cruzada.")
    v.require(1 <= args.max_turns <= recovery.MAX_TURNS, "Elige entre 1 y 10000 encargos.")
    assets = design.assets(args.assets)
    kit = kit32.load(args.kit, assets) if getattr(args, "kit", None) else None
    v.require(not kit or args.workshops != "off", "El kit necesita los talleres. Quita --workshops off.")
    selected = catalog29.freeze(args.guide, args.guide_budget)
    production = dict(mode=args.workshops, selected=stages29.choose(args.workshops, refs, assets),
                      approved=selected, budget=args.guide_budget,
                      model_profile=inventory32.profile(args.model_profile, raw),
                      automatic=coverage30.auto_guides(matrix, args.guide_budget, selected))
    model = routes.pin(args.vision_model, "direct") if args.vision_model else None
    state = dict(id=args.id, schema=7, matrix=matrix, focus=None, art_inventory=None,
                 knowledge=dict(knowledge31.registration(), tasks={}, references={}, local=args.offline_skills)
                 if args.auto_skills else None, reuse=reuse, auto_repair=args.auto_repair,
                 production=production, vision_model=model, legacy=False, blender=args.blender, sensitive=sensitive,
                 max_turns=args.max_turns, source=tc.sha(raw), blocks=len(groups), refs=len(refs), cfg=cfg,
                 rounds=args.rounds, assets=assets, status="planning", phase="plan",
                 autonomous=args.autonomous, attempts={}, accepted={}, repairs={}, candidates={},
                 checks={}, events=[], notices=[], waiting={}, manual={}, studio=None, build=None,
                 plan=None, approval=None, digest=None, planned=0, integrated=None)
    recovery.init(state)
    folder.mkdir(parents=True, mode=0o700)
    tc.write(gp.local(folder, "original.txt"), raw)
    if kit:
        kit32.keep(folder, kit)
    write(folder, "inventory.json", refs)
    persist(folder, state)
    return state, raw


def adopt(folder, state, plan, refs, *, kit=None, prior=None):
    legacy = state["legacy"]
    production = state.get("production", {}) if state["schema"] >= 3 else {}
    if state["schema"] >= 6:
        v.require(isinstance(plan, dict), "Necesitas un contrato JSON.")
        plan = deepcopy(plan)
        plan["model_profile"] = production["model_profile"]
        inventory32.integrate(plan, state["assets"], state.get("art_inventory"))
    design.validate(plan, refs, legacy=legacy, assets=state["assets"], workshops=production.get("mode"))
    coverage30.validate(state.get("matrix"), plan)
    ui = interface27.compose(state["id"], plan, legacy=legacy)
    if state["schema"] >= 6:
        focus = semantic32.validate(refs, plan, state.get("matrix"))
        view = inventory32.inventory(plan, state["assets"], ui["report"] if ui else None)
        v.require(not state["approval"] or gp.digest(plan) != gp.digest(state["plan"])
                  or (prior is not None and prior != state["assets"]),
                  "El contrato no cambió. Usa game repair o game resume para reintentarlo.")
    points = coverage30.context(state.get("matrix"), plan)
    config = state.get("knowledge") if state["schema"] >= 5 else None
    pool = knowledge31.prepare(plan, points, local=config["local"],
                               budget=production.get("budget", 300)) if config else None
    guides = design.guides(plan, legacy=legacy, by_role=state["schema"] >= 3,
                           approved=production.get("approved"), budget=production.get("budget", 300),
                           points=points, automatic=production.get("automatic"), knowledge=pool)
    if config:
        state["knowledge"] = knowledge31.freeze(dict(knowledge31.registration(), local=config["local"]), pool, guides)
    if state["plan"]:
        kept = recovery.retain(state, plan, ui["report"] if ui else None, previous_assets=prior)
        for name in ("reuse_checked", "visual_baseline", "skill_turns"):
            state.pop(name, None)
        state["reused"] = [k for k in state.get("reused", []) if k in kept]
        checks = {cid: ok for item in kept.values() for cid, ok in item["tests"].items()}
        state.update(approval=None, integrated=None, epoch=state["epoch"]+1, accepted=kept, saved={},
                     candidates={}, attempts={}, paused={}, seen={}, repairs={}, checks=checks,
                     build=None, studio=None, manual={}, suggested=[])
    if kit:
        kit32.keep(folder, kit)
    if state["schema"] >= 6:
        state.update(focus=focus, art_inventory=view)
    state.pop("plan_parts", None)
    state.update(plan=plan, guides=guides, ui=ui["report"] if ui else None, waiting={}, notices=[],
                 status="questions" if plan["questions"] else "approval_required", phase="approval")
    state["digest"] = scope(state)
    write(folder, gp.PLAN, plan)
    write(folder, "feature_list.json", gp.rows(plan))
    if ui:
        tc.write(gp.local(folder, "UI.html"), ui["preview"].encode())
    specs(folder, state)
    persist(folder, state)


def specs(folder, state):
    for row, f, _ in design.tasks(state["plan"]):
        for filename, text in gp.spec(row, f).items():
            if state["approval"]:
                text = text.replace("status: draft", "status: approved", 1)
                text = text.replace("- [ ] Aprobado por humano (fecha: ____-__-__)",
                                    "Aprobación del plan completo · " + state["approval"])
            tc.write(gp.local(folder, filename), text.encode())


class Job:
    def __init__(self, args, folder, state, raw):
        self.folder, self.state = folder, state
        self.session = session33.Session(args)
        self.sensitive = recovery.private(raw)
        self.refs, self.groups = coverage30.inventory(raw, state)
        self.deadline = time.monotonic() + args.wait if args.wait else None
        self.authorized = args.included and args.no_overage
        self.studio = args.studio_qa
        self.visual_task = getattr(args, "visual_repair", None)

    @contextmanager
    def timing(self, phase):
        start = time.monotonic()
        try:
            yield
        finally:
            phases = self.session.phases
            phases[phase] = phases.get(phase, 0) + time.monotonic()-start

    def ask(self, phase, requests, *, partial=False):
        s = self.state
        s.update(status="waiting", phase=phase, waiting={})
        persist(self.folder, s)
        if self.session.pause(s):
            return None
        if self.sensitive:
            s.update(status="blocked", waiting={"source": "privacy"},
                     notices=["Revisa enlaces, datos personales y contenido protegido del documento original."])
            return None
        if not self.authorized:
            s["status"] = "quota_required"
            return None
        if any(len(r["prompt"].encode()) > 1024**2 for r in requests.values()):
            s.update(status="blocked", notices=["Un turno supera 1 MiB. Divide el alcance de esa tarea."])
            return None
        wait = max(0, math.ceil(self.deadline-time.monotonic())) if self.deadline else 0
        if self.deadline and not wait:
            s["waiting"] = {"time": "deadline"}
            return None
        rows = recovery.sync(self.folder, s)
        needed = sum(k not in s["receipts"] or rows.get(k, {}).get("status") == "quota" for k in requests)
        if phase in ("implement", "pipeline"):
            # Reservar margen para que cada propuesta pueda tener una revisión independiente.
            needed += sum(k.startswith("impl-") for k in requests)
        if needed and recovery.used(s) + needed > s["max_turns"]:
            s.update(status="turn_limit", waiting={"batch": "turn_limit"},
                     notices=[f"Esta fase necesita {needed} turnos adicionales. Se conserva el estado."])
            return None
        send_by = self.deadline
        if self.session.limit:
            now = time.monotonic()
            left = self.session.remaining()
            if not left:
                self.session.pause(s)
                return None
            wait = min(wait, left)
            send_by = min(send_by, now+left) if send_by else now+left
        with self.timing("herdr"):
            answers = dispatch27.batch(self.folder, s["cfg"], requests, wait=wait, authorized=True,
                                       max_turns=s["max_turns"], first_ready=partial, idle_seconds=self.session.idle, send_by=send_by)
        recovery.sync(self.folder, s)
        for key, reply in answers.items():
            if reply.get("agent") and reply["status"] in ("pending", "ready", "failed"):
                s["receipts"].setdefault(key, 1)
        persist(self.folder, s)
        for key in requests:
            a = answers[key]
            if a["status"] != "ready" or a.get("agent") not in s["cfg"]["agents"]:
                s["waiting"][key] = a.get("reason") or a["status"]
                if a["status"] != "pending":
                    s["status"] = "blocked"
            elif a["agent"] == requests[key].get("exclude"):
                s["waiting"][key] = "same_reviewer"
                s["status"] = "blocked"
        if "turn_limit" in s["waiting"].values():
            s["status"] = "turn_limit"
        if partial:
            # Solo los recibos válidos liberan dependencias. El resto sigue reservado.
            return {k: answers[k] for k in requests if k not in s["waiting"]} or None
        return None if s["waiting"] else answers

    def outline(self, suffix):
        if len(self.groups) == 1:
            return {}
        # Un resumen acotado por bloque coordina nombres. Los autores siguen recibiendo la fuente exacta.
        notes = self.ask("index", {f"index-{i+1}{suffix}": dict(prompt=
            'Diseña sin herramientas. Devuelve {"summary":"objetivos, restricciones y APIs, hasta 600 '
            'caracteres"} para coordinar el bloque ' + str(i+1) + ". Datos del diseño\n" + gp.encode(group))
            for i, group in enumerate(self.groups)})
        if not notes:
            return None
        summaries = [design.parse(r["output"])["summary"] for r in notes.values()]
        v.require(all(isinstance(x, str) and 1 <= len(x) <= 600 for x in summaries), "Resumen fuera de límites.")
        key = "architecture" + suffix
        answer = self.ask("architecture", {key: dict(prompt=
            "Devuelve JSON con arquitectura Roblox, prefijo de archivo y slug por bloque numerado desde 1, "
            "contratos compartidos y grafo de dependencias sin ciclos. Bloque 1 integra cliente y servidor "
            "y diseña la UI. Sin comandos. Datos originales resumidos\n" + gp.encode(summaries))})
        if answer:
            result = design.parse(answer[key]["output"])
            v.require(isinstance(result, dict) and result, "Falta una arquitectura de integración.")
            return result
        return None

    def plan(self):
        s = self.state
        if self.authorized and not self.sensitive and not s["receipts"] and len(self.groups) > 1:
            minimum = 2*len(self.groups)+1
            if minimum > s["max_turns"]:
                s.update(status="turn_limit", notices=[f"El plan por bloques requiere al menos {minimum} turnos."])
                return
        while s["planned"] <= s["round_cap"]:
            suffix = f"-{s['planned']}" if s["planned"] else ""
            try:
                if "blueprint" not in s:
                    blueprint = self.outline(suffix)
                    if blueprint is None:
                        return
                    s["blueprint"] = blueprint
                    persist(self.folder, s)
                blueprint = s["blueprint"]
                requests, positions = {}, {}
                reuse = s.get("auto_repair") and len(self.groups) > 1
                parts = s.get("plan_parts", {}) if reuse else {}
                for i, group in enumerate(self.groups):
                    if str(i) in parts:
                        continue
                    key = ("plan" if not blueprint else f"plan-{i+1}-block") + suffix
                    prompt = design.plan_prompt(s["id"], group, s["assets"], i, blueprint or None, legacy=s["legacy"],
                                                workshops=s.get("production", {}).get("selected", ()),
                                                model_profile=s.get("production", {}).get("model_profile"))
                    prompt = coverage30.instructions(s.get("matrix"), group) + prompt
                    if s["schema"] >= 6:
                        prompt = semantic32.GUIDE + (inventory32.GUIDE if i == 0 else "") + prompt
                        if s["schema"] >= 7:
                            prompt = session33.GUIDE + prompt
                    if s.get("plan_errors"):
                        prompt += "\nCorrige estos problemas del intento anterior\n" + gp.encode(s["plan_errors"])
                    requests[key] = dict(prompt=prompt)
                    positions[key] = str(i)
                answers = self.ask("plan", requests)
                if not answers:
                    return
                if reuse:
                    # Las respuestas válidas no pagan otra vuelta si un bloque se quedó corto.
                    parts = dict(parts)
                    errors = []
                    for key, reply in answers.items():
                        block = positions[key]
                        try:
                            proposal = design.parse(reply["output"])
                            mapped = {ref for f in proposal["features"] for c in f["criteria"] for ref in c["refs"]}
                            missing = self.groups[int(block)].keys() - mapped
                            v.require(not missing, "Faltan criterios para " + ", ".join(sorted(missing)[:20]))
                            parts[block] = proposal
                        except INVALID as exc:
                            errors.append(f"Bloque {int(block)+1} · {str(exc)[:350]}")
                    if errors:
                        previous = s.get("invalid_parts")
                        s.update(plan_parts=parts, invalid_parts=gp.digest([errors, [a["output"] for a in answers.values()]]))
                        if s["invalid_parts"] == previous:
                            s["planned"] = recovery.MAX_ROUNDS + 1
                        raise ValueError(" / ".join(errors)[:1800])
                    proposals = [parts[str(i)] for i in range(len(self.groups))]
                    # Un fallo transversal exige revisar la unión. No reenviar todos los bloques.
                    s.pop("plan_parts", None)
                else:
                    proposals = [design.parse(answers[key]["output"]) for key in requests]
                plan = design.combine(proposals)
                fingerprint = gp.digest(plan)
                if fingerprint == s.get("invalid_plan"):
                    s.update(status="needs_revision", notices=s["notices"]+["La propuesta se repitió. Usa game revise."],
                             planned=recovery.MAX_ROUNDS+1)
                    return
                s["invalid_plan"] = fingerprint
                write(self.folder, "proposal.json", plan)
                adopt(self.folder, s, plan, self.refs)
                return
            except INVALID as exc:
                s.update(status="needs_revision", notices=[str(exc)[:3000]], plan_errors=[str(exc)[:3000]], planned=s["planned"]+1)
                if isinstance(exc, semantic32.Mismatch):
                    s["planned"] = recovery.MAX_ROUNDS + 1
                if s.get("auto_repair") and len(self.groups) > 1 and "plan_parts" not in s:
                    s.update(planned=recovery.MAX_ROUNDS+1,
                             notices=[*s["notices"], "Revisa la unión de bloques antes de reenviar el diseño."])
                persist(self.folder, s)

    def reject(self, slugs, reason):
        s = self.state
        failed = sorted(set(slugs))
        if not failed:
            s.update(status="diagnosis_required", notices=[reason])
            persist(self.folder, s)
            return
        for slug in failed:
            row = s["accepted"].pop(slug, None) or s["candidates"].pop(slug, None)
            previous = row["code"] if row else s["repairs"].get(slug, {}).get("previous", {})
            if previous:
                self.remember(slug, previous)
            s["repairs"][slug] = dict(issue=reason, previous=previous)
            s["attempts"][slug] = s["attempts"].get(slug, 0)+1
            s["saved"].pop(slug, None)
        s["events"].append(dict(phase=s["phase"], affected=failed, reason=reason,
                                build=s.get("build"), studio=s.get("studio")))
        # Las dependencias conservan su contrato y sus fuentes. Toda evidencia del lugar es de una sola versión.
        s.update(build=None, studio=None, manual={}, suggested=[], notices=[reason], phase="repair",
                 checks={k: ok for row in s["accepted"].values() for k, ok in row["tests"].items()})
        persist(self.folder, s)

    def remember(self, slug, code):
        seen = self.state["seen"].setdefault(slug, [])
        fingerprint = recovery.fingerprint(code)
        if fingerprint in seen:
            return False
        seen.append(fingerprint)
        return True

    def wave(self, items, review=None):
        s = self.state
        requests, jobs = {}, {}
        streaming = review is None
        for row, f, cases in items:
            if streaming:
                review = row["name"] in s["candidates"]
            slug = row["name"]
            key = ("review-" if review else "impl-") + row["external_id"] + "-" + str(s["attempts"].get(slug, 0)+1)
            if s["epoch"]:
                key += "-v" + str(s["epoch"])
            prior = s["repairs"].get(slug, {})
            candidate = s["candidates"].get(slug, {})
            code = candidate.get("code", {}) if review else prior.get("previous", {})
            issue = prior.get("issue", "")
            if issue and not review and s.get("auto_repair") and s.get("matrix"):
                # Una sola pista para el fallo concreto, sin reenviar el inventario.
                ids = {i for k, c in cases.items() if k in issue for i in c["refs"]}
                for item in s["matrix"]["entries"].values():
                    if item["ref"] in ids:
                        issue += "\nPrueba sugerida para contrastar con el contrato · " + item["prueba"]
                        break
            prompt = design.work_prompt(s, self.refs, row, f, cases, code, issue, review)
            requests[key] = dict(prompt=prompt, exclude=candidate.get("author"))
            if s["schema"] >= 4:
                specialty = dispatch27.specialty(slug + " " + row["description"], review=review)
                if s["schema"] >= 6:
                    specialty = inventory32.route(slug, row["description"], review, specialty)
                requests[key]["specialty"] = specialty
            jobs[key] = (slug, f, cases)
        phase = "pipeline" if streaming else "review" if review else "implement"
        answers = self.ask(phase, requests, partial=streaming)
        if not answers:
            return False
        for role in (True, False):
            delivered = {k: requests[k] for k in answers if k.startswith("review-") == role}
            if delivered:
                learn31.sent(s, delivered, jobs, review=role)
        # Cada Lune tiene un entorno temporal independiente. Solo el coordinador escribe Git,
        # el estado y los recibos. No volver a probar un candidato ya revisado.
        checked = {}
        def check(key):
            slug, f, cases = jobs[key]
            try:
                code = forge.sources(answers[key]["output"], f)
                if recovery.fingerprint(code) in s["seen"].get(slug, ()):
                    return code, {}
                return code, forge.tests(cases, code)
            except INVALID as exc:
                return exc
        authors = [k for k in answers if k.startswith("impl-")]
        if authors:
            from . import perf14
            slots = min(len(authors), s["cfg"]["workers"], perf14.workers())
            with self.timing("luau"), ThreadPoolExecutor(max_workers=slots) as executor:
                checked = dict(zip(authors, executor.map(check, authors)))
        for key, answer in answers.items():
            slug, f, cases = jobs[key]
            review = key.startswith("review-")
            try:
                if review:
                    verdict = design.parse(answer["output"])
                    ids = {ref for c in cases.values() for ref in c["refs"]}
                    v.require(isinstance(verdict, dict) and isinstance(verdict.get("cases"), dict)
                              and isinstance(verdict.get("coverage"), dict) and verdict["coverage"].keys() == ids
                              and all(x is True for x in verdict["coverage"].values())
                              and verdict["cases"].keys() == cases.keys()
                              and all(x is True for x in verdict["cases"].values()) and verdict.get("issues") == [],
                              "Revisión incompleta o desfavorable · " + gp.encode(verdict)[:1600])
                    candidate = s["candidates"].pop(slug)
                    s["accepted"][slug] = dict(**candidate, reviewer=answer["agent"], verdict=verdict)
                    s["checks"].update(candidate["tests"])
                    s["repairs"].pop(slug, None)
                    recovery.checkpoint(self.folder, s, "review")
                else:
                    if isinstance(checked[key], Exception):
                        raise checked[key]
                    code, checks = checked[key]
                    if not self.remember(slug, code):
                        s["paused"][slug] = "same_code"
                        self.reject([slug], slug + " · La corrección repite código anterior. Se evitó otra revisión.")
                        continue
                    parents = [s["accepted"][d]["commit"] for d in f["depends_on"]]
                    try:
                        commit = forge.branch(self.folder, "tasks/" + key, code, parents)
                    except ValueError as exc:
                        # La respuesta ya está en el transporte. Reusar el turno tras reparar Git local.
                        s["seen"][slug].pop()
                        s.update(status="blocked", notices=[str(exc)])
                        return False
                    candidate = dict(author=answer["agent"], code=code, commit=commit, tests={})
                    s["candidates"][slug] = candidate
                    failed = [k for k, ok in checks.items() if not ok]
                    if failed and s.get("knowledge"):
                        learn31.failure(s, [slug], kind="lune", failed=failed)
                    v.require(not failed, "Lune · fallan " + ", ".join(failed))
                    candidate["tests"] = checks
            except INVALID as exc:
                self.reject([slug], slug + " · " + str(exc)[:2000])
            persist(self.folder, s)
        return True

    def compile(self, ui):
        s = self.state
        s.update(phase="build", notices=[])
        try:
            s["build"] = forge.build(s, ui)
        except forge.WorkshopError as exc:
            s.update(status="workshop_pending", notices=[str(exc)])
            return False
        except forge.ModelError as exc:
            s.update(status="models_pending", notices=[str(exc)])
            return False
        except ValueError as exc:
            reason = str(exc).replace(str(tc.ROOT), ".")
            reason = reason.replace(str(tc.CACHE), ".rbx")
            self.reject(recovery.compile_owners(s, reason), reason)
            return False
        s.setdefault("builds", {})[s["build"]["marker"]] = s["build"]
        recovery.checkpoint(self.folder, s, "build")
        persist(self.folder, s)
        return True

    def verify(self, tasks, ui):
        s = self.state
        info = s["build"]
        root = forge.audit(info)
        probes = {k: c["probe"] for _, _, cases in tasks for k, c in cases.items()
                  if c["mode"] == "studio" and c.get("probe")}
        steps = {k: c["steps"] for _, _, cases in tasks for k, c in cases.items()
                 if c.get("steps") and not s["legacy"]}
        if not s["studio"] or s["studio"]["status"] != "passed":
            if not self.studio and s["status"] == "diagnosis_required":
                return False
            s.update(phase="studio", status="studio_pending")
            if not self.studio:
                return False
            persist(self.folder, s)
            qa = studio27.check(root, root/"Juego.rbxlx", info["marker"], execute=True,
                                probes=probes, expected_sha256=info["place_sha256"],
                                **({"steps": steps} if steps else {}))
            s["suggested"] = []
            s["studio"] = qa
            s["notices"] = qa["diagnostics"]
            if qa["status"] == "failed":
                owners = recovery.studio_owners(s, tasks, qa)
                reason = "Studio · " + " ".join(s["notices"])[:1800]
                if not self.authorized:
                    s.update(status="diagnosis_required", suggested=owners)
                    return False
                if owners and s.get("knowledge"):
                    learn31.failure(s, owners, kind="studio")
                self.reject(owners, reason)
                return bool(owners)
            if qa["status"] != "passed" or qa.get("executed") is not True or (
                    qa.get("place_sha256") != info["place_sha256"]):
                s["studio"]["status"] = "pending"
                return False
        studio = s["studio"]
        v.require(set(steps) == set(studio.get("interactions", {})), "Faltan pruebas de interacción.")
        audit_qa(root, info, studio)
        if (s.get("art_inventory") or {}).get("pending"):
            s.update(status="models_pending", phase="models",
                     notices=["Hay mallas pendientes. Consulta game models y revisa el plan con game revise --kit."])
            return False
        try:
            critique = review29.judge(s, root)
        except (OSError, ValueError) as exc:
            s.update(status="vision_pending", notices=[str(exc)[:450]])
            return False
        if critique and critique["needs_review"] and not critique.get("accepted"):
            if (self.visual_task and self.authorized and not s.get("visual_baseline")
                    and critique["advice"] and s["attempts"].get(self.visual_task, 0) < s["round_cap"]
                    and s["max_turns"] - recovery.used(s) >= 2):
                s["visual_baseline"] = critique
                self.reject([self.visual_task], "Revisión visual · " + " ".join(critique["advice"]))
                return True
            s.update(status="visual_review", notices=["Revisa las capturas y el informe de crítica local."])
            return False
        s["notices"] = []
        for k in probes:
            s["checks"][k] = studio["cases"].get(k) is True
        if not all(s["checks"].get(k) is True or k in s["manual"] for _, _, cases in tasks for k in cases):
            s.update(status="evidence_pending", phase="evidence")
            return False
        if s.get("matrix") and coverage30.report(s)["summary"]["pendientes"]:
            s.update(status="evidence_pending", phase="evidence",
                     notices=["Quedan criterios sin revisión independiente o sin evidencia de la compilación actual."])
            return False
        forge.audit(info)
        try:
            marker, files = forge.package(s, ui)
        except forge.ModelError as exc:
            s.update(status="models_pending", notices=[str(exc)])
            return False
        except forge.WorkshopError as exc:
            s.update(status="workshop_pending", notices=[str(exc)])
            return False
        v.require(marker == info["marker"], "Los generadores cambiaron tras compilar. Revisa el candidato.")
        parents = [entry["commit"] for entry in s["accepted"].values()]
        s["integrated"] = forge.branch(self.folder, "main", files, parents)
        s.update(status="verified", phase="complete", notices=[])
        return False

    def run(self):
        s = self.state
        if not s["plan"]:
            self.plan()
            return
        if not s["approval"] or s["integrated"]:
            return
        tasks = design.tasks(s["plan"])
        ui = interface27.compose(s["id"], s["plan"], legacy=s["legacy"])
        v.require((ui["report"] if ui else None) == s["ui"], "Cambió la UI aprobada. Revisa la versión.")
        for tool in ("rojo", "lune", "luau-lsp"):
            tc.need(tool)
        v.require(tc.types_ready() and shutil.which("git"), "Instala Git y ejecuta setup.")
        while True:
            stopped = {k for k, count in s["attempts"].items() if count > s["round_cap"] and k not in s["accepted"]}
            review = [t for t in tasks if t[0]["name"] in s["candidates"]]
            streaming = s["schema"] >= 7
            if review and not streaming:
                if not self.wave(review, True):
                    return
                continue
            work = [t for t in tasks if t[0]["name"] not in s["accepted"]
                    and t[0]["name"] not in s["candidates"] and t[0]["name"] not in stopped and t[0]["name"] not in s["paused"]
                    and set(t[1]["depends_on"]) <= s["accepted"].keys()]
            if work or review:
                if self.session.pause(s):
                    return
                if memory30.stage(self, work):
                    continue
                if streaming:
                    # Reservar primero entregas en curso y revisiones. Si falta margen
                    # de cuota, terminar esas revisiones antes de iniciar más código.
                    running = []
                    fresh = []
                    for item in work:
                        row = item[0]
                        key = "impl-" + row["external_id"] + "-" + str(s["attempts"].get(row["name"], 0)+1)
                        if s["epoch"]:
                            key += "-v" + str(s["epoch"])
                        (running if key in s["receipts"] else fresh).append(item)
                    pool = [*review, *running]
                    if not pool or recovery.used(s) + len(pool) + 2*len(fresh) <= s["max_turns"]:
                        pool.extend(fresh)
                    if not self.wave(pool):
                        return
                elif not self.wave(work, False):
                    return
                continue
            if stopped or s["paused"]:
                s["status"] = "repair_limit" if stopped else "stalled"
                s["notices"] = [s["repairs"].get(k, {}).get("issue", k + " · Límite alcanzado.") for k in sorted(stopped | s["paused"].keys())]
                return
            v.require(len(s["accepted"]) == len(tasks), "Dependencias pendientes.")
            if self.session.pause(s):
                return
            with self.timing("build"):
                if not s["build"] and not self.compile(ui):
                    if s["status"] in ("diagnosis_required", "models_pending", "workshop_pending"):
                        return
                    continue
            if self.session.pause(s):
                return
            with self.timing("verification"):
                if not self.verify(tasks, ui):
                    return


def execute(args):
    folder = home(args.id)
    action = args.game_action
    session33.validate(args)
    job = None
    if hasattr(args, "wait"):
        v.require(0 <= args.wait <= 86400, "Espera permitida entre 0 y 86400 segundos.")
    if action == "monitor":
        # Lectura del último estado atómico, incluso mientras el coordinador espera a Herdr.
        saved = gp.read(gp.local(folder, "run.json"))
        state = saved["state"]
        v.require(gp.digest(state) == saved["digest"] and state["id"] == args.id, "Estado alterado.")
        return dict(id=args.id, phase=state["phase"], status=state["status"],
                    completed=len(state["accepted"]), **session33.monitor(state, folder))
    with jobqueue.exclusive("game-" + args.id + ".lock"):
        state, raw = create(args, folder) if action == "create" else read(folder, restoring=action == 'restore')
        if getattr(args, "expected_approval", None) is not None:
            v.require(state["approval"] and state["approval"] == args.expected_approval,
                      "Esta reanudación requiere la aprobación original.")
        if action in ("resume", "approve", "attest", "repair") and not state["integrated"]:
            kit32.checked_xml(state)
        if action in ("resume", "repair"):
            recovery.extend(state, args)
        if action == "revise":
            recovery.idle(folder, state)
            v.require(not state["integrated"], "Conserva la entrega verificada y crea otro ID.")
            edited = design.parse(design.raw_file(args.file).decode("utf-8-sig"))
            prior, kit = state["assets"], None
            state.update(schema=max(state["schema"], 3), legacy=False)
            production = state.setdefault("production", dict(mode="auto", selected=[], approved={}, budget=300))
            refs = coverage30.inventory(raw, state)[0]
            if args.kit:
                v.require(production["mode"] != "off", "El kit necesita los talleres.")
                media = {k: x for k, x in prior.items() if x["kind"] != "model"}
                kit = kit32.load(args.kit, media)
                # Una copia perdida se restaura solo si coincide con todo el manifiesto aprobado.
                if prior == media and state["approval"] and edited == state["plan"]:
                    try:
                        kit32.checked_xml(state)
                    except (OSError, ValueError):
                        kit32.keep(folder, kit)
                        kit32.checked_xml(state)
                        return report27.render(folder, state, refs)
                state["assets"] = media
                production["selected"] = stages29.choose(production["mode"], refs, media)
                if state["schema"] == 5:
                    state.update(schema=6, focus=None, art_inventory=None)
                    production.setdefault("model_profile", inventory32.profile("auto", raw))
            if state["schema"] < 6:
                v.require(not state["approval"] or gp.digest(edited) != gp.digest(state["plan"]) or prior != state["assets"],
                          "El contrato no cambió. Usa game repair o game resume para reintentarlo.")
            adopt(folder, state, edited, refs, kit=kit, prior=prior)
        if action == "restore":
            recovery.restore(folder, state, args.checkpoint)
        if action == "repair":
            recovery.idle(folder, state)
            slug = args.task
            v.require(state["approval"] and not state["integrated"] and gp.meaningful(args.note, 12, 1500)
                      and any(f["slug"] == slug for f in state["plan"]["features"]),
                      "Indica una tarea del plan aprobado y un diagnóstico concreto.")
            v.require(not recovery.private(args.note.encode()), "Retira información privada del diagnóstico.")
            if slug in state["accepted"] or slug in state["candidates"]:
                job = Job(args, folder, state, raw)
                job.reject([slug], args.note)
            elif slug not in state["repairs"]:
                state["repairs"][slug] = dict(previous={}, issue=args.note)
            state["repairs"][slug]["issue"] = args.note
            state["paused"].pop(slug, None)
            state.update(epoch=state["epoch"]+1, waiting={}, status="approved", phase="repair",
                         notices=[slug + " · " + args.note])
            if state["attempts"].get(slug, 0) > state["round_cap"]:
                state["status"] = "repair_limit"
        if action in ("approve", "resume"):
            if args.vision_model:
                v.require(not state.get("integrated"), "La entrega ya está verificada.")
                state["vision_model"] = routes.pin(args.vision_model, "direct")
                state["vision_deferred"] = False
            if args.visual_repair:
                v.require(state.get("vision_model") and args.included and args.no_overage
                          and any(f["slug"] == args.visual_repair for f in (state.get("plan") or {}).get("features", [])),
                          "Selecciona una tarea existente, visión local y cuota incluida para corregir.")
        if action == "resume" and args.accept_visual:
            v.require(state["status"] == "visual_review" and state["build"]["place_sha256"] == args.accept_visual
                      and state["studio"]["critique"]["model"] == state.get("vision_model")
                      and not args.visual_repair, "Revisa el informe y usa la huella de la compilación pendiente.")
            state["studio"]["critique"]["accepted"] = True
        if action == "resume" and args.defer_vision:
            v.require(state["status"] == "vision_pending" and not args.visual_repair and not args.vision_model,
                      "Solo puedes aplazar una crítica local no disponible.")
            state.update(vision_model=None, vision_deferred=True)
        if action == "approve":
            v.require(state["status"] == "approval_required" and args.digest == state["digest"]
                      and not state["plan"]["questions"], "Comprueba supuestos, preguntas y huella del plan.")
            state.update(approval=args.digest, status="approved", phase="implement")
            specs(folder, state)
            if state["accepted"]:
                recovery.checkpoint(folder, state, "retained")
            persist(folder, state)
        if action == "attest":
            cases = {k for _, _, group in design.tasks(state["plan"] or {"features": []})
                     for k, c in group.items() if c["mode"] == "studio" and not c.get("probe")}
            v.require(state["status"] == "evidence_pending" and args.case in cases
                      and state["build"]["place_sha256"] == args.sha and gp.meaningful(args.note, 12, 2000),
                      "Se necesita un caso manual abierto, la huella de Juego.rbxlx y una observación concreta.")
            state["manual"][args.case] = dict(place_sha256=args.sha, observation=args.note)
        if action in ("create", "resume", "approve", "attest"):
            if not args.wait and not args.poll:
                if args.minutes or args.continuous or args.window:
                    args.wait = (args.minutes or 1440)*60
                elif state["autonomous"]:
                    args.wait = 3600
            if args.poll:
                args.wait = 0
            job = Job(args, folder, state, raw)
            job.run()
            if job.session.limit and job.session.remaining() == 0 and state["status"] == "waiting":
                job.session.pause(state)
            job.session.record(state)
            if state["status"] == "verified" and state.get("knowledge") and not state.get("learning"):
                state["learning"] = learn31.record(state)
        persist(folder, state)
        report = report27.render(folder, state, coverage30.inventory(raw, state)[0])
        if job and args.hibernate:
            report["hibernation"] = session33.hibernate_if_idle(folder, job.session)
        return report


def cli(args):
    try:
        print(gp.encode(execute(args)), end="")
    except (OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        raise ValueError("No se pudo continuar el juego · " + str(exc)) from exc


def register(sub):
    command = sub.add_parser("game", help="Transformar un diseño libre en un juego Rojo con Herdr.")
    cmds = command.add_subparsers(dest="game_action", required=True)
    from . import doctor25
    doctor25.register(cmds, independent=True)
    catalog29.register(cmds)
    knowledge31.register(cmds)
    select30.register(cmds)
    inventory32.register(cmds)
    from . import preview29
    preview29.register(cmds)
    for action, help_text in {
        "create": "Archivar la idea y proponer el plan.", "approve": "Autorizar una vez el contrato y continuar.",
        "resume": "Retomar el último paso pendiente.", "revise": "Revisar el plan y solicitar la aprobación de la nueva huella.",
        "monitor": "Consultar progresos sin interrumpir una ejecución activa.",
        "status": "Comprobar estado, fuentes y evidencias.", "audit": "Validar huellas y ver pendientes.",
        "attest": "Registrar una observación humana de una prueba manual.",
        "repair": "Preparar la corrección de una tarea, sin enviar un encargo.",
        "checkpoints": "Listar puntos de recuperación del proyecto.",
        "restore": "Recuperar código con el mismo ID y sin restaurar gastos ni evidencias.",
    }.items():
        p = cmds.add_parser(action, help=help_text)
        p.add_argument("id")
        p.set_defaults(handler=cli)
        if action in ("create", "resume", "repair"):
            p.add_argument("--rounds", type=int, default=2 if action == "create" else None,
                           choices=range(recovery.MAX_ROUNDS+1), help="Máximo de correcciones por tarea.")
            p.add_argument("--max-turns", type=int, default=recovery.DEFAULT_TURNS if action == "create" else None,
                           help="Límite acumulado de turnos de Herdr, incluidos los reintentos.")
        if action == "repair":
            p.set_defaults(wait=0, included=False, no_overage=False, studio_qa=False)
            p.add_argument("--task", required=True)
            p.add_argument("--note", required=True)
        if action == "restore":
            p.add_argument("--checkpoint", required=True)
        if action == "create":
            source = p.add_mutually_exclusive_group(required=True)
            source.add_argument("--design")
            source.add_argument("--query")
            p.add_argument("--orchestrator", choices=("herdr",), default="herdr")
            p.add_argument("--agents", help="claude,antigravity,codex,opencode")
            p.add_argument("--session", default="roblox")
            p.add_argument("--agent-turns", action="append", metavar="AGENTE=N",
                           help="Tope acumulado por cliente de Herdr. Cero lo excluye. Repetible.")
            p.add_argument("--auto-skills", action=argparse.BooleanOptionalAction, default=True,
                           help="Asignar guías por tarea y rol. Activo por defecto.")
            p.add_argument("--offline-skills", action="store_true",
                           help="Usar solo fichas propias, sin fragmentos externos de la caché.")
            p.add_argument("--auto-coverage", action="store_true", help="Proponer puntos aplicables antes de aprobar.")
            p.add_argument("--auto-repair", action="store_true",
                           help="Reparar solo bloques defectuosos del plan cuando sea posible y limitar reintentos.")
            p.add_argument("--points", action="append", help="IDs obligatorios, por ejemplo 33.01-33.08,19.20.")
            p.add_argument("--points-file", help="Archivo local de IDs JSON. El resto de sus campos se ignora.")
            p.add_argument("--exclude-points", action="append", help="IDs que se excluyen de la detección automática.")
            p.add_argument("--reuse", metavar="ID", help="Revisar de nuevo módulos compatibles de un juego local verificado.")
            p.add_argument("--opencode-model")
            p.add_argument("--workers", type=int, default=4, choices=range(1, 5))
            p.add_argument("--blender", action="store_true", help="Exportar y verificar los modelos con Blender local.")
            p.add_argument("--model-profile", choices=("auto", "mobile", "standard", "full"), default="auto",
                           help="Presupuesto local para la escena 3D. auto se adapta al diseño y al equipo.")
            p.add_argument("--assets")
            p.add_argument("--kit", metavar="CARPETA",
                           help="Modelos importados por ti con kit.json y kit.rbxmx, y su permiso comprobado.")
            p.add_argument("--workshops", choices=("auto", "all", "off"), default="auto",
                           help="Esquemas de producción que recibe el planificador.")
            p.add_argument("--guide", action="append", help="Referencia con ficha local registrada. Repetible.")
            p.add_argument("--guide-budget", type=int, default=300,
                           help="300 a 4000 tokens estimados solo para autores con fichas coincidentes.")
            p.add_argument("--autonomous", action="store_true", help="Espera hasta una hora sin cruzar la aprobación.")
        if action in ("create", "approve", "resume", "attest"):
            session33.options(p)
            p.add_argument("--included", action="store_true", help="Confirma cuota incluida para este comando.")
            p.add_argument("--no-overage", action="store_true", help="Confirma excedentes y recargas desactivados.")
            p.add_argument("--no-extra-cost", action="store_true", default=True, help="Siempre activo.")
            p.add_argument("--wait", type=int, default=0, help="Segundos de espera para Herdr.")
            p.add_argument("--poll", action="store_true", help="Una pasada, sin espera.")
            p.add_argument("--studio-qa", action="store_true", help="Prueba el candidato local en Studio MCP.")
        if action in ("create", "approve", "resume"):
            p.add_argument("--vision-model", help="Modelo visual instalado localmente en Ollama, con etiqueta.")
        if action in ("approve", "resume"):
            p.add_argument("--visual-repair", metavar="SLUG", help="Permitir una corrección visual en esta tarea.")
        if action == "resume":
            p.add_argument("--expected-approval", help="Reanudar solo si sigue aprobado este contrato.")
            choice = p.add_mutually_exclusive_group()
            choice.add_argument("--accept-visual", metavar="SHA", help="Aceptar una revisión pendiente tras mirar el lugar.")
            choice.add_argument("--defer-vision", action="store_true", help="Aplazar la crítica local no disponible.")
        if action == "approve":
            p.add_argument("--digest", required=True)
        if action == "revise":
            p.add_argument("--file", required=True)
            p.add_argument("--kit", metavar="CARPETA", help="Sustituir los modelos importados del juego.")
        if action == "attest":
            p.add_argument("--case", required=True)
            p.add_argument("--sha", required=True)
            p.add_argument("--note", required=True)
