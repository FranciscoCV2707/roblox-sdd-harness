"""Guías de interfaz móvil con repositorio, revisión y licencia fijados en el índice."""
import json

from . import toolchain as tc

PINS = {
    "index.json": "baf4d0531dacaeab3d547144c3acaf33833b0ae4dc58b28febd3b33499e0bdd6",
    "NOTICE.md": "27c63b32e0f0e5c2b581012ed9ba551a8d08f58771a30d59ffdce25412423e80",
}


def file(root, filename):
    folder = root / "skills/guides26"
    path = folder / filename
    if path.parent != folder or path.resolve() != path or not path.is_file():
        raise ValueError(f"Ruta de ficha no permitida o ausente: {filename}")
    return path


def checked(root, filename):
    with file(root, filename).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536 or tc.sha(raw) != PINS[filename]:
        raise ValueError("Integridad de guías o licencias incorrecta en guides26/" + filename)
    return raw


def index(root=tc.ROOT):
    rows = json.loads(checked(root, "index.json"))
    for item in rows.values():
        item.update(license="MIT", collection="guides26",
                    reference="{source}/blob/{revision}/{upstream}".format(**item))
    return rows


def audit(root, names):
    checked(root, "NOTICE.md")
    if {p.name for p in (root / "skills/guides26").iterdir()} != set(PINS) | {n + ".md" for n in names}:
        raise ValueError("Revisa los archivos ausentes o sin registrar de guides26.")


def briefing(objective, *, review=False, focus="identity"):
    """Dos fichas locales de origen fijo. El texto del objetivo nunca se interpola."""
    from . import skill_router as router
    line = router.normalize(objective)
    if review:
        keys = ("roblox-ui-review", "roblox-ui-layout")
    else:
        if router.matches(["tycoon", "studs", "simulador", "fábrica"], line):
            focus = "genre-studs"
        elif router.matches(["shooter", "terminal", "órbita", "orbit", "sci-fi", "naves", "táctico"], line):
            focus = "genre-scifi"
        keys = ("roblox-ui-mobile", "roblox-ui-" + focus)
    cards = index()
    return "\n\n".join(router.load_block(name, cards[name]) for name in keys)
