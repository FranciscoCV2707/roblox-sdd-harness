"""Ensayo controlado privado. Congelar la selección y variar una pieza sin gastar otra cuota."""
from copy import deepcopy
from pathlib import Path
import tempfile

from . import (compare16, contract16, evaluation23, fusion16, gameplan as gp, jobqueue,
               parts16, toolchain as tc, triple17, variants16 as v)


def register(add):
    parser = add("refine", "Comparar una pieza en el contexto de la selección actual sin heredar notas")
    parser.add_argument("--as", dest="target", required=True, help="ID nuevo para el ensayo aislado")
    parser.add_argument("--component", help="Pieza a variar. Por defecto usa la prioridad del informe")


def choose(report, explicit):
    if explicit:
        v.require(explicit in report["components"], "La pieza indicada no existe en el contrato.")
        return explicit
    for task in report["next_round"]:
        if task["reason"] in ("below_target", "needs_playtest"):
            return task["component"]
    raise ValueError("Sin piezas pendientes. Elige una con --component.")


def run(folder, state, args):
    dest = v.home(args.target)
    v.require(not dest.exists(), "Elige un ID nuevo para la segunda ronda.")
    v.require(triple17.can_validate(state) and triple17.local_projects(state)
              and not state["complete"].get("icon_origin") and not state["complete"].get("controlled"),
              "Usa la primera ronda de un diseño local intacto y sin iconos externos. Para autores usa authors retry.")
    report, _, raw, idx = compare16.evaluate(folder, state)
    focus = choose(report, args.component)
    selection = dict(report["selection"])
    # Una fusión ya verificada incluye elecciones manuales y posibles reparaciones de compatibilidad.
    if "final" in state["slots"]:
        check = fusion16.audit(folder, state)
        v.require(check["passed"], "Resuelve las regresiones de la fusión antes de usarla como referencia.")
        selection = dict(state["slots"]["final"]["selection"])
    for slot in v.keys(state):
        v.require(not evaluation23.blockers(report["rubric"], slot), "Resuelve las incidencias de " + slot.upper())
        v.require(not report["components"][focus]["blocked"][slot],
                  "La candidata " + slot.upper() + " tiene una regresión o un bloqueo en " + focus)
    for key, slot in selection.items():
        v.require(not report["components"][key]["blocked"][slot], "La selección vigente tiene bloqueos en " + key)

    with jobqueue.exclusive("variants-" + dest.name + ".lock"):
        v.require(not dest.exists(), "El ID de destino ya existe.")
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp)
            data = deepcopy(state["complete"])
            old = data["candidates"]
            data["candidates"] = {}
            data["version"] = tc.VERSION
            data["controlled"] = dict(parent=state["id"], component=focus, selection=selection,
                                      inputs=report["diversity"]["unique_xml"], comparison_sha256=gp.digest(report),
                                      origins={})
            v.store(stage, v.content(folder, data["original"]))
            order = list(v.keys(state))
            # A de la nueva ronda contiene la combinación de referencia exacta.
            pos = order.index(selection[focus])
            order[0], order[pos] = order[pos], order[0]
            slots = {}
            for slot, alternative in zip(v.keys(state), order):
                picks = {**selection, focus: alternative}
                data["controlled"]["origins"][slot] = picks
                compiled, checks = fusion16.compose(raw, idx, state["contract"], picks)
                proof = triple17.validate_final(folder, state, picks, compiled)
                if slot == "a" and "final" in state["slots"]:
                    v.require(tc.sha(compiled) == state["slots"]["final"]["sha256"], "La referencia cambió.")
                fields = triple17.files_for(folder, state, picks)
                hashes = {k: v.store(stage, blob, ".bin") for k, blob in fields.items()}
                table = parts16.index(compiled)
                parts = {}
                for key, source in picks.items():
                    row = old[source]["parts"][key]
                    v.require(triple17.assessment(state, key, source, table[row["path"]]["sha256"]),
                              "No se conservó la pieza de origen · " + key)
                    parts[key] = row
                slots[slot] = v.snapshot(stage, compiled, "complete")
                data["candidates"][slot] = dict(files=hashes, parts=parts, simulation=proof["simulation"],
                                                checks=dict(checks, typechecked=proof["typechecked"]),
                                                sha256=slots[slot]["sha256"])
            v.require(len({r["sha256"] for r in slots.values()}) == len(slots), "Hay alternativas duplicadas.")
            new = dict(schema=1, id=dest.name, private=True, providers=[], mode="eco", title=state["title"],
                       base=slots["a"]["sha256"], slots=slots, complete=data, contract=state["contract"],
                       evidence={}, revisions=[])
            contract16.matrices(stage, new)
            if state.get("git"):
                v.checkpoint(stage, new)
            v.save(stage, new)
            stage.rename(dest)
    return v.status(dest, new)
