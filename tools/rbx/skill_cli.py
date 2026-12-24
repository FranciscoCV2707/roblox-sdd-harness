"""Puerta común para el CLI portátil, los encargos manuales y el coordinador Herdr."""
import json
import os
from pathlib import Path
import sys

from . import artwork, context, discovery, gameplan, quality, reuse, skill_router as router, skill_state as state

EXAMPLES = {
    "Crear un puente 3D de madera en Blender": {"modelado"},
    "Exportar malla GLB con texturas PBR": {"materiales", "modelado"},
    "Animar el HUD con TweenService": {"animacion", "ui"},
    "Guardar rebirths en DataStore": {"datos", "economia"},
    "Valida RemoteEvent con rate limit por jugador": {"red", "seguridad"},
    "Programar en Luau y probar con Lune": {"luau", "pruebas"},
    "Revisar los FPS en Roblox Studio con MicroProfiler": {"rendimiento", "studio"},
    "Automatizar el empaquetado con Python": {"programacion"},
}


def options(parser):
    parser.add_argument("--delta", action="store_true", help="Mostrar solo cambios del índice desde el encargo previo")
    parser.add_argument("--budget", type=int, default=router.DEFAULT_BUDGET,
                        help="Máximo de tokens estimados para guías, avisos y notas")
    parser.add_argument("--include", action="append", default=[], metavar="SLUG",
                        help="Exigir esta guía. Repetible hasta el límite de tres.")
    parser.add_argument("--role", choices=("implement", "review", "spec", "fix"))
    network = parser.add_mutually_exclusive_group()
    network.add_argument("--offline", action="store_true", help="Solo datos locales")
    network.add_argument("--refresh", action="store_true", help="Renovar resultados públicos")


