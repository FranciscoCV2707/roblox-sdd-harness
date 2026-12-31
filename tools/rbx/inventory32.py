"""Biblioteca 3D compartida por proyecto. El selector no necesita cuentas, red ni turnos."""
from functools import lru_cache
from pathlib import Path
import re
import runpy

from . import (catalog, gameplan as gp, jobqueue, kit32, models28, perf14, privacy19, skill_router,
               toolchain as tc, visual28)
from .variants16 import require

ROOT = Path(__file__).resolve().parents[2]
DATA = ".agent-team/modelos32"
SOURCE_SHA = "515009b1d0bf70b61f19ca1baee9733d3d9f83a9d032f391aa2dc3e8e40f161a"
GUIDE = """
En el primer bloque usa models_wanted para objetos 3D que requieren malla externa y aún no están en el kit.
Un registro por objeto único. Ejemplo [{"id":"Farola","search":"street light","size":[2,9,2],"at":[10,0,4]}].
ID único ASCII de hasta 40 caracteres, búsqueda en inglés de 1 a 6 palabras, tamaño en studs y posición
del suelo. Para objetos generados en partida omite at. Máximo 64. Sin URLs, marcas, ID de Roblox ni autores.
El harness busca coincidencias locales y coloca un prototipo cuando hay at. No dupliques esos modelos.
Si basta un diseño original usa models. Deriva la escala, la luz, el HUD y los materiales de art.
Para models_wanted o un kit incluye un criterio manual de Studio que compruebe los modelos, texturas, escala y créditos.
"""
WORDS = {
    "mesa": "table", "mesas": "table", "silla": "chair", "sillas": "chair",
    "mesa de madera": "wooden table", "lampara": "lamp", "farola": "street light",
    "arbol": "tree", "arboles": "tree", "casa": "house", "coche": "car", "auto": "car",
    "barco": "boat", "bote": "boat", "piedra": "rock", "banco": "bench", "caja": "crate",
    "comida": "food", "plato": "plate", "horno": "oven", "estufa": "stove",
    "refrigerador": "fridge", "pescado": "fish", "pez": "fish", "cana de pescar": "fishing rod",
    "edificio": "building", "puerta": "door", "ventana": "window", "puente": "bridge",
    "soldado": "soldier", "barril": "barrel", "cofre": "chest", "huevo": "egg", "espada": "sword",
}


@lru_cache(maxsize=1)
def _tool():
    # Únicamente el programa local de esta distribución, nunca un script descargado con un modelo.
    path = gp.local(ROOT, ".claude/skills/modelos-3d-con-permiso/scripts/modelos.py")
    require(tc.sha(path.read_bytes().replace(b"\r\n", b"\n")) == SOURCE_SHA, "Cambió el lector de modelos.")
    return runpy.run_path(str(path), run_name="rbx_assets32")


@lru_cache(maxsize=1)
def _catalog():
    return _tool()["catalogo"](offline=True, root=ROOT)


def profile(choice, raw):
    if choice != "auto":
        return choice
    text = skill_router.normalize(raw.decode("utf-8-sig"))
    if perf14.workers() == 1 or re.search(r"\b(?:celular\w*|movil\w*|tablet\w*|mobile|android|iphone)\b", text):
        return "mobile"
    return "standard"


def _query(text):
    term = skill_router.normalize(text)
    return WORDS.get(term, term)


def _library(names):
    path = gp.local(tc.ROOT, DATA + "/library")
    if not path.is_dir():
        return {}
    return {name: card for name, (card, color, errors) in _tool()["fichas"](path, aliases=names).items()
            if color != "rojo" and not errors}


def search(query, *, style="low-poly", size=None, limit=3):
    words = _query(query).split()
    require(1 <= len(words) <= 6 and len(query) <= 80, "Busca un objeto con una a seis palabras.")
    engine = _tool()
    if engine["semaforo"]("CC0-1.0", " ".join(words))[0] != "verde":
        return []
    hits = []
    for obj in _catalog().values():
        score, exact = engine["puntaje"](words, obj)
        if not exact or score <= 1 or engine["semaforo"](obj["licencia"], obj["titulo"])[0] != "verde":
            continue
        dims = obj["medidas_m"]
        if not min(dims) > 0:
            continue
        # Penalizar deformaciones de la silueta aun cuando coincida el nombre.
        gap = max(abs(a/max(size) - b/max(dims)) for a, b in zip(size, dims)) if size else 0
        item = dict(id=obj["id"], triangles=obj["triangulos"], style=obj["estilo"],
                    size=[round(v/.28, 2) for v in dims], evidence="catalog_only")
        hits.append(((obj["estilo"] != style, gap > .25, -score + gap * 4, item["triangles"], item["id"]), item))
    return [row for _, row in sorted(hits)[:limit]]


