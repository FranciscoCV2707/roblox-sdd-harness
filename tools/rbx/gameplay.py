"""Selección local y composición de mecánicas por diseño. No ejecuta código proporcionado."""
import re

from . import audioplan as ap, gameplan as gp, opensource, skill_router, toolchain as tc

# Identificador público, nombre de módulo, intención, acciones, hito de sesión.
PACKS = {
    "plot": ("Plot", r"tycoons?|parcelas?|construir|construye|construction|base building|racks?|coloca\w*|cuadricula|grid|construccion libre|placement",
             ("build",), "Reclama una parcela y coloca un generador"),
    "inventory": ("Inventory", r"inventario\w*|mochilas?|equip\w*|fabric\w*|inventory|crafting|comercio|rpg",
                  ("craft", "trade"), "Reúne mineral y fabrica una herramienta"),
    "actors": ("Actors", r"npcs?|trabajador\w*|tecnicos?|patrulla\w*|mascotas?|pets?|workers?|companions?|enemigos?|drones?",
               (), "Pide al técnico que repare el faro"),
    "combat": ("Combat", r"jefes?|boss\w*|combate?|poderes?|habilidades|fighting|battle|lucha\w*",
               ("combat",), "Derrota al Centinela"),
    "story": ("Story", r"dialog\w*|convers\w*|decisiones|narrativ\w*|historias?|questline|rpg",
              ("dialogue",), "Alcanza un final de la historia"),
    "drive": ("Drive", r"condu\w*|vehicul\w*|coches?|carros?|carreras?|racing|driving|automoviles?",
              ("drive",), "Conduce por los tres arcos en orden"),
    "dungeon": ("Dungeon", r"mazmorra\w*|dungeons?|laberinto\w*|procedural\w*|roguelike|maze",
                (), "Encuentra el núcleo del laberinto"),
    "systems": ("Systems", r"circuito de oficios", (), "Completa las estaciones de tu especialidad"),
}
AVAILABLE = ('plot', 'inventory', 'actors', 'combat', 'story', 'drive', 'dungeon', 'systems')
TITLES = {"plot":"Parcelas", "actors":"Drones", "inventory":"Taller", "combat":"Centinela",
          "story":"Historia", "drive":"Circuito", "dungeon":"Laberinto","systems":"Desafíos"}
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
    text = " ".join(dict.fromkeys([spec["genre"], spec["brief"], spec["title"],
                                  *(g["label"] for g in spec["goals"])]))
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


def objectives(spec):
    modules, _, _ = recommended(spec)
    if not modules:
        raise ValueError("Define goals o elige al menos una actividad jugable en mechanics.")
    def title(key):
        if key=="systems":
            from .systems import NAMES
            return ("Completa " + ", ".join(spec["custom"]["name"] if m=="custom" and "custom" in spec else NAMES[m] for m in spec.get("circuits", ["defense"])))[:65]
        if key=="actors" and spec.get("hunt"):
            return "Recupera la radio junto al faro y vuelve al técnico"
        if key=="drive" and spec.get("laps"):
            return f"Completa {spec['laps']} vueltas por los tres arcos"
        return PACKS[key][3]
    return [dict(id="room-"+key, kind="quest", requires=key, label=title(key),
                 reward=50, line="Misión registrada · "+TITLES[key]) for key in modules]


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
    from . import worldkit
    plan = route(spec)
    selected = plan["available"]
    if selected:
        target = out/"src/server/Gameplay"
        from . import systems
        config = worldkit.normalize(spec)
        systems.configure(spec, config)
        config["activities"] = {key: PACKS[key][3] for key in selected}
        if spec.get("hunt"):
            config["activities"]["actors"]="Radio al fondo del recinto. Vuelve al técnico"
        if "story" in spec:
            config["story"] = spec["story"]
        tc.write(out/"src/shared/Config.luau", ("--!strict\nreturn "+worldkit._literal(config)+"\n").encode())
        lines = ["--!strict", "return {"]
        tc.write(target/"Hub.server.luau", gp.local(ROOT,"Hub.server.luau").read_bytes())
        for key in selected:
            module = PACKS[key][0]
            for name in (module,module+"Runtime"):
                file = name+".luau"
                tc.write(target/file, gp.local(ROOT,file).read_bytes())
            if key == "drive":
                tc.write(out/"src/client/DriveInput.client.luau", gp.local(ROOT,"DriveInput.client.luau").read_bytes())
            lines.append(f'\t{{key="{key}",title="{TITLES[key]}",runtime=require(script.Parent.{module}Runtime)}},')
            check = gp.local(ROOT,"check-"+module+".luau").read_text(encoding="utf-8")
            check = check.replace('require("./'+module+'")', 'require("../../src/server/Gameplay/'+module+'")')
            tc.write(out/"tests/luau"/("check-"+module+".luau"), check.encode())
        tc.write(target/"Index.luau", ("\n".join(lines+["}", ""])).encode())
    ap.save(out/"mechanics.json", plan)
    return plan
