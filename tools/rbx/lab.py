"""Laboratorio aislado de prototipos. Cada ejecución local reconstruye sus pruebas."""
import io
import json
from pathlib import Path
import tempfile
import zipfile

from . import art, gameplan as gp, labdesk, labeditor, labmechanics, labrecipe, labrepair, labstudio, labworld, toolchain as tc, uiexternal

TEMPLATES = Path(__file__).resolve().parents[1] / "lab" / "game"
BOARD = Path(__file__).with_name("lab-board.html")
SCRIPTS = ("Rules.luau","Game.server.luau","HUD.client.luau","check.luau")
ORIGINS = ("rules","plan","recipe","ollama","codex","claude")
GUIDE = """# Prototipo de Roblox

Extrae todo el ZIP. Abre game.rbxlx en Roblox Studio como lugar local nuevo, pulsa Play y camina
sobre las placas. Tras la victoria espera ocho segundos. En modo cooperativo prueba con dos clientes.
Para ensayar la ruta sin Studio abre index.html. La prueba del navegador es orientativa.

Con Rojo puedes reconstruir una copia desde esta carpeta con
`rojo build default.project.json -o copia.rbxlx`. El script check.luau se usa solo con Lune.
La receta permite volver a generar el juego desde el harness. Conserva tus modificaciones en una
copia propia. Los informes originales solo sirven para las fuentes intactas.

Los objetivos, la escena y la interfaz utilizan piezas nativas. Sin recursos importados, compras,
datos guardados ni publicación. Revisa títulos, permisos, experiencia móvil y multijugador antes
de considerar una integración al juego. Ninguna prueba automática aprueba el lanzamiento.
"""


def encode(data):
    return gp.encode(data).encode()


def source_files(spec):
    world = labworld.layout(spec)
    base = TEMPLATES.parent / "custom" if "mechanics" in spec else TEMPLATES
    files = {name: (base/name).read_bytes().replace(b"\r\n",b"\n") for name in SCRIPTS}
    if "mechanics" in spec:
        files["Mechanics.luau"] = ("--!strict\nreturn " + labmechanics.literal(spec["mechanics"]) + "\n").encode()
        files["mechanics.json"] = encode(spec["mechanics"])
    if "scene" in spec:
        files["scene.json"] = encode(spec["scene"])
    files.update({"LabConfig.luau":labworld.config(spec,world), "world.json":encode(world),
                  "recipe.json":encode(spec), "LEEME.md":GUIDE.encode()})
    # Vincula el diseño del mapa y el código a la marca sin depender del directorio temporal.
    project = labworld.project(spec,world,"LAB_MARKER")
    digest = gp.digest(dict(version=tc.VERSION, project=project, inputs=hashes(files)))
    marker = "Lab_" + digest[:32]
    server = project["tree"]["ServerScriptService"]
    server[marker] = server.pop("LAB_MARKER")
    files["default.project.json"] = encode(project)
    return files, world, digest, marker


def hashes(files):
    return {name:tc.sha(data) for name,data in files.items()}


def rehearse(folder, spec):
    keys = ("mode","count","players","seed")
    raw = tc.run("lune", "run", str(folder/"check.luau"), *(str(spec[k]) for k in keys), capture=True)
    sim = json.loads(raw)
    if (not isinstance(sim,dict) or sim.get("passed") is not True or sim.get("reset") is not True
            or sim.get("studio") != "pending" or sim.get("rounds") != 1
            or any(sim.get(k)!=spec[k] for k in keys)
            or any(type(sim.get(k)) is not int or sim[k]<1 for k in ("assertions","accepted","rejected"))
            or sorted(sim.get("order",[]))!=list(range(1,spec["count"]+1))):
        raise ValueError("La simulación no demuestra una partida completa con estos parámetros.")
    if "mechanics" in spec:
        final = labmechanics.trace(spec["mechanics"], sim["order"])[-1]
        if any(type(sim.get(k)) is not int or sim[k] != final[k] for k in ("balance", "score")):
            raise ValueError("Los resultados del servidor y el verificador de objetivos difieren.")
    return sim


def board(spec,world,simulation):
    context = dict(recipe=spec,world=world,goal=labworld.goal(spec),simulation=simulation)
    # ASCII escapa también los separadores de línea de JavaScript.
    payload = json.dumps(context,ensure_ascii=True,separators=(",",":"))
    for char in "<>&":
        payload = payload.replace(char, f"\\u{ord(char):04x}")
    html = BOARD.read_text(encoding="utf-8")
    if html.count("__LAB_DATA__")!=1:
        raise ValueError("Falta el punto de montaje del tablero.")
    return html.replace("__LAB_DATA__",payload).encode()


