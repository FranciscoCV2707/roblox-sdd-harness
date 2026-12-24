"""Mesa de comparación local. Los ejemplos y candidatos no se instalan en el juego."""
from html import escape
from pathlib import Path
import tempfile

from . import art, artmake, artreview, artstage, eyes, gameplan as gp, meshcheck, toolchain as tc

EXAMPLES = {
    "arch": ("Umbral del Alba", "Entorno", "Portal de piedra con un motivo solar y vegetación en las juntas."),
    "moss": ("Bellotita", "Criatura", "Orejas en punta, cola amplia y un broche de hoja."),
    "kestrel": ("Aguijón", "Vehículo", "Dos turbinas y aletas inclinadas enmarcan la cabina."),
    "beacon": ("Luciérnaga", "Objeto", "Contraste de esmalte, cristal y latón con borla lateral."),
}
LABELS = {"three": "Perspectiva", "front": "Frente", "side": "Perfil", "mobile": "Lejos", "lod": "LOD",
          "back": "Dorso", "top": "Superior", "other": "Izquierda", "rear": "Trasera", "clay": "Arcilla"}
ADDITIONAL = {"overlay": "Diferencias", "pose-01": "Inicio", "pose-02": "Gesto",
              "pose-03": "Cierre", "albedo": "Albedo"}
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f5f3ed;color:#1c322f;font:16px/1.55 system-ui,sans-serif}
main{width:min(1440px,94%);margin:auto;padding:32px 0}header,footer,.meta,.stats,nav{display:flex;align-items:center;
justify-content:space-between;gap:12px;flex-wrap:wrap}header,footer{border-block:1px solid #adb7ac;padding:14px 0}
small,header,footer,.kind{font:600 12px/1.5 ui-monospace,monospace;letter-spacing:.07em;text-transform:uppercase}
b{font-weight:720}header b{letter-spacing:.14em}header i{color:#c05229;font-style:normal}
h1{font:500 clamp(36px,5vw,76px)/1.1 Georgia,serif;letter-spacing:-.04em;margin:32px 0 12px}
h2{font:500 34px Georgia,serif;margin:0}p{margin:.65rem 0}main>p{max-width:75ch;color:#43615a}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:20px;margin:32px 0}
article{background:white;border:1px solid #d5d9d1;border-radius:16px;overflow:hidden;min-width:0}
.desc{padding:20px}.desc p,li{font-size:15px;color:#47605c;overflow-wrap:anywhere}
.views{display:flex;justify-content:center;flex-wrap:wrap;gap:2px;padding:14px 5px 0;background:#163333}
input{position:absolute;opacity:0;pointer-events:none}label{color:#c9d9d7;font-size:13px;cursor:pointer;
padding:6px 8px;border-radius:7px}input:focus-visible+label{outline:2px solid #ffb473}
input:checked+label{background:#b4efcd;color:#173836}figure{display:none;order:9;margin:0;width:100%;
background:radial-gradient(ellipse,#3c615e,transparent 69%);text-align:center}
input:checked+label+figure{display:block}img{width:100%;max-height:490px;object-fit:contain;aspect-ratio:1;display:block}
.kind{color:#a44322}.stats{border-block:1px solid #d6ded9;padding:12px 0;margin:16px 0}
.stats div{display:grid;font-size:19px}.stats small{color:#546761;font-size:10px}
a{color:#10554b;font-weight:600;text-underline-offset:4px}details{border-top:1px solid #dde2dd;margin-top:14px;padding-top:12px}
summary{cursor:pointer;font-weight:600}ul{padding-left:18px}.alert{color:#953719}footer{margin-top:24px}
@media(prefers-reduced-motion:no-preference){label:hover{background:#426966}}
"""


def card(i, row):
    info, review = row["info"], row["review"]
    mesh, lod = info["mesh"], info["report"]["lod"]
    choices = []
    extra = {k: v for k, v in ADDITIONAL.items() if k in row.get("extras", [])}
    for k, label in {**LABELS, **extra}.items():
        if k in artstage.EXTRA and k+".png" not in info.get("files", {}):
            continue
        if k == "lod" and not lod:
            continue
        src = escape(row["folder"] + "/" + k + ".png")
        name = f"v{i}-{k}"
        selected = " checked" if k == "three" else ""
        choices.append(f'<input type="radio" name="v{i}" id="{name}"{selected}><label for="{name}">{label}</label>'
                       f'<figure><img src="{src}" alt="{escape(row["title"])} · {label}"></figure>')
    stats = [(mesh["triangles"], "Triángulos"), (mesh["materials"], "Materiales")]
    if lod:
        stats.extend([(lod["triangles"], "LOD"), (f'{review["lod_iou"]:.1%}', "Silueta LOD")])
    else:
        stats.append((mesh["textures"], "Texturas"))
    data = "".join(f"<div><b>{v}</b><small>{k}</small></div>" for v,k in stats)
    links = []
    if row.get("model"):
        links.append(f'<a href="{escape(row["model"])}" download>Modelo GLB ↓</a>')
    if lod:
        links.append(f'<a href="{escape(row["folder"])}/lod.glb" download>Fondo GLB ↓</a>')
    reasons = review["issues"] + review["warnings"]
    if row.get("vision"):
        v = row["vision"]
        reasons += [f'Opinión de IA · {sum(v["scores"].values())}/100', *v["observations"], *v["blockers"], *v["fixes"]]
    state = "Revisar" if review["issues"] else "Inspección"
    notes = "".join("<li>"+escape(note)+"</li>" for note in reasons)
    if not notes:
        notes = "<li>Sin avisos automáticos. Comprueba lectura, escala y contacto en el juego.</li>"
    return f"""<article><div class="views">{''.join(choices)}</div><div class="desc">
<div class="meta"><h2>{escape(row['title'])}</h2><span class="kind">{escape(row['kind'])}</span></div>
<p>{escape(row['signature'])}</p><div class="stats">{data}</div><nav>{''.join(links)}</nav>
<details><summary>{state} · {len(reasons)} notas</summary><ul>{notes}</ul></details></div></article>"""


def page(base, title, rows):
    index = gp.local(base, "index.html")
    header = escape(title)
    text = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file:">
<title>{header} · Roblox SDD</title><style>{STYLE}</style></head><body><main>
<header><b>Roblox SDD &nbsp; / &nbsp; Taller 3D</b><i>Revisión local &nbsp; · &nbsp; {len(rows):02} modelos</i></header>
<h1>{header}</h1><p>Compara la forma desde varios ángulos. Cambia a <b>Lejos</b> para ver qué detalles
sobreviven a distancia y a <b>LOD</b> para revisar la malla ligera cuando esté disponible.</p>
<section>{''.join(card(i, row) for i,row in enumerate(rows))}</section>
<footer><span>Blender · vista de referencia</span><span>Valida el resultado en Roblox Studio</span></footer>
</main></body></html>"""
    tc.write(index, text.encode())
    return index.relative_to(tc.ROOT).as_posix()


def board(args):
    key = args.id
    base = art.folder(key, True)
    latest = gp.read(gp.local(base, "current.json"))
    path, info = artstage.current(key)
    rows = []
    for label, ref in (("Actual", (path, info)), ("Anterior", None)):
        if not ref and not latest.get("previous"):
            break
        path, info = ref or artstage.record(key, latest["previous"])
        b = info["direction"]["brief"]
        vision_path = gp.local(path, "vision.json")
        rows.append(dict(folder=path.name, title=label, kind=path.name[:8], signature=b["signature"],
                         info=info, review=artreview.inspect(path, info),
                         vision=gp.read(vision_path) if vision_path.exists() else None))
    return dict(board=page(base, key, rows), versions=len(rows))


def produce(args, examples=False):
    if examples:
        d = dict(brief=dict(width_studs=3, copies=1, max_triangles=12000))
        paths = [f"tools/art/recipes/{name}.json" for name in EXAMPLES]
        base = art.local("build/art-examples")
        title = "Estudios de forma"
    else:
        d, paths = art.direction(args.id), args.recipes
        if not 2 <= len(paths) <= 4:
            raise ValueError("Compara entre dos y cuatro recetas.")
        base = gp.local(art.folder(args.id, True), "comparisons")
        title = "Variantes de " + args.id
    base.mkdir(parents=True, exist_ok=True)
    rows, results = [], []
    with tempfile.TemporaryDirectory(dir=base) as temp:
        out = Path(temp) / "gallery"
        out.mkdir()
        for i, rel in enumerate(paths):
            recipe, raw, _ = artmake.compile_recipe(rel)
            name = Path(rel).stem if examples else "option-" + str(i+1)
            mesh = meshcheck.inspect(raw)
            b = d["brief"]
            mesh.update(issues=["Excede el presupuesto."] if mesh["triangles"] > b["max_triangles"] else [],
                        total_visible=mesh["triangles"]*b["copies"])
            if args.mesh_only:
                tc.write(out / (name+".glb"), raw)
                results.append(dict(name=name, triangles=mesh["triangles"], issues=mesh["issues"]))
                continue
            folder = out / name
            info = artstage.process(args, d, raw, mesh, folder, recipe)
            review = artreview.inspect(folder, info)
            vision = None
            if getattr(args, "vision", None):
                views = artreview.paths(folder)
                for j, ref in enumerate(d["refs"]):
                    views["reference-"+str(j+1)] = art.local(ref)
                vision = eyes.critique(views, artreview.prompt(info), args.vision)
            name_text, kind, desc = EXAMPLES[name] if examples else (recipe["name"], name, b["signature"])
            rows.append(dict(folder=name, model=name+".glb", title=name_text, kind=kind, signature=desc,
                             info=info, review=review, vision=vision))
            art.save(folder/"inspection.json", dict(review=review, vision=vision, source=rel,
                                                    sha256=mesh["sha256"], recipe=gp.digest(recipe)))
            results.append(dict(name=name, source=rel, triangles=mesh["triangles"], issues=review["issues"],
                                warnings=review["warnings"], vision=vision))
        if rows:
            page(out, title, rows)
        art.save(out/"report.json", results)
        # Conservar los resultados anteriores. Ningún candidato se copia encima del juego.
        dest = Path(tempfile.mkdtemp(prefix="run-", dir=base))
        out.rename(dest/"models")
    where = (dest/"models").relative_to(tc.ROOT).as_posix()
    return dict(output=where, board=where+"/index.html" if rows else None, models=results,
                passed=not any(row["issues"] for row in results))


def options(command, cmds):
    command("board", "Comparar revisiones del mismo activo", board)
    p = cmds.add_parser("examples", help="Generar una galería de ejemplos sin modificar el proyecto")
    p.set_defaults(handler=art.run, action=lambda args: produce(args, True), strict_art=True)
    c = command("compare", "Probar de dos a cuatro recetas antes de elegir", produce)
    c.add_argument("recipes", nargs="+")
    c.add_argument("--vision", metavar="MODELO:ETIQUETA")
    c.set_defaults(strict_art=True, mesh_only=False)
    for arg in (c, p):
        arg.add_argument("--size", type=int, default=384)
        arg.add_argument("--ratio", type=float, default=.45)
    p.add_argument("--mesh-only", action="store_true")
