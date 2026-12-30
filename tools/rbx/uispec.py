"""Contrato de pantalla y catálogo nativo. Las frases se interpretan mediante reglas locales."""
import re
import unicodedata
from . import gameplan as gp, uiicons

COLORS = ("bg", "panel", "text", "muted", "accent", "onAccent")
THEMES = {k: dict(zip(COLORS, ["#"+v for v in values.split()])) for k, values in {
    "laguna": "08181D 113137 F4FAF5 B7D5CF 78EDBF 08282B",
    "orbita": "080E29 17214A F6F8FF BFCBF9 FFBC62 261837",
    "bosque": "12231C 22382A FFFBED D4E5BB E7EF8F 242C15",
    "tinta": "1A111D 362137 FFF6F9 EBCBDF FF98B2 2A0F1E",
    "bruma": "1E2541 F1F3FF 17204E 43547C 354BCA FFFFFF",
    "arena": "342618 FCF3D9 43291D 6D4A36 953517 FFF9ED",
    "arcade": "100B24 281A46 F9F6FF DAC6FC 6FE5FF 161338",
    "noche": "080A10 1C1D22 F9F9FA CACBD0 FFC33F 181A1B",
    "fosforo": "030E14 071F25 E8FFF4 9CC9BF 76F6AA 06251C",
    "capital": "0A2436 11344C F2FAFF C1D6E0 FFCD63 243345",
    "canela": "431F14 FFF2D8 3A221A 744438 A12E21 FFF9EB",
}.items()}

# Nombre visible, icono y frase para iniciar una conversación de diseño.
PAGES = {
    "menu": ("Menú principal", "home", "Elige tu siguiente paso."),
    "hud": ("En partida", "play", ""),
    "inventory": ("Inventario", "bag", "Selecciona un objeto para ver sus detalles."),
    "shop": ("Tienda", "shop", "Revisa los detalles antes de elegir."),
    "settings": ("Ajustes", "gear", "Adapta los controles a tu forma de jugar."),
    "rewards": ("Recompensas", "gift", "Consulta el avance de esta semana."),
    "pass": ("Pase de temporada", "star", "Avanza jugando y revisa los premios."),
    "pets": ("Compañeros", "heart", "Elige quién te acompañará en la aventura."),
    "quests": ("Misiones", "quest", "Sigue un objetivo durante la partida."),
    "map": ("Mapa", "map", "Selecciona una zona para marcarla."),
    "results": ("Resultados", "trophy", "Tu resumen de la última ronda."),
    "pause": ("Pausa", "pause", "Este menú no detiene la partida en el servidor."),
}
WORDS = {
    "menu": "menu|inicio|principal", "hud": "hud|vida|health|energia|marcador",
    "inventory": "inventario|inventory|mochila|bag", "shop": "tienda|shop|store|catalogo",
    "settings": "ajustes|settings|configuracion|opciones", "rewards": "regalos?|recompensas?|rewards?|diarias?",
    "pass": "pase|pass|battlepass", "pets": "mascotas?|pets?|companeros?",
    "quests": "misiones?|mision|quests?|objetivos?", "map": "mapa|map",
    "results": "resultados?|results?|victoria|ranking", "pause": "pausa|pause",
}


def identifier(value):
    if (not isinstance(value, str) or not re.fullmatch("[a-z][a-z0-9-]{0,39}", value)
            or gp.RESERVED.match(value)):
        raise ValueError("Usa un identificador de hasta 40 caracteres en minúsculas, números y guiones.")
    return value


def _string(text, limit, blank=False):
    if (not isinstance(text, str) or (not blank and not text.strip()) or not text.isprintable()
            or len(text) > limit or text != text.strip()):
        raise ValueError(f"Revisa los textos visibles, espacios y longitud máxima de {limit} caracteres.")


def _shape(data, required, optional=()):
    if not isinstance(data, dict) or set(data) - set(required) - set(optional) or set(required) - set(data):
        raise ValueError("Campos ausentes o inesperados en UI. Revisa el contrato de docs/ui.md.")


