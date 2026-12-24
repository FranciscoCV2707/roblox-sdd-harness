"""Composición de pantallas. Una propuesta de apariencia nunca redefine el contrato de acciones."""
from copy import deepcopy
from . import art, gameplan as gp, uidirection, uiexternal, uispec

CHOICES = {
    "menu": ("rail","grid","split"), "inventory": ("split","grid","radial"),
    "hud": ("hud","hotbar","rail"), "shop": ("carousel","grid","split"),
    "quests": ("tree","track","split"), "results": ("track","dialogue","panel"),
    "rewards": ("track","grid","carousel"), "pass": ("track","tree","grid"),
    "map": ("map","split","grid"), "pets": ("grid","carousel","radial"),
    "settings": ("panel","split","rail"), "pause": ("dialogue","rail","panel"),
}
SIGNATURE = {
    "journal": dict(inventory="split", menu="split", map="map", quests="tree"),
    "orbit": dict(inventory="radial", menu="radial", hud="hotbar", shop="carousel"),
    "shadow": dict(inventory="rail", menu="rail", hud="hud", map="split", shop="panel"),
    "sport": dict(menu="track", hud="hotbar", results="track", inventory="carousel"),
    "arcade": dict(menu="grid", inventory="grid", pets="carousel", hud="hotbar"),
    "classic": dict(menu="rail", inventory="grid"),
}


def choices(page, family):
    key = page["id"]
    if key=="hud":
        return ["hotbar","hud","rail"] if family in ("sport","arcade","orbit") else ["hud","hotbar","rail"]
    preferred = SIGNATURE[family].get(key, CHOICES.get(key, (page["layout"],))[0])
    count = len(page["items"])
    if key == "menu" and count > 6:
        preferred = "grid"
    if preferred == "radial" and count > 8:
        preferred = "split"
    layouts = (preferred, *CHOICES.get(key, ()), "grid", "split", "rail", "track")
    return list(dict.fromkeys(x for x in layouts if x != "radial" or count <= 8))


def composition(spec):
    # Colores, textos y orden de filas no bastan para distinguir dos diseños.
    return gp.digest(sorted((p["id"], p["layout"], len(p["items"])) for p in spec["screens"]))


def contract(spec):
    return gp.digest([spec["start"], {p["id"]: {i["id"]: {k:v for k,v in i.items() if k not in
                        ("text","icon","primary")} for i in p["items"]} for p in spec["screens"]}])


def arrange(base, direction, index=0, layouts=None):
    spec = deepcopy(uispec.validate(base))
    family = direction["family"]
    spec.update(schema=2, style=deepcopy(direction["style"]))
    if layouts and not set(layouts) <= {p["id"] for p in spec["screens"]}:
        raise ValueError("La composición menciona una pantalla desconocida.")
    for page in spec["screens"]:
        options = choices(page, family)
        page["layout"] = (layouts or {}).get(page["id"], options[index % len(options)])
    uispec.validate(spec)
    if contract(base) != contract(spec):
        raise ValueError("Contrato de navegación y acciones incompatible.")
    return spec


def make(args, key):
    from . import ui
    d = uidirection.resolve(args)
    if args.source:
        if args.title or args.screens:
            raise ValueError("No se cambian las pantallas ni el título durante la migración.")
        base = ui.read(args.source)
        base["id"] = key
        if args.theme:
            base["theme"] = uispec.THEMES[args.theme].copy()
    else:
        title = args.title or ((art.plan().get("name") if args.from_plan else None) or key.replace("-"," ").title())
        base = uispec.generate(key, title[:40].strip(), screens=args.screens or d["screens"],theme=args.theme or d["theme"])
    selected = {}
    for pair in args.layout:
        name, sep, value = pair.partition("=")
        if not sep or name in selected or value not in uispec.LAYOUTS:
            raise ValueError("Usa --layout inventory=grid con un identificador existente y sin repetirlo.")
        selected[name] = value
    return arrange(base,d,layouts=selected),d


def create(args):
    from . import ui
    path = ui.source(args.id)
    if path.exists():
        raise ValueError("Elige otro identificador para conservar la interfaz original.")
    spec, direction = make(args,args.id)
    uiexternal.save(path,spec)
    return dict(spec=ui.relative(path), direction=direction, digest=gp.digest(spec),
                composition=composition(spec), next="ui build "+args.id, approved=False)


def flags(p):
    uidirection.flags(p)
    p.add_argument("--title")
    p.add_argument("--theme",choices=uispec.THEMES)
    p.add_argument("--screens",nargs="+",choices=uispec.PAGES)
    p.add_argument("--source",help="Identificador de un diseño anterior que se conservará intacto")
    p.add_argument("--layout",action="append",default=[],metavar="PANTALLA=COMPOSICIÓN")
