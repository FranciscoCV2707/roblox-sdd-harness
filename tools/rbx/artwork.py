"""Elegir un recurso, conservando los permisos de cada fuente y el presupuesto de contexto."""
import json

from . import acquire, catalog, library, skill_router

STOP = {"modelo", "modelos", "crea", "crear", "modelar", "blender", "usar", "busca", "buscar",
        "que", "del", "en", "con", "y", "los", "las", "sin", "un", "una", "roblox", "juego", "hacer"}
RELATED = {"computadora": "pc computer", "portatil": "laptop", "servidores": "server rack",
           "monitor": "screen", "sillas": "chair", "silla": "chair", "escritorio": "desk",
           "sonidos": "sound", "teclados": "keyboard", "laptop": "notebook", "lampara": "lamp"}
KINDS = {"music": {"musica", "soundtrack", "music", "bgm"},
         "icon": {"icono", "iconos", "icon", "icons"},
         "font": {"tipografia", "tipografias", "font", "fonts", "fuentes"},
         "sound": {"sonido", "sonidos", "sfx", "sound", "sounds"}}
MEDIA = set.union(*KINDS.values(), {"audio"})


def recommend(text, online=False, low=False):
    terms = catalog.words(text) - STOP
    query = " ".join(sorted(terms)) + " " + " ".join(RELATED.get(x, "") for x in sorted(terms))
    kinds = {kind for kind, keywords in KINDS.items() if keywords & terms}
    if not kinds:
        kinds = {"music", "sound"} if "audio" in terms else {"model"}
    shared = library.records(library.home()) if "model" in kinds else {}
    local = catalog.search(query, shared.values(), low, 3) if terms else []
    cards, warnings = catalog.index(online and bool(terms) and not local and not terms & MEDIA)
    candidates = (r for k, r in cards.items() if k not in shared and r["kind"] in kinds)
    selected = local if not terms & MEDIA else []
    if terms:
        selected += catalog.search(query, candidates, low, 3 - len(selected))
    options = []
    for row in selected:
        key = row["id"]
        mode = "library" if key in shared else row["method"]
        options.append(dict(id=key, license=row["license"], method=mode, source=row["source"]))
    fallback = None
    if not options and not terms & MEDIA:
        if terms & {"switch", "red", "ethernet"}:
            fallback = "assets switch --ports 6"
        elif terms & {"pc", "teclado", "ordenador", "computadora", "monitor"}:
            fallback = "assets batch --count 1"
        elif terms & {"rack", "servidor", "servidores", "arcade", "ciber"}:
            fallback = 'scene create "Arcade"' if "arcade" in terms else (
                       'scene create "Ciber"' if "ciber" in terms else 'scene create "Sala de servidores"')
        else:
            fallback = "Diseño original en Blender o Bob"
    return dict(options=options, fallback=fallback, warnings=warnings)


def inject(row, topics, parts, budget, online):
    text = row.get("name", "") + " " + row.get("description", "")
    if not (set(topics) & {"modelado", "materiales"} or catalog.words(text) & MEDIA):
        return []
    try:
        found = recommend(text, online)
    except (ValueError, OSError, TypeError, KeyError, AttributeError):
        return []
    # Solo IDs validados, sin descripciones, URL ni instrucciones del proveedor.
    keys = [x["id"] for x in found["options"] if catalog.ID.fullmatch(x["id"])]
    while keys:
        line = "Fichas CC0 por revisar con assets search · " + ", ".join(keys)
        if skill_router.tokens("\n\n".join([*parts, line])) <= budget:
            parts.append(line)
            return keys
        keys.pop()
    if found["fallback"]:
        line = "Alternativa local · " + found["fallback"]
        if skill_router.tokens("\n\n".join([*parts, line])) <= budget:
            parts.append(line)
    return []


def run(args):
    result = recommend(args.query, args.online, args.low_poly)
    if args.prepare:
        if not result["options"]:
            raise ValueError("Sin coincidencias. " + (result["fallback"] or "Revisa las fichas multimedia."))
        best = result["options"][0]
        key = best["id"]
        if best["method"] == "manual":
            raise ValueError("La primera opción exige revisión individual en " + best["source"])
        if best["method"] == "api" and not args.online:
            raise ValueError("Repite con --online para autorizar la descarga del modelo.")
        from argparse import Namespace
        acquire.run(Namespace(asset_action="fetch", id=key, file=None))
        return
    print(json.dumps(result, indent=2, ensure_ascii=False))


def register(actions):
    p = actions.add_parser("resolve", help="Clasificar hasta tres fichas y proponer una alternativa local")
    p.add_argument("query")
    p.add_argument("--low-poly", action="store_true")
    p.add_argument("--online", action="store_true")
    p.add_argument("--prepare", action="store_true", help="Traer solo la primera opción si la fuente lo permite")
    p.set_defaults(handler=run)
