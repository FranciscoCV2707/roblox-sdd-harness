"""Objetivos declarativos con prueba exhaustiva de solvencia por ronda."""
import json

from . import art, skill_state, uiexternal


def validate(rules):
    if (not isinstance(rules, dict) or set(rules) != {"shared", "resetSeconds", "steps"}
            or type(rules["shared"]) is not bool or type(rules["resetSeconds"]) is not int
            or rules["resetSeconds"] != 8 or not isinstance(rules["steps"], list)
            or not 3 <= len(rules["steps"]) <= 16):
        raise ValueError("Usa de 3 a 16 objetivos, shared booleano y resetSeconds de 8.")
    labels = set()
    for i, step in enumerate(rules["steps"], 1):
        if not isinstance(step, dict) or set(step) != {"label", "requires", "cost", "grant", "points"}:
            raise ValueError(f"Campos ausentes o desconocidos en el objetivo {i}.")
        label = step["label"]
        if (not isinstance(label, str) or not 1 <= len(label) <= 40 or not label.isprintable()
                or label != label.strip() or label.casefold() in labels or skill_state.SENSITIVE.search(label)):
            raise ValueError(f"Usa un nombre breve, único y sin secretos para el objetivo {i}.")
        labels.add(label.casefold())
        deps = step["requires"]
        if (not isinstance(deps, list) or len(deps) >= i
                or any(type(n) is not int or not 1 <= n < i for n in deps) or len(set(deps)) != len(deps)):
            raise ValueError(f"El objetivo {i} solo puede pedir objetivos anteriores sin repetirlos.")
        for key in ("cost", "grant", "points"):
            if type(step[key]) is not int or not 0 <= step[key] <= 999:
                raise ValueError(f"Objetivo {i} · {key} debe ser un entero de 0 a 999.")
    return rules


def analyze(rules):
    """Con acciones únicas, el saldo depende del conjunto de metas, nunca del orden."""
    steps = validate(rules)["steps"]
    last = (1 << len(steps)) - 1
    actions = [(1 << i, sum(1 << (j - 1) for j in s["requires"]), s["cost"], s["grant"])
               for i, s in enumerate(steps)]
    balances = [None] * (last + 1)
    balances[0] = 0
    states = edges = 0
    for mask, balance in enumerate(balances):
        if balance is None:
            continue
        states += 1
        if mask == last:
            break
        moved = False
        for bit, needs, cost, grant in actions:
            if mask & bit or mask & needs != needs or cost > balance:
                continue
            balances[mask | bit] = balance - cost + grant
            moved = True
            edges += 1
        if not moved:
            done = [n for n in range(1, len(steps) + 1) if mask & (1 << (n - 1))]
            raise ValueError(f"Partida bloqueada con objetivos {done} y saldo {balance}. Revisa costes y requisitos.")
    return dict(passed=True, count=len(steps), shared=rules["shared"], reachable=states, transitions=edges,
                balance=balances[last], score=sum(s["points"] for s in steps))


def trace(rules, order):
    """Devuelve el estado esperado después de cada paso de un recorrido completo."""
    steps = rules["steps"]
    if (not isinstance(order, list) or any(type(j) is not int for j in order)
            or sorted(order) != list(range(1, len(steps) + 1))):
        raise ValueError("La ruta debe completar cada objetivo exactamente una vez.")
    done = set()
    states = [dict(mask=0, score=0, balance=0)]
    for index in order:
        s = steps[index - 1]
        prev = states[-1]
        if not done.issuperset(s["requires"]) or prev["balance"] < s["cost"]:
            raise ValueError(f"El objetivo {index} aún está bloqueado en la ruta de prueba.")
        done.add(index)
        states.append(dict(mask=prev["mask"] | (1 << (index - 1)), score=prev["score"] + s["points"],
                           balance=prev["balance"] + s["grant"] - s["cost"]))
    return states


def load(relative):
    path = art.local(relative)
    if path.stat().st_size > 32768:
        raise ValueError("El archivo de objetivos excede 32 KiB.")
    return uiexternal.document(path)


def options(cmds):
    p = cmds.add_parser("mechanics", help="Comprobar todos los órdenes de gasto y desbloqueo de una ronda")
    p.add_argument("file")
    p.add_argument("--order", type=int, nargs="+", help="Probar un recorrido concreto")
    p.set_defaults(handler=run)


def run(args):
    rules = load(args.file)
    result = analyze(rules)
    if args.order:
        result["trace"] = trace(rules, args.order)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def literal(rules, indent=""):
    """Solo las etiquetas validadas se interpolan como cadenas entre comillas."""
    validate(rules)
    out = ["{", "\tshared = " + json.dumps(rules["shared"]) + ",", "\tresetSeconds = 8,", "\tsteps = {"]
    for step in rules["steps"]:
        deps = ", ".join(map(str, step["requires"]))
        deps = "{ " + deps + " }" if deps else "{}"
        out.extend(["\t\t{", "\t\t\tlabel = " + json.dumps(step["label"], ensure_ascii=False) + ",",
                    "\t\t\trequires = " + deps + ","])
        for key in ("cost", "grant", "points"):
            out.append(f"\t\t\t{key} = {step[key]},")
        out.append("\t\t},")
    out.extend(["\t},", "}"])
    return ("\n" + indent).join(out)
