"""Medición de rondas aceptadas y evaluación local de los encargos de Roblox."""
from collections import defaultdict
import json
import math
from pathlib import Path
import tempfile

from . import quality, release, scaffold, skill_router

METERS = ("input_tokens", "output_tokens", "cached_tokens", "seconds")
LIMIT = 16 * 1024 * 1024


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Campo duplicado en el registro.")
        result[key] = value
    return result


def label(value):
    return isinstance(value, str) and 0 < len(value) <= 160 and value.strip() == value and value.isprintable()


def validate(event):
    if not isinstance(event, dict) or not all(label(event.get(k)) for k in ("id", "task", "agent", "model")):
        raise ValueError("Falta un identificador de evento, tarea, agente o modelo.")
    if event.get("role") not in ("spec", "implement", "fix", "review"):
        raise ValueError("Rol desconocido.")
    if event.get("status") not in ("ok", "failed", "accepted", "rejected", "blocked"):
        raise ValueError("Estado desconocido.")
    if event["status"] == "accepted" and event["role"] != "review":
        raise ValueError("Solo una revisión puede aceptar la tarea.")
    for key in METERS:
        value = event.get(key)
        if value is None:
            continue
        allowed = (int, float) if key == "seconds" else (int,)
        if type(value) not in allowed or not 0 <= value <= 10**15 or not math.isfinite(value):
            raise ValueError("Medición inválida en " + key)
    cached, total = event.get("cached_tokens"), event.get("input_tokens")
    if cached is not None and total is not None and cached > total:
        raise ValueError("Los tokens en caché ya están incluidos en la entrada.")
    for key in ("suite", "cache"):
        if key in event and not label(event[key]):
            raise ValueError("Etiqueta inválida en " + key)
    for key in ("checks", "faults"):
        values = event.get(key, [])
        if not isinstance(values, list) or not all(map(label, values)) or len(values) != len(set(values)):
            raise ValueError("Se requiere una lista de IDs distintos en " + key)


def read_events(path):
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("Se requiere un archivo JSONL de hasta 16 MiB.")
    rows, seen = [], set()
    with path.open(encoding="utf-8-sig") as lines:
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line, object_pairs_hook=unique)
                validate(event)
                if event["id"] in seen:
                    raise ValueError("ID de evento duplicado.")
            except (ValueError, RecursionError) as exc:
                raise ValueError(f"Registro inválido en la línea {number} · {exc}") from exc
            seen.add(event["id"])
            rows.append(event)
    if not rows:
        raise ValueError("No hay rondas registradas.")
    return rows


def measurements(rows):
    totals = {}
    for key in METERS:
        values = [r.get(key) for r in rows]
        totals[key] = sum(values) if None not in values else None
    missing = sum(r.get("input_tokens") is None or r.get("output_tokens") is None for r in rows)
    return dict(**totals, calls=len(rows), unknown_calls=missing,
                total_tokens=None if missing else totals["input_tokens"] + totals["output_tokens"],
                fixes=sum(r["role"] == "fix" for r in rows),
                reviews=sum(r["role"] == "review" for r in rows),
                unsuccessful_calls=sum(r["status"] in ("failed", "blocked", "rejected") for r in rows))


