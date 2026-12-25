"""Recorre una copia local con controles de Studio y contrasta el avance en el servidor."""
from collections import deque
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from . import (audioplan as ap, gameplan as gp, jobqueue, studio_mcp, studio_test, systems,
               toolchain as tc, worldkit, worldqa)

CLIENT = worldqa.SCRIPTS / "pilot.luau"
PROFILES = {
    "beginner": "Leer el HUD y avanzar con pausas",
    "experienced": "Seguir la ruta directa",
    "explorer": "Recorrer también las salas opcionales y buscar otra rama",
    "competitive": "Medir cada etapa contra el presupuesto de tiempo",
    "mobile": "Validar el HUD y activar controles táctiles en un teléfono simulado",
    "collector": "Fabricar y comprobar que el pico queda equipado",
    "free": "Terminar la ruta sin utilizar la tienda",
    "persistent": "Comprobar la victoria y el reinicio de la ronda",
}
ROOMS = {"plot", "inventory", "actors", "combat", "story", "drive", "dungeon", "systems"}


class Studio(studio_mcp.Studio):
    """Permisos adicionales exclusivos del controlador. Nunca se guarda ni publica un juego."""
    allowed = studio_mcp.ALLOWED | {"video_capture", "close_place"}

    def properties(self, name):
        if name in self.tools and name in ("video_capture", "close_place"):
            return self.tools[name]["properties"]
        return super().properties(name)


def story_path(nodes, alternate):
    if not nodes:
        return [2, 5, 2] if alternate else [1, 4, 1]
    queue = deque([(1, [])])
    visited = set()
    while queue:
        index, path = queue.popleft()
        if index in visited:
            continue
        visited.add(index)
        branches = nodes[index-1]["choices"]
        if not branches:
            return path
        options = list(enumerate(branches, 1))
        for number, choice in reversed(options) if alternate else options:
            queue.append((choice["target"], path + [number] + ([number+3] if choice.get("mission") else [])))
    raise ValueError("La historia carece de una ruta a un final.")


def custom(data, rooms):
    """Las entradas solo apuntan a controles en la sala declarada o en CourseHUD."""
    if not isinstance(data, dict) or set(data) - set(rooms):
        raise ValueError("Las claves del recorrido deben corresponder a salas instaladas.")
    for steps in data.values():
        if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
            raise ValueError("Usa de 1 a 64 acciones por sala.")
        for step in steps:
            if isinstance(step, dict):
                if set(step) in ({"prompt"}, {"action"}):
                    value = next(iter(step.values()))
                    if isinstance(value, str) and value.isprintable() and 1 <= len(value.strip()) <= len(value) <= 70:
                        continue
                if (set(step) == {"button"} and isinstance(step["button"], str)
                        and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,39}", step["button"])):
                    continue
                if set(step) == {"wait"} and type(step["wait"]) is int and 1 <= step["wait"] <= 5000:
                    continue
                if (set(step) == {"key", "ms"} and step["key"] in ("A", "W", "S", "D", "Space", "E")
                        and type(step["ms"]) is int and 1 <= step["ms"] <= 3000):
                    continue
            raise ValueError("Acción no permitida. Consulta docs/playtest.md.")
    return data


def route(spec, rooms, profile, overrides):
    steps, seen = [], set()

    def visit(key):
        if not key or key in seen:
            return
        if key not in rooms or key not in ROOMS and key not in overrides:
            raise ValueError(f"Falta un recorrido para {key}. Indícalo en --script.")
        previous = spec.get("links", {}).get(key)
        if previous:
            if previous not in rooms or rooms.index(previous) >= rooms.index(key):
                raise ValueError("La dependencia de la sala no se puede cumplir.")
            visit(previous)
        seen.add(key)
        solve = dict(op="solve", room=key)
        if key in overrides:
            solve["controls"] = overrides[key]
        elif key == "story":
            solve["choices"] = story_path(spec.get("story"), profile == "explorer")
        elif key == "actors" and spec.get("hunt"):
            solve["hunt"] = True
        elif key == "systems":
            solve["circuits"] = [dict(mode=mode, delays=[row[3] for row in systems.RECIPES.get(mode, [])])
                                 for mode in spec.get("circuits", ["defense"])]
            for item in solve["circuits"]:
                if item["mode"]=="custom":
                    item["delays"]=[step["wait"] for step in spec["custom"]["steps"]]
            solve["waves"] = worldkit.integer(spec.get("waves", 3), 1, 12)
        steps.extend([dict(op="enter", room=key), solve, dict(op="leave", room=key)])

    if profile == "collector" and "inventory" not in rooms:
        raise ValueError("El perfil collector necesita inventario.")
    for i, goal in enumerate(spec["goals"], 1):
        visit(goal.get("requires"))
        if i == len(spec["goals"]):
            for room in rooms:
                if profile == "explorer" or profile == "collector" and room == "inventory":
                    visit(room)
        steps.append(dict(op="goal", index=i, kind=goal["kind"], count=goal.get("count", 1)))
    if profile == "persistent":
        steps.append(dict(op="reset", seconds=spec["reset_seconds"]))
    if set(overrides) - seen:
        raise ValueError("El recorrido personalizado contiene salas opcionales. Usa --profile explorer.")
    return steps


