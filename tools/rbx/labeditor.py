"""Entrega un editor sin servidor. La exportación sigue sujeta al mismo validador que el CLI."""
import json
from pathlib import Path
import re
import tempfile

from . import art, gameplan as gp, labrecipe, labscene, labworld, toolchain as tc, uiexternal

TEMPLATE = Path(__file__).with_name("lab-editor.html")


def render(spec, recipe_file):
    world = labworld.layout(spec)
    scene = labscene.extract(world)
    labscene.validate(scene, spec["count"])
    context = dict(recipe=spec, recipeFile=recipe_file, scene=scene, palette=world["palette"])
    data = json.dumps(context, ensure_ascii=True, separators=(",", ":"))
    for char in "<>&":
        data = data.replace(char, f"\\u{ord(char):04x}")
    html = TEMPLATE.read_text(encoding="utf-8")
    if html.count("__EDITOR_DATA__") != 1:
        raise ValueError("Falta el bloque de datos del editor.")
    return {"index.html": html.replace("__EDITOR_DATA__", data).encode(),
            "recipe.json": gp.encode(spec).encode(), "scene.json": gp.encode(scene).encode()}


def describe(root, spec):
    return dict(passed=True, id=spec["id"], editor=root+"index.html", recipeFile=root+"recipe.json",
                sceneFile=root+"scene.json", sent=False, published=False, studio="pending")


def generate(spec):
    labrecipe.validate(spec)
    parent = art.local("build/lab/" + spec["id"])
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="staging-", dir=parent) as tmp:
        draft = Path(tmp)
        dest = parent / ("editor-" + draft.name.removeprefix("staging-"))
        result = describe(dest.relative_to(tc.ROOT).as_posix()+"/", spec)
        for key, content in render(spec, result["recipeFile"]).items():
            tc.write(draft/key, content)
        draft.rename(dest)
    return result


def checked(relative):
    match = re.fullmatch(r"(build/lab/([a-z][a-z0-9-]{0,39})/editor-[a-zA-Z0-9_-]+/)index\.html", relative)
    if not match:
        raise ValueError("Usa un editor generado en el proyecto.")
    root, key = match.groups()
    spec = labrecipe.validate(uiexternal.document(art.local(root+"recipe.json")))
    if spec["id"] != key:
        raise ValueError("La receta no corresponde a esta carpeta.")
    result = describe(root, spec)
    for name, expected in render(spec, result["recipeFile"]).items():
        path = art.local(root+name)
        if not path.is_file() or path.stat().st_size != len(expected) or path.read_bytes() != expected:
            raise ValueError("Archivo del editor modificado. Vuelve a generar el editor.")
    return result


def run(args):
    spec, _ = labrecipe.parse(args)
    print(json.dumps(generate(spec), ensure_ascii=False, indent=2))


def options(cmds):
    p = cmds.add_parser("editor", help="Crear un editor visual offline del escenario y una receta reutilizable")
    labrecipe.flags(p)
    p.set_defaults(handler=run)