def report(path):
    rows = read_events(path)
    agents, groups = defaultdict(list), defaultdict(list)
    for row in rows:
        agents[row["agent"], row["model"]].append(row)
        groups[row["task"]].append(row)
    tasks = {}
    for task, events in groups.items():
        last = events[-1]
        authors = {e["agent"].casefold() for e in events if e["role"] in ("implement", "fix")}
        reviewed = bool(authors) and last["agent"].casefold() not in authors
        changes = [e for e in events if e["role"] in ("implement", "fix")]
        implemented = bool(changes) and changes[-1]["status"] == "ok"
        accepted = last["status"] == "accepted" and reviewed and implemented
        labels = {}
        for key in ("suite", "cache"):
            values = {e.get(key) for e in events}
            labels[key] = values.pop() if len(values) == 1 else None
        tasks[task] = dict(**measurements(events), accepted=accepted, status=last["status"],
                           checks=last.get("checks", []), faults=last.get("faults", []),
                           clients=sorted({("implement" if e["role"] == "fix" else e["role"],
                                            e["agent"], e["model"]) for e in events}), **labels)
    count = sum(t["accepted"] for t in tasks.values())
    totals = measurements(rows)
    cost = totals["total_tokens"]
    return dict(**totals, accepted=count, not_accepted=len(tasks)-count, tasks=tasks,
                tokens_per_accepted=cost/count if count and cost is not None else None,
                agents=[dict(agent=a, model=m, **measurements(events)) for (a, m), events in sorted(agents.items())])


def compare(baseline, candidate, target=20):
    if not 0 <= target <= 100:
        raise ValueError("Usa un objetivo entre 0 y 100.")
    before, after = report(baseline), report(candidate)
    issues = []
    tasks, other = before["tasks"], after["tasks"]
    if set(tasks) != set(other):
        issues.append("Conjuntos de tareas diferentes")
    for key in sorted(set(tasks) & set(other)):
        old, new = tasks[key], other[key]
        for name in ("suite", "cache", "clients"):
            if not old[name] or old[name] != new[name]:
                issues.append(f"{key} · condiciones diferentes o desconocidas en {name}")
        if old["accepted"] and not new["accepted"]:
            issues.append(f"{key} · perdió la aceptación independiente")
        for name in ("checks", "faults"):
            if not old[name] or not set(old[name]).issubset(new[name]):
                issues.append(f"{key} · faltan evidencias en {name}")
    a, b = before["tokens_per_accepted"], after["tokens_per_accepted"]
    if not a or b is None:
        issues.append("Medición incompleta, referencia nula o ninguna tarea aceptada")
    reduction = None if issues else 100 * (1 - b/a)
    return dict(comparable=not issues, issues=issues, target_pct=target,
                savings_pct=None if reduction is None else round(reduction, 3),
                passed=reduction is not None and reduction + 1e-9 >= target,
                baseline=before, candidate=after)


def seeded_faults():
    """Casos negativos locales. Un control positivo evita contar un analizador averiado."""
    valid = "ok 1 - DEMO-R1 control\n1..1"
    quality.parse_tap(valid, ["DEMO-R1"])
    graph = [{"id": 1, "name": "base", "status": "pending"}]
    quality.verify_graph(graph)
    probes = {
        "missing_case": (quality.parse_tap, (valid, ["DEMO-R2"])),
        "skipped_case": (quality.parse_tap, (valid.replace("control", "control # SKIP"), ["DEMO-R1"])),
        "duplicate_case": (quality.parse_tap, ("ok 1 - DEMO-R1 a\nok 2 - DEMO-R1 b\n1..2", ["DEMO-R1"])),
        "dependency_cycle": (quality.verify_graph, ([dict(graph[0], depends_on=["base"])],)),
        "missing_dependency": (quality.verify_graph, ([dict(graph[0], depends_on=["unknown"])],)),
    }
    result = {}
    for name, (probe, args) in probes.items():
        try:
            probe(*args)
        except ValueError:
            result[name] = True
        else:
            result[name] = False
    return result


