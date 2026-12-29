"""Una decisión por encargo. Si se inicia una operación nunca se reenvía a otro proveedor."""
from contextlib import nullcontext, redirect_stdout
import io
import os
from pathlib import Path
from types import SimpleNamespace

from . import (budget19, compare16, forgegui, forgebudget, gameplan as gp, govern15, jobqueue, perf14,
               privacy19, rehearsal, ropilot, ropilotbudget, studio_mcp, studio_test, toolchain as tc,
               variants16 as variants)

CLIENTS = ("codex", "claude", "antigravity")
STUDIO = ("state", "capture", "playtest")
ART = ("gui", "image", "model")
EDIT = ("map", "mechanics")
TASKS = STUDIO + ART + EDIT
LOCAL = dict(state="studio-mcp list", capture="studio-mcp list", playtest="quick",
             gui="ui production --from-plan --autonomous", image="ui demo --studio",
             model="art doctor", map="scene create Mapa", mechanics="quick")


def installed():
    try:
        studio_mcp.command()
        return True
    except (OSError, KeyError, ValueError):
        return False


def offline(provider):
    return os.getenv("RBX_" + provider.upper() + "_OFFLINE", "").strip().lower() not in ("", "0", "false", "no")


def status(client, key):
    confidential = privacy19.policy(tc.ROOT)[0]
    profile = perf14.selected()
    report = budget19.status(tc.ROOT)
    forge = forgebudget.status(forgegui.database(tc.ROOT))
    pilot = ropilotbudget.status(tc.ROOT)
    return dict(client=client, confidential=confidential, account_checked=False, connected=False,
                power=profile, ram_target_mib=govern15.RAM[profile], parallel=1,
                budget_configured=report["configured"], over_budget=report["over_budget"],
                studio=dict(launcher_found=installed(), transport="stdio"),
                forgegui=dict(key_present=bool(key), offline=offline("forgegui"), blocked=forge["blocked"],
                              remaining_credits=forge["remaining"]["credits"]),
                ropilot=dict(external_client=client in ("codex", "antigravity"), offline=offline("ropilot"),
                             blocked=pilot["blocked"], remaining_actions=pilot["actions"]["remaining"]["amount"],
                             remaining_credits=pilot["credits"]["remaining"]["amount"]))


def fallback(task, reason):
    return dict(task=task, provider="local", reason=reason, next=LOCAL[task], executed=False,
                sent=False, reserved=False, published=False, studio="pending")


def studio(task, session):
    # Comparte el bloqueo del editor y el del proyecto con capturas y ensayos existentes.
    with jobqueue.exclusive("studio-capture.lock"), rehearsal.control(session):
        govern15.ready("studio", attempts=1)
        if task == "playtest":
            # studio-test valida huellas, copia de QA, dos clientes y ticket antes de acreditar el resultado.
            with redirect_stdout(io.StringIO()):
                studio_test.run(SimpleNamespace(action="run", studio_id=session, min_fps=0, max_memory_mb=0))
            return dict(studio="qa_passed", manual="pending")
        with studio_mcp.Studio() as client:
            client.require_local_edit(session)
            info = dict(local_edit=True)
            if task == "capture":
                gp.local(tc.ROOT, "build")
                path = Path(studio_mcp.save_image(client.call("screen_capture", session))["image"])
                info.update(image=path.name, sha256=tc.file_sha(path))
            return info


def request(args, provider, execute):
    # Las variantes reutilizan la política, las cuotas y el filtrado de componentes de variants request.
    params = SimpleNamespace(provider=provider, variant_action="request", experiment=args.experiment,
                             request=args.request, component=args.component, whole_game=False, prompt=args.prompt,
                             actions=args.actions, rp_credits=args.rp_credits, cents=0, credits=args.credits,
                             type="gui_icon" if args.task == "gui" else None, kind=args.task, quality=None,
                             allow_paid=False, included=execute, execute=execute, private=False, no_extra_cost=False,
                             forge_action="generate", import_as=None, index=0, reference_id=None, reference=None)
    if provider == "forgegui":
        params.import_as = "mcp-" + tc.sha(args.request.encode())[:32]
    else:
        ropilot.check_handoff_prompt(args.prompt)
    if args.experiment:
        return variants.run(params)
    return forgegui.run(tc.ROOT, params)


