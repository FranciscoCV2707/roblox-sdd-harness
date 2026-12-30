"""Dirección de interfaz reproducible a partir de datos del juego. Sin envíos ni instalaciones."""
import re
import unicodedata

from tools.art import pixels
from . import art, gameplan as gp, look26, uispec

# El género sugiere una base editable. Las decisiones de producto pertenecen al plan.
FAMILIES = {
    "kitchen": ("canela", "Antique", 7, 9, 1, 130, "regular",
                "Comandas por turno, divisores perforados y lectura de pedidos en una sola columna.",
                "restaurantes?|restaurant|cocina|cocinar|cafeteria|taqueria|catering|cooking|diner"),
    "terminal": ("fosforo", "Code", 1, 6, 1, 60, "compact",
                 "Rutas y comandos alineados. Un cursor identifica la orden principal sin parpadeos.",
                 "linux|terminal|shell|bash|computacion|hacking|programacion|software|sistemas operativos"),
    "tycoon": ("capital", "BuilderSans", 14, 12, 1, 150, "regular",
               "Distinguir operaciones, inventario y progreso con bloques y barras escalonadas.",
               "tycoon|fabrica|factory|negocios?|empresa|magnate|economia|gestion|management"),
    "journal": ("arena", "Antique", 3, 12, 1, 160, "regular",
                "Fichas y pestañas sobre papel. Reservar la tinta de contraste para marcas útiles.",
                "exploracion|aventura|rpg|medieval|bosque|forest|survival|supervivencia|adventure|magia|fantasy|fantasia"),
    "orbit": ("orbita", "SciFi", 4, 8, 1, 130, "regular",
              "Instrumentos por sectores y lectura de precisión. Separar navegación de telemetría.",
              "ciencia ficcion|naves?|sci-fi|espacial|espacio|space|futurista"),
    "shadow": ("noche", "Code", 0, 12, 1, 80, "compact",
               "Información contextual mínima en los bordes. Preservar la visión en penumbra.",
               "terror|suspenso|horror|misterio|stealth|sigilo"),
    "sport": ("bruma", "Gotham", 6, 6, 2, 100, "compact",
              "Marcadores de alto contraste, cifras estables y acciones con objetivos amplios.",
              "carreras?|racing|runner|plataformas|obby|deportes?|sports?|futbol|competitivo|tenis|basketball|baloncesto"),
    "arcade": ("arcade", "Cartoon", 10, 10, 3, 180, "roomy",
               "Siluetas gruesas e iconos rítmicos. Reservar la animación para resultados.",
               "arcade|retro|pixel|casual|mascotas|pets"),
    "classic": ("laguna", "BuilderSans", 8, 10, 1, 120, "regular",
                "Agrupar por tarea, destacar una acción y mantener la escena despejada.", ""),
}
FIELDS = ("font", "radius", "gap", "stroke", "motion", "density")


def normalize(s):
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def tokens(family):
    return dict(family=family, **dict(zip(FIELDS, FAMILIES[family][1:7])))


def suggest(*phrases):
    for phrase in phrases:
        for key, row in FAMILIES.items():
            if row[-1] and re.search(r"\b(?:" + row[-1] + r")\b", normalize(phrase)):
                return key
    return "classic"


def direction(prompt="", plan=None, family=None, references=()):
    if not isinstance(prompt, str) or len(prompt) > 2000 or (prompt and not prompt.isprintable()):
        raise ValueError("Usa una indicación de hasta 2000 caracteres en una línea.")
    data = plan if plan is not None else {}
    if not isinstance(data, dict) or family and family not in FAMILIES:
        raise ValueError("Revisa el plan y la familia visual.")
    def field(k):
        return data[k] if isinstance(data.get(k), str) else ""
    if plan is not None and not (field("genre").strip() or field("vision").strip() or field("art").strip()):
        raise ValueError("Falta definir el género, la visión o el arte en game.plan.json. También puedes usar --prompt sin --from-plan.")
    key = family or suggest(prompt, field("genre"), field("art"), field("vision"))
    row = FAMILIES[key]
    brief = normalize(" ".join([prompt] + [field(k) for k in ("genre", "vision", "loop", "controls", "audience")]))
    camera = next((v for k, v in (("primera persona", "first"), ("first person", "first"),
                 ("tercera persona", "third"), ("third person", "third"), ("cenital", "top"),
                 ("top down", "top"), ("lateral", "side")) if k in brief), "unspecified")
    inputs = [k for k, pat in (("touch","movil|tactil|tacto|telefono|tablet|mobile|celular"),
              ("keyboard","teclado|pc|raton|computadora|keyboard|mouse"),
              ("gamepad","mando|gamepad|consola|controller")) if re.search(r"\b("+pat+r")\b",brief)]
    # Evita introducir secciones expresamente excluidas del alcance o del presupuesto.
    intent = re.sub(r"\b(?:sin|excluye|no incluir|sin incluir|no agregar|without|no shop)\b[^.;]*","",brief)
    pages = uispec.infer(intent)[0]
    if not pages:
        pages = ["menu", "hud", "settings"]
    refs = []
    if len(references) > 6:
        raise ValueError("Admite hasta seis referencias PNG locales.")
    for ref in references:
        path = art.local(ref)
        if path.suffix.lower() != ".png" or not path.is_file() or not 0 < path.stat().st_size <= 12000000:
            raise ValueError("Referencia PNG ausente o excesiva.")
        with path.open("rb") as fp:
            width, height, _ = pixels.size(fp.read(33))
        refs.append(dict(path=ref, sha256=art.fingerprint(path), size=[width,height], rights="pending",
                         analysis=look26.analyze(path)))
    fast = key=="sport" or bool(re.search(r"combate|rapido|velocidad|shooter|tiempo real",brief))
    context = {k: field(k)[:500] for k in ("art","audience","loop","controls","performance") if field(k)}
    result = dict(schema=1, family=key, style=tokens(key), theme=row[0], intent=row[-2],
                  camera=camera, pace="fast" if fast else "deliberate", inputs=inputs or ["touch","keyboard","gamepad"],
                  reserve=["center", "system"] + (["thumbs"] if "touch" in inputs or not inputs else []),
                  avoid=["decoración sin función", "repetir la misma jerarquía en todas las tareas",
                         "ocultar la trayectoria" if fast else "usar solo color para indicar estado"],
                  screens=pages, references=refs, context=context, plan=gp.digest(data) if data else None,
                  approved=False, sent=False, rights="pending")
    look26.apply(result)
    result["digest"] = gp.digest(result)
    return result


def flags(p):
    p.add_argument("--from-plan", action="store_true")
    p.add_argument("--prompt", default="")
    p.add_argument("--family", choices=FAMILIES)
    p.add_argument("--reference", action="append", default=[], metavar="RUTA.png")


def resolve(args):
    return direction(args.prompt, art.plan() if args.from_plan else None, args.family, args.reference)
