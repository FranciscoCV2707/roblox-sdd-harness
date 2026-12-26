"""Encargos asistidos de RoPilot. Ninguna operación se conecta a Studio ni a la cuenta."""
from copy import deepcopy
from pathlib import Path
import re
import tempfile

from . import (compare16, fusion16, gameplan as gp, jobqueue, privacy19, privacyxml19, rebirthwork,
               rebirthxml, ropilotbudget as budget, toolchain as tc, variants16 as v)


def _job(key):
    v.require(re.fullmatch("[a-z][a-z0-9-]{0,39}", key) and not gp.RESERVED.match(key),
              "Usa un ID de encargo de hasta 40 letras minúsculas, números y guiones. Empieza con una letra.")
    return gp.local(tc.ROOT, ".agent-team/ropilot/jobs/" + key)


def _parent(state):
    if "d" in state["slots"]:
        # El resultado de D sigue siendo válido aunque antes lleguen las propuestas de B o C.
        return dict(id=state["id"], contract_sha256=gp.digest(state["contract"]), base=state["base"],
                    variants={"d": state["slots"]["d"]["sha256"]}, reference="d")
    return dict(id=state["id"], contract_sha256=gp.digest(state["contract"]),
                variants={k: row["sha256"] for k, row in state["slots"].items()},
                reference="final" if "final" in state["slots"] else "a")


def _targets(state, component):
    rows = state["contract"]["components"]
    v.require(component is None or component in rows, "El componente no figura en el contrato.")
    group = rows[component].get("group") if component else None
    selected = [k for k, row in rows.items() if component is None or k == component
                or (group and row.get("group") == group)]
    locked = {rows[k].get("group") for k in selected if rows[k].get("keep") and rows[k].get("group")}
    keys = [k for k in selected if not rows[k].get("keep") and rows[k].get("group") not in locked]
    v.require(keys, "El contrato protege las piezas solicitadas.")
    return {k: rows[k]["path"] for k in sorted(keys)}


def prepare(folder, state, args, allowed):
    dest = _job(args.request)
    v.require(args.type is None and args.import_as is None and args.credits is None
              and (args.actions is None) != (args.rp_credits is None), "Usa --actions o --rp-credits para RoPilot.")
    v.require(args.execute or not (args.included or args.allow_paid), "Autoriza solo al usar --execute.")
    unit, amount = ("actions", args.actions) if args.actions is not None else ("credits", args.rp_credits)
    quote = budget.quote(tc.ROOT, unit, args.request, amount, args.cents)
    targets = _targets(state, args.component)
    parent = _parent(state)
    source = parent["variants"][parent["reference"]]
    raw = v.content(folder, source)
    template, notice, privacy = privacyxml19.prepare(tc.ROOT, raw, list(targets.values()))
    brief = ("Trabaja únicamente en trabajo.rbxlx. Crea una propuesta independiente.\n"
             + rebirthwork._line(args.prompt) + "\n" + notice
             + "No publiques, subas recursos, instales dependencias ni compres nada. Detente antes de exceder "
             + quote["amount"] + " " + unit + ". Explica los cambios y las pruebas pendientes.\n")
    privacy19.check(tc.ROOT, args.request, brief)
    eligible = (allowed and quote["fits_budget"] and not dest.exists() and not privacy["confidential"]
                and not args.private and not args.no_extra_cost and not state["private"])
    result = dict(quote, id=state["id"], provider="ropilot", request=args.request, targets=targets,
                  source_sha256=source, slot=parent["reference"], allowed_by_mode=allowed,
                  privacy=privacy, requires_human_send=True, template_sha256=tc.sha(template),
                  eligible=eligible, sent=False, published=False, account_checked=False, reserved=False)
    if not args.execute:
        return result
    v.require(eligible, "Modo, presupuesto o ID no disponible para este encargo de RoPilot.")
    privacy19.allow(tc.ROOT)
    receipt = dict(schema=2, template_sha256=tc.sha(template), request=args.request, parent=parent, unit=unit, amount=quote["amount"],
                   cents=args.cents, component=args.component, targets=targets, brief_sha256=tc.sha(brief.encode()))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)
        tc.write(stage / "original.rbxlx", template)
        tc.write(stage / "intercambio/trabajo.rbxlx", template)
        tc.write(stage / "intercambio/encargo.txt", brief.encode())
        tc.write(stage / "receipt.json", gp.encode(dict(receipt, seal=gp.digest(receipt))).encode())
        budget.reserve(tc.ROOT, unit, args.request, amount, args.cents, args.included, args.allow_paid)
        stage.rename(dest)
    return dict(result, directory=v.location(dest / "intercambio"), reserved=True)