def benchmark(budgets=(800, 460)):
    if not 1 <= len(budgets) <= 6 or len(set(budgets)) != len(budgets) or not all(
            type(b) is int and 1 <= b <= 8192 for b in budgets):
        raise ValueError("Usa entre uno y seis presupuestos distintos de 1 a 8192.")
    faults = seeded_faults()
    trials = []
    for budget in budgets:
        samples = []
        with tempfile.TemporaryDirectory() as folder:
            for name in ("cooperativo", "creativo", "obby"):
                plan = scaffold.ROOT / "examples/plans" / (name + ".json")
                root = scaffold.create(Path(folder).resolve() / name, plan=plan)
                for number, feature in enumerate(quality.read(plan)["features"], 1):
                    key = f"RBX-{number:03d}"
                    case = {"plan": name, "task": key, "expected": len(feature["criteria"])}
                    try:
                        text = release.invoke(root, "brief", key, "--role", "spec", "--agent", "codex",
                                              "--offline", "--budget", str(budget))
                    except ValueError as exc:
                        if "Presupuesto insuficiente" not in str(exc):
                            raise
                        case.update(blocked=True, estimated_tokens=None, visible=0, intact=False)
                    else:
                        size = skill_router.tokens(text)
                        visible = sum(f"{key}-R{i}" in text and c["test"] in text and c["accept"] in text
                                      for i, c in enumerate(feature["criteria"], 1))
                        fields = [feature["goal"], *feature["depends_on"], *feature["files"]]
                        if (name, number) in (("cooperativo", 2), ("creativo", 1)):
                            fields.append("### seguridad")
                        case.update(blocked=False, estimated_tokens=size, visible=visible,
                                    intact=visible == case["expected"] and size <= budget and all(f in text for f in fields))
                    samples.append(case)
        delivered = [s for s in samples if not s["blocked"]]
        complete = len(delivered) == len(samples) == 9 and all(s["intact"] for s in samples)
        trials.append(dict(budget=budget, complete=complete, tasks=len(samples), blocked=len(samples)-len(delivered),
                           visible=sum(s["visible"] for s in samples), expected=sum(s["expected"] for s in samples),
                           estimated_tokens=sum(s["estimated_tokens"] for s in samples) if complete else None,
                           samples=samples))
    safe = all(faults.values()) and all(s["intact"] or s["blocked"] for t in trials for s in t["samples"])
    return dict(measurement="estimated_utf8_bytes_divided_by_four", trials=trials,
                seeded_faults=faults, passed=safe and trials[0]["complete"])


def run(args):
    if args.metric == "compare":
        data = compare(args.baseline, args.candidate, args.target)
    elif args.metric == "report":
        data = report(args.file)
    else:
        data = benchmark(args.budgets)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif args.metric == "benchmark":
        for trial in data["trials"]:
            print("Presupuesto", trial["budget"], "· tokens estimados", trial["estimated_tokens"] or "incompleto",
                  "· procedimientos", f"{trial['visible']}/{trial['expected']}", "· bloqueadas", trial["blocked"])
        print("Fallos detectados", sum(data["seeded_faults"].values()), "de", len(data["seeded_faults"]))
    elif args.metric == "compare":
        print("Ahorro porcentual", data["savings_pct"] if data["comparable"] else "no comparable")
        for issue in data["issues"]:
            print("-", issue)
        print("Objetivo", data["target_pct"], "% ·", "alcanzado" if data["passed"] else "no acreditado")
    else:
        cost = data["tokens_per_accepted"]
        print("Aceptadas", data["accepted"], "· sin aceptar", data["not_accepted"],
              "· rondas sin medición", data["unknown_calls"])
        print("Tokens por tarea aceptada", round(cost, 2) if cost is not None else "desconocido")
    if not data.get("passed", True):
        raise SystemExit(1)


def commands(sub):
    p = sub.add_parser("metrics", help="Medir costo por tarea aceptada y comprobar regresiones")
    p.set_defaults(handler=run)
    actions = p.add_subparsers(dest="metric", required=True)
    for action in ("report", "compare", "benchmark"):
        cmd = actions.add_parser(action)
        cmd.add_argument("--json", action="store_true")
        if action == "compare":
            cmd.add_argument("baseline", type=Path)
            cmd.add_argument("candidate", type=Path)
            cmd.add_argument("--target", type=float, default=20)
        elif action == "report":
            cmd.add_argument("file", type=Path)
        else:
            cmd.add_argument("--budgets", nargs="+", type=int, default=[800, 460])