def _select(args, key, provider, result):
    task = args.task
    if offline(provider):
        return fallback(task, "offline")
    if provider == "ropilot":
        if args.client == "claude":
            return fallback(task, "use_ropilot_studio")
        if not args.experiment or not (args.actions or args.rp_credits):
            return fallback(task, "experiment_and_quota_required")
    elif not args.credits or not key:
        return fallback(task, "credits_or_key_missing")
    if not args.request or not args.prompt:
        return fallback(task, "request_and_prompt_required")
    if args.experiment:
        govern15.ready("package", attempts=1)
        state = variants.load(variants.home(args.experiment))
        if state["private"] or state["mode"] == "eco" or provider not in state["providers"]:
            return fallback(task, "experiment_local")
    preview = request(args, provider, False)
    if preview.get("already_submitted"):
        return fallback(task, "check_existing_request")
    if not preview["fits_budget"]:
        return fallback(task, "budget")
    if not preview.get("eligible", True):
        return fallback(task, "policy_or_contract")
    if provider == "forgegui":
        # La autorización liga el texto y todas las opciones, incluso la copia C si la hay.
        result["approval_sha256"] = gp.digest(dict(
            task=task, request=args.request, prompt=args.prompt, credits=args.credits,
            experiment=args.experiment, component=args.component, source=preview.get("source_sha256")))
    else:
        result.update(unit=preview["unit"], amount=preview["amount"], requires_human_send=True)
    return result


def route(args, key=None, *, approval=None, agent=False):
    task = args.task
    if task not in TASKS or args.client not in CLIENTS:
        raise ValueError("Cliente o tarea MCP desconocidos.")
    result = dict(task=task, executed=False, sent=False, reserved=False, published=False,
                  studio="pending", account_checked=False)
    if task in STUDIO:
        if any(x is not None for x in (args.prompt, args.request, args.experiment, args.component,
                                       args.credits, args.actions, args.rp_credits)) or args.included:
            raise ValueError("Studio solo necesita la ventana y la autorización local.")
        if not installed():
            return fallback(task, "studio_unavailable")
        result["provider"] = "studio"
        if args.execute:
            if not args.local_copy or not args.studio_id:
                raise ValueError("Para ejecutar usa --studio-id ID --local-copy sobre una copia sin publicar.")
            result.update(studio(task, args.studio_id), executed=True)
        return result
    if args.studio_id or args.local_copy or bool(args.execute) != bool(args.included):
        raise ValueError("Los encargos externos solo se ejecutan con --execute --included.")
    provider = "forgegui" if task in ART else "ropilot"
    if (bool(args.experiment) != bool(args.component) or (args.experiment and task in ("image", "model"))
            or (provider == "forgegui" and (args.actions is not None or args.rp_credits is not None))
            or (provider == "ropilot" and args.credits is not None)):
        raise ValueError("Revisa componente, experimento y unidad del proveedor.")
    result["provider"] = provider
    lock = jobqueue.exclusive("variants-" + variants.home(args.experiment).name + ".lock") if args.experiment else nullcontext()
    with lock:
        if args.private or args.no_extra_cost or privacy19.policy(tc.ROOT)[0]:
            plan = fallback(task, "local_only")
        else:
            plan = _select(args, key, provider, result)
        if plan["provider"] == "local" and args.experiment and approval is None:
            # Conservar la propuesta mejor evaluada. No escribir un informe ni fusionar sin permiso.
            folder = variants.home(args.experiment)
            state = variants.load(folder)
            if agent and state["private"]:
                return fallback(task, "local_only")
            govern15.ready("package", attempts=1)
            report = compare16.evaluate(folder, state)[0]
            if args.component not in report["selection"]:
                raise ValueError("Pieza ausente en la comparación local.")
            plan.update(candidate=report["selection"][args.component], next="variants compare " + args.experiment)
        if not args.execute or plan["provider"] == "local":
            return plan
        if approval is not None and (provider != "forgegui" or plan["approval_sha256"] != approval):
            raise ValueError("El encargo no coincide con la autorización.")
        govern15.ready("package", attempts=1)
        if provider == "ropilot":
            receipt = request(args, provider, True)
            return dict(plan, executed=True, reserved=True, directory=receipt["directory"],
                        template_sha256=receipt["template_sha256"])
        # La clave nunca se entrega al proceso de Studio ni se incluye en la configuración de los agentes.
        with perf14.environment({"FORGEGUI_API_KEY": key}):
            receipt = request(args, provider, True)
        return dict(plan, executed=True, sent=True, reserved=True, state=receipt["job"]["state"],
                    imported=receipt["imported"], asset_id=receipt.get("asset", {}).get("id"),
                    visual=receipt.get("asset", {}).get("status"), settled=receipt["reservation"]["settled"])


