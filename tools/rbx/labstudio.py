"""Prueba acotada de un prototipo local del laboratorio en Roblox Studio."""
import json
from pathlib import Path
import re
import tempfile
import time
from xml.etree import ElementTree

from . import art, artbridge, artcapture, eyes, gameplan as gp, jobqueue, labmechanics, metrics, studio_mcp, toolchain as tc


# Las únicas sustituciones son la marca interna y dos enteros acotados.
_ENCODE = '''
local data = game:GetService("HttpService"):JSONEncode(result)
local encoded = string.gsub(data, ".", function(c) return string.format("%02x", string.byte(c)) end)
return "LAB_DATA_" .. encoded .. "_END"'''

_INSPECT = r'''local server = game:GetService("ServerScriptService")
local expected = {
    Game = {server, "Script"},
    Rules = {server, "ModuleScript"},
    LabConfig = {game:GetService("ReplicatedStorage"), "ModuleScript"},
    HUD = {game:GetService("StarterPlayer").StarterPlayerScripts, "LocalScript"},
}
local result = {}
local core = game:GetService("CoreGui")
for _, item in game:GetDescendants() do
    if item:IsA("LuaSourceContainer") and not item:IsDescendantOf(core) then
        local slot = expected[item.Name]
        if not slot or result[item.Name] or item.Parent ~= slot[1] or item.ClassName ~= slot[2] then
            return "UNEXPECTED_SCRIPT"
        end
        if item:IsA("BaseScript") and not item.Enabled then return "DISABLED" end
        local text = string.gsub(item.Source, "\r\n", "\n")
        local hash = game:GetService("EncodingService"):ComputeStringHash(text, Enum.HashAlgorithm.Sha256)
        if #hash == 32 then
            hash = string.gsub(hash, ".", function(c) return string.format("%02x", string.byte(c)) end)
        end
        result[item.Name] = string.lower(hash)
    end
end''' + _ENCODE

_LIVE = '''local run = game:GetService("RunService")
if not (run:IsStudio() and run:IsRunning() and game.PlaceId == 0 and game.GameId == 0) then
    return "NOT_LOCAL"
end
local players = game:GetService("Players")
local function waitFor(predicate, seconds)
    local deadline = os.clock() + (seconds or 5)
    repeat
        if predicate() then return true end
        run.Heartbeat:Wait()
    until os.clock() >= deadline
    return false
end
'''

_SERVER = '''if not run:IsServer() or not game:GetService("ServerScriptService"):FindFirstChild("@MARK@") then
    return "WRONG_SERVER"
end
'''

_CLIENT = '''if not run:IsClient() then return "WRONG_CLIENT" end
'''

_STEP = '''local step = @STEP@
local count = @COUNT@
local round = @ROUND@
local target = @TARGET@
local previous = @PREVIOUS@
local mask = @MASK@
local custom = @CUSTOM@
if not waitFor(function() return #players:GetPlayers() > 0 end) or #players:GetPlayers() ~= 1 then
    return "NOT_SOLO"
end
local player = players:GetPlayers()[1]
if not waitFor(function() return player:GetAttribute("LabRestartAt") ~= nil end) then return "NO_TIMER" end
local function state()
    local info = {progress = player:GetAttribute("LabProgress"), mask = player:GetAttribute("LabMask"),
        round = player:GetAttribute("LabRound"), won = player:GetAttribute("LabWon"),
        restart = player:GetAttribute("LabRestartAt") > 0}
    if custom then
        info.balance = player:GetAttribute("LabBalance")
        info.score = player:GetAttribute("LabScore")
    end
    return info
end
'''

_MOVE = '''if not waitFor(function()
    local model = player.Character
    local humanoid = model and model:FindFirstChildOfClass("Humanoid")
    return humanoid and humanoid.Health > 0 and model:FindFirstChild("HumanoidRootPart")
end) then return "NO_CHARACTER" end
if step > 0 then
    local before = state()
    if before.progress ~= step - 1 or before.mask ~= previous or before.round ~= 1
        or before.won ~= false or #players:GetPlayers() ~= 1 then return "BAD_START" end
    local pad = workspace.LabWorld.Targets:FindFirstChild(string.format("N%02d", target))
    if not pad or not pad:IsA("BasePart") or pad:GetAttribute("Index") ~= target or not pad.CanTouch then
        return "BAD_TARGET"
    end
    player.Character:PivotTo(CFrame.new(pad.Position + Vector3.new(0, pad.Size.Y / 2 + 3.2, 0)))
end
waitFor(function()
    local current = state()
    return current.round == round and current.progress == step and current.won == (step == count)
end, if round == 2 then 11 else 5)
local result = state()''' + _ENCODE