def direction(plan, ui):
    art = skill_router.normalize(plan["art"])
    look = next((row for row in visual28.LOOKS if re.search(r"\b(?:" + row[1] + r")\b", art)), None)
    ui_art = (ui or {}).get("art_direction") or {}
    theme = ui_art.get("theme", {})
    explicit = visual28._colors(plan["art"].casefold())
    return dict(motif=ui_art.get("motif") or (look[0] if look else "original"),
                base=theme.get("panel", explicit.get("panel", look[2] if look else "#345265")),
                accent=theme.get("accent", explicit.get("accent", look[3] if look else "#F1B954")),
                style="realista" if re.search(r"\b(?:realismo|realista|realistic|fotorealista)\b", art) else "low-poly")


def _prototype(row, style):
    """Volúmenes propios y desmontables, sin derivar geometría de un archivo de terceros."""
    x, y, z = row["size"]
    parts = []

    def add(shape, at, size, accent=False, material="Wood"):
        parts.append(dict(id="Forma"+str(len(parts)+1), shape=shape,
                          at=[round(v, 5) for v in at], size=[round(v, 5) for v in size],
                          color=style["accent" if accent else "base"], material=material))

    term = _query(row["search"]).split()[-1]
    if min(x, y, z) < 1.1:
        add("block", [0, y/2, 0], [x, y, z])
    elif term in ("table", "chair", "bench", "desk"):
        h = y if term in ("table", "desk") else y*.53
        add("block", [0, h-.05*y, 0], [x, .1*y, z], True, "WoodPlanks")
        for dx in (-.4, .4):
            for dz in (-.4, .4):
                add("block", [x*dx, (h-.1*y)/2, z*dz], [.1*x, h-.1*y, .1*z])
        if h < y:
            add("block", [0, (h+y)/2, z*.45], [x, y-h, z*.1])
    elif term in ("tree", "light", "lamp"):
        pole = .2 * min(x, z)
        add("cylinder", [0, y*.32, 0], [pole, y*.64, pole], material="Wood" if term == "tree" else "Metal")
        add("block", [0, .82*y, 0], [x, .36*y, z], True, "Grass" if term == "tree" else "Neon")
    else:
        add("block", [0, y*.39, 0], [x, .78*y, z], material="SmoothPlastic")
        add("block", [0, y*.89, 0], [x*.86, .22*y, z*.86], True, "WoodPlanks")
    return dict(id=row["id"], at=row["at"], parts=parts)


def validate_wanted(plan):
    rows = plan.get("models_wanted", [])
    require(isinstance(rows, list) and len(rows) <= 64, "Usa hasta 64 solicitudes de malla.")
    seen, aliases = set(), set()
    for r in rows:
        require(isinstance(r, dict) and {"search", "id", "size"} <= set(r) <= {"search", "id", "size", "at"}
                and isinstance(r["id"], str) and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,39}", r["id"])
                and isinstance(r["search"], str) and len(r["search"]) <= 80
                and re.fullmatch(r"[a-zA-Z0-9]+(?:[ -][a-zA-Z0-9]+){0,5}", r["search"])
                and models28._vector(r["size"], .1, 512)
                and ("at" not in r or models28._vector(r["at"], -10000, 10000)),
                "Revisa id, search, size y at de models_wanted.")
        models28._id(r, seen)
        normalized = r["id"].lower().replace("_", "")
        require(normalized not in aliases, "Dos alias se confunden al importar en Studio.")
        aliases.add(normalized)
    return rows