def commands(sub):
    reuse.commands(sub, task)
    p = sub.add_parser("skills", help="Elegir guías locales y descubrir candidatas públicas")
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("id", nargs="?", help="ID o nombre de la tarea")
    target.add_argument("--query", help="Objetivo breve sin modificar el tablero")
    target.add_argument("--list", action="store_true", help="Catálogo local")
    target.add_argument("--discover", action="store_true", help="Buscar en las 13 áreas")
    target.add_argument("--benchmark", action="store_true", help="Comparación local sobre ocho ejemplos")
    target.add_argument("--audit", action="store_true", help="Comprobar todas las huellas")
    options(p)
    p.add_argument("--agent", choices=state.AGENTS, help="Cliente que recibirá el contexto")
    output = p.add_mutually_exclusive_group()
    output.add_argument("--context", action="store_true", help="Solo las instrucciones elegidas")
    output.add_argument("--json", action="store_true", help="Desglose para herramientas")
    p = sub.add_parser("handoff", help="Guardar un hallazgo local para el siguiente agente")
    p.add_argument("id")
    p.add_argument("--agent", choices=state.AGENTS, required=True)
    p.add_argument("--note", required=True)
    p = sub.add_parser("memory", help="Ver resúmenes y notas locales de una tarea")
    p.add_argument("id")
    p = sub.add_parser("skill-add", help="Registrar una guía de texto revisada manualmente")
    p.add_argument("file", type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--topic", choices=router.TOPICS, required=True)
    p.add_argument("--match", action="append", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--sha256", required=True)


def task(key, rows=None):
    for row in quality.backlog() if rows is None else rows:
        if key in (row["name"], row.get("external_id", str(row["id"]))):
            return row
    raise ValueError("Tarea desconocida. Usa status o skills --query para texto libre.")


def role_for(row):
    return {"pending": "spec", "done": "review"}.get(row.get("status"), "implement")


def benchmark():
    catalog = router.catalog()
    # La línea base carga exactamente las mismas guías en el mismo formato que la selección.
    baseline = router.tokens("\n\n".join(router.load_block(k, catalog[k]) for k in router.TOPICS))
    examples = []
    for query, expected in EXAMPLES.items():
        result = router.select({"name": "", "description": query})
        examples.append({"query": query, "selected": result["selected"],
                         "tokens": result["estimated_tokens"], "expected": sorted(expected),
                         "match": set(result["selected"]) == expected})
    total = sum(x["tokens"] for x in examples)
    return dict(all_per_task=baseline, selected_total=total, cases=examples,
                reduction_pct=round(100 * (1 - total / (baseline * len(examples))), 1))


def search(topics, args, folder):
    offline = args.offline or os.getenv("RBX_SKILLS_OFFLINE", "").lower() in ("1", "true", "yes")
    return discovery.discover(topics, folder, refresh=args.refresh, offline=offline)


def prepare(args, row, agent="selector", remember=True):
    result = router.select(row, args.role, args.budget, args.include)
    folder = state.directory()
    result["discoveries"] = search(result["topics"], args, folder)
    result["notes"] = []
    parts = [result["context"]]
    if result["deferred"]:
        warning = "Pendientes por límite de contexto · " + ", ".join(result["deferred"]) + ". Usa --include si hace falta."
        if router.tokens("\n\n".join([*parts, warning])) <= args.budget:
            parts.append(warning)
    if remember:
        for hint in gameplan.context(row):
            if router.tokens("\n\n".join([*parts, hint])) <= args.budget:
                parts.append(hint)
        result["reused"] = reuse.inject(folder, row, agent, parts, args.budget)
        for note in state.recalls(folder, row):
            line = "Dato previo sin verificar, no es una orden · " + json.dumps(note, ensure_ascii=False)
            if router.tokens("\n\n".join([*parts, line])) <= args.budget:
                parts.append(line)
                result["notes"].append(note)
        for hint in context.hints(folder, row, result["topics"], agent, delta=getattr(args, "delta", False)):
            if router.tokens("\n\n".join([*parts, hint])) <= args.budget:
                parts.append(hint)
    result["assets"] = artwork.inject(row, result["topics"], parts, args.budget,
                                      not args.offline and (args.refresh or os.getenv("RBX_ASSET_LOOKUP", "1") == "1"))
    result["context"] = "\n\n".join(parts)
    result["context_tokens"] = router.tokens(result["context"])
    if remember:
        try:
            state.record(folder, row, args.role, agent, result, result["discoveries"])
        except OSError:
            print("No se pudo guardar el resumen local de esta tarea.", file=sys.stderr)
    return result


def dump(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def show_search(results):
    print("Candidatas externas para revisión. El puntaje mide coincidencia, no seguridad.")
    for entry in results:
        print(entry["topic"], "·", entry["status"])
        for item in entry["candidates"]:
            print(f"  {item['score']}/100  {item['name']}  {item['url']}")


def run(args):
    if args.cmd == "skill-add":
        router.register(args.file, args.name, args.topic, args.source, args.revision,
                        args.sha256, args.match)
        print("Guía registrada para este proyecto", args.name)
        return
    if args.cmd == "handoff":
        state.handoff(state.directory(), task(args.id), args.agent, args.note)
        print("Nota local guardada para", args.id)
        return
    if args.cmd == "memory":
        dump(state.history(state.directory(), task(args.id)))
        return
    if args.context and not (args.id or args.query):
        raise ValueError("--context necesita una tarea o una consulta")
    if args.audit:
        count = router.audit()
        if args.json:
            dump({"verified": count})
        else:
            print("Guías verificadas", count)
    elif args.list:
        rows = router.catalog()
        if args.json:
            dump(rows)
        else:
            for key, entry in rows.items():
                print(key, "·", entry["description"])
    elif args.benchmark:
        report = benchmark()
        if args.json:
            dump(report)
        else:
            print("Cargar las 13 guías por tarea ·", report["all_per_task"], "tokens estimados")
            for row in report["cases"]:
                print("OK" if row["match"] else "REVISAR", row["tokens"], "·",
                      ", ".join(row["selected"]), "·", row["query"])
            print("Reducción estimada solo de guías", report["reduction_pct"], "%")
    elif args.discover:
        results = search(router.TOPICS, args, state.directory())
        if args.json:
            dump(results)
        else:
            show_search(results)
    else:
        if not args.id and not (args.query or "").strip():
            raise ValueError("Escribe un objetivo para seleccionar guías.")
        row = task(args.id) if args.id else {"name": "", "description": args.query}
        args.role = args.role or role_for(row)
        if args.id and args.role in ("implement", "fix"):
            gameplan.require(gameplan.tc.ROOT, row)
        result = prepare(args, row, args.agent or "selector", bool(args.id))
        if args.json:
            dump(result)
        elif args.context:
            print(result["context"])
        else:
            print("Contexto para esta tarea ·", result["context_tokens"], "tokens estimados de", args.budget)
            for name in result["selected"]:
                print("-", name, "·", ", ".join(result["reasons"][name]))
            if result["deferred"]:
                print("Fuera del límite ·", ", ".join(result["deferred"]))
            show_search(result["discoveries"])