_OBSERVE = '''if players.LocalPlayer ~= player then return "WRONG_PLAYER" end
local hud
waitFor(function()
    local gui = player:FindFirstChildOfClass("PlayerGui")
    hud = gui and gui:FindFirstChild("LabHUD")
    return hud and hud:GetAttribute("LabProgress") == step and hud:GetAttribute("LabWon") == (step == count)
        and hud:GetAttribute("LabRound") == round and player:GetAttribute("LabMask") == mask
        and (not custom or (hud:GetAttribute("LabMask") == mask
            and hud:GetAttribute("LabBalance") == player:GetAttribute("LabBalance")
            and hud:GetAttribute("LabScore") == player:GetAttribute("LabScore")))
end)
if not hud then return "NO_HUD" end
local elapsed = 0
for i = 1, 12 do elapsed += run.RenderStepped:Wait() end
local result = state()
local status = hud.Panel.Status
result.hud = {progress = hud:GetAttribute("LabProgress"), round = hud:GetAttribute("LabRound"),
    won = hud:GetAttribute("LabWon"), visible = hud.Enabled and hud.Panel.Visible and status.Visible
        and status.AbsoluteSize.X > 0 and status.AbsoluteSize.Y > 0 and status.Text ~= "",
    fits = status.TextFits}
if custom then
    result.hud.balance = hud:GetAttribute("LabBalance")
    result.hud.score = hud:GetAttribute("LabScore")
    result.hud.mask = hud:GetAttribute("LabMask")
end
result.fps = math.round(12 / elapsed)''' + _ENCODE

_CONSOLE = '''local result = {errors = 0, warnings = 0, messages = 0}
for _, entry in game:GetService("LogService"):GetLogHistory() do
    result.messages += 1
    if entry.messageType == Enum.MessageType.MessageError then
        result.errors += 1
    elseif entry.messageType == Enum.MessageType.MessageWarning then
        result.warnings += 1
    end
end''' + _ENCODE


def sources(path):
    """El XML ya fue contrastado con la compilación reproducible en lab.checked."""
    data = path.read_bytes()
    if len(data) > 24 * 1024 ** 2 or b"<!DOCTYPE" in data or b"\0" in data:
        raise ValueError("El lugar del laboratorio requiere XML local sin declaraciones externas.")
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as exc:
        raise ValueError("No se pudo leer la copia del laboratorio.") from exc
    expected = dict(Game="Script", Rules="ModuleScript", HUD="LocalScript", LabConfig="ModuleScript")
    result = {}
    for item in root.iter("Item"):
        if item.get("class") in expected.values():
            name = item.findtext("./Properties/*[@name='Name']")
            source = item.findtext("./Properties/*[@name='Source']")
            if name in result or expected.get(name) != item.get("class") or not source:
                raise ValueError("La copia contiene código inesperado.")
            result[name] = tc.sha(source.replace("\r\n", "\n").encode())
    if result.keys() != expected.keys():
        raise ValueError("Faltan scripts originales en la copia.")
    return result


def decode(reply, stage):
    hits = re.findall(r"\bLAB_DATA_([0-9a-f]{2,8192})_END\b", json.dumps(reply))
    if len(hits) == 1:
        try:
            record = json.loads(bytes.fromhex(hits[0]), object_pairs_hook=metrics.unique)
            if isinstance(record, dict):
                return record
        except ValueError:
            pass
    raise ValueError(f"Respuesta incompleta o ambigua de Studio en {stage}.")


def capture(client, session, dest, result, label):
    file = dest / (label + ".png")
    extra = {"datamodel_type": "Client"} if "datamodel_type" in client.properties("screen_capture") else {}
    image = artbridge.image(client.call("screen_capture", session, **extra), file)
    if min(image["width"], image["height"]) < 128 or eyes.inspect_views({"studio": file})["issues"]:
        result["issues"].append(f"Captura insuficiente para revisar {label}.")
    if result["frames"] and image["sha256"] == result["frames"][0]["sha256"]:
        result["issues"].append("Las capturas de inicio y victoria son idénticas.")
    result["frames"].append(dict(image, path=file.relative_to(tc.ROOT).as_posix()))