LAYOUTS = ("panel","hud","grid","split","radial","rail","track","map","dialogue","tree","carousel","hotbar")
LIMITS = dict(radius=(0,24), gap=(4,16), stroke=(0,4), motion=(0,400))


def style_tokens(style):
    from .uidirection import FAMILIES, FIELDS
    _shape(style, ("family", *FIELDS))
    if (not isinstance(style["family"],str) or style["family"] not in FAMILIES or style["font"] not in [x[1] for x in FAMILIES.values()]
            or style["density"] not in ("compact","regular","roomy")):
        raise ValueError("Revisa familia, tipografía y densidad.")
    for key,(lo,hi) in LIMITS.items():
        if type(style[key]) is not int or not lo <= style[key] <= hi:
            raise ValueError(f"El valor de {key} debe ser entero entre {lo} y {hi}.")
    return style


def validate(spec):
    if not isinstance(spec, dict) or type(spec.get("schema")) is not int or spec["schema"] not in (1,2):
        raise ValueError("Usa el formato de interfaz 1 o 2.")
    modern = spec["schema"] == 2
    fields = ("schema", "id", "title", "theme", "start", "screens")
    _shape(spec, fields + (("style",) if modern else ()), ("forgeIcons",) if modern else ())
    if modern:
        style_tokens(spec["style"])
    identifier(spec["id"])
    identifier(spec["start"])
    _string(spec["title"], 40)
    _shape(spec["theme"], COLORS)
    if any(not isinstance(x, str) or not re.fullmatch("#[0-9a-fA-F]{6}", x) for x in spec["theme"].values()):
        raise ValueError("Usa colores #RRGGBB.")
    pages = spec["screens"]
    if not isinstance(pages, list) or not 1 <= len(pages) <= 12:
        raise ValueError("Usa entre 1 y 12 pantallas.")
    graph = {}
    for page in pages:
        _shape(page, ("id", "title", "subtitle", "layout", "items"))
        _string(page["title"], 40)
        _string(page["subtitle"], 100, True)
        key = identifier(page["id"])
        if key in graph or page["layout"] not in (LAYOUTS if modern else ("panel", "hud")):
            raise ValueError("Pantalla duplicada o layout inválido.")
        items = page["items"]
        if not isinstance(items, list) or not 1 <= len(items) <= 24:
            raise ValueError("Se necesitan de 1 a 24 componentes por pantalla.")
        graph[key] = set()
        seen = set()
        for item in items:
            _shape(item, ("id", "kind", "text"), ("icon", "to", "action", "value", "primary"))
            if identifier(item["id"]) in seen:
                raise ValueError("Componente duplicado en " + key)
            seen.add(item["id"])
            _string(item["text"], 48)
            if "icon" in item and (not isinstance(item["icon"], str) or item["icon"] not in uiicons.NAMES):
                raise ValueError("Icono desconocido en " + key)
            kind = item["kind"]
            if kind == "button":
                if ("action" in item) == ("to" in item) or "value" in item or type(item.get("primary", False)) is not bool:
                    raise ValueError("Cada botón necesita un destino o una acción, solo uno.")
                if "to" in item:
                    graph[key].add(identifier(item["to"]))
                else:
                    identifier(item["action"])
            else:
                extra = set(item) - {"id", "text", "icon", "kind"}
                if kind == "toggle" and extra == {"action", "value"} and type(item["value"]) is bool:
                    identifier(item["action"])
                elif kind == "meter" and extra == {"value"} and type(item["value"]) in (float, int) and 0 <= item["value"] <= 1:
                    pass
                elif kind != "label" or extra:
                    raise ValueError("Revisa tipo, valor y acción de " + item["id"])
    if "forgeIcons" in spec:
        from . import forgeui
        forgeui.validate(spec)
    start = spec["start"]
    if start not in graph or any(target not in graph for links in graph.values() for target in links):
        raise ValueError("Pantalla de inicio o destino inexistente.")
    reached, pending = set(), [start]
    while pending:
        page = pending.pop()
        if page not in reached:
            reached.add(page)
            pending.extend(graph[page] - reached)
    if reached != set(graph):
        raise ValueError("Pantallas inaccesibles desde el inicio · " + ", ".join(sorted(set(graph) - reached)))
    return spec


