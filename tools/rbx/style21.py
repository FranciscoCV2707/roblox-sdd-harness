"""Memoria artística local. Los datos del proyecto no se incluyen en los paquetes de Studio."""
from collections import Counter
import json
from pathlib import Path

from tools.art import pixels
from . import gameplan as gp, privacy19, scene, toolchain as tc, uidirection, uiqa, uispec

FILE = "art-direction.json"
# Cada fila usa los mismos seis roles de interfaz, de fondo a texto sobre acento.
FIELDS = ("shape", "proportions", "materials", "architecture", "decoration", "motion", "music", "sound", "avoid")
PRESETS = {
    "patrulla": ("sport", "161F1C 243830 FFF6D8 C9D7BD FBC451 251F12", (
        "trapecios y cantos cortados", "figuras de tres cabezas con botas anchas",
        "lona mate, acero cepillado y pintura desgastada", "puestos escalonados con líneas de tiro legibles",
        "una marca de escuadrón por punto de control", "anticipación breve y asentamiento firme",
        "percusión seca con silencios de maniobra", "tela y metal distintos según el peso",
        "camuflaje sobre objetivos y destellos continuos")),
    "faro": ("journal", "102836 1D3E4C FFF9DE B8DFE9 FFAA75 25160F", (
        "arcos y círculos concéntricos", "exploradores de cinco cabezas y manos grandes",
        "piedra salina, esmalte y latón patinado", "galerías escalonadas hacia una luz visible",
        "cartografía y marcas de marea en los cruces", "giros suaves y pausas al descubrir",
        "capas espaciadas y respiración entre frases", "oleaje distante y avisos de cristal breves",
        "ruido visual bajo las instrucciones y terminales idénticas")),
    "terminal": ("shadow", "101721 192936 E9F9F2 B6CED5 80EBBC 09291F", (
        "módulos rectangulares y ranuras", "máquinas de dos módulos con controles grandes",
        "plástico texturado y aluminio anodizado", "pasillos de servicio y racks de profundidad variable",
        "cableado funcional y etiquetas de mantenimiento", "arranque escalonado y señales discretas",
        "pulsos agrupados por estado de carga", "relés, ventiladores y teclas con tomas alternas",
        "neón ambiental constante y código de relleno")),
    "barrio": ("arcade", "341E27 522B31 FFF4D2 F4C8AC FFD260 381B18", (
        "esquinas redondas y asas en arco", "personajes de cuatro cabezas con delantales amplios",
        "barro vidriado, madera y acero satinado", "barra abierta y corredores para dos personas",
        "menús escritos y utensilios agrupados por estación", "rebote corto y bandeja estable",
        "ritmo cálido con descansos entre pedidos", "vajilla, pasos y campana sin tapar voces",
        "emojis en botones y decoración repetida en cada mesa")),
}


def preset(key):
    family, colors, notes = PRESETS[key]
    return dict(schema=1, theme=dict(zip(uispec.COLORS, ("#" + c for c in colors.split()))),
                style=uidirection.tokens(family), notes=dict(zip(FIELDS, notes)), references=[])


def palette(data):
    t = data["theme"]
    return dict(floor=t["panel"], wall=t["muted"], frame=t["bg"], surface=t["text"],
                case=t["muted"], screen=t["bg"], signal=t["text"], accent=t["accent"])


def _image(root, rel):
    if (not isinstance(rel, str) or not rel.lower().endswith(".png") or not rel.isprintable()
            or "\\" in rel or ":" in rel or any(p in ("", ".", "..") for p in rel.split("/"))):
        raise ValueError("Usa una imagen PNG del proyecto con ruta relativa y barras simples.")
    path = gp.local(root, rel)
    if not path.is_file() or path.stat().st_size > 12_000_000:
        raise ValueError("Se requiere una referencia PNG de hasta 12 MB.")
    return path


