"""Añadir adaptadores y módulos a copias de un experimento local. Nunca se modifica el ZIP original."""
from io import BytesIO
import json
import re
from pathlib import Path
import tempfile
from zipfile import ZipFile

from . import (audioplan, build17, delivery17, fusion16, gameplan as gp, gameproduction,
               packages18, rebirthxml, source17, stream15, toolchain as tc, triple17, variants16 as v)

TEMPLATES = Path(__file__).resolve().parents[1] / "integrations18"
PROFILE = "ProfileStore"
CAMPAIGN = "src/server/Main.server.luau"
ANCHOR = "Hooks.progress(member, index, s.score, s.inventory, s.won, credit)"
WIN = """
					if s.won then
						local best = tonumber(member:GetAttribute("HarnessCampaignBest")) or 0
						member:SetAttribute("HarnessCampaignBest", math.max(best, s.score))
						member:SetAttribute("HarnessCampaignWins", (tonumber(member:GetAttribute("HarnessCampaignWins")) or 0) + 1)
					end"""


def options(p):
    p.add_argument("--ui", choices=packages18.UI, default="native", help="Panel de equipo de Fusion u OnyxUI")
    p.add_argument("--profiles", choices=("off", "mock", "live"), default="off",
                   help="Récords y victorias por jugador, independientes del comercio")
    p.add_argument("--allow-live", action="store_true", help="Habilitar persistencia solo en Final fuera de Studio")


def selected(args):
    v.require((args.profiles == "live") == args.allow_live, "El modo live y --allow-live deben usarse juntos.")
    return packages18.select(args.profiles != "off", args.ui)


def _once(raw, token, text):
    v.require(raw.count(token) == 1, "Cambió la plantilla del adaptador. Revisa " + token)
    return raw.replace(token, text)


def _offline_studio(raw):
    # ProfileStore sondea el acceso a Studio con un SetAsync incluso cuando se elige Mock.
    start = b"-- DataStore API access check:"
    end = b"-- Update loop:"
    v.require(raw.count(start) == raw.count(end) == 1 and raw.index(start) < raw.index(end),
              "Revisa la comprobación de acceso de ProfileStore.")
    guard = b'type(profile_key) ~= "string" or string.len(profile_key) == 0'
    v.require(raw.count(guard) == 2, "Revisa la validación de claves de ProfileStore.")
    raw = raw.replace(guard, b'type(profile_key) ~= "string" or profile_key == ""')
    return raw.split(start)[0] + b"""-- Modified by Roblox SDD Harness 18. Studio never probes live DataStore keys.
-- RemoveAsync and VersionQuery compare string keys to "" for Luau type compatibility.
DataStoreState = if IsStudio then "NoAccess" else "Access"
ProfileStore.DataStoreState = DataStoreState

""" + end + raw.split(end)[1]


def transform(base, game, ui, profiles, modules):
    files = dict(base)
    project = json.loads(files[source17.PROJECT])
    v.require(all(path == source17.PROJECT or path in source17.MODELS or source17.SOURCE.fullmatch(path)
                  for path in base), "El proyecto contiene archivos incompatibles.")
    source17.check_tree(project, base)
    v.require(set(modules) == set(packages18.select(profiles != "off", ui)), "Conjunto de módulos incompatible.")
    for name, package in modules.items():
        server = name == PROFILE
        service = project["tree"]["ServerScriptService" if server else "ReplicatedStorage"]
        packages = service.setdefault("Packages", {"$className":"Folder"})
        v.require(name not in packages, "Ya existe el módulo " + name)
        path = "vendor/" + name
        packages[name] = {"$path":path + ("/ProfileStore.luau" if server else "/src")}
        for sub, raw in package.items():
            if sub.endswith(".storybook.luau"):
                continue
            files[path + "/" + sub] = _offline_studio(raw) if server and sub == "ProfileStore.luau" else raw
    if profiles != "off":
        source = (TEMPLATES/"ProfileRuntime.server.luau").read_text(encoding="utf8")
        source = _once(source, '"HARNESS_GAME_ID"', json.dumps(audioplan.slug(game)))
        if profiles == "live":
            source = _once(source, "local live = false", "local live = true")
        files["src/server/ProfileRuntime.server.luau"] = source.encode()
        files["src/server/ProfileSession.luau"] = (TEMPLATES/"ProfileSession.luau").read_bytes()
        if CAMPAIGN in files:
            files[CAMPAIGN] = _once(files[CAMPAIGN].decode(), ANCHOR, ANCHOR + WIN).encode()
    if ui != "native":
        source = (TEMPLATES/"Dashboard.client.luau").read_text(encoding="utf8")
        if ui == "onyx":
            source = _once(source, "local useOnyx = false", "local useOnyx = true")
        files["src/client/Dashboard.client.luau"] = source.encode()
        files["src/client/DashboardModel.luau"] = (TEMPLATES/"DashboardModel.luau").read_bytes()
    files[source17.PROJECT] = gp.encode(project).encode()
    return files


def _verify_modules(raw, files):
    sources = rebirthxml.scripts(raw)
    for name, data in files.items():
        if not name.startswith("vendor/") or not name.endswith((".lua", ".luau")):
            continue
        _, module, _, *parts = name.split("/")
        if module == PROFILE:
            route = "ServerScriptService/Packages/ProfileStore"
        else:
            stem = Path(parts.pop()).stem
            if stem != "init":
                parts.append(stem)
            route = "/".join(["ReplicatedStorage", "Packages", module, *parts])
        v.require(sources.get(route) == data.decode("utf8").replace("\r\n","\n"),
                  "Falta un módulo o difiere su contenido · " + route)


