"""Paquetes portátiles y comprobaciones finales, sin instalación, conexión o publicación."""
from argparse import Namespace
import json
from pathlib import Path
import tempfile
from xml.etree import ElementTree

from . import art, gameplan as gp, lab, labeditor, labkit, labrepair, toolchain as tc

ROOT = Path(__file__).resolve().parents[2]
GUIDE = """# Laboratorio de Roblox

Extrae todo el ZIP. Abre juego/index.html en un navegador para ensayar las reglas o juego/game.rbxlx en
Roblox Studio para jugar en una copia local. Camina sobre las placas, revisa el saldo cuando corresponda,
completa los objetivos y espera ocho segundos. Prueba la cooperación con dos clientes en Studio.

## Cambiar el mapa

Abre editor/index.html, mueve las placas, coloca piezas y guarda el plano. Copia la carpeta editor a la
raíz de tu proyecto del harness en un directorio libre y coloca ahí también el JSON descargado, al lado
de la carpeta editor. Ejecuta desde la raíz el comando que muestra el editor. El archivo de receta
conserva las reglas. Una nueva compilación genera un lugar distinto y conserva las copias anteriores.

## Aprovechar el contenido en un juego existente

En modulos/README.md encontrarás cómo usar los objetivos mediante eventos validados en el servidor.
Puedes importar la geometría y las reglas por separado. No hace falta instalar ningún plugin para jugar.

## Probar en Studio

Las comprobaciones de la entrega son locales. La prueba interactiva, la física y el multijugador en
Roblox siguen pendientes. Para utilizar el adaptador MCP desde el harness, compila otra copia con
`python harness.py lab build ensayo --recipe editor/recipe.json` y sigue la guía de Studio con el
informe nuevo. No se incluyen credenciales, datos de jugadores ni permisos de publicación.
"""


def include(target, prefix, folder, hashes, skip):
    for name, digest in hashes.items():
        if name in skip:
            continue
        if Path(name).name != name or "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("Ruta de paquete inválida.")
        content = gp.local(folder, name).read_bytes()
        if tc.sha(content) != digest:
            raise ValueError("El paquete cambió durante la entrega.")
        target[prefix + "/" + name] = content


def deliver(record):
    report = record["report"]
    kit = labkit.export(report)
    preview = labrepair.repair(Namespace(report=report, execute=False, inspect_only=True, min_fps=0, delay=4))
    if (kit["digest"] != record["digest"] or preview["digest"] != record["digest"]
            or not preview["preview"] or preview["attempts"] or not kit["passed"]):
        raise ValueError("Falló la revisión local del paquete.")
    folder = art.local(report).parent
    spec = record["recipe"]
    files = {"EMPIEZA-AQUI.md": GUIDE.encode()}
    include(files, "juego", folder, record["hashes"], {"game.zip"})
    include(files, "modulos", art.local(kit["report"]).parent, kit["hashes"], {"kit.zip"})
    for name, content in labeditor.render(spec, "editor/recipe.json").items():
        files["editor/"+name] = content
    manifest = dict(version=tc.VERSION, id=record["id"], digest=record["digest"],
                    order=preview["order"], hashes=lab.hashes(files), studio="pending",
                    published=False, approved=False)
    files["manifest.json"] = lab.encode(manifest)
    data = lab.archive(files)
    path = folder/"delivery.zip"
    tc.write(path, data)
    return dict(passed=True, id=record["id"], version=tc.VERSION, report=report, sent=record["sent"],
                place=record["place"], board=record["board"], kit=kit["archive"], modules=kit["modules"],
                scenery=kit["scenery"], archive=path.relative_to(tc.ROOT).as_posix(), sha256=tc.sha(data),
                simulation=record["simulation"], studio="pending", published=False, approved=False)


def guard():
    source = ROOT/"tools/lab/plugin"
    proof = json.loads(tc.run("lune", "run", str(source/"check.luau"), capture=True))
    if (proof.get("passed") is not True or proof.get("studio") != "pending"
            or type(proof.get("assertions")) is not int or proof["assertions"] < 1):
        raise ValueError("Fallaron las comprobaciones del plugin local.")
    parent = art.local("build/lab")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="draft-", dir=parent) as tmp:
        draft = Path(tmp)
        dest = draft/"Guard.rbxmx"
        tc.run("rojo", "build", str(source/"default.project.json"), "-o", str(dest), capture=True)
        root = ElementTree.fromstring(dest.read_bytes())
        found = []
        for item in root.iter("Item"):
            kind = item.get("class")
            name = item.findtext("./Properties/*[@name='Name']")
            found.append((kind, name))
            if kind in ("Script","ModuleScript"):
                expected = "Guard.server.luau" if kind == "Script" else "Snapshot.luau"
                if item.findtext("./Properties/*[@name='Source']") != (source/expected).read_text(encoding="utf-8"):
                    raise ValueError("El plugin compilado contiene código inesperado.")
        if sorted(found) != [("Model","Guard"), ("ModuleScript","Snapshot"), ("Script","Guard")]:
            raise ValueError("Modelo de plugin inesperado.")
        tc.write(draft/"README.md", (ROOT/"docs/lab-guard.md").read_bytes())
        folder = parent/("guard-"+draft.name.removeprefix("draft-"))
        info = dict(proof, installed=False, published=False, sha256=art.fingerprint(dest),
                    plugin=(folder/dest.name).relative_to(tc.ROOT).as_posix())
        art.save(draft/"verification.json", info)
        draft.rename(folder)
    return info


def options(cmds):
    p = cmds.add_parser("guard", help="Probar y compilar el plugin local de restauración sin instalarlo")
    p.set_defaults(handler=lambda args: lab.output(guard()))