def binaries():
    """Solo rutas de instalación locales de Studio. La presencia del binario no acredita acceso anticipado."""
    if sys.platform == "darwin":
        folder = Path("/Applications/RobloxStudio.app/Contents/MacOS")
        pairs = [(folder / "RobloxStudio", folder / "StudioMCP")]
    elif sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        versions = Path(os.environ["LOCALAPPDATA"]) / "Roblox/Versions"
        programs = sorted(versions.glob("*/RobloxStudioBeta.exe"), key=lambda p: p.stat().st_mtime, reverse=True)
        pairs = [(app, app.with_name("StudioMCP.exe")) for app in programs]
    else:
        return None
    return next(((app, mcp) for app, mcp in pairs if all(
        p.is_absolute() and p.resolve() == p and p.is_file() and not p.is_relative_to(tc.ROOT)
        for p in (app, mcp))), None)


def preview_ownership(client, session, directory, raw):
    listing = client.call("list_roblox_studios")
    if isinstance(listing, dict):
        listing = listing.get("studios", listing.get("instances", []))
    if not isinstance(listing, list):
        raise ValueError("No se pudo comprobar el proceso sin ventana.")
    row = next((r for r in listing if isinstance(r, dict) and r.get("id", r.get("studio_id")) == session), {})
    file = row.get("file")
    if (row.get("headless") is not True or row.get("mode") != "Edit" or not isinstance(file, str)
            or not re.fullmatch(r"background-[0-9]+[.]rbxlx", Path(file).name)):
        raise ValueError("Selecciona el proceso sin ventana de la copia de controles y espera a que esté en Edit.")
    temp = gp.local(directory, Path(file).name)
    if (Path(file) not in (Path(temp.name), temp) or temp.read_bytes() != raw):
        raise ValueError("La copia del proceso sin ventana no coincide con esta compilación.")
    return temp


def checked(qa_dir):
    if not isinstance(qa_dir, str) or ":" in qa_dir or qa_dir.startswith(("/", "\\")):
        raise ValueError("Usa el qa_dir relativo de production.")
    qa = gp.local(tc.ROOT, qa_dir.replace("\\", "/"))
    if qa.name != "qa" or qa.parent.parent.parent != tc.ROOT/"build/production":
        raise ValueError("Usa el qa_dir de una compilación de producción.")
    meta, _, _ = worldqa._checked(qa)
    spec = gp.read(gp.local(qa.parent, "design.json"))
    src = gp.local(qa.parent, "world/game.rbxlx").read_bytes()
    if tc.sha(src) != meta["place_sha256"] or gp.digest(spec) != meta["design_sha256"]:
        raise ValueError("El diseño o la partida cambiaron.")
    return qa, meta, spec, src


def bundle(meta, src):
    # Ningún manejador de QA ni señal de hito simulado en esta copia.
    ticket = "Pilot_" + gp.digest(meta)[:32]
    root = ET.fromstring(src)
    storage = root.find("./Item[@class='ReplicatedStorage']")
    if storage is None:
        raise ValueError("Falta ReplicatedStorage.")
    folder = ET.SubElement(storage, "Item", {"class": "Folder", "referent": ticket})
    ET.SubElement(ET.SubElement(folder, "Properties"), "string", name="Name").text = ticket
    return ticket, ET.tostring(root, encoding="utf-8")


