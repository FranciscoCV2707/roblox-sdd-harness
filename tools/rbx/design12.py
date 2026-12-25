"""Intenciones de diseño locales. Nunca evaluar el contenido de un pliego como código."""
import re
from . import skill_router, gameplan as gp

GENRES = {
    "Defensa": r"tower defense|defensa de torres|oleadas?",
    "Terror": r"terror|horror|monstruos?|espeluznante",
    "Carreras": r"carreras?|karts?|racing",
    "Industria": r"tycoon|fabrica industrial|linea de produccion",
    "Supervivencia": r"survival|supervivencia|sobrevivir",
    "Granja": r"granja|siembra|cultiv\w*|farm\w*",
    "Exploración": r"mazmorras?|dungeon|exploracion",
    "Rol": r"rpg|facciones|reputacion",
}
NEEDS = {
    "defense": r"tower defense|defensa de torres|oleadas?",
    "hunt": r"monstruo\w*|terror|horror|persecucion",
    "race": r"vueltas?|laps?|karts?|mejora\w* de motor",
    "farm": r"granja|siembra|cultiv\w*|farm\w*",
    "fish": r"pesca\w*|fishing",
    "mine": r"miner[ií]a|minar|mining",
    "survive": r"supervivencia|survival|hambre",
    "faction": r"facciones|faccion|reputacion",
    "talent": r"arbol de habilidades|talentos?|skill tree",
    "pet": r"criar mascotas|entrenar mascotas|crianza",
    "duel": r"cuerpo a cuerpo|a distancia|melee|arqueria",
    "factory": r"(?:generador|energia|electricidad).*\b(?:taller|fabrica)|linea de produccion",
    "sandbox": r"construccion libre|construir libremente",
}
NUMBERS = ("cero", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez")


def clean(text):
    return re.sub(r"\b(?:sin|excepto|no incluir|without|no) (?:usar |un |una |el |la )?\w+(?: (?:ni|y|or|and) \w+)*",
                  "", skill_router.normalize(text))


def match(text, pattern):
    return bool(re.search(r"\b(?:"+pattern+r")\b", text))


def requests(text):
    return [k for k, pattern in NEEDS.items() if match(clean(text), pattern)]


def quantity(text, noun, default, limit):
    found = re.search(r"\b([0-9]+|"+"|".join(NUMBERS)+r") (?:"+noun+r")\b", text)
    if not found:
        return default
    n = found[1]
    count = int(n) if n.isdigit() else NUMBERS.index(n)
    if not 1 <= count <= limit:
        raise ValueError(f"La cantidad para {found[0]} excede el intervalo 1–{limit}.")
    return count


def outline(text):
    s = clean(text)
    coop = match(s, "cooperativ[oa]|coop|co op")
    return dict(genre=next((k for k, v in GENRES.items() if match(s, v)), "Personalizado"),
                cooperative=coop, players=quantity(s, "jugadores?|players?", 4 if coop else 1, 16),
                persistence=match(s, r"guardar|guardado|persistente|persistencia|save game"),
                monetization="cosmetics" if match(s, "cosmeticos|tienda de skins") else "free")


def contract(spec, route, warnings):
    goals = spec["goals"]
    mapped=set(spec.get("circuits",[]))
    if spec.get("hunt"):
        mapped.add("hunt")
    if "laps" in spec:
        mapped.add("race")
    pending = [m for m in requests(spec["brief"]) if m not in mapped]
    if "sandbox" in mapped:
        pending.append("Edición libre fuera de las piezas guiadas")
    if "talent" in mapped or "faction" in mapped:
        pending.append("Especialización y relaciones entre ramas")
    pending.extend(w for w in warnings if w.startswith("Sin acción"))
    jobs = [dict(id="DES-"+gp.digest(item)[:10], requirement=item, approved=False,
                 task="Implementar en un módulo de servidor aislado con interfaz de cliente.",
                 tests=["Rechazar una acción inválida sin mutar el estado", "Verificar el resultado en Studio"])
            for item in dict.fromkeys(pending)]
    return dict(genre=spec["genre"], devices=["desktop","touch","gamepad"],
                art=dict(theme=spec["theme"],palette=spec["palette"],music=spec["music"]),
                players=spec["players"], cooperative=spec["cooperative"], save=spec["persistence"],
                offers=spec["monetization"], review=bool(warnings or pending), tasks=jobs,
                systems=route["selected"],
                acceptance=[dict(goal=g["id"], action=g["label"], count=g["count"],
                                 requires=g.get("requires",""), before=goals[i-1]["id"] if i else None,
                                 reward=g["reward"], test="Validar en servidor y repetir fuera de orden")
                            for i,g in enumerate(goals)],
                win=goals[-1]["id"], max_score=sum(g["reward"] for g in goals),
                assumptions=["Confirmar derrota, controles y alcance en el diseño"] if warnings else [])
