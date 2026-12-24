"""Dirección artística local. Cada activo mantiene su intención y sus revisiones."""
import json
from pathlib import PurePosixPath
import re

from . import gameplan as gp, toolchain as tc

KINDS = {
    "prop": ["agarre o interacción", "desgaste en puntos de contacto", "escala junto al avatar"],
    "character": ["perfil, rostro y expresión", "giro de hombros y cadera", "manos y pies en movimiento",
                  "anclajes de accesorios", "ropa sin atravesar el cuerpo"],
    "environment": ["trayecto transitable", "foco de atención", "variación entre módulos", "escala y profundidad"],
    "vehicle": ["lectura del frente", "apoyo o suspensión", "giro y puntos móviles", "vista de conducción"],
    "creature": ["línea de acción", "apoyos y articulaciones", "silueta en movimiento"],
    "other": ["silueta en uso", "función inequívoca", "consistencia en escena"],
}
ROLES = {
    "direction": "Fija formas dominantes y prohibidas, dos rasgos propios, proporción y contraste.",
    "concept": "Compara dos siluetas originales a tamaño de icono. Justifica cuál se lee mejor.",
    "model": "Construye primero masas y espacios negativos. Añade biseles y detalles funcionales visibles.",
    "character": "Define anatomía, ropa, expresiones y puntos de anclaje. Prueba el perfil.",
    "environment": "Prueba escala con un avatar. Varía fachadas y ritmos sin cerrar recorridos.",
    "materials": "Diferencia materiales por respuesta a luz. Comprueba UV, textura, desgaste y paleta.",
    "animation": "Prueba poses límite, agarre y ciclo en movimiento. Busca penetraciones y deslizamientos.",
    "performance": "Mide triángulos e instancias visibles. Compara la versión lejana en móvil.",
    "review": "Contrasta las vistas con el encargo. Identifica fallos localizados y correcciones comprobables.",
    "rights": "Registra autor, origen, permisos para Roblox, modificaciones, créditos y evidencia comercial.",
}


def local(rel):
    if not isinstance(rel, str) or not rel or len(rel) > 220 or any(
            p in ("", ".", "..") or p.endswith((" ", ".")) or gp.RESERVED.match(p)
            for p in rel.split("/")) or not re.fullmatch(r"[\w ./-]+", rel) or PurePosixPath(rel).is_absolute():
        raise ValueError("Usa una ruta relativa al proyecto, con / y sin enlaces.")
    return gp.local(tc.ROOT, rel)


def folder(key, output=False):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", key) or gp.RESERVED.match(key):
        raise ValueError("Identificador en minúsculas, sin espacios ni nombres reservados.")
    return local(("build/art/" if output else "art/") + key)


def save(path, data):
    tc.write(path, gp.encode(data).encode())


def fingerprint(path):
    return tc.sha(path.read_bytes())


def plan():
    p = local(gp.PLAN)
    return gp.read(p) if p.exists() else {}


def init(args):
    base = folder(args.id)
    game = plan()
    brief = dict(schema=1, id=args.id, kind=args.kind, purpose=args.purpose,
                 style=args.style or game.get("art", ""), signature=args.signature,
                 camera=args.camera, references=args.reference, palette=args.color,
                 width_studs=args.width, copies=args.copies, max_triangles=args.budget,
                 source=args.source or f"assets/{args.id}.glb")
    validate(brief, args.id)
    base.mkdir(parents=True, exist_ok=True)
    with gp.local(base, "brief.json").open("x", encoding="utf8") as fp:
        fp.write(gp.encode(brief))
    return direction(args.id)