def variant_summary(experiment):
    """Proyección de solo lectura. No copiar al agente texto libre del ensayo ni del XML."""
    from . import evaluation23

    policy = privacy19.policy(tc.ROOT)
    confidential, protected, terms = policy
    variants.require(not confidential, "Consulta no disponible.")
    folder = variants.home(experiment)
    state = variants.load(folder)
    variants.require(state.get("private") is False, "Consulta no disponible.")
    slots = variants.keys(state)
    # Evitar tanto el sondeo de proveedores como la creación de informes o bloqueos en disco.
    report = compare16.evaluate(folder, dict(state, providers=[]))[0]
    origins = {*variants.AUTHOR_ORIGINS, "complete", "adapted", "manual", "git", "produce", "rojo", "xml",
               "xml-local", "local-warm", "local-cool", "local-dusk", "local-mist", "local-dawn"}
    origin = {slot: state["slots"][slot].get("origin") for slot in slots}
    visible = [key for key in evaluation23.DOMAINS if key in report["components"]
               and not privacy19.restricted(report["components"][key]["path"], protected)
               and not any(term in key for term in terms)]

    def picks(selection):
        variants.require(set(selection) == set(report["components"]) and set(selection.values()) <= set(slots),
                         "Selección incompatible.")
        return {key: selection[key] for key in visible}

    comparison = picks(report["selection"])
    final = None
    if "final" in state["slots"]:
        row = state["slots"]["final"]
        variants.content(folder, row["sha256"])
        final = picks(row["selection"])
    diversity, rubric = report["diversity"], report["rubric"]
    review = [[row["left"], row["right"]] for row in diversity["pairs"] if row["review"]]
    overlap = [row["code_pct"] for row in diversity["pairs"] if row["code_pct"] is not None]
    priorities = [dict(component=row["component"], reason=row["reason"]) for row in report["next_round"]
                  if row["component"] in visible and row["reason"] in ("below_target", "missing_alternative", "duplicate", "needs_playtest")]
    # Un cambio de privacidad o de revisión durante el cálculo invalida el resultado.
    variants.require(variants.load(folder) == state and privacy19.policy(tc.ROOT) == policy,
                     "El experimento o su política cambiaron.")
    return dict(count=len(slots), origins={s: value if value in origins else "other" for s, value in origin.items()},
                components=visible, hidden_components=len(report["components"]) - len(visible),
                comparison=comparison, final=final, next_round=priorities,
                rubric=dict(missing=rubric["missing"], missing_axes=len(rubric["missing"]) * len(evaluation23.WEIGHTS),
                            incomparable=[k for k, row in rubric["entries"].items() if not row["comparable"]],
                            critical=[k for k, row in rubric["entries"].items() if row["critical"]]),
                similarity=dict(unique_xml=diversity["unique_xml"], review_pairs=review,
                                max_code_pct=max(overlap, default=None), truncated=bool(diversity["truncated"])),
                executed=False, sent=False, published=False, billing=False, approved=False)