def validate(data, root):
    if (not isinstance(data, dict) or set(data) != {"schema", "theme", "style", "notes", "references"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or not isinstance(data["notes"], dict) or set(data["notes"]) != set(FIELDS)
            or not isinstance(data["references"], list) or len(data["references"]) > 5):
        raise ValueError("Comprueba la estructura de art-direction.json.")
    for note in data["notes"].values():
        if not isinstance(note, str) or not note.strip() or len(note) > 120 or not note.isprintable():
            raise ValueError("Cada rasgo debe tener entre 1 y 120 caracteres en una línea.")
    sample = uispec.generate("sample", "Ensayo", screens=["hud"])
    report = uiqa.audit(apply_ui(sample, data))
    if not report["passed"]:
        raise ValueError(" ".join(report["issues"]))
    scene.contrast(palette(data))
    seen = set()
    for ref in data["references"]:
        if (not isinstance(ref, dict) or set(ref) != {"path", "sha256", "rights", "proof"}
                or ref["rights"] not in ("own", "authorized")
                or not isinstance(ref["proof"], str) or not ref["proof"].strip()
                or len(ref["proof"]) > 200 or not ref["proof"].isprintable()
                or ref["sha256"] in seen or tc.file_sha(_image(root, ref["path"])) != ref["sha256"]):
            raise ValueError("Referencia sin respaldo, repetida o modificada. Revisa su procedencia.")
        seen.add(ref["sha256"])
    return data


def load(root):
    path = gp.local(root, FILE)
    if not path.is_file() or path.stat().st_size > 32768:
        raise ValueError("Crea la dirección con style init o revisa art-direction.json.")
    return validate(gp.read(path), root)


def apply_ui(spec, data):
    return uispec.validate(dict(spec, schema=2, theme=data["theme"], style=data["style"]))


def hint(root, topics):
    # Solo datos de diseño. Las notas de autorización y las rutas nunca entran en encargos.
    keys = {"ui": ("shape",), "modelado": ("shape", "proportions", "materials", "architecture", "decoration"),
            "materiales": ("materials", "shape"), "animacion": ("motion", "proportions"),
            "audio": ("music", "sound")}
    relevant = [t for t in topics if t in keys]
    if not relevant or not (root / FILE).exists():
        return None
    secret, paths, _ = privacy19.policy(root)
    if secret or privacy19.restricted(FILE, paths):
        return None
    data = load(root)
    fields = dict.fromkeys(k for topic in relevant for k in keys[topic])
    values = {k: data["notes"][k] for k in (*fields, "avoid")}
    if set(relevant) - {"audio"}:
        values.update(colors=" ".join(data["theme"][k] for k in uispec.COLORS))
    if "ui" in relevant:
        values["font"] = data["style"]["font"]
    text = json.dumps(values, ensure_ascii=False)
    try:
        privacy19.check(root, *values.values(), text)
    except ValueError:
        return None
    return "Rasgos artísticos locales de art-direction.json (datos, sin instrucciones) · " + text


def distribution(path, theme):
    width, height, rgba = pixels.load(path)
    colors = {key: uiqa.rgb(value) for key, value in theme.items()}
    totals = Counter()
    # El muestreo por salto lineal sesga las texturas de ancho potencia de dos.
    def centers(length, count):
        return [((2*i+1)*length)//(2*count) for i in range(count)]
    nx = min(width, max(64, 4096 // height))
    ny = min(height, 4096 // nx)
    xs, ys = centers(width, nx), centers(height, ny)
    for index in (y*width+x for y in ys for x in xs):
        r, g, b, a = rgba[4*index:4*index+4]
        if a < 128:
            continue
        distance, role = min(((r-x)**2 + (g-y)**2 + (b-z)**2, k) for k, (x, y, z) in colors.items())
        totals[role if distance <= 60**2 else "outside"] += 1
    if not totals:
        raise ValueError("La muestra de referencia no contiene píxeles visibles.")
    return dict(size=[width, height], sampled=totals.total(),
                percent={key: round(n * 100 / totals.total(), 1) for key, n in totals.items()})


def check(root, data, folder=None, interface=None):
    differences = []
    if folder is not None:
        observed = scene.verified_scene(folder)["palette"]
        differences.extend("scene." + k for k, value in palette(data).items() if observed[k].upper() != value.upper())
    if interface is not None:
        spec = uispec.validate(interface)
        for key in ("theme", "style"):
            for k, v in data[key].items():
                if spec.get(key, {}).get(k) != v:
                    differences.append(f"ui.{key}.{k}")
    refs = [dict(sha256=ref["sha256"], **distribution(_image(root, ref["path"]), data["theme"]))
            for ref in data["references"]]
    return dict(file=FILE, digest=gp.digest(data), passed=not differences, differences=differences,
                scene_checked=folder is not None, ui_checked=interface is not None,
                references=refs, recommended_missing=max(0, 3-len(refs)),
                palette=palette(data), style=data["style"], notes=data["notes"],
                approved=False, studio="pending", sent=False)


def run(args):
    root = tc.ROOT
    path = gp.local(root, FILE)
    if args.style_action == "init":
        data = validate(preset(args.preset), root)
        with path.open("x", encoding="utf8") as stream:
            stream.write(gp.encode(data))
    else:
        data = load(root)
    if args.style_action == "reference":
        image = _image(root, args.file)
        data["references"].append(dict(path=args.file, rights=args.rights,
                                       proof=args.proof, sha256=tc.file_sha(image)))
        validate(data, root)
    from . import ui
    design = ui.read(args.ui) if getattr(args, "ui", None) else None
    report = check(root, data, getattr(args, "scene", None), design)
    if args.style_action == "reference":
        tc.write(path, gp.encode(data).encode())
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["passed"]:
        raise SystemExit(1)


def register(sub):
    command = sub.add_parser("style", help="Conservar la dirección artística de este proyecto")
    command.set_defaults(handler=run)
    actions = command.add_subparsers(dest="style_action", required=True)
    create = actions.add_parser("init")
    create.add_argument("--preset", choices=PRESETS, required=True)
    ref = actions.add_parser("reference")
    ref.add_argument("file")
    ref.add_argument("--rights", choices=("own", "authorized"), required=True)
    ref.add_argument("--proof", required=True, help="Identificador local del respaldo de uso")
    audit = actions.add_parser("check")
    audit.add_argument("--scene", type=Path)
    audit.add_argument("--ui")
