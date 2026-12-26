"""Pruebas anónimas declaradas por partida. Las simulaciones no expresan preferencias humanas."""
from pathlib import Path
from statistics import mean, median

from . import evidence16, gameplan as gp, score16, toolchain as tc, variants16 as v


def register(add):
    p = add("playtest", "Preparar o importar sesiones anónimas de juego para la comparación")
    p.add_argument("slot", choices=(*v.ALL_SLOTS, "final"))
    inputs = p.add_mutually_exclusive_group()
    inputs.add_argument("--file", type=Path, help="JSON con observaciones y valoraciones por sesión")
    inputs.add_argument("--clear", action="store_true")


def template(digest, components):
    sample = dict(fun=None, replay=None, completed=None, crashed=None, errors=None,
                  ratings=dict.fromkeys(components))
    return dict(place_sha256=digest, device="", scenario="", seed=42, sessions=[sample]*3)


def _stars(x):
    return type(x) is int and 1 <= x <= 5


def summarize(doc, digest, components):
    v.require(isinstance(doc, dict) and set(doc) == set(template(digest, components))
              and doc["place_sha256"] == digest, "Faltan campos o las sesiones son de otro lugar.")
    for name in ("scenario", "device"):
        label = doc[name]
        v.require(isinstance(label, str) and label.strip() == label and label.isprintable()
                  and 0 < len(label) <= 80, "Indica escenario y dispositivo sin datos personales.")
    rows = doc["sessions"]
    v.require(type(doc["seed"]) is int and 0 <= doc["seed"] < 2**32 and isinstance(rows, list)
              and 3 <= len(rows) <= 120, "Usa semilla entera y de 3 a 120 partidas por versión.")
    for sample in rows:
        v.require(isinstance(sample, dict) and set(sample) == {"fun","replay","completed","crashed","errors","ratings"}
                  and _stars(sample["fun"]) and type(sample["errors"]) is int and 0 <= sample["errors"] <= 10000
                  and all(type(sample[k]) is bool for k in ("replay","completed","crashed"))
                  and isinstance(sample["ratings"], dict) and set(sample["ratings"]) == set(components)
                  and all(_stars(x) for x in sample["ratings"].values()),
                  "Rellena las estrellas de 1 a 5, errores enteros y banderas booleanas de cada sesión.")
    def percentage(key):
        return round(100 * mean(row[key] for row in rows), 2)
    ratings = {key: round(25 * (median(r["ratings"][key] for r in rows)-1), 2) for key in components}
    fun = median(r["fun"] for r in rows)
    replay = percentage("replay")
    stable = round(100 * mean(not r["crashed"] and not r["errors"] for r in rows), 2)
    # El juicio sobre la pieza tiene más peso que el resultado general de la partida.
    scores = {key: round(.65 * value + .15 * (fun-1)*25 + .1 * replay + .1 * stable, 2)
              for key, value in ratings.items()}
    return dict(source="declared", place_sha256=digest, device=doc["device"], scenario=doc["scenario"],
                seed=doc["seed"], count=len(rows), fun=fun, replay_pct=replay, completed_pct=percentage("completed"),
                crashes=sum(r["crashed"] for r in rows), errors=sum(r["errors"] for r in rows),
                stable_pct=stable, ratings=ratings, scores=scores)


def regressions(base, other):
    if not other:
        return ["Faltan sesiones comparables con A."] if base else []
    problems = []
    if other["crashes"]:
        problems.append("Se registraron cierres inesperados en la prueba de juego.")
    if base:
        if score16._conditions(base) != score16._conditions(other):
            problems.append("Las sesiones difieren en dispositivo, escenario, semilla o cantidad.")
        else:
            if base["stable_pct"] - other["stable_pct"] > 10:
                problems.append("La proporción de partidas sin incidentes bajó más de 10 puntos.")
            if base["completed_pct"] - other["completed_pct"] > 15:
                problems.append("La tasa de finalización bajó más de 15 puntos.")
            if base["fun"] - other["fun"] >= 1:
                problems.append("La diversión declarada bajó al menos una estrella.")
    return problems


def run(folder, state, args):
    slot = args.slot
    v.require(slot in state["slots"], "La versión todavía no existe.")
    digest = state["slots"][slot]["sha256"]
    v.content(folder, digest)
    components = state["contract"]["components"]
    current = evidence16.latest(state, slot)
    if args.clear:
        current.pop("playtest", None)
        v.save(folder, state)
        return dict(slot=slot, cleared=True)
    if not args.file:
        doc = template(digest, components)
        target = gp.local(folder, f"playtest/{slot}/{gp.digest(doc)}/Plantilla.json")
        if not target.exists():
            tc.write(target, gp.encode(doc).encode())
        return dict(slot=slot, template=v.location(target), current=current.get("playtest"), sent=False)
    result = summarize(v.read_json(args.file, 524288), digest, components)
    from . import privacy19
    privacy19.check(tc.ROOT, result["device"], result["scenario"])
    entry = state["evidence"].setdefault(slot, dict(place_sha256=digest, components={}))
    entry["playtest"] = result
    v.save(folder, state)
    return dict(slot=slot, playtest=result, sent=False, approved=False,
                regressions=[] if slot=="a" else regressions(evidence16.latest(state,"a").get("playtest"), result))