def infer(prompt):
    phrase = unicodedata.normalize("NFKD", prompt.lower()).encode("ascii", "ignore").decode()
    pages = [k for k, v in WORDS.items() if re.search(r"\b(?:"+v+r")\b", phrase)]
    style = next((k for k in THEMES if re.search(r"\b"+k+r"\b", phrase)), None)
    if not style:
        for k, words in (("arcade", "retro|pixel|neon"), ("orbita", "espacio|naves|espacial"),
                         ("bosque", "naturaleza|forest|selva"), ("noche", "oscuro|terror|horror"),
                         ("bruma", "claro|light"), ("arena", "desierto|oeste")):
            if re.search(r"\b(?:"+words+r")\b", phrase):
                style = k
                break
    return pages, style or "laguna"


def generate(key, title, prompt="", screens=None, theme=None):
    detected, palette = infer(prompt)
    selected = list(dict.fromkeys(screens or detected or ["menu", "hud", "inventory", "settings"]))
    if any(x not in PAGES for x in selected):
        raise ValueError("Pantalla desconocida.")
    if len(selected) > 1:
        selected = ["menu"]+[k for k in selected if k != "menu"]
    if selected == ["menu"]:
        selected += ["hud", "settings"]

    def item(key, kind, text, icon, **options):
        return dict(id=key, kind=kind, text=text, icon=icon, **options)

    def action(key, text, icon):
        return item(key, "button", text, icon, action=key)

    def link(dest, primary=False):
        label, icon, _ = PAGES[dest]
        return item("go-"+dest, "button", "Jugar" if dest == "hud" else label,
                    icon, to=dest, primary=primary)

    page_items = {
        "hud": [item("health", "meter", "Salud · 80 / 100", "heart", value=.8),
                item("energy", "meter", "Energía · 65 / 100", "bolt", value=.65)],
        "inventory": [item("capacity", "meter", "Espacios · 6 / 12", "bag", value=.5),
                      action("inspect-key", "Llave del observatorio", "lock"),
                      action("inspect-map", "Mapa plegado", "map")],
        "shop": [item("balance", "label", "Saldo · 250 fichas", "coin"),
                 action("details-trail", "Ver estela solar", "star"), action("details-pack", "Ver mochila", "bag")],
        "settings": [item("effects", "toggle", "Efectos de sonido", "sound", action="effects", value=True),
                     item("motion", "toggle", "Reducir movimiento", "bolt", action="motion", value=False),
                     item("chat", "toggle", "Mostrar avisos", "chat", action="notices", value=True)],
        "rewards": [item("week", "meter", "Semana · Día 3 de 7", "calendar", value=3/7),
                    action("reward-details", "Ver premio de hoy", "gift")],
        "pass": [item("level", "meter", "Nivel 4 · 240 de 400 puntos", "star", value=.6),
                 action("pass-details", "Explorar las recompensas", "gift")],
        "pets": [action("select-one", "Brisa · Nivel 3", "heart"), action("select-two", "Rayo · Nivel 1", "bolt")],
        "quests": [item("progress", "meter", "Explora tres zonas · 2 / 3", "quest", value=2/3),
                   action("track", "Seguir misión", "map")],
        "map": [action("mark-base", "Marcar punto de partida", "home"), action("mark-goal", "Marcar objetivo", "map")],
        "results": [item("score", "label", "Puntuación · 1,240", "trophy"), action("retry", "Volver a jugar", "play")],
        "pause": [action("resume", "Continuar", "play")],
    }
    screens_out = []
    for name in selected:
        header, _, subtitle = PAGES[name]
        if name == "menu":
            items = [link(dest, i == 0) for i, dest in enumerate(selected[1:])]
        else:
            items = page_items[name]
            if "menu" in selected:
                items.append(item("return", "button", "Menú principal", "home", to="menu"))
        screens_out.append(dict(id=name, title=header, subtitle=subtitle,
                                layout="hud" if name == "hud" else "panel", items=items))
    return validate(dict(schema=1, id=key, title=title, theme=THEMES[theme or palette].copy(),
                         start=selected[0], screens=screens_out))