def integrate(plan, media, previous=None):
    """Sustituir solo prototipos propios intactos. Una colocación explícita tiene prioridad."""
    wanted = validate_wanted(plan)
    if not wanted and not previous:
        return
    old = (previous or {}).get("prototypes", {})
    if old and isinstance(plan.get("models"), list):
        plan["models"] = [m for m in plan["models"] if not isinstance(m, dict)
                          or old.get(str(m.get("id"))) != gp.digest(m)]
    available = kit32.models(media)
    for row in wanted:
        key = row["id"]
        if key not in available:
            continue
        stage = plan.setdefault("kitstage", {"places": []})
        require(isinstance(stage, dict) and isinstance(stage.get("places"), list)
                and isinstance(stage.get("dynamic", []), list), "Revisa kitstage antes de incorporar modelos.")
        if "at" in row and any(isinstance(p, dict) and p.get("model") == key for p in stage["places"]):
            continue
        if "at" not in row and key in stage.get("dynamic", []):
            continue
        if "at" in row:
            scale = max(row["size"]) / max(available[key]["size"])
            require(.25 <= scale <= 4, f"Define una escala de 0.25 a 4 para {key} en kitstage.")
            stage["places"].append(dict(id=key, model=key, at=row["at"], scale=round(scale, 6)))
        else:
            stage.setdefault("dynamic", []).append(key)


def inventory(plan, media, ui):
    style = direction(plan, ui)
    wanted = validate_wanted(plan)
    available = kit32.models(media)
    profile_name = plan["model_profile"]
    count, _, maximum = models28.PROFILES[profile_name]
    models = models28.validate(plan)
    ids = {m["id"].casefold() for m in models}
    library = _library([row["id"] for row in wanted]) if wanted else {}
    cache, entries, placeholders, warnings = {}, [], {}, []
    used = sum(len(m["parts"]) for m in models)
    for row in wanted:
        key = row["id"]
        require(key.casefold() not in ids, "Evita duplicar un modelo solicitado en models · " + key)
        state = "kit" if key in available else "pending"
        choices = []
        if state != "kit":
            query = _query(row["search"])
            identity = (query, tuple(row["size"]))
            if identity not in cache:
                cache[identity] = search(query, style=style["style"], size=row["size"])
            choices = cache[identity].copy()
            if key in library:
                candidate = library[key]
                if _query(candidate["about"]) == query or _query(candidate["title"]) == query or any(
                        c["id"] == candidate["id"] for c in choices):
                    choices.insert(0, dict(id=candidate["id"], triangles=candidate["triangles"],
                                           sha256=candidate["sha256"], evidence="library"))
                else:
                    warnings.append("Hay otro objeto con ese alias en la biblioteca · " + key)
            if "at" in row:
                model = _prototype(row, style)
                if len(models) < count and used + len(model["parts"]) <= maximum:
                    if "models" not in plan or plan["models"] is None:
                        plan["models"] = models
                    models.append(model)
                    ids.add(key.casefold())
                    used += len(model["parts"])
                    placeholders[key] = gp.digest(model)
                    state = "prototype"
                else:
                    warnings.append("Prototipo fuera del presupuesto · " + key)
        entries.append(dict(row, status=state, candidates=choices))
    models28.validate(plan)
    if used > 1000:
        warnings.append("Más de 1,000 piezas. Mide memoria, física y tiempo de cuadro antes de entregar.")
    summary = kit32.summary(plan, media) if plan.get("kitstage") else {}
    warnings.extend(summary.get("warnings", []))
    if profile_name == "mobile" and any(r["candidates"] and r["candidates"][0]["triangles"] > 5000 for r in entries):
        warnings.append("Hay objetos detallados para celular. Comprueba las copias visibles y simplifica los lejanos.")
    return dict(profile=profile_name, pieces=used, direction=style, wanted=entries, kit=summary,
                pending=[r["id"] for r in entries if r["status"] != "kit"],
                prototypes=placeholders, warnings=warnings, searches=len(cache))


def route(slug, description, review, initial):
    if review:
        return initial
    text = skill_router.normalize(slug + " " + description)
    if re.search(r"\b(?:3d|modelos?|mallas?|blender|mesh|texturas?|escenario|kitstage)\b", text):
        return "visual"
    return initial


def references(candidates):
    """Enlaces de consulta locales. Nunca se insertan imágenes remotas en el informe."""
    index = _catalog()
    return {item["id"]: dict(photo=obj["foto"] or None, source=obj["fuente"], declared=obj["licencia"])
            for item in candidates if item["id"].startswith("mint:") and
            (obj := index.get(item["id"][5:]))}


