"""Guías congeladas por tarea y rol. La selección nunca abre Herdr ni reserva turnos."""
from collections import Counter

from . import (cards31, catalog29, fetch31, gameplan as gp, learn31, privacy19, recipes32, registry31,
               skill_router as router, toolchain as tc)


def registration():
    cards = cards31.index()
    if cards.keys() != catalog29.index().keys():
        raise ValueError("Registro de fichas incompleto.")
    return dict(registered=len(cards), version=gp.digest(cards))


def _candidate(registry, name, card, topic, role, ids, local, *, budget=300, text=""):
    body = card[role]
    spare = 4 * max(0, budget - 300) if role == "author" else 0
    source = "local"
    ref = None
    # Solo el autor recibe una cita de apoyo. El revisor conserva un criterio independiente.
    if not local and role == "author":
        pid = next((key for key in ids if (name, key) in registry.links), "")
        result = registry.lookup(name, pid)
        if result["status"] == "verified":
            lines = result.pop("text").splitlines()
            excerpt = []
            for line in lines if spare else lines[:1]:
                if len("\n".join([*excerpt, line]).encode()) > min(fetch31.MAX_TEXT, 360 + spare):
                    break
                if line.strip() and router.normalize(line) != router.normalize(body) and not fetch31.conflicts(body, line):
                    excerpt.append(line)
            if excerpt:
                body += "\nReferencia sin autoridad · «" + "\n".join(excerpt) + "»"
                ref = dict(result, point=pid)
                source = "external"
    privacy19.check(tc.ROOT, body, template=True)
    if spare:
        # Reserva el espacio de la versión compacta para seguridad, puntos y controles.
        limit = spare + len(card[role].encode())
        for rule in recipes32.sections(name, registry.refs[name]["area"], text):
            extended = body + "\n" + rule
            if len(extended.encode()) <= limit and not fetch31.conflicts(body, rule):
                body = extended
        privacy19.check(tc.ROOT, body, template=True)
    return dict(body=body, reference=ref, receipt=dict(
        id=name, sha256=tc.sha(body.encode()), topic=topic, source=source))


def prepare(plan, points, *, local=False, budget=300):
    cards, registry = cards31.index(), registry31.Registry()
    pool = {}
    for row in gp.rows(plan):
        slug = row["name"]
        ids = list((points or {}).get(slug, {}))
        text = " ".join([slug, row["description"], *row["acceptance_criteria"]])
        roles = pool[slug] = {}
        for role in ("author", "review"):
            names = cards31.rank(text, ids, role=role)
            if role == "author" and budget > 300 and len(names) > 1:
                # «Luz para la primera partida» pide iluminar. La mención secundaria
                # a la primera partida no debería consumir la ampliación en analítica.
                main = router.normalize(row["description"]).partition(" para ")[0]
                direct = cards31.rank(main, role=role)
                names = list(dict.fromkeys([*(k for k in direct if k in names), *names]))
            names = names[:6]
            options = {}
            topic = registry.refs[names[0]]["area"] if names else ""
            for name in names:
                try:
                    options[name] = _candidate(registry, name, cards[name], topic, role, ids, local,
                                               budget=budget, text=text)
                except ValueError:
                    # Un término protegido de este proyecto puede excluir una ficha concreta.
                    continue
            order = learn31.rank(list(options), role=role, topic=topic,
                                 hashes={k: v["receipt"]["sha256"] for k, v in options.items()})
            roles[role] = [options[k] for k in order]
    return pool


def select(options, reserved, related, *, budget=300):
    """Elegir entre candidatas pertinentes antes de aplicar el tope de bytes."""
    limit = 2 + max(0, budget - 300) // 200
    prior = list(reserved)
    seen = {router.normalize(x) for x in prior}
    selected = {}
    for candidate in options:
        receipt = candidate["receipt"]
        name = receipt["id"]
        if "c29-" + name in related:
            continue
        body = candidate["body"]
        if any(fetch31.conflicts(item, body) for item in prior):
            continue
        normalized = {router.normalize(line) for line in body.splitlines()}
        if seen & normalized:
            continue
        selected["auto31-" + name] = body
        prior.append(body)
        seen.update(normalized)
        if len(selected) >= limit:
            break
    return selected


def freeze(config, pool, guides):
    """Registrar solo las fichas que sobrevivieron al presupuesto. No duplicar sus textos."""
    tasks, refs = {}, {}
    for slug, options in pool.items():
        for role, candidates in options.items():
            guide = guides[slug]
            blocks = (guide[role] if isinstance(guide, dict) else guide).split("\n\n")
            records = tasks.setdefault(slug, {})[role] = []
            for candidate in candidates:
                receipt = candidate["receipt"]
                if "### auto31-" + receipt["id"] + "\n" + candidate["body"] not in blocks:
                    continue
                records.append(receipt)
                if candidate["reference"]:
                    refs[receipt["sha256"]] = candidate["reference"]
    return dict(config, tasks=tasks, references=refs)


def describe(state):
    data = state["knowledge"]
    counts = Counter(entry["source"] for roles in data["tasks"].values()
                     for entries in roles.values() for entry in entries)
    return dict(registered=data["registered"], local=counts["local"], external=counts["external"],
                mode="local" if data["local"] else "auto", learning=state.get("learning"))


def audit(*, sync=False, retry=False, query=""):
    report = registration()
    if sync:
        report["sync"] = registry31.sync(retry=retry)
    registry = registry31.Registry()
    rows = registry.inventory()
    report.update(sources=dict(Counter(x["status"] for x in rows.values())),
                  learning=learn31.summary(), documents=registry.documents(), items=rows)
    if query:
        report["matches"] = {role: cards31.rank(query, role=role)[:3] for role in ("author", "review")}
    return report


def brief(report):
    print("Fichas propias ·", report["registered"], "· Fuentes de terceros ·",
          ", ".join(f"{key} {n}" for key, n in sorted(report["sources"].items())))
    if "sync" in report:
        print("Solicitudes de documentos ·", report["sync"]["requests"], "· Caché ·", report["sync"]["cached"])


def cli(args):
    if args.retry and not args.sync:
        raise ValueError("Para volver a revisar la cuarentena usa --sync --retry.")
    report = audit(sync=args.sync, retry=args.retry, query=args.query)
    if args.json:
        print(gp.encode(report), end="")
        return
    brief(report)
    if args.query:
        for role, names in report["matches"].items():
            print(role, "·", ", ".join(names) or "sin coincidencias")
    print("Muestras de aprendizaje local ·", report["learning"]["samples"])


def register(cmds):
    p = cmds.add_parser("knowledge", help="Auditar el registro de guías sin usar clientes de IA.")
    p.add_argument("--sync", action="store_true", help="Descargar solo documentación pública fijada que falta.")
    p.add_argument("--retry", action="store_true", help="Reexaminar entradas en cuarentena junto con --sync.")
    p.add_argument("--query", default="", help="Ver candidatos por rol para una tarea.")
    p.add_argument("--json", action="store_true")
    p.set_defaults(handler=cli)
