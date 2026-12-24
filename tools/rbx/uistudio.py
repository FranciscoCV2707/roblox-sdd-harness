"""Prueba de una interfaz aislada en la ventana local seleccionada de Studio."""
import json
from pathlib import Path
import re
import tempfile
import time

from . import art, artbridge, artcapture, gameplan as gp, jobqueue, studio_mcp, toolchain as tc
from . import uiclient, uiqa, uispec


# No se interpola el programa del proyecto. La ventana debe contener únicamente el cliente emitido.
INSPECT = r'''local only = nil
for _, item in game:GetDescendants() do
    if item:IsA("LuaSourceContainer") and not item:IsDescendantOf(game:GetService("CoreGui")) then
        if only or not item:IsA("LocalScript") or not item:IsDescendantOf(game:GetService("StarterPlayer")) then
            return "UNEXPECTED_SCRIPT"
        end
        only = item
    end
end
if not only then return "NO_CLIENT" end
local text = string.gsub(only.Source, "\r\n", "\n")
local hash = game:GetService("EncodingService"):ComputeStringHash(text, Enum.HashAlgorithm.Sha256)
if #hash == 32 then
    hash = string.gsub(hash, ".", function(c) return string.format("%02x", string.byte(c)) end)
end
return "UI_SOURCE_" .. string.lower(hash)'''

# Solo los identificadores validados entran en este programa fijo.
MEASURE = '''local run = game:GetService("RunService")
if not (run:IsStudio() and run:IsClient() and run:IsRunning() and game.PlaceId == 0 and game.GameId == 0) then
    return "NOT_LOCAL_CLIENT"
end
local player = game:GetService("Players").LocalPlayer
local gui = player and player:WaitForChild("PlayerGui", 3)
local ui = gui and gui:WaitForChild("HarnessUI_@ID@", 3)
if not ui or not ui.Enabled then return "MISSING_UI" end
ui.Navigate:Fire("@SCREEN@")
run.RenderStepped:Wait()
run.RenderStepped:Wait()
if ui:GetAttribute("Screen") ~= "@SCREEN@" then return "WRONG_SCREEN" end
local data = game:GetService("HttpService"):JSONEncode(ui.Snapshot:Invoke())
local encoded = string.gsub(data, ".", function(c) return string.format("%02x", string.byte(c)) end)
return "UI_LAYOUT_" .. encoded .. "_END"'''


def decode(reply, screen):
    hits = re.findall(r"\bUI_LAYOUT_([0-9a-f]{2,32768})_END\b", json.dumps(reply))
    if len(hits) != 1:
        raise ValueError("No hubo una medición inequívoca del cliente. Revisa la ventana y --delay.")
    data = json.loads(bytes.fromhex(hits[0]))
    if (not isinstance(data, dict) or set(data) != {"screen", "width", "height", "canvasHeight", "items"}
            or data["screen"] != screen or not isinstance(data["items"], list)
            or any(not isinstance(i, dict) or set(i) != {"id", "x", "y", "width", "height", "fits"}
                   or not isinstance(i["id"], str) or type(i["fits"]) is not bool for i in data["items"])):
        raise ValueError("La medición no corresponde a la pantalla elegida.")
    return data


def take(args, spec, marker, screen, dest):
    session = args.studio_id
    with studio_mcp.Studio() as client:
        camera = client.properties("screen_capture")
        props = client.properties("execute_luau")
        key = next((k for k in ("code", "luau", "source", "script") if k in props), None)
        if not key or "datamodel_type" not in props:
            raise ValueError("Se necesita una conexión MCP que permita seleccionar el cliente.")
        artcapture.verify_window(client, session, marker)
        source = client.execute(session, INSPECT)
        if not re.search(r"\bUI_SOURCE_" + tc.sha(uiclient.render(spec).encode()) + r"\b", json.dumps(source)):
            raise ValueError("Abre la demo original sin scripts adicionales ni cambios en el cliente.")
        client.play(session, True)
        try:
            time.sleep(args.delay)
            program = MEASURE.replace("@ID@", uispec.identifier(spec["id"])).replace("@SCREEN@", uispec.identifier(screen))
            response = client.call("execute_luau", session, datamodel_type="Client", **{key: program})
            data = decode(response, screen)
            review = uiqa.geometry(spec, data)
            extra = {"datamodel_type": "Client"} if "datamodel_type" in camera else {}
            blocks = client.call("screen_capture", session, **extra)
            image = artbridge.image(blocks, dest / "screen.png")
            return data, review, image
        finally:
            try:
                client.play(session, False)
            except (ValueError, OSError) as exc:
                raise ValueError("No se confirmó la parada. Comprueba y detén la prueba en Studio.") from exc


def capture(args):
    from . import ui
    spec = uispec.validate(ui.read(uispec.identifier(args.id)))
    screen = uispec.identifier(args.screen or spec["start"])
    if (screen not in {s["id"] for s in spec["screens"]} or spec["id"] != args.id
            or not args.studio_id.strip() or not args.studio_id.isprintable()
            or len(args.studio_id) > 200 or not 0 <= args.delay <= 30):
        raise ValueError("Revisa la pantalla, el identificador de Studio y la espera de 0 a 30 segundos.")
    digest = gp.digest(spec)
    marker = "UI_" + digest[:32]
    info = dict(id=args.id, marker=marker, digest=digest, screen=screen, approved=False, published=False)
    if not args.execute:
        return dict(**info, preview=True, operations=["verify", "play", "navigate", "snapshot", "capture", "stop"])
    with jobqueue.exclusive("studio-capture.lock"):
        build = ui.build(spec, studio=True)
        if build["digest"] != digest:
            raise ValueError("Cambió el diseño. Compila y abre otra vez la copia de prueba.")
        file = art.local(build["place"])
        original = art.fingerprint(file)
        dest = Path(tempfile.mkdtemp(prefix="studio-", dir=file.parent))
        data, review, image = take(args, spec, marker, screen, dest)
        if gp.digest(ui.read(args.id)) != digest or art.fingerprint(file) != original:
            raise ValueError("Cambió el diseño o la copia local durante la captura.")
        art.save(dest / "layout.json", data)
        out = dest.relative_to(tc.ROOT).as_posix()
        result = dict(**info, preview=False, layout=out+"/layout.json", capture=out+"/screen.png",
                      review=review, passed=review["passed"], image=image, place_sha256=original)
        art.save(dest / "session.json", result)
        return result


def run(args):
    result = capture(args)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    if result.get("passed") is False:
        raise SystemExit(1)


def options(cmds):
    p = cmds.add_parser("studio", help="Medir y capturar una pantalla de la demo local de Studio")
    p.add_argument("id")
    p.add_argument("--studio-id", required=True)
    p.add_argument("--screen", help="Por defecto, la pantalla inicial")
    p.add_argument("--delay", type=float, default=4, help="Segundos para que cargue el cliente")
    p.add_argument("--execute", action="store_true", help="Iniciar y detener la simulación local")
    p.set_defaults(handler=run)
