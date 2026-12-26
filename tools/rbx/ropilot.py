"""Encargos asistidos de RoPilot. Ninguna operación se conecta a Studio ni a la cuenta."""
from copy import deepcopy
from pathlib import Path
import re
import tempfile

from . import (compare16, contract16, fusion16, gameplan as gp, jobqueue, parts16, rebirthwork,
               rebirthxml, ropilotbudget as budget, toolchain as tc, variants16 as v)


def _job(key):
    v.require(re.fullmatch("[a-z][a-z0-9-]{0,39}", key) and not gp.RESERVED.match(key),
              "Usa un ID de encargo de hasta 40 letras minúsculas, números y guiones. Empieza con una letra.")
    return gp.local(tc.ROOT, ".agent-team/ropilot/jobs/" + key)


def _parent(state):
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
    brief = ("Trabaja únicamente en trabajo.rbxlx, una copia local de " + state["title"] + ".\n"
             "Crea una variante jugable con el mismo objetivo, configuración, misiones y autoridad de servidor.\n"
             + rebirthwork._line(args.prompt) + "\n"
             "Conserva nombres, rutas, clases y contratos de comunicación. Edita solo estas piezas.\n"
             + "".join("- " + k + " · " + path + "\n" for k, path in targets.items())
             + "No publiques, subas recursos, instales dependencias ni compres nada. Detente antes de exceder "
             + quote["amount"] + " " + unit + ". Explica los cambios y las pruebas pendientes.\n")
    eligible = allowed and quote["fits_budget"] and not dest.exists()
    result = dict(quote, id=state["id"], provider="ropilot", request=args.request, targets=targets,
                  source_sha256=source, slot=parent["reference"], brief=brief, allowed_by_mode=allowed,
                  eligible=eligible, sent=False, published=False, account_checked=False, reserved=False)
    if not args.execute:
        return result
    v.require(eligible, "Modo, presupuesto o ID no disponible para este encargo de RoPilot.")
    receipt = dict(schema=1, request=args.request, parent=parent, unit=unit, amount=quote["amount"],
                   cents=args.cents, component=args.component, targets=targets, brief_sha256=tc.sha(brief.encode()))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)
        tc.write(stage / "original.rbxlx", raw)
        tc.write(stage / "trabajo.rbxlx", raw)
        tc.write(stage / "encargo.txt", brief.encode())
        tc.write(stage / "receipt.json", gp.encode(dict(receipt, seal=gp.digest(receipt))).encode())
        budget.reserve(tc.ROOT, unit, args.request, amount, args.cents, args.included, args.allow_paid)
        stage.rename(dest)
    return dict(result, directory=v.location(dest), reserved=True)


def _verify(job, state, key):
    receipt = v.read_json(gp.local(job, "receipt.json"), 131072)
    seal = receipt.pop("seal")
    v.require(receipt["schema"] == 1 and gp.digest(receipt) == seal and receipt["request"] == key
              and receipt["parent"] == _parent(state), "Encargo alterado o experimento de origen distinto.")
    brief = rebirthwork._file(job / "encargo.txt", 262144)
    v.require(tc.sha(brief) == receipt["brief_sha256"]
              and _targets(state, receipt["component"]) == receipt["targets"], "Cambió el encargo de RoPilot.")
    entry = budget.entry(tc.ROOT, receipt["unit"], key)
    v.require(all(receipt[k] == entry[k] for k in ("unit", "amount", "cents")), "La reserva no coincide.")
    return receipt


def _extract(original, raw, targets, complete):
    """Reconstruir la candidata a partir de la base. Las ediciones fuera de contrato se descartan."""
    old, new = parts16.index(original), parts16.index(raw)
    if complete:
        left, right = rebirthxml.scripts(original), rebirthxml.scripts(raw)
        config = "ReplicatedStorage/Shared/Config"
        v.require(config in left and left[config] == right.get(config),
                  "No se reconoce la configuración del juego original.")
    picks = {}
    for path in targets.values():
        if not complete and path not in old and path not in new:
            continue
        v.require(path in new and (path not in old or old[path]["class"] == new[path]["class"]),
                  "Se requiere una pieza inequívoca de la misma clase en " + path)
        if complete:
            v.require(path in left and path in right, "Falta la fuente local de " + path)
            if left[path] == right[path]:
                continue
        if new[path] != old.get(path):
            picks[path] = (raw, new[path]["sha256"])
    v.require(picks, "Sin cambios aplicables en las piezas del encargo.")
    candidate = parts16.merge(original, picks)
    return candidate, sorted(picks)


def adopt(folder, state, args):
    v.require(args.destination and args.destination != state["id"], "Elige otro experimento con --as.")
    dest = v.home(args.destination)
    job = _job(args.request)
    receipt = _verify(job, state, args.request)
    parent = receipt["parent"]
    source = parent["variants"][parent["reference"]]
    original = v.content(folder, source)
    v.require(tc.sha(rebirthwork._place(job / "original.rbxlx")) == source, "Se alteró el original del encargo.")
    raw = rebirthwork._place(args.place or job / "trabajo.rbxlx")
    candidate, paths = _extract(original, raw, receipt["targets"], "complete" in state)
    checks = fusion16.check(candidate)
    diff = rebirthxml.compare(original, raw)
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