# Solo se ejecutan programas locales fijos. Los datos de usuario entran como literales.
GUARD = """
local run = game:GetService("RunService")
assert(run:IsStudio() and game.PlaceId == 0 and game.GameId == 0, "Solo una copia local")
assert(game:GetService("ReplicatedStorage"):WaitForChild(ticket, 5), "Copia equivocada")
local function result(data)
    data.ticket = ticket
    return game:GetService("HttpService"):JSONEncode(data)
end
"""
EDIT = """
assert(not run:IsRunning())
return result({edit = true})
"""
SERVER = """
assert(run:IsRunning() and run:IsServer())
local players = game:GetService("Players")
local stop = os.clock() + 12
local p
repeat
    p = players:GetPlayers()[1]
    if p and p:GetAttribute("GoalIndex") ~= nil then break end
    task.wait(0.1)
until os.clock() > stop
assert(p and #players:GetPlayers() == 1, "Usa un jugador en esta copia")
local done = {}
for name, value in p:GetAttributes() do
    if value == true and string.sub(name, 1, 5) == "Done_" then
        table.insert(done, string.sub(name, 6))
    end
end
return result({
    room=p:GetAttribute("Activity") or "", done=done, index=p:GetAttribute("GoalIndex"),
    score=p:GetAttribute("Score"), inventory=p:GetAttribute("Inventory"), won=p:GetAttribute("Won"),
    round=p:GetAttribute("Round"), pick=p.Character and p.Character:FindFirstChild("MiningPick") ~= nil
})
"""
PHONE = """
assert(not run:IsRunning())
local simulator = game:GetService("StudioDeviceSimulatorService")
local previous = simulator:GetDeviceAsync()
local function phone(id)
    local info = simulator:GetDeviceInfoAsync(id)
    return info.DeviceForm == Enum.DeviceForm.Phone or tostring(info.DeviceForm) == "Phone"
end
if previous and previous ~= "" then
    assert(phone(previous), "Selecciona un teléfono o detén la emulación previa")
    return result({device=previous, changed=false})
end
for _, id in simulator:GetDeviceListAsync() do
    if phone(id) then
        simulator:SetDeviceAsync(id)
        return result({device=id, changed=true})
    end
end
error("No hay teléfono disponible en el emulador.")
"""
RESTORE = """
assert(not run:IsRunning())
local simulator = game:GetService("StudioDeviceSimulatorService")
assert(simulator:GetDeviceAsync() == cmd.device)
simulator:StopSimulationAsync()
return result({restored=true})
"""


def invoke(client, session, ticket, model, code, cmd=None, timeout=30):
    if not re.fullmatch(r"Pilot_[a-f0-9]{32}", ticket):
        raise ValueError("Identificador de copia inválido.")
    source = 'local ticket = "' + ticket + '"\n' + GUARD
    if cmd is not None:
        source += "local cmd = " + worldkit._literal(cmd) + "\n"
    value = studio_test.extract(client.execute(session, source + code, timeout=timeout, model=model))
    if value.get("ticket") != ticket:
        raise ValueError("Studio no confirmó la copia.")
    if "error" in value:
        raise ValueError("Studio · " + str(value["error"])[:250])
    return value


def observe(snapshot, expected, done):
    if (not worldqa._matches(snapshot, expected) or not isinstance(snapshot.get("done"), list)
            or sorted(snapshot["done"]) != sorted(done)):
        raise ValueError("El servidor no confirmó el avance esperado.")


