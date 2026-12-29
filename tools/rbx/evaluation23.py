"""Rúbrica declarada y comparación estructural. No ejecuta juegos ni califica diversión por simulación."""
from itertools import combinations
from pathlib import Path
import re

from . import evidence16, gameplan as gp, rebirthxml, toolchain as tc, variants16 as v

WEIGHTS = dict(diversion=25, mecanicas=15, mapa=12, arte=10, estabilidad=10, interfaz=8,
               progresion=8, audio=5, respuesta=4, accesibilidad=3)
CRITICAL = ("seguridad", "datos", "derechos", "bloqueo")
# Nunca aplicar la puntuación global de un juego a todas sus piezas.
DOMAINS = {
    "mapa": ("mapa", "arte"), "mecanicas": ("diversion", "mecanicas", "progresion", "respuesta"),
    "interfaz": ("interfaz", "accesibilidad"), "entrada": ("interfaz", "accesibilidad"),
    "luz": ("arte",), "iluminacion": ("arte",), "camara": ("respuesta", "accesibilidad"),
    "interaccion": ("respuesta", "accesibilidad"), "botones": ("interfaz", "respuesta"),
    "senales": ("arte", "accesibilidad"), "audio": ("audio",),
}
MAX_TEXT = 512 * 1024
MAX_LINES = 8192


def register(add):
    p = add("rubric", "Preparar o registrar la evaluación de diez criterios de una variante")
    p.add_argument("slot", choices=(*v.ALL_SLOTS, "final"))
    p.add_argument("--file", type=Path, help="JSON evaluado. Sin archivo devuelve el formulario pendiente")


def template(state, slot):
    v.require(slot in state["slots"], "Genera primero la variante solicitada.")
    return dict(slot=slot, place_sha256=state["slots"][slot]["sha256"],
                contract_sha256=gp.digest(state["contract"]), device="", scenario="", seed=None,
                scores=dict.fromkeys(WEIGHTS), issues=dict.fromkeys(CRITICAL))


def validate(state, slot, form):
    expected = template(state, slot)
    v.require(isinstance(form, dict) and set(form) == set(expected) and
              all(form[k] == expected[k] for k in ("place_sha256", "slot", "contract_sha256")),
              "La rúbrica no corresponde a esta plaza, compilación o contrato.")
    for k in ("device", "scenario"):
        value = form[k]
        v.require(isinstance(value, str) and value.isprintable() and value.strip() == value
                  and 1 <= len(value) <= 120, "Indica dispositivo y escenario.")
    v.require(type(form["seed"]) is int and 0 <= form["seed"] < 2**32, "Semilla inválida.")
    for field in ("scores", "issues"):
        data = form[field]
        v.require(isinstance(data, dict) and set(data) == set(expected[field]), "Revisa los campos de " + field)
    v.require(all(type(n) is int and 0 <= n <= 100 for n in form["scores"].values()),
              "Registra diez puntuaciones enteras entre 0 y 100.")
    v.require(all(type(flag) is bool for flag in form["issues"].values()),
              "Indica explícitamente si detectaste cada problema crítico.")
    return form


def run(folder, state, args):
    slot = args.slot
    if not args.file:
        return template(state, slot)
    v.content(folder, template(state, slot)["place_sha256"])
    form = validate(state, slot, v.read_json(args.file, 32768))
    from . import privacy19
    privacy19.check(tc.ROOT, form["device"], form["scenario"])
    obs = dict(evidence16.latest(state, slot), place_sha256=form["place_sha256"], rubric=form)
    obs.setdefault("components", {})
    state["evidence"][slot] = obs
    v.save(folder, state)
    return dict(slot=slot, score=weighted(form), critical=issues(form), source="declared",
                approved=False, published=False, sent=False)


def weighted(form, keys=WEIGHTS):
    return round(sum(form["scores"][k] * WEIGHTS[k] for k in keys) / sum(WEIGHTS[k] for k in keys), 4)


def issues(form):
    return [key for key in CRITICAL if form and form["issues"][key]]


def summary(state, slots):
    forms = {}
    for slot in slots:
        form = evidence16.latest(state, slot).get("rubric")
        if form is not None:
            forms[slot] = validate(state, slot, form)
    base = forms.get("a")
    evaluations = {}
    for slot, form in forms.items():
        comparable = bool(base) and all(form[k] == base[k] for k in ("device", "scenario", "seed"))
        evaluations[slot] = dict(total=weighted(form), scores=form["scores"], comparable=comparable,
                                 critical=issues(form), device=form["device"], scenario=form["scenario"],
                                 seed=form["seed"])
    ranking = sorted((k for k, row in evaluations.items() if row["comparable"] and not row["critical"]),
                     key=lambda k: -evaluations[k]["total"])
    return dict(weights=WEIGHTS, entries=evaluations, ranking=ranking, source="declared",
                missing=[k for k in slots if k not in forms])


