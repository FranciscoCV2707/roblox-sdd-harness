"""Extrae módulos pasivos de servidor y un escenario independiente para otro proyecto."""
import json
from pathlib import Path
import tempfile
from xml.etree import ElementTree as ET

from . import art, lab, labmechanics, toolchain as tc


_CHECK = '''--!strict
local serde = require("@lune/serde")
local Rules = require("./Rules")
local config = require("./Mechanics")
local order = { @ORDER@ }
local room = Rules.new(config)
assert(not Rules.complete(room, 1, order[1], 0))
assert(Rules.join(room, 1) and Rules.join(room, 2))
assert(not Rules.complete(room, 1, 0, 0))
for n, index in order do
\tlocal user = if config.shared and n % 2 == 0 then 2 else 1
\tlocal accepted, reason = Rules.complete(room, user, index, n)
\tassert(accepted, reason)
\tassert(not Rules.complete(room, user, index, n))
\tassert(Rules.read(room, 1).progress == n)
\tassert(Rules.read(room, 2).progress == (if config.shared then n else 0))
end
local state = Rules.read(room, 1)
local results = { count = state.progress, score = state.score, balance = state.balance, mask = state.mask }
assert(state.restartAt == #order + 8)
assert(not Rules.reset(room, 1, #order + 7))
assert(Rules.reset(room, 1, #order + 8))
assert(state.round == 2 and state.progress == 0 and state.score == 0 and state.balance == 0)
Rules.leave(room, 1)
Rules.leave(room, 2)
print(serde.encode("json", results))
'''


def mechanics(spec):
    if "mechanics" in spec:
        return labmechanics.validate(spec["mechanics"])
    steps = [dict(label=f"Objetivo {i:02d}", requires=[i-1] if i > 1 and spec["mode"] == "route" else [],
                  cost=0, grant=0, points=0) for i in range(1, spec["count"]+1)]
    return labmechanics.validate(dict(shared=spec["mode"] == "team", resetSeconds=8, steps=steps))


def scene(project):
    area = json.loads(project)["tree"]["Workspace"]["LabWorld"]
    area["$className"] = "Model"
    start = area["Start"]
    start["$className"] = "Part"
    for key in ("Neutral","Enabled","Duration","AllowTeamChangeOnTouch"):
        start["$properties"].pop(key, None)
    start["$properties"]["CanTouch"] = False
    return dict(name="LabWorld", tree=area)


def audit(name, raw, files):
    root = ET.fromstring(raw)
    items = root.findall("Item")
    if root.tag != "roblox" or len(items) != 1:
        raise ValueError("Se requiere una única raíz en el modelo exportado.")
    def label(item):
        return item.findtext("./Properties/*[@name='Name']")
    parent = items[0]
    if name == "Objectives":
        children = parent.findall("Item")
        if (parent.get("class") != "Folder" or label(parent) != "Objectives" or len(children) != 2
                or {label(i) for i in children} != {"Rules","Mechanics"} or len(list(root.iter("Item"))) != 3):
            raise ValueError("El paquete debe contener exactamente dos módulos.")
        for obj in children:
            code = obj.findtext("./Properties/*[@name='Source']")
            if (obj.get("class") != "ModuleScript" or not code
                    or code.encode() != files[label(obj)+".luau"]):
                raise ValueError("Los módulos compilados no coinciden con sus fuentes.")
    elif (name != "Scene" or label(parent) != "LabWorld" or parent.get("class") != "Model"
          or any(i.get("class") not in ("Model","Folder","Part") for i in root.iter("Item"))
          or len([i for i in parent.findall("Item") if label(i) == "Start" and i.get("class") == "Part"]) != 1):
        raise ValueError("El modelo de escenario debe contener solo geometría y agrupaciones.")


def export(relative):
    record = lab.checked(relative)
    spec = record["recipe"]
    original, _, digest, marker = lab.source_files(spec)
    if (record["digest"] != digest or record["marker"] != marker
            or any(record["hashes"][k] != h for k,h in lab.hashes(original).items())):
        raise ValueError("Las plantillas cambiaron después de comprobar la partida.")
    rules = mechanics(spec)
    order = record["simulation"]["order"]
    expected = dict(labmechanics.trace(rules,order)[-1], count=len(order))
    game = lab.TEMPLATES.parent/"custom"/"Rules.luau"
    guide = Path(__file__).resolve().parents[2]/"docs"/"lab-kit.md"
    modules = {"$className":"Folder", "Rules":{"$path":"Rules.luau"}, "Mechanics":{"$path":"Mechanics.luau"}}
    files = {
        "Rules.luau":game.read_bytes().replace(b"\r\n",b"\n"),
        "Mechanics.luau":("--!strict\nreturn " + labmechanics.literal(rules) + "\n").encode(),
        "check.luau":_CHECK.replace("@ORDER@",", ".join(map(str,order))).encode(),
        "Objectives.project.json":lab.encode(dict(name="Objectives",tree=modules)),
        "Scene.project.json":lab.encode(scene(original["default.project.json"])),
        "mechanics.json":lab.encode(rules),
        "recipe.json":original["recipe.json"],
        "README.md":guide.read_text(encoding="utf8").encode(),
    }
    parent = art.local(record["report"]).parent
    with tempfile.TemporaryDirectory(prefix="draft-",dir=parent) as tmp:
        draft = Path(tmp)
        for name,data in files.items():
            tc.write(draft/name,data)
        observed = json.loads(tc.run("lune","run",str(draft/"check.luau"),capture=True))
        if observed != expected or not all(type(n) is int for n in observed.values()):
            raise ValueError("La prueba de eventos de servidor no coincide con la simulación de objetivos.")
        for name in ("Objectives","Scene"):
            dest = draft/(name+".rbxmx")
            tc.run("rojo","build",str(draft/(name+".project.json")),"-o",str(dest),capture=True)
            files[dest.name] = dest.read_bytes()
            audit(name,files[dest.name],files)
        files["kit.zip"] = lab.archive(files)
        tc.write(draft/"kit.zip",files["kit.zip"])
        folder = parent/("kit-"+draft.name.removeprefix("draft-"))
        base = folder.relative_to(tc.ROOT).as_posix()+"/"
        result = dict(passed=True, digest=digest, archive=base+"kit.zip", modules=base+"Objectives.rbxmx",
                      scenery=base+"Scene.rbxmx", report=base+"result.json", hashes=lab.hashes(files),
                      simulation=observed, shared=rules["shared"], studio="pending", installed=False, published=False)
        art.save(draft/"result.json",result)
        draft.rename(folder)
    return result


def options(cmds):
    p = cmds.add_parser("kit",help="Exportar módulos de objetivos y geometría para otro juego de Roblox")
    p.add_argument("report",help="Ruta al informe de la ronda verificada")
    p.set_defaults(handler=lambda args:lab.output(export(args.report)))