def build(root, files):
    for key, raw in files.items():
        tc.write(gp.local(root, key), raw)
    gameproduction.analyze(root)
    output = root/"game.rbxlx"
    tc.run("rojo", "build", str(root/source17.PROJECT), "-o", str(output), capture=True)
    raw = output.read_bytes()
    checks = fusion16.check(raw)
    build17.inspect_sources(raw, files)
    _verify_modules(raw, files)
    return raw, dict(checks, project_sources_checked=True, vendor_sources_verified=True)


def run(folder, state, args):
    names = selected(args)
    v.require(names, "Selecciona --ui fusion/onyx o --profiles mock/live.")
    v.require(triple17.local_projects(state) and "bundle" in state["slots"].get("final", {}),
              "Se necesitan los proyectos locales verificados de variants auto.")
    delivery17.validate(folder, state)
    final = state["slots"]["final"]
    v.require(fusion16.audit(folder, state)["passed"], "Revisa la fusión antes de añadir paquetes.")
    modules = packages18.sources(names)
    lock = packages18.lock()
    parent = gp.local(tc.ROOT, "build/variants/" + state["id"])
    receipt = dict(schema=1, version=tc.VERSION, id=state["id"], ui=args.ui,
                   packages={k:lock[k] for k in names}, original_sha256=final["bundle_sha256"],
                   projects={}, studio="pending", published=False, billing=False)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp)
        manifest = {}
        def put(name, data):
            manifest[name] = stream15.add(archive, name, BytesIO(data), len(data))
        with ZipFile(stage/"Integraciones.zip", "x") as archive:
            for slot in (*v.keys(state), "final"):
                label = slot.capitalize()
                selection = final["selection"] if slot == "final" else dict.fromkeys(triple17.component_names(state), slot)
                mode = "mock" if slot != "final" and args.profiles == "live" else args.profiles
                base = triple17.files_for(folder, state, selection)
                files = transform(base, state["complete"]["game"], args.ui, mode, modules)
                raw, checks = build(stage/label, files)
                for key, data in sorted(files.items()):
                    put(label + "/" + key, data)
                put(label + "/game.rbxlx", raw)
                receipt["projects"][slot] = dict(checks, profiles=mode, selection=selection,
                                                  original=state["slots"][slot]["sha256"])
            put("Integraciones.json", gp.encode(receipt).encode())
            put("LEEME.md", (delivery17.GUIDE + "\n" + GUIDE).encode())
            with ZipFile(gp.local(tc.ROOT, final["bundle"])) as original:
                for key in ("Comparacion.html", "Comparacion.json", "Requisitos.json", "Resultado.json",
                            "Multijugador.json", "Licencias.json"):
                    if key in original.namelist():
                        put(key, original.read(key))
            put("Archivos.json", gp.encode(manifest).encode())
        digest = stream15.verify(stage/"Integraciones.zip", manifest)
        dest = gp.local(parent, "integraciones-" + digest[:20])
        if dest.exists():
            v.require(tc.file_sha(gp.local(dest, "Integraciones.zip")) == digest, "El ZIP anterior cambió.")
            verify_projects(dest, manifest)
        else:
            stage.rename(dest)
    state["integrations"] = dict(original=final["bundle_sha256"], sha256=digest)
    v.save(folder, state)
    return dict(receipt, bundle=v.location(dest/"Integraciones.zip"), bundle_sha256=digest,
                place=v.location(dest/"Final/game.rbxlx"))


def verify_projects(dest, manifest):
    labels = ("A","B","C","D","Final") if "D/game.rbxlx" in manifest else ("A","B","C","Final")
    for label in labels:
        root = gp.local(dest, label)
        expected = {k for k in manifest if k.startswith(label + "/")}
        seen = set()
        for path in root.rglob("*"):
            v.require(not path.is_symlink() and path.resolve() == path, "Se detectó un enlace en la entrega.")
            if path.is_dir():
                continue
            key = path.relative_to(dest).as_posix()
            v.require(key in expected and tc.file_sha(path) == manifest[key], "Hay cambios en la copia · " + key)
            seen.add(key)
        v.require(expected and expected == seen, "Faltan archivos en el proyecto " + label)


def audit(state):
    previous = state.get("integrations", {})
    digest = previous.get("sha256", "")
    v.require(re.fullmatch("[0-9a-f]{64}", digest) and previous["original"] ==
              state["slots"]["final"].get("bundle_sha256"), "Usa variants equip sobre la fusión vigente.")
    dest = gp.local(tc.ROOT, "build/variants/" + state["id"] + "/integraciones-" + digest[:20])
    archive = gp.local(dest, "Integraciones.zip")
    v.require(tc.file_sha(archive) == digest, "El paquete equipado cambió.")
    with ZipFile(archive) as z:
        inventory = z.read("Archivos.json")
        manifest = json.loads(inventory)
        receipt = json.loads(z.read("Integraciones.json"))
    v.require(receipt["original_sha256"] == previous["original"] and receipt["id"] == state["id"],
              "La entrega pertenece a otra fusión.")
    manifest["Archivos.json"] = tc.sha(inventory)
    stream15.verify(archive, manifest)
    verify_projects(dest, manifest)
    return dict(verified=True, bundle_sha256=digest, projects=len(receipt["projects"]), studio="pending")


GUIDE = """## Adaptadores opcionales

Consulta Integraciones.json para ver el modo de cada proyecto. La comparación y los resultados locales
corresponden a las variantes originales antes de añadir el panel y los perfiles. Prueba los controles,
el panel con varios clientes y la reconexión en Studio antes de publicar. La carpeta vendor contiene las
licencias. El adaptador de ProfileStore omite la escritura de sondeo en Studio. En modo mock los récords
son temporales. Solo Final puede llevar el adaptador en live y solo se activa en servidores publicados.
"""
