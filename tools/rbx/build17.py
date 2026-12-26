"""Compilar cada candidato en un directorio nuevo y verificar las fuentes que contiene el XML."""
import json
from pathlib import Path
import tempfile
from xml.etree import ElementTree as ET

from . import (fusion16, gameplan as gp, gameplay, gameproduction, hybrid14, market13, quality,
               source17, toolchain as tc, variants16 as v, worldkit)

TARGETS = {
    "venue": {"mapa":"src/server/Scenery.luau", "mecanicas":source17.RULES,
              "interfaz":"src/client/Interface.client.luau"},
    "campaign": {"mapa":"src/server/Art.luau", "mecanicas":source17.RULES,
                 "interfaz":"src/client/HUD.client.luau"},
}
PREFIXES = {"server":"ServerScriptService/Server", "shared":"ReplicatedStorage/Shared",
            "audio":"StarterPlayer/StarterPlayerScripts/AdaptiveAudio",
            "client":"StarterPlayer/StarterPlayerScripts/Client"}


def logical(name):
    _, area, stub = name.split("/", 2)
    return PREFIXES[area] + "/" + stub.split(".")[0]


def contract(family):
    components = {k: {"path":logical(name)} for k,name in TARGETS[family].items()}
    return dict(schema=1, components=components)


def inspect_sources(raw, files):
    """Comprobar también el subdirectorio y la clase, no solo el nombre corto de la fuente."""
    root = ET.fromstring(raw)
    for name, data in files.items():
        if not source17.SOURCE.fullmatch(name):
            continue
        parent = root
        for segment in logical(name).split("/"):
            rows = [row for row in parent.findall("Item")
                    if row.findtext("./Properties/string[@name='Name']", row.get("class")) == segment]
            v.require(len(rows) == 1, "Ruta ausente o ambigua en Rojo · " + name)
            parent = rows[0]
        kind = ("Script" if ".server." in name else "LocalScript" if ".client." in name else "ModuleScript")
        v.require(parent.get("class") == kind and
                  parent.findtext("./Properties/*[@name='Source']") == data.decode("utf8").replace("\r\n","\n"),
                  "El XML no contiene la fuente prevista · " + name)


def build(files):
    """Inspección estática sin ejecutar scripts del lugar."""
    v.require(all(k in (source17.PROJECT, *source17.MODELS) or source17.SOURCE.fullmatch(k)
                  for k in files), "Fichero fuera de la compilación.")
    source17.check_tree(json.loads(files[source17.PROJECT]), files)
    with tempfile.TemporaryDirectory(prefix="rbx17-") as tmp:
        root = Path(tmp).resolve()
        for name, data in files.items():
            tc.write(gp.local(root, name), data)
        gameproduction.analyze(root)
        tc.run("rojo", "build", str(root/source17.PROJECT), "-o", str(root/"game.rbxlx"), capture=True)
        raw = (root/"game.rbxlx").read_bytes()
        checks = fusion16.check(raw)
        inspect_sources(raw, files)
        return raw, dict(checks, typechecked=True)


def simulate(project, generated_rules):
    """Solo para reglas recién generadas por la plantilla local. Nunca para importaciones o revisiones."""
    with tempfile.TemporaryDirectory(prefix="reglas-") as tmp:
        root = Path(tmp).resolve()
        tc.write(root / source17.RULES, generated_rules)
        if project.family == "venue":
            check = (tc.ROOT / "tools/venue/check.luau").read_text(encoding="utf8")
            tc.write(root/"check.luau", check.replace('require("./Rules")','require("./src/server/Rules")').encode())
            output = hybrid14.run_tests(root/"check.luau", timeout=30)
            v.require(output.strip().startswith("ok - venue"), "Fallo de reglas de partida continua.")
            stats = market13.economy(root, project.spec)["results"][0]
            v.require(stats["wins"] > 0, "Los participantes simulados no lograron ganar ninguna ronda.")
            return dict(rounds=stats["sessions"], wins=stats["wins"], losses=stats["losses"], economy=True)
        config = worldkit.normalize(project.spec)
        script = ("--!strict\nreturn " + worldkit._literal(config) + "\n").encode()
        tc.write(root/"src/shared/Config.luau", script)
        plan = gameplay.install(project.spec, root)
        for path in (root/"src").rglob("*.luau"):
            name = path.relative_to(root).as_posix()
            if name != source17.RULES:
                v.require(project.files.get(name) == path.read_bytes(), "Cambió la campaña · " + name)
        cases = []
        for key in plan["available"]:
            module = gameplay.PACKS[key][0]
            log = hybrid14.run_tests(root/"tests/luau"/("check-"+module+".luau"))
            v.require(log.strip() == "PASS "+module, "Falló la actividad " + key)
            cases.append("PACK-" + key.upper() + "-R1")
        for template, ids in [("worldkit/run.luau",[f"WORLD-R{i}" for i in range(1,6)]),
                              ("production/Bots.luau",["PLAY-R1"])]:
            path = root / "tests/luau" / Path(template).name
            tc.write(path, (tc.ROOT / "tools" / template).read_bytes())
            cases.extend(quality.parse_tap(hybrid14.run_tests(path, timeout=60), ids))
        return dict(rounds=16, wins=16, losses=0, tests=cases)