def validate(b, key):
    if "geometry" in b:
        from tools.art.geometry import validate as validate_geometry
        validate_geometry(b["geometry"])
    if b.get("schema") != 1 or b.get("id") != key or b.get("kind") not in KINDS:
        raise ValueError("Identidad o tipo de activo incorrecto.")
    for field in ("purpose", "style", "signature", "camera"):
        if not gp.meaningful(b.get(field), 5, 3000):
            raise ValueError("Define " + field + " con texto concreto en el encargo o en game.plan.json.")
    for field, high in (("max_triangles", 2000000), ("copies", 100000), ("width_studs", 100000)):
        v = b.get(field)
        if type(v) not in ((int, float) if field == "width_studs" else (int,)) or not 0 < v <= high:
            raise ValueError("Medida inválida · " + field)
    if not isinstance(b.get("palette"), list) or len(b["palette"]) > 24 or any(
            not re.fullmatch("#[0-9a-fA-F]{6}", x) for x in b["palette"]):
        raise ValueError("Paleta inválida, usa #RRGGBB.")
    if not isinstance(b.get("references"), list) or len(b["references"]) > 6:
        raise ValueError("Hasta seis referencias.")
    for ref in b["references"]:
        p = local(ref)
        if p.suffix.lower() != ".png" or not p.is_file() or not 0 < p.stat().st_size <= 12000000:
            raise ValueError("Falta una referencia PNG local de hasta 12 MB.")
        from tools.art.pixels import size
        with p.open("rb") as f:
            size(f.read(33))
    if "target" in b:
        from . import artmatch
        artmatch.validate(b)
    if local(b["source"]).suffix.lower() != ".glb":
        raise ValueError("El modelo debe ser GLB.")


def direction(key):
    b = gp.read(gp.local(folder(key), "brief.json"))
    validate(b, key)
    game = plan()
    context = {k: game.get(k, "") for k in ("name", "genre", "audience", "art", "performance")}
    refs = {x: fingerprint(local(x)) for x in b["references"]}
    roles = {k: v for k, v in ROLES.items()
             if (k != "character" or b["kind"] in ("character", "creature"))
             and (k != "environment" or b["kind"] == "environment")
             and (k != "animation" or b["kind"] in ("vehicle", "character", "creature"))}
    return dict(brief=b, game=context, refs=refs, checks=KINDS[b["kind"]], roles=roles,
                digest=gp.digest([b, context, refs]))


def run(args):
    data = args.action(args)
    print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))
    if getattr(args, "strict_art", False) and not data["passed"]:
        raise SystemExit(1)


def parser(sub):
    cmds = sub.add_parser("art", help="Dirigir una producción 3D").add_subparsers(required=True)

    def command(name, help_text, action):
        p = cmds.add_parser(name, help=help_text)
        p.add_argument("id")
        p.set_defaults(handler=run, action=action)
        return p

    p = command("init", "Definir la intención de un modelo", init)
    p.add_argument("--kind", choices=KINDS, default="prop")
    p.add_argument("--purpose", required=True)
    p.add_argument("--style", help="Por defecto, art del plan del juego")
    p.add_argument("--signature", required=True, help="Rasgo distintivo visible en juego")
    p.add_argument("--camera", default="Cámara del jugador y vista móvil")
    p.add_argument("--color", action="append", default=[])
    p.add_argument("--reference", action="append", default=[])
    p.add_argument("--width", type=float, required=True, help="Ancho en studs")
    p.add_argument("--budget", type=int, default=12000)
    p.add_argument("--copies", type=int, default=1)
    p.add_argument("--source")
    from . import artstage
    artstage.options(command)
    from . import artblend
    artblend.options(command)
    from . import artreview
    artreview.options(command)
    from . import artgate
    artgate.options(command)
    artgate.register(cmds)
    from . import artmake
    artmake.options(command)
    from . import artboard
    artboard.options(command, cmds)
    from . import artteam
    artteam.options(command)
    from . import artsource
    artsource.options(command)
    from . import artmatch
    artmatch.options(command)
    from . import artguide
    artguide.options(command)
    from . import artbridge
    artbridge.options(command)
    from . import artsurface
    artsurface.options(command)
    from . import artpuppet
    artpuppet.options(command)
    from . import artrefine
    artrefine.options(command)
    from . import artcapture
    artcapture.options(command)
    from . import artproduction
    artproduction.options(command)
    command("inspect", "Revisar el GLB sin renderizar", lambda a: intake(direction(a.id))[1])
    command("brief", "Ver el encargo y revisiones por rol", lambda a: direction(a.id))


def intake(d):
    from . import meshcheck
    b = d["brief"]
    file = local(b["source"])
    if file.stat().st_size > 64*1024**2:
        raise ValueError("Reduce el GLB a 64 MiB o menos.")
    raw = file.read_bytes()
    m = meshcheck.inspect(raw)
    issues = ["Excede el presupuesto del encargo."] if m["triangles"] > b["max_triangles"] else []
    m.update(issues=issues, total_visible=m["triangles"] * b["copies"], source=b["source"],
             direction=d["digest"], tracked_by_rights=b["source"].startswith("assets/"))
    return raw, m