def exercise(client, session, spec, report, capture, limit, video=False):
    ticket, profile = report["ticket"], report["profile"]
    code = gp.local(CLIENT.parent, CLIENT.name).read_text(encoding="utf-8")

    def request(model, text, *args):
        return invoke(client, session, ticket, model, text, *args)

    def check_server():
        server = request("Server", SERVER)
        observe(server, expected, done)
        return {key: server[key] for key in [*expected, "done"]}

    client.require_local_edit(session)
    if request("Edit", EDIT).get("edit") is not True:
        raise ValueError("Falta confirmar la copia de Studio.")
    phone = request("Edit", PHONE) if profile == "mobile" else None
    if phone:
        if not isinstance(phone.get("device"), str) or type(phone.get("changed")) is not bool:
            raise ValueError("El emulador no confirmó un teléfono.")
        report["device"] = phone["device"]
    started = recording = False
    try:
        client.play(session, True)
        started = True
        expected = dict(index=1, score=0, inventory=0, room="", won=False, round=1)
        done = set()
        # El modelo Server puede tardar en aparecer. Nunca repetimos una entrada o un timeout.
        for pause in (0.7, 1, 2, 4, 6):
            time.sleep(pause)
            try:
                check_server()
                break
            except ValueError as exc:
                if pause == 6 or not str(exc).startswith("Falló execute_luau"):
                    raise
        if video:
            client.call("video_capture", session, is_start=True)
            recording = True
        for step in report["steps"]:
            start = time.monotonic()
            action = dict(op=step["op"], target=step.get("room", step.get("index")), passed=False)
            report["actions"].append(action)
            op, key = step["op"], step.get("room")
            timeout = 180 + 24 * step.get("waves", 0) if op == "solve" else step.get("seconds", 90) + 20
            info = request("Client", code, dict(step, profile=profile, timeout=timeout-5), timeout)
            sent = info.get("sent")
            passive = op == "reset" or (op == "goal" and step.get("kind") in ("survive", "race"))
            if type(sent) is not int or not (0 if passive else 1) <= sent <= 5000 or info.get("hud") is not True:
                raise ValueError("Faltan entradas del cliente o el HUD no se ve.")
            if op == "enter":
                expected["room"] = key
            elif op == "solve":
                done.add(key)
                if profile == "collector" and key == "inventory":
                    expected["pick"] = True
            elif op == "leave":
                expected["room"] = ""
                expected.pop("pick", None)  # El taller retira el equipo al salir.
            elif op == "goal":
                goal = spec["goals"][step["index"]-1]
                expected.update(index=step["index"]+1, score=expected["score"]+goal["reward"],
                                inventory=expected["inventory"]+goal["grant"]-goal["cost"],
                                won=step["index"] == len(spec["goals"]))
            elif op == "reset":
                expected.update(index=1, score=0, inventory=0, won=False, round=2)
            action.update(inputs=sent, server=check_server(), seconds=round(time.monotonic()-start, 3))
            if capture and (op == "solve" or expected["won"]):
                image = studio_mcp.save_image(client.call("screen_capture", session))
                path = Path(image["image"])
                action.update(image=path.relative_to(tc.ROOT).as_posix(), image_sha256=tc.sha(path.read_bytes()))
            if profile == "competitive" and action["seconds"] > limit:
                raise ValueError("Se excedió el presupuesto de tiempo por etapa.")
            action["passed"] = True
            if op == "leave":
                report["coverage"].append(key)
    finally:
        try:
            if recording:
                # La ruta la elige Studio. No se abre un archivo indicado por el servidor.
                response = client.call("video_capture", session, is_start=False)
                label = response.get("path") if isinstance(response, dict) else response
                if not isinstance(label, str) or ".mp4" not in label.lower() or len(label) > 2048:
                    raise ValueError("Studio no confirmó una grabación MP4.")
                report["studio_video"] = label
        finally:
            if started:
                client.play(session, False)
            if phone and phone.get("changed") is True:
                if request("Edit", RESTORE, dict(device=phone["device"])).get("restored") is not True:
                    raise ValueError("Comprueba el emulador del dispositivo.")