def _verify(job, state, key):
    receipt = v.read_json(gp.local(job, "receipt.json"), 131072)
    seal = receipt.pop("seal")
    v.require(receipt["schema"] == 2 and gp.digest(receipt) == seal and receipt["request"] == key
              and receipt["parent"] == _parent(state), "Encargo alterado o experimento de origen distinto.")
    brief = rebirthwork._file(job / "intercambio/encargo.txt", 262144)
    v.require(tc.sha(brief) == receipt["brief_sha256"]
              and _targets(state, receipt["component"]) == receipt["targets"], "Cambió el encargo de RoPilot.")
    entry = budget.entry(tc.ROOT, receipt["unit"], key)
    v.require(all(receipt[k] == entry[k] for k in ("unit", "amount", "cents")), "La reserva no coincide.")
    return receipt


def adopt(folder, state, args):
    fourth = "d" in state["slots"]
    if fourth:
        v.require(args.destination is None and args.rival is None, "Con cuatro variantes, RoPilot ocupa D. Omite --as y --rival.")
    else:
        v.require(args.destination and args.destination != state["id"], "Elige otro experimento con --as.")
        dest = v.home(args.destination)
    job = _job(args.request)
    receipt = _verify(job, state, args.request)
    parent = receipt["parent"]
    source = parent["variants"][parent["reference"]]
    original = v.content(folder, source)
    v.require(tc.sha(rebirthwork._place(job / "original.rbxlx")) == receipt["template_sha256"],
              "Se alteró la plantilla original del encargo.")
    raw = rebirthwork._place(args.place or job / "intercambio/trabajo.rbxlx")
    candidate, paths = privacyxml19.restore(original, raw, list(receipt["targets"].values()), receipt["template_sha256"])
    v.require(paths, "Sin cambios aplicables en las piezas del encargo.")
    checks = fusion16.check(candidate)
    diff = rebirthxml.compare(original, candidate)
    if fourth:
        result = v.replace(folder, state, "d", candidate, "ropilot", request=args.request,
                           input_sha256=tc.sha(raw), source_sha256=source, paths=paths, approved=False,
                           script_changes=diff["script_changes"])
        return dict(result, paths=paths, checks=checks, approved=False, script_changes=diff["script_changes"])
    rival = args.rival or next((k for k in ("b", "c", "a") if parent["variants"][k] != source), "b")
    alternative = v.content(folder, parent["variants"][rival])
    doc = deepcopy(state["contract"])
    for key, item in doc["components"].items():
        if key not in receipt["targets"]:
            item["keep"] = True
    with jobqueue.exclusive("variants-" + dest.name + ".lock"):
        v.require(not dest.exists(), "El experimento de destino ya existe.")
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp)
            slots = dict(a=v.snapshot(stage, original, "baseline"), b=v.snapshot(stage, alternative, "reference"),
                         c=v.snapshot(stage, candidate, "ropilot"))
            slots["c"].update(request=args.request, approved=False, input_sha256=tc.sha(raw), paths=paths)
            child = dict(schema=1, id=dest.name, title=state["title"], private=True, mode="eco", providers=[],
                         base=source, parent=dict(parent, rival=rival), slots=slots, contract=doc,
                         evidence={}, revisions=[])
            report, images, _, _ = compare16.evaluate(stage, child)
            summary = compare16.write(stage, report, images)
            tc.write(stage / "cambios.json", gp.encode(diff).encode())
            v.save(stage, child)
            stage.rename(dest)
    for key in ("report", "board"):
        summary[key] = v.location(dest / (tc.ROOT / summary[key]).relative_to(stage))
    return dict(summary, id=dest.name, parent=parent, rival=rival, paths=paths, changes=v.location(dest / "cambios.json"),
                script_changes=diff["script_changes"], checks=checks, approved=False, published=False)
