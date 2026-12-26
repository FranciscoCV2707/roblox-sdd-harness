"""Decisiones reproducibles por componente. La evidencia del juego completo no demuestra por sí sola una mejora local."""
from collections import defaultdict

from . import (board16, contract16, evidence16, gameplan as gp, score16,
               toolchain as tc, variants16 as v)


def _groups(rows):
    result = defaultdict(list)
    for key, item in rows.items():
        result[item.get("group") or "/" + key].append(key)
    return result


def choose(report, doc, overrides):
    rows = report["components"]
    chosen = {key: row["winner"] for key, row in rows.items()}
    explicit = {}
    for pair in overrides:
        key, _, slot = pair.partition("=")
        v.require(key in rows and key not in explicit and slot in v.SLOTS,
                  "Usa --pick componente=b una vez por componente.")
        explicit[key] = slot
    for members in _groups(doc["components"]).values():
        fixed = {explicit[k] for k in members if k in explicit}
        v.require(len(fixed) <= 1, "Dos selecciones fuerzan orígenes distintos en un grupo.")
        if fixed:
            source = fixed.pop()
            for key in members:
                blocked = rows[key]["blocked"][source]
                v.require(not blocked, f"No se admite {key} de {source}. " + " ".join(blocked))
                chosen[key] = source
        elif len({chosen[k] for k in members}) > 1:
            for key in members:
                chosen[key] = "a"
                rows[key]["warnings"].append("El grupo no tiene un ganador común. Se conserva A.")
    return chosen


def evaluate(folder, state, threshold=None, picks=()):
    from . import triple17
    if threshold is None:
        threshold = 0 if "complete" in state else 3
    raw, idx, doc = contract16.matrices(folder, state)
    evidence = {k: evidence16.latest(state, k) for k in v.SLOTS}
    metrics = {k: row.get("metrics") for k, row in evidence.items()}
    report = dict(id=state["id"], title=state["title"], mode=state["mode"],
                  variants={k: state["slots"][k] for k in v.SLOTS},
                  components={}, metrics=metrics, contract_sha256=gp.digest(doc),
                  version=tc.VERSION, studio="pending", published=False, sent=False)
    images = {}
    for key, spec in doc["components"].items():
        path = spec["path"]
        entries, blocks, profiles = {}, {}, {}
        for slot in v.SLOTS:
            obs = evidence[slot].get("components", {}).get(key, {})
            visual = obs.get("visual")
            if visual:
                images[key,slot] = evidence16.verified_png(folder, visual["sha256"])
                if visual["reference_sha256"]:
                    evidence16.verified_png(folder, visual["reference_sha256"])
            blocked = contract16.guards(state, raw, idx, key, slot)
            if slot != "a":
                if visual and visual["status"] == "reject":
                    blocked.append("Captura rechazada por los controles técnicos.")
                blocked.extend(score16.regressions(metrics["a"], metrics[slot]))
            blocks[slot] = blocked
            entries[slot] = dict(eligible=not blocked, visual=visual, quality=obs.get("quality"),
                                 metrics=metrics[slot], sha256=idx[slot].get(path, {}).get("sha256"),
                                 place_sha256=state["slots"][slot]["sha256"])
            profile = triple17.assessment(state, key, slot, entries[slot]["sha256"])
            if profile:
                profiles[slot] = profile
        # Si se sustituyó B o C, una captura o valoración común permite incluir la importación
        # sin inventar una nota técnica para el archivo externo.
        if len(profiles) == 3 or (entries["a"]["quality"] is None and entries["a"]["visual"] is None):
            for slot, profile in profiles.items():
                entries[slot]["technical"] = profile["score"]
        result = score16.rank(entries, threshold=threshold)
        if (entries["a"]["quality"] is None and entries["a"]["visual"] is None
                and entries["a"].get("technical") is None and result["winner"] != "a"):
            result["winner"] = "a"
            result["reasons"] = ["El rendimiento global no identifica qué pieza causó la mejora."]
        report["components"][key] = dict(result, path=path, blocked=blocks, profiles=profiles,
                                          quality={k: e["quality"] for k,e in entries.items()},
                                          visual={k: e["visual"] for k,e in entries.items()})
    report["selection"] = choose(report, doc, picks)
    report["recommendations"] = _suggest(state, report)
    return report, images, raw, idx


def _suggest(state, report):
    options = {}
    if "ropilot" in state["providers"] and not state["private"]:
        from . import ropilotbudget
        suggest_ropilot = not ropilotbudget.status(tc.ROOT)["blocked"]
    else:
        suggest_ropilot = False
    for key, row in report["components"].items():
        spec = state["contract"]["components"][key]
        if spec.get("keep") or not state["providers"] or state["private"]:
            continue
        scores = [v for v in row["scores"].values() if v is not None]
        measured = row["quality"]["a"] is not None or row["visual"]["a"] is not None or "a" in row["profiles"]
        if not measured or not scores or max(scores) >= spec.get("target", 80):
            continue
        providers = ["rebirth"]
        if suggest_ropilot:
            providers.append("ropilot")
        if key == "interfaz" or row["path"].split("/")[0] in ("StarterGui", "Workspace", "ReplicatedStorage"):
            providers.append("forgegui")
        eligible = [p for p in providers if p in state["providers"]]
        if eligible:
            options[key] = eligible
    return options


def recommendations(folder, state):
    return evaluate(folder, state)[0]["recommendations"]


def write(folder, report, images):
    stamp = gp.digest(report)
    dest = gp.local(folder, "reports/" + stamp[:20])
    tc.write(gp.local(dest, "Comparacion.json"), gp.encode(report).encode())
    tc.write(gp.local(dest, "Comparacion.html"), board16.render(report, images).encode())
    return dict(report=v.location(dest / "Comparacion.json"), board=v.location(dest / "Comparacion.html"),
                comparison_sha256=stamp, selection=report["selection"], recommendations=report["recommendations"],
                scores={k: item["scores"] for k,item in report["components"].items()}, sent=False)


def options(p):
    p.add_argument("--threshold", type=int, help="Mejora mínima en puntos para sustituir la base")
    p.add_argument("--pick", action="append", default=[], metavar="COMPONENTE=b",
                   help="Forzar una pieza elegible y su grupo, repetible")


def register(add):
    options(add("compare", "Puntuar componentes y generar el informe HTML y JSON"))


def run(folder, state, args):
    report, images, _, _ = evaluate(folder, state, args.threshold, args.pick)
    return write(folder, report, images)