def run(args):
    if (args.execute != bool(args.studio_id) or args.studio_id == ""
            or not args.execute and (args.capture or args.video)):
        raise ValueError("Para ejecutar usa --execute y --studio-id ID juntos.")
    if not 1 <= args.max_seconds <= 300:
        raise ValueError("Usa entre 1 y 300 segundos por etapa.")
    qa, meta, spec, src = checked(args.qa_dir)
    rooms = meta["rooms"]
    overrides = custom(gp.read(ap.local_file(args.script, limit=32000)), rooms) if args.script else {}
    steps = route(spec, rooms, args.profile, overrides)
    ticket, raw = bundle(meta, src)
    directory = gp.local(qa.parent, "pilot")
    copy = gp.local(directory, "controls.rbxlx")
    if copy.exists() and copy.read_bytes() != raw:
        raise ValueError("La copia de controles cambió. Conserva tus cambios y crea otra compilación.")
    if not copy.exists():
        if args.execute:
            raise ValueError("Primero prepara la copia sin --execute y ábrela en Studio.")
        tc.write(copy, raw)
    if args.headless and args.profile == "mobile":
        raise ValueError("Para simular un teléfono usa Studio de escritorio.")
    pair = binaries()
    report = dict(ticket=ticket, copy=copy.relative_to(tc.ROOT).as_posix(), place_sha256=meta["place_sha256"],
                  copy_sha256=tc.sha(raw), profile=args.profile, purpose=PROFILES[args.profile],
                  studio="pending", passed=False, rooms=rooms, steps=steps, actions=[], errors=[],
                  coverage=[], simulated_milestones=[], billing=False, published=False,
                  headless_binaries=bool(pair), early_access="unknown", headless=args.headless)
    report["driver_sha256"] = gp.digest([GUARD, SERVER, PHONE, CLIENT.read_text(encoding="utf-8")])
    if not args.execute:
        if args.headless:
            if not pair:
                raise ValueError("No hay binarios compatibles. Abre la copia con Studio de escritorio.")
            # La versión preliminar guarda al cerrar. Solo abrir en una segunda copia desechable.
            app, _ = pair
            temporary = gp.local(directory, f"background-{time.time_ns()}.rbxlx")
            tc.write(temporary, raw)
            child = subprocess.Popen([str(app), "-localPlaceFile", str(temporary), "--headless"],
                                     cwd=app.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
            report.update(pid=child.pid, opened=temporary.relative_to(tc.ROOT).as_posix())
        return report
    if args.headless and not pair:
        raise ValueError("Usa Studio de escritorio sin --headless.")
    evidence = gp.local(directory, args.profile+".json")
    report["evidence"] = evidence.relative_to(tc.ROOT).as_posix()
    with jobqueue.exclusive("playtest.lock"):
        ap.save(evidence, report)
        try:
            with Studio([str(pair[1]), "--stdio"] if args.headless else None) as client:
                if args.headless:
                    temp = preview_ownership(client, args.studio_id, directory, raw)
                    report["opened"] = temp.relative_to(tc.ROOT).as_posix()
                    report["early_access"] = "observed"
                try:
                    exercise(client, args.studio_id, spec, report, args.capture, args.max_seconds, args.video)
                finally:
                    if args.headless:
                        client.require_local_edit(args.studio_id)
                        if invoke(client, args.studio_id, ticket, "Edit", EDIT).get("edit") is True:
                            preview_ownership(client, args.studio_id, directory, raw)
                            client.call("close_place", args.studio_id)
            if (checked(args.qa_dir)[1] != meta or copy.read_bytes() != raw
                    or report["driver_sha256"] != gp.digest([GUARD, SERVER, PHONE, CLIENT.read_text(encoding="utf-8")])):
                raise ValueError("Cambió la compilación o el controlador durante la partida.")
        except (ValueError, OSError, TypeError, KeyError, subprocess.SubprocessError) as exc:
            report.update(studio="failed", errors=[str(exc)[:420]])
        else:
            report.update(studio="observed", passed=True)
        ap.save(evidence, report)
    return report


def cli(args):
    result = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.execute and not result["passed"]:
        raise SystemExit(1)


def register(sub):
    cmd = sub.add_parser("playtest", help="Recorrer una copia de Studio mediante controles y comprobar el servidor")
    cmd.add_argument("qa_dir", help="Ruta local devuelta por production build o full")
    cmd.add_argument("--profile", choices=tuple(PROFILES), default="beginner")
    cmd.add_argument("--execute", action="store_true")
    cmd.add_argument("--studio-id")
    cmd.add_argument("--capture", action="store_true", help="Guardar fotos al resolver cada sala y ganar")
    cmd.add_argument("--video", action="store_true", help="Solicitar grabación local si Studio ofrece video_capture")
    cmd.add_argument("--headless", action="store_true", help="Abrir otra copia en vista previa o conectar con su ID")
    cmd.add_argument("--script", help="Recorrido JSON local por sala")
    cmd.add_argument("--max-seconds", type=int, default=90, help="Presupuesto por etapa en el perfil competitivo")
    cmd.set_defaults(handler=cli)