def archive(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def render(folder,spec):
    files,world,digest,marker = source_files(spec)
    for name,data in files.items():
        tc.write(folder/name,data)
    simulation = rehearse(folder,spec)
    place = folder/"game.rbxlx"
    tc.run("rojo","build",str(folder/"default.project.json"),"-o",str(place),capture=True)
    actual = labstudio.sources(place)
    expected = {k:tc.sha(files[name]) for k,name in (("Rules","Rules.luau"),("LabConfig","LabConfig.luau"),
                ("Game","Game.server.luau"),("HUD","HUD.client.luau"))}
    if expected!=actual:
        raise ValueError("El código compilado difiere de las fuentes.")
    files.update({"game.rbxlx":place.read_bytes(),"simulation.json":encode(simulation),
                  "index.html":board(spec,world,simulation)})
    files["game.zip"] = archive(files)
    return files,dict(version=tc.VERSION,id=spec["id"],recipe=spec,marker=marker,digest=digest,
                      passed=True,studio="pending",approved=False,published=False,simulation=simulation,
                      hashes=hashes(files),scope=labrecipe.LIMITS)


def report(folder, origin, result):
    root = folder.relative_to(tc.ROOT).as_posix()+"/"
    return dict(result,origin=origin,sent=origin in ("codex","claude","ollama"),report=root+"report.json",
                board=root+"index.html",place=root+"game.rbxlx",archive=root+"game.zip",project=root+"default.project.json")


def build(spec,origin):
    spec = dict(sorted(labrecipe.validate(spec).items()))
    if origin not in ORIGINS:
        raise ValueError("Origen de la receta inesperado.")
    parent = art.local("build/lab/"+spec["id"])
    parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="draft-",dir=parent) as tmp:
        draft = Path(tmp)
        files,result = render(draft,spec)
        for name in ("index.html","simulation.json","game.zip"):
            tc.write(draft/name,files[name])
        dest = parent/("run-"+draft.name.removeprefix("draft-"))
        data = report(dest,origin,result)
        art.save(draft/"report.json",data)
        draft.rename(dest)
    return data


def checked(relative):
    """No ejecuta archivos del informe. Regenera desde las plantillas en un directorio privado."""
    path = labdesk.report_path(relative)
    data = uiexternal.document(path)
    origin = data.get("origin")
    spec = dict(sorted(labrecipe.validate(data.get("recipe")).items()))
    if origin not in ORIGINS or path.parent.parent.name != spec["id"]:
        raise ValueError("La ruta no coincide con la receta.")
    with tempfile.TemporaryDirectory(prefix="lab-check-") as tmp:
        files,result = render(Path(tmp).resolve(),spec)
    if gp.digest(data)!=gp.digest(report(path.parent,origin,result)):
        raise ValueError("El informe no corresponde a esta versión y receta. Genera una copia nueva.")
    for name,content in files.items():
        item = gp.local(path.parent,name)
        if not item.is_file() or item.stat().st_size != len(content) or item.read_bytes()!=content:
            raise ValueError("Ha cambiado un archivo del prototipo · "+name)
    return data


def output(data):
    print(json.dumps(data,ensure_ascii=False,indent=2))


def create(args):
    if args.design and not args.agent:
        raise ValueError("Elige un agente o --agent manual para diseñar objetivos.")
    if args.execute and not args.agent:
        raise ValueError("La ejecución de IA requiere un agente elegido explícitamente.")
    if args.model and args.agent!="ollama":
        raise ValueError("Usa --model solo con --agent ollama.")
    spec,origin = labrecipe.parse(args)
    if args.agent:
        proposal = labrecipe.advise(args,spec)
        if proposal["preview"]:
            return output(proposal)
        spec,origin = proposal["recipe"],args.agent
    record = build(spec, origin)
    if args.bundle:
        from . import labdelivery
        record = labdelivery.deliver(record)
    output(record)


def plan(args):
    spec,origin = labrecipe.parse(args)
    output(dict(recipe=spec,world=labworld.layout(spec),goal=labworld.goal(spec),origin=origin,
                sent=False,approved=False,scope=labrecipe.LIMITS))


def serve(args):
    record = checked(args.report)
    tc.run("rojo","serve",str(art.local(record["project"])),"--address","127.0.0.1",timeout=None)


def parser(sub):
    from . import labdelivery, labkit
    cmds = sub.add_parser("lab",help="Prototipos jugables aislados desde una idea o un plan").add_subparsers(required=True)
    p = cmds.add_parser("plan",help="Previsualizar la receta y el mapa sin compilar")
    labrecipe.flags(p)
    p.set_defaults(handler=plan)
    for command, help_text in (("build", "Simular la ronda, compilar el lugar y empaquetar las fuentes"),
                               ("deliver", "Compilar y verificar el juego, el editor y los módulos en un ZIP")):
        p = cmds.add_parser(command, help=help_text)
        labrecipe.flags(p)
        p.add_argument("--agent",choices=("manual","ollama","codex","claude"),help="Previsualizar un encargo opcional")
        p.add_argument("--design", action="store_true", help="Pedir al agente reglas de la ronda en formato cerrado")
        p.add_argument("--model",help="Etiqueta de un modelo local de Ollama")
        p.add_argument("--execute",action="store_true",help="Solicitar una receta al agente indicado una vez")
        p.set_defaults(handler=create, bundle=command=="deliver")
    p = cmds.add_parser("check",help="Reconstruir desde cero y comprobar los archivos de un prototipo")
    p.add_argument("report")
    p.set_defaults(handler=lambda args:output(checked(args.report)))
    p = cmds.add_parser("serve",help="Servir un prototipo verificado por Rojo en 127.0.0.1")
    p.add_argument("report")
    p.set_defaults(handler=serve)
    cmds.add_parser("desktop",help="Abrir la ventana del laboratorio local").set_defaults(handler=labdesk.run)
    labstudio.options(cmds)
    labrepair.options(cmds)
    labmechanics.options(cmds)
    labeditor.options(cmds)
    labkit.options(cmds)
    labdelivery.options(cmds)