def choose(wanted, picks):
    defaults = {row["id"]: row["candidates"][0] for row in wanted if row["candidates"]}
    if not picks:
        return defaults
    selected = {}
    for choice in picks:
        key, _, number = choice.partition("=")
        options = next((r["candidates"] for r in wanted if r["id"] == key), [])
        require(key not in selected and number in ("1", "2", "3", "4") and int(number) <= len(options),
                "Elige un candidato disponible por alias con --pick Alias=1.")
        selected[key] = options[int(number)-1]
    return selected


def cli(args):
    from . import game27
    require(not args.pick or args.prepare or args.studio, "Usa --pick con --prepare o --studio.")
    if args.query:
        require(not (args.id or args.prepare or args.studio), "Usa solo --query para una búsqueda local.")
        hits = search(args.query, style=args.style)
        print(gp.encode(dict(count=len(_catalog()), candidates=hits, references=references(hits), turns=0)), end="")
        return
    require(args.id, "Indica el ID del juego o --query.")
    folder = game27.home(args.id)
    with jobqueue.exclusive("game-" + args.id + ".lock"):
        state, _ = game27.read(folder)
        view = state.get("art_inventory")
        require(view, "Necesitas un plan nuevo de la versión 32.")
        result = dict(turns=0, published=False, inventory=view)
        selected = choose(view["wanted"], args.pick)
        chosen = {name: item["id"] for name, item in selected.items()}
        result["references"] = references(c for row in view["wanted"] for c in row["candidates"])
        if args.prepare or args.studio:
            require(chosen and not state["sensitive"], "No hay modelos pendientes aptos para este lote.")
            with jobqueue.exclusive("models32.lock"):
                tool = _tool()
                if args.prepare:
                    for alias, card in _library(list(chosen)).items():
                        require(selected[alias].get("sha256", card["sha256"]) == card["sha256"],
                                "Cambió la copia aprobada de " + alias)
                    result["batch"] = tool["preparar_mint"](chosen, root=tc.ROOT,
                        offline=catalog.offline() or any(privacy19.policy(tc.ROOT)))
                else:
                    source = gp.local(tc.ROOT, args.studio)
                    require(source.is_relative_to(tc.ROOT) and source.suffix.lower() == ".rbxmx",
                            "Elige una exportación .rbxmx del proyecto.")
                    require(source.is_file() and 0 < source.stat().st_size <= tool["LIMITE_XML"], "Tamaño de kit no válido.")
                    available = _library(list(chosen))
                    require(available, "Prepara las fichas con game models --prepare antes de importar.")
                    receipts = {}
                    for row in view["wanted"]:
                        alias = row["id"]
                        if alias not in available:
                            continue
                        item = selected[alias]
                        receipt = available[alias]
                        require(receipt["id"] == item["id"] and item.get("sha256", receipt["sha256"]) == receipt["sha256"],
                                "La ficha no coincide con el modelo elegido · " + alias)
                        receipts[alias] = receipt["receipt"]
                    out = gp.local(folder, "imports/" + gp.digest([state["digest"], tc.file_sha(source), receipts])[:20])
                    document = tool["construir_kit"](source, list(receipts), root=tc.ROOT, salida=out)
                    kit32.load(out.relative_to(tc.ROOT), {})
                    result["kit"] = out.relative_to(tc.ROOT).as_posix()
                    result["models"] = sorted(document["models"])
    print(gp.encode(result), end="")


def register(cmds):
    p = cmds.add_parser("models", help="Consultar modelos locales o preparar un lote para Studio sin usar IA.")
    p.add_argument("id", nargs="?")
    p.add_argument("--query", help="Búsqueda local por nombre de objeto.")
    p.add_argument("--style", choices=("low-poly", "realista"), default="low-poly")
    p.add_argument("--pick", metavar="ALIAS=N", action="append",
                   help="Elegir solo este objeto y candidato (desde 1). Repetible al preparar y al importar.")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Preparar las primeras coincidencias del plan.")
    mode.add_argument("--studio", metavar="ARCHIVO", help="Comprobar el .rbxmx y generar un kit para game revise.")
    p.set_defaults(handler=cli)
