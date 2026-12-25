"""Selección local y composición de mecánicas por diseño. No ejecuta código proporcionado."""
import re

from . import audioplan as ap, gameplan as gp, opensource, skill_router, toolchain as tc

# Identificador público, nombre de módulo, intención, acciones, hito de sesión.
PACKS = {
    "plot": ("Plot", r"tycoons?|parcelas?|racks?|coloca\w*|cuadricula|grid|construccion libre|placement",
             ("build",), "Reclama una parcela y coloca un generador"),
    "inventory": ("Inventory", r"inventario\w*|mochilas?|equip\w*|fabric\w*|inventory|crafting|comercio|rpg",
                  ("craft", "trade"), "Reúne mineral y fabrica una herramienta"),
    "actors": ("Actors", r"npcs?|trabajador\w*|tecnicos?|patrulla\w*|mascotas?|pets?|enemigos?|drones?",
               (), "Pide al técnico que repare el faro"),
    "combat": ("Combat", r"jefes?|boss\w*|combate?|poderes?|habilidades|battle|lucha\w*",
               ("combat",), "Derrota al Centinela"),
    "story": ("Story", r"dialog\w*|convers\w*|decisiones|narrativ\w*|historias?|questline|rpg",
              ("dialogue",), "Alcanza un final de la historia"),
    "drive": ("Drive", r"condu\w*|vehicul\w*|coches?|carros?|racing|driving|automoviles?",
              ("drive",), "Conduce por los tres arcos en orden"),
    "dungeon": ("Dungeon", r"mazmorra\w*|dungeons?|laberinto\w*|procedural\w*|roguelike|maze",
                (), "Encuentra el núcleo del laberinto"),
}
AVAILABLE = ()
ROOT = tc.ROOT/"tools/gameplay"


def validate(value):
    if value == "auto":
        return value
    if (not isinstance(value, list) or any(not isinstance(k, str) or k not in PACKS for k in value)
            or len(set(value)) != len(value)):
        raise ValueError("Usa mechanics auto o una lista sin duplicados de "+", ".join(PACKS))
    return value


def recommended(spec):
    explicit = validate(spec.get("mechanics", "auto"))
    text = " ".join([spec["genre"], spec["brief"], spec["title"], *(g["label"] for g in spec["goals"])])
    natural = skill_router.normalize(text)
    positive = re.sub(r"\b(?:sin|excepto|without|no incluir|no) (?:usar |un |una |el |la )?\w+"
                      r"(?: (?:ni|y|or|and) \w+)*", "", natural)
    kinds = {g["kind"] for g in spec["goals"]}
    selected, reasons = [], {}
    for key, (_, pattern, actions, _) in PACKS.items():
        hit = re.search(r"\b(?:"+pattern+r")\b", positive)
        matches = sorted(kinds.intersection(actions))
        if explicit != "auto":
            if key not in explicit:
                continue
            why = "diseño"
        elif key == "story" and "story" in spec:
            why = "story"
        elif any(g.get("requires") == key for g in spec["goals"]):
            why = "requires"
        elif matches or hit:
            why = matches[0] if matches else hit[0]
        else:
            continue
        selected.append(key)
        reasons[key] = why
    if explicit != "auto":
        selected = list(explicit)
    return selected, reasons, positive+" "+" ".join(sorted(kinds))


def route(spec):
    keys, reasons, text = recommended(spec)
    libraries = opensource.select(text+" "+" ".join(keys), limit=3)
    candidates = [{k:r[k] for k in ("nombre","tipo","licencia","repo","commit","prueba")} for r in libraries]
    local = skill_router.select(dict(name="Roblox Luau "+text), budget=800)
    return dict(selected=keys, reasons=reasons, available=[k for k in keys if k in AVAILABLE],
                deferred=[k for k in keys if k not in AVAILABLE], candidates=candidates,
                skills=local["selected"], estimated_tokens=local["estimated_tokens"],
                external_installed=False, agents_sent=False)


def install(spec, out):
    plan = route(spec)
    ap.save(out/"mechanics.json", plan)
    return plan
