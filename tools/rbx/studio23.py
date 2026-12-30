"""Sesiones secuenciales de Studio en copias locales. El diagnóstico de WEPPY es optativo."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sys
import time
import xml.etree.ElementTree as ET

from . import (gameplan as gp, govern15, jobqueue, mcpserver, privacy19, rebirthxml,
               rehearsal, studio_mcp, studio_test, toolchain as tc, triple17, variants16 as v)

# Sin permisos de escritura en el árbol. Solo se inserta una huella hexadecimal calculada aquí.
CHECK = """
local r = game:GetService("RunService")
if not (r:IsStudio() and game.PlaceId == 0 and game.GameId == 0 and @MODE@) then return "WRONG_MODE" end
local hits = 0
for _, node in game:GetService("ReplicatedStorage"):GetChildren() do
    if string.sub(node.Name, 1, 6) == "SDD23_" then
        if node.Name ~= "SDD23_@ID@" or not node:IsA("Folder") then return "OTHER" end
        hits += 1
    end
end
if hits ~= 1 then return "MISSING" end
return "CONFIRMED_" .. "@ID@"
"""
CAMERA_FRAME = """
assert(run:IsRunning() and run:IsClient())
local camera = assert(workspace.CurrentCamera)
local p = Vector3.new(cmd[1],cmd[2],cmd[3])
local target = Vector3.new(cmd[4],cmd[5],cmd[6])
local up = math.abs((target-p).Unit.Y) > 0.99 and Vector3.xAxis or Vector3.yAxis
camera.CameraType = Enum.CameraType.Scriptable
local frame = CFrame.lookAt(p, target, up)
camera.CFrame = frame
camera.FieldOfView = 70
task.wait(0.25)
assert((camera.CFrame.Position-p).Magnitude < 0.1 and camera.CFrame.LookVector:Dot(frame.LookVector) > 0.999)
"""
CAMERA = CAMERA_FRAME + "return result({framed=true})\n"
WEPPY_TOOLS = {"system_info", "query_instances", "manage_scripts", "manage_logs", "manage_sync"}


def selected(state, slots):
    available = (*v.keys(state), *(("final",) if "final" in state["slots"] else ()))
    result = slots or available
    v.require(set(result) <= set(available) and len(set(result)) == len(result),
              "Elige variantes existentes sin repetirlas.")
    return result


def copy_info(folder, state, slot, create=False):
    item = state["slots"][slot]
    sha = item["sha256"]
    raw = v.content(folder, sha)
    v.check_export(raw)
    token = gp.digest([state["id"], slot, sha])
    root, _ = rebirthxml._tree(raw)
    stores = root.findall("./Item[@class='ReplicatedStorage']")
    v.require(len(stores) <= 1, "ReplicatedStorage ambiguo.")
    store = stores[0] if stores else ET.SubElement(root, "Item", {"class": "ReplicatedStorage",
                                                                  "referent": "Store_" + token})
    v.require(not any(rebirthxml._item(n)[1].startswith("SDD23_") for n in store.findall("Item")),
              "El lugar ya contiene un marcador reservado.")
    marker = ET.SubElement(store, "Item", {"class": "Folder", "referent": "SDD23_" + token})
    ET.SubElement(ET.SubElement(marker, "Properties"), "string", name="Name").text = "SDD23_" + token
    data = ET.tostring(root, encoding="utf-8")
    path = gp.local(tc.ROOT, f"build/studio-batch/{state['id']}/{slot}-{token[:16]}.rbxlx")
    if create and not path.exists():
        tc.write(path, data)
    v.require(path.is_file() and path.stat().st_size == len(data) and tc.file_sha(path) == tc.sha(data),
              "Falta la copia o ha cambiado. Conserva las ediciones aparte y repite prepare.")
    return dict(slot=slot, place_sha256=sha, copy_sha256=tc.sha(data), marker=token, file=v.location(path))


def playable(state, slot):
    # Una importación, incluso revisada o restaurada, nunca autoriza ejecutar sus fuentes.
    row = state["slots"][slot]
    if slot == "final":
        return row.get("origin") in ("merged", "rollback") and bool(row.get("selection")) and \
            triple17.local_projects(state, row["selection"])
    return triple17.local_projects(state, dict.fromkeys(triple17.component_names(state), slot))


def bindings(folder):
    path = gp.local(folder, "studio-bindings.json")
    if not path.exists():
        return {}
    doc = v.read_json(path, 65536)
    v.require(doc.pop("seal") == gp.digest(doc), "Registro de ventanas alterado.")
    return doc["bindings"]


def check_window(client, sid, info, running=False):
    listing = client.call("list_roblox_studios")
    if isinstance(listing, dict):
        listing = listing.get("studios", listing.get("instances"))
    v.require(isinstance(listing, list) and sum(1 for row in listing if isinstance(row, dict)
              and row.get("studio_id", row.get("id", row.get("studioId"))) == sid) == 1,
              "Ventana ausente o ambigua. Vuelve a consultar studio-mcp list y usa bind.")
    if not running:
        client.require_local_edit(sid)
    mode = "r:IsRunning() and r:IsServer()" if running else "not r:IsRunning()"
    code = CHECK.replace("@MODE@", mode).replace("@ID@", info["marker"])
    reply = client.execute(sid, code, model="Server" if running else "Edit")
    v.require(re.search(r"\bCONFIRMED_" + info["marker"] + r"\b", json.dumps(reply)),
              "La ventana no confirmó esta copia, su estado o el marcador.")


def bind(folder, state, slot, sid):
    v.require(isinstance(sid, str) and 1 <= len(sid) <= 200 and sid.isprintable() and sid == sid.strip(),
              "Usa un studio_id de studio-mcp list.")
    selected(state, [slot])
    sessions = bindings(folder)
    v.require(all(k == slot or r["studio_id"] != sid for k, r in sessions.items()),
              "Esta ventana ya está vinculada a otra variante. Usa unbind.")
    info = copy_info(folder, state, slot)
    with jobqueue.exclusive("studio-capture.lock"), rehearsal.control(sid), studio_mcp.Studio() as client:
        check_window(client, sid, info)
    sessions[slot] = dict(info, studio_id=sid)
    save_bindings(folder, sessions)
    return sessions[slot]


def open_copies(folder, state, args):
    from . import pilot13

    slots = selected(state, args.slots)
    v.require(all(playable(state, slot) for slot in slots),
              "Solo se abren automáticamente las variantes de origen local comprobado.")
    plans = [copy_info(folder, state, slot, True) for slot in slots]
    if not args.execute:
        return dict(executed=False, copies=plans)
    v.require(not set(slots).intersection(bindings(folder)), "Desvincula las ventanas anteriores con unbind.")
    opened = []
    for info in plans:
        govern15.ready("studio", attempts=1)
        path = gp.local(tc.ROOT, info["file"])
        v.require(tc.file_sha(path) == info["copy_sha256"], "Copia modificada antes de abrir.")
        v.require(pilot13._launch(path) is not None,
                  "No se encontró Studio MCP instalado en Windows o macOS. Abre la copia manualmente.")
        with studio_mcp.Studio() as client:
            sid = pilot13._select(client, path)
        opened.append(bind(folder, state, info["slot"], sid))
    return dict(executed=True, windows=opened)


def save_bindings(folder, sessions):
    doc = dict(bindings=sessions)
    doc["seal"] = gp.digest(doc)
    tc.write(gp.local(folder, "studio-bindings.json"), gp.encode(doc).encode())


def sample(client, sid, record, capture):
    console = json.dumps(client.call("get_console_output", sid), ensure_ascii=False)
    record.update(console_sha256=tc.sha(console.encode()), error_signals=len(re.findall(
        r"(?i)\b(?:MessageError|ScriptError|error|stack begin|assertion failed)\b", console)))
    if capture:
        gp.local(tc.ROOT, "build")
        image = Path(studio_mcp.save_image(client.call("screen_capture", sid))["image"])
        record.update(image=v.location(image), image_sha256=tc.file_sha(image))


def observe(client, sid, info, row, args):
    check_window(client, sid, info)
    if not args.play:
        sample(client, sid, row, args.capture)
        return
    from . import playtest, worldkit

    def invoke(model, snippet, cmd=None):
        ticket = "SDD23_" + info["marker"]
        source = 'local ticket = "' + ticket + '"\n' + playtest.GUARD
        if cmd is not None:
            source += "local cmd = " + worldkit._literal(cmd) + "\n"
        data = studio_test.extract(client.execute(sid, source + snippet, timeout=30, model=model))
        v.require(data.get("ticket") == ticket, "Studio respondió desde otra copia.")
        return data

    phone = invoke("Edit", playtest.PHONE) if args.mobile else None
    if phone is not None:
        v.require(isinstance(phone.get("device"), str) and type(phone.get("changed")) is bool,
                  "No se pudo comprobar el teléfono seleccionado.")
        row.update(device=phone["device"], restore="pending" if phone["changed"] else "unneeded")
    try:
        # Un fallo al iniciar puede dejar una sesión activa. Nunca repetir la acción.
        row["play"] = "check_manually"
        client.play(sid, True)
        time.sleep(args.seconds)
        # Solo se reintenta la sonda de lectura si todavía no existe el servidor.
        for delay in (0, 1, 2, 4):
            if delay:
                time.sleep(delay)
            try:
                check_window(client, sid, info, running=True)
                break
            except ValueError as exc:
                if delay == 4 or not str(exc).startswith("Falló execute_luau"):
                    raise
        try:
            if args.camera:
                from . import live26
                live = getattr(args, "live_ui", False)
                reply = invoke("Client", CAMERA_FRAME + live26.PROBE if live else CAMERA, args.camera)
                v.require(reply.get("framed") is True, "No se pudo comprobar el encuadre.")
                if live:
                    row["layout"] = live26.analyze(reply.get("layout"))
            sample(client, sid, row, args.capture)
        finally:
            # No detener una copia nueva que haya heredado la ventana.
            check_window(client, sid, info, running=True)
            client.play(sid, False)
            row["play"] = "stop_requested"
        check_window(client, sid, info)
        row["play"] = "stopped"
    finally:
        if phone and phone["changed"]:
            check_window(client, sid, info)
            v.require(invoke("Edit", playtest.RESTORE, {"device": phone["device"]}).get("restored") is True,
                      "Comprueba el emulador en Studio.")
            row["restore"] = "done"


def batch(folder, state, args):
    v.require(not args.mobile or args.play, "Usa --mobile junto con --play.")
    if args.camera:
        v.require(args.capture and args.play and all(abs(x) <= 100000 for x in args.camera)
                  and sum((x-y)**2 for x, y in zip(args.camera, args.camera[3:])) > 0.01,
                  "Usa --play --capture y una cámara con posición y destino distintos.")
    sessions = bindings(folder)
    targets = {}
    for slot in selected(state, args.slots):
        info = copy_info(folder, state, slot)
        bound = sessions.get(slot)
        v.require(bound and all(bound.get(k) == value for k, value in info.items()),
                  f"Vincula de nuevo la copia actual de {slot} con bind.")
        v.require(not args.play or playable(state, slot),
                  "Play exige variantes completas locales o una fusión de piezas locales.")
        targets[slot] = bound
    v.require(len(set(row["studio_id"] for row in targets.values())) == len(targets),
              "Una misma ventana está asignada dos veces.")
    result = dict(experiment=state["id"], windows=targets, capture=args.capture, play=args.play,
                  mobile=args.mobile, camera=args.camera,
                  seconds=args.seconds if args.play else 0, executed=False, observations=[],
                  published=False, approved=False, human_playtest="pending")
    if not args.execute:
        return result
    path = gp.local(folder, "studio-runs/" + secrets.token_hex(12) + ".json")
    result.update(report=v.location(path), executed=True)
    with jobqueue.exclusive("studio-capture.lock"), studio_mcp.Studio() as client:
        for slot, info in targets.items():
            govern15.ready("studio", attempts=1)
            row = dict(slot=slot, status="pending")
            result["observations"].append(row)
            sid = info["studio_id"]
            try:
                with rehearsal.control(sid):
                    observe(client, sid, info, row, args)
                row["status"] = "review_console" if row["error_signals"] else "observed"
            except (ValueError, OSError, KeyError, TypeError) as exc:
                row["status"] = "check_studio"
                raise ValueError(f"Lote detenido en {slot}. Revisa Studio y {result['report']} antes de reconectar.") from exc
            finally:
                tc.write(path, gp.encode(result).encode())
    return result


def weppy_package(path):
    v.require(not str(path).startswith(("//", "\\\\")), "Usa un paquete local.")
    path = path.absolute()
    package = v.read_json(path, 65536)
    version = package.get("version", "")
    v.require(path.name == "package.json" and package.get("name") == "@weppy/roblox-mcp"
              and re.fullmatch(r"2\.\d+\.\d+", version), "Se requiere @weppy/roblox-mcp 2.x.")
    entry = package.get("bin")
    if isinstance(entry, dict):
        entry = entry.get("roblox-mcp") or (next(iter(entry.values())) if len(entry) == 1 else None)
    v.require(isinstance(entry, str) and re.fullmatch(r"(?:\./)?[a-zA-Z0-9_./-]+\.[cm]?js", entry)
              and ".." not in entry and not Path(entry).is_absolute(), "BIN de WEPPY no admitido.")
    script = gp.local(path.parent, entry)
    v.require(script.is_file() and script.stat().st_size <= 64 * 1024**2, "Falta el ejecutable local.")
    return script, version, gp.digest([tc.file_sha(path), tc.file_sha(script)])


class Weppy(studio_mcp.Studio):
    allowed = WEPPY_TOOLS


def diagnostic(script, version):
    privacy19.allow(tc.ROOT)
    node = shutil.which("node.exe" if os.name == "nt" else "node")
    v.require(node and Path(node).is_absolute() and Path(node).suffix.lower() not in (".cmd", ".bat"),
              "Se necesita Node.js 22+ ya instalado.")
    env = {k: val for k, val in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "USERPROFILE", "LOCALAPPDATA", "PATH"}}
    env["ENABLE_TELEMETRY"] = "false"
    with Weppy([node, str(script)], cwd=script.parent, env=env) as client:
        names = sorted(client.tools)
        v.require("system_info" in names, "No se encontró system_info en WEPPY.")
        reply = client.request("tools/call", {"name": "system_info", "arguments": {"action": "connection"}})
        v.require(not reply.get("isError"), "No se pudo consultar la conexión de WEPPY.")
        data = reply.get("structuredContent")
        if not isinstance(data, dict):
            data = json.loads(reply["content"][0]["text"])
        plugins = data.get("pluginClients") if isinstance(data, dict) else None
        return dict(version=version, tools=names, clients=len(plugins) if isinstance(plugins, list) else None,
                    read_only=True, changes=False)


def weppy(args):
    script, version, pin = weppy_package(args.manifest)
    if args.client:
        cmd = [sys.executable, "-E", "-s", "-X", "utf8", str(tc.ROOT / "harness.py"), "studio-batch",
               "weppy", "--manifest", str(args.manifest.absolute()), "--serve", "--pin", pin]
        entry = dict(command=cmd[0], args=cmd[1:])
        if args.client == "codex":
            return "[mcp_servers.weppy_diagnostic]\n" + "\n".join(
                f"{key} = {json.dumps(val, ensure_ascii=False)}" for key, val in entry.items())
        return {"mcpServers": {"weppy_diagnostic": entry}}
    if args.serve:
        v.require(pin == args.pin, "Genera de nuevo la configuración tras actualizar WEPPY.")

        def query(name, params):
            v.require(name == "weppy_status" and not params, "Consulta sin parámetros.")
            new_script, new_version, new_pin = weppy_package(args.manifest)
            v.require(new_pin == pin, "Cambió el paquete de WEPPY.")
            return diagnostic(new_script, new_version)

        tools = [dict(name="weppy_status", description="Consultar el estado local de WEPPY sin editar.",
                      inputSchema=dict(type="object", properties={}, additionalProperties=False))]
        return mcpserver.serve(tools, query, server_name="weppy_diagnostic")
    if args.connect:
        return diagnostic(script, version)
    return dict(version=version, pin=pin, executed=False)


def cli(args):
    action = args.batch_action
    if action == "weppy":
        result = weppy(args)
    else:
        folder = v.home(args.experiment)
        with jobqueue.exclusive("variants-" + folder.name + ".lock"):
            state = v.load(folder)
            if action == "prepare":
                result = [copy_info(folder, state, slot, True) for slot in selected(state, args.slots)]
            elif action == "open":
                result = open_copies(folder, state, args)
            elif action == "bind":
                result = bind(folder, state, args.slot, args.studio_id)
            elif action == "unbind":
                sessions = bindings(folder)
                v.require(sessions.pop(args.slot, None), "Esta variante no tiene ventana vinculada.")
                save_bindings(folder, sessions)
                result = dict(released=args.slot)
            elif action == "status":
                sessions = bindings(folder)
                result = {s: dict(bound=s in sessions, studio_id=sessions.get(s, {}).get("studio_id"),
                                  same_revision=sessions.get(s, {}).get("place_sha256") == state["slots"][s]["sha256"],
                                  play_allowed=playable(state, s)) for s in selected(state, None)}
            else:
                result = batch(folder, state, args)
    if result is not None:
        print(result if isinstance(result, str) else json.dumps(result, indent=2, ensure_ascii=False))


def register(sub):
    group = sub.add_parser("studio-batch", help="Coordinar copias locales de variantes en Studio")
    group.set_defaults(handler=cli)
    actions = group.add_subparsers(dest="batch_action", required=True)
    from . import studio24
    studio24.register(actions)
    for name in ("prepare", "open", "bind", "unbind", "status", "run", "weppy"):
        p = actions.add_parser(name, allow_abbrev=False)
        if name == "weppy":
            p.add_argument("--manifest", type=Path, required=True)
            p.add_argument("--pin", help=argparse.SUPPRESS)
            mode = p.add_mutually_exclusive_group()
            mode.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
            mode.add_argument("--client", choices=("claude", "codex"))
            mode.add_argument("--connect", action="store_true")
            continue
        p.add_argument("experiment")
        if name in ("bind", "unbind"):
            p.add_argument("slot")
        if name == "bind":
            p.add_argument("--studio-id", required=True)
        if name in ("prepare", "run", "open"):
            p.add_argument("--slots", nargs="+", required=name == "open", help="Solo las variantes indicadas, en este orden")
        if name in ("open", "run"):
            p.add_argument("--execute", action="store_true")
        if name == "run":
            p.add_argument("--play", action="store_true", help="Iniciar y detener una partida por copia local")
            p.add_argument("--seconds", type=int, choices=range(1, 31), default=4, metavar="N")
            p.add_argument("--capture", action="store_true")
            p.add_argument("--mobile", action="store_true", help="Usar un teléfono simulado durante Play")
            p.add_argument("--camera", nargs=6, type=float, metavar="N",
                           help="Posición X Y Z y objetivo X Y Z en studs para las capturas durante Play")