def traverse(client, args, result, dest, field):
    session = args.studio_id
    count = result["count"]

    def probe(side, source):
        guard = _SERVER.replace("@MARK@", result["marker"]) if side == "Server" else _CLIENT
        reply = client.call("execute_luau", session, datamodel_type=side, **{field: _LIVE + guard + source})
        return decode(reply, result["stage"])

    def sample(step, current_round):
        won = step == count
        states = result.get("economy")
        target = result["order"][step - 1] if step else 0
        expected = dict(progress=step, round=current_round, won=won, mask=2**step - 1, restart=won)
        previous = 2**max(0, step-1) - 1
        if states:
            expected.update(states[step])
            previous = states[max(0, step-1)]["mask"]
        preamble = (_STEP.replace("@STEP@", str(step)).replace("@COUNT@", str(count))
                    .replace("@ROUND@", str(current_round)).replace("@TARGET@", str(target))
                    .replace("@CUSTOM@", "true" if states else "false")
                    .replace("@PREVIOUS@", str(previous)).replace("@MASK@", str(expected["mask"])))
        point = f"{step}/{count}" if current_round == 1 else "reinicio"
        result["stage"] = "servidor " + point
        server = probe("Server", preamble + _MOVE)
        if gp.digest(server) != gp.digest(expected):
            raise ValueError(f"El servidor no confirmó el progreso del paso {point}.")
        result["stage"] = "cliente " + point
        observed = probe("Client", preamble + _OBSERVE)
        fps = observed.pop("fps", None)
        expected["hud"] = dict(progress=step, round=current_round, won=won, visible=True, fits=True)
        if states:
            expected["hud"].update(states[step])
        if gp.digest(observed) != gp.digest(expected) or type(fps) is not int or not 0 < fps <= 2000:
            raise ValueError(f"Revisa la réplica del progreso, el HUD y sus textos en el paso {point}.")
        if fps < args.min_fps:
            result["issues"].append(f"Paso {point} por debajo de {args.min_fps} FPS.")
        return dict(server=server, client=observed, fps=fps, target=target)

    try:
        for step in range(count + 1):
            result["steps"].append(sample(step, 1))
            if step in (0, count):
                result["stage"] = "captura"
                capture(client, session, dest, result, "victoria" if step else "inicio")
        result["reset"] = sample(0, 2)
    finally:
        for side in ("Server", "Client"):
            try:
                log = probe(side, _CONSOLE)
                if (log.keys() != {"errors", "warnings", "messages"}
                        or any(type(v) is not int or v < 0 for v in log.values())
                        or log["errors"] + log["warnings"] > log["messages"]):
                    raise ValueError("Historial de consola inválido.")
            except (ValueError, OSError):
                result["issues"].append(f"No se pudo leer la consola de {side}.")
                continue
            result["console"][side] = log
            if log["errors"]:
                result["issues"].append(f'{side} registró {log["errors"]} errores de consola.')


def play(client, args, result, dest):
    session = args.studio_id
    props = client.properties("execute_luau")
    field = next((k for k in ("code", "luau", "source", "script") if k in props), None)
    models = {"Edit", "Client", "Server"}
    if (not field or "datamodel_type" not in props
            or not models.issubset(props["datamodel_type"].get("enum", models))
            or "studio_id" not in client.properties("screen_capture")):
        raise ValueError("Se requieren capturas y acceso explícito a Edit, Client y Server.")
    result["stage"] = "verificación de la copia"
    artcapture.verify_window(client, session, result["marker"])
    if decode(client.execute(session, _INSPECT), result["stage"]) != result["sources"]:
        raise ValueError("Los scripts de Studio difieren del prototipo original.")
    result["stage"] = "inicio de la simulación"
    try:
        client.play(session, True)
    except (ValueError, OSError) as exc:
        raise ValueError("No se confirmó el inicio. Revisa la ventana antes de volver a probar.") from exc
    try:
        time.sleep(args.delay)
        traverse(client, args, result, dest, field)
    finally:
        try:
            client.play(session, False)
            result["stopped"] = True
        except (ValueError, OSError) as exc:
            raise ValueError("No se confirmó la parada. Detén la prueba manualmente en Studio.") from exc