def component(rubric, slot, key):
    row = rubric["entries"].get(slot)
    if row and row["comparable"] and key in DOMAINS:
        return weighted(row, DOMAINS[key])
    return None


def blockers(rubric, slot):
    row = rubric["entries"].get(slot, {})
    return ["Incidencia crítica declarada en " + slot.upper() + " · " + k for k in row.get("critical", [])]


def audit(state, selected, pending, regressions):
    slots = tuple(dict.fromkeys(("a", *selected.values(), "final")))
    result = summary(state, slots)
    for slot in slots:
        regressions.extend(blockers(result, slot))
    before, after = (result["entries"].get(k) for k in ("a", "final"))
    if not before or not after:
        if result["entries"] or state.get("complete", {}).get("expanded") or state.get("authors"):
            pending.append("Falta la rúbrica de A o de la fusión final.")
    elif not after["comparable"]:
        pending.append("Repite la rúbrica de Final con el dispositivo, escenario y semilla de A.")
    else:
        for key in WEIGHTS:
            if before["scores"][key] - after["scores"][key] > 10:
                regressions.append("Retroceso superior a diez puntos en la rúbrica · " + key)
    return result


def _lines(blob):
    """Muestra acotada de líneas sin formato. Solo se publican los conteos de coincidencias."""
    lines, budget = set(), MAX_TEXT
    for source in rebirthxml.scripts(blob).values():
        sample = source[:budget]
        budget -= len(sample)
        for line in sample.splitlines():
            normalized = re.sub(r"\s+", " ", line.strip())
            if len(normalized) >= 12 and not normalized.startswith("--"):
                lines.add(tc.sha(normalized.encode()))
                if len(lines) >= MAX_LINES:
                    return lines, True
        if not budget:
            return lines, True
    return lines, False


def diversity(raw, idx, contract):
    shapes = {slot: {k: idx[slot].get(spec["path"], {}).get("sha256")
                     for k, spec in contract["components"].items()} for slot in raw}
    samples = {slot: _lines(blob) for slot, blob in raw.items()}
    pairs = []
    for left, right in combinations(raw, 2):
        a, b = shapes[left], shapes[right]
        common = [k for k in a if a[k] and b[k]]
        same = [k for k in common if a[k] == b[k]]
        x, y = samples[left][0], samples[right][0]
        overlap = round(100 * len(x & y) / len(x | y), 1) if x and y else None
        exact = raw[left] == raw[right]
        similar = bool(common) and len(same) / len(common) >= 0.8
        pairs.append(dict(left=left, right=right, identical_xml=exact, same=same, comparable=len(common),
                          code_pct=overlap, review=exact or similar or (overlap is not None and overlap >= 95)))
    return dict(pairs=pairs, unique_xml=len({tc.sha(blob) for blob in raw.values()}),
                unique_contracts=len({gp.digest(shape) for shape in shapes.values()}),
                truncated=[k for k, (_, limited) in samples.items() if limited])


def next_round(report, contract):
    """Priorizar piezas débiles y duplicadas sin generar envíos ni instrucciones desde XML."""
    tasks = []
    for key, row in report["components"].items():
        spec = contract["components"][key]
        if spec.get("keep"):
            continue
        slot = report["selection"][key]
        score = row["scores"].get(slot)
        hashes = [r["sha256"] for r in row["breakdown"].values() if r.get("sha256")]
        target = spec.get("target", 80)
        reason = None
        if score is not None and score < target:
            reason = "below_target"
        elif len(hashes) < 2:
            reason = "missing_alternative"
        elif len(set(hashes)) == 1:
            reason = "duplicate"
        elif score is None or set(row["weights"]) <= {"technical", "metrics"}:
            reason = "needs_playtest"
        if reason:
            tasks.append(dict(component=key, selected=slot, reason=reason, score=score, target=target,
                              group=spec.get("group"), requires=spec.get("requires", [])))
    order = ("below_target", "missing_alternative", "duplicate", "needs_playtest")
    return sorted(tasks, key=lambda t: (order.index(t["reason"]), (t["score"] or 0) - t["target"], t["component"]))