def checked(report):
    from . import lab
    return lab.checked(report)


def prepare(args):
    record = checked(args.report)
    count = record["recipe"]["count"]
    if (type(count) is not int or not 3 <= count <= 16 or not re.fullmatch("[a-f0-9]{64}", record["digest"])
            or record["marker"] != "Lab_" + record["digest"][:32]
            or not 0 <= args.delay <= 30 or not 0 <= args.min_fps <= 240):
        raise ValueError("Revisa la copia, el umbral de FPS y el tiempo de carga del laboratorio.")
    place = art.local(record["place"])
    hashes = record["hashes"]
    expected = dict(Game=hashes["Game.server.luau"], Rules=hashes["Rules.luau"],
                    LabConfig=hashes["LabConfig.luau"], HUD=hashes["HUD.client.luau"])
    if sources(place) != expected or art.fingerprint(place) != hashes["game.rbxlx"]:
        raise ValueError("La copia cambió después de verificar el informe.")
    result = dict(id=record["id"], digest=record["digest"], marker=record["marker"], place=record["place"],
                  sources=expected, place_sha256=hashes["game.rbxlx"], count=count, mode=record["recipe"]["mode"],
                  preview=not args.execute, studio="pending", multiplayer="pending", approved=False, published=False,
                  targets=[f"N{i:02d}" for i in range(1, count + 1)], min_fps=args.min_fps)
    result["order"] = list(range(1, count+1))
    if "mechanics" in record["recipe"]:
        rules = record["recipe"]["mechanics"]
        labmechanics.validate(rules)
        result["order"] = record["simulation"]["order"]
        result["economy"] = labmechanics.trace(rules, result["order"])
        result["targets"] = [f"N{i:02d}" for i in result["order"]]
    return record, result


def playtest(args):
    record, result = prepare(args)
    place = art.local(record["place"])
    if not args.execute:
        return result
    if not args.studio_id or not args.studio_id.strip() or not args.studio_id.isprintable() or len(args.studio_id) > 200:
        raise ValueError("Selecciona la ventana del laboratorio con --studio-id.")
    with jobqueue.exclusive("studio-capture.lock"):
        folder = art.local(record["report"]).parent
        dest = Path(tempfile.mkdtemp(prefix="playtest-", dir=folder))
        report = dest / "result.json"
        result.update(passed=False, stopped=False, steps=[], frames=[], issues=[], console={}, stage="conexión",
                      report=report.relative_to(tc.ROOT).as_posix())
        try:
            with studio_mcp.Studio() as client:
                simulated = client.argv is not None
                result["transport"] = "simulated" if simulated else "studio-mcp"
                play(client, args, result, dest)
            result["stage"] = "verificación final"
            if checked(args.report) != record or art.fingerprint(place) != result["place_sha256"]:
                raise ValueError("El prototipo cambió durante la prueba.")
            result["passed"] = not result["issues"]
            result["studio"] = "pending" if simulated else ("demo-tested" if result["passed"] else "demo-failed")
            result["stage"] = "fin"
        except (ValueError, OSError) as exc:
            raise ValueError(f'{exc} Evidencia parcial en {result["report"]}.') from exc
        finally:
            art.save(report, result)
    return result


def run(args):
    result = playtest(args)
    print(json.dumps({k: v for k, v in result.items() if k not in ("steps", "sources")}, ensure_ascii=False, indent=2))
    if result.get("passed") is False:
        raise SystemExit(1)


def options(cmds):
    p = cmds.add_parser("playtest", help="Recorrer y medir un prototipo en una ventana local de Roblox Studio")
    p.add_argument("report", help="Ruta al informe del laboratorio")
    p.add_argument("--studio-id")
    p.add_argument("--min-fps", type=int, default=0, help="Umbral opcional de 0 a 240 FPS")
    p.add_argument("--delay", type=float, default=4, help="Espera de carga en segundos, de 0 a 30")
    p.add_argument("--execute", action="store_true")
    p.set_defaults(handler=run)
