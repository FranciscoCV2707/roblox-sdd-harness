"""Recorrido de arranque en una copia sin publicar, identificado por un testigo de un solo uso."""
from contextlib import contextmanager
from pathlib import Path
import json
import re
import secrets
import tempfile
import time
import xml.etree.ElementTree as ET

from . import gameplan as gp, quality as q, studio_mcp as mcp, studio_test as st, toolchain as tc

PLACE = "rehearsal.rbxlx"
INFO = "rehearsal-input.json"
REPORT = "rehearsal.json"
PROBE = """
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 or game.GameId ~= 0 then return end
local player = game:GetService("Players").LocalPlayer
local root = player:WaitForChild("PlayerGui", 10)
local untilTime = os.clock() + 18
repeat task.wait(0.1) until workspace:GetAttribute("HarnessReady") or os.clock() > untilTime
assert(workspace:GetAttribute("HarnessReady") and workspace:GetAttribute("HarnessScenario") == "__GAME__")
local gui = assert(root:WaitForChild("HarnessUI", 8))
assert(gui.Enabled and gui:IsA("ScreenGui"))
assert(game:GetService("ReplicatedStorage"):WaitForChild("HarnessGame", 5):IsA("RemoteEvent"))
task.wait(1)
print("RBX_PLAY_" .. script.Name)
"""


def bundle(ticket):
    if not re.fullmatch("QA_[0-9a-f]{32}", ticket):
        raise ValueError("Identificador de ensayo inválido.")
    sheet = q.studio_sheet()
    game = q.plan().get("playable")
    if game not in ("cooperativo", "creativo", "obby"):
        raise ValueError("Usa una plantilla playable o define tu adaptador en studio-test.")
    tree = ET.fromstring(q.PLACE.read_bytes())
    target = tree.find("./Item[@class='StarterPlayer']/Item[@class='StarterPlayerScripts']")
    if target is None:
        raise ValueError("Falta StarterPlayerScripts.")
    st.add(target, "LocalScript", ticket, PROBE.replace("__GAME__", game))
    xml = ET.tostring(tree, encoding="utf-8")
    return xml, dict(ticket=ticket, game=game, code=sheet["code"], place=sheet["place"], qa=tc.sha(xml))


def prepare():
    xml, info = bundle("QA_" + secrets.token_hex(16))
    tc.write(gp.local(tc.ROOT, "build/" + PLACE), xml)
    q.save(q.OUT / INFO, info)
    return info


def checked():
    info = gp.read(q.OUT / INFO)
    xml, current = bundle(info["ticket"])
    if current != info or (q.OUT / PLACE).read_bytes() != xml:
        raise ValueError("El ensayo cambió. Repite rehearsal prepare.")
    return info


@contextmanager
def control(session):
    if not session:
        raise ValueError("Usa studio-mcp list y selecciona --studio-id.")
    lock = Path(tempfile.gettempdir()) / ("rbx-studio-" + tc.sha(session.encode()) + ".lock")
    with lock.open("x"):
        pass
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def play(client, session, ticket, timeout):
    client.require_local_edit(session)
    marker = "RBX_PLAY_" + ticket
    source = ('local s = game:GetService("StarterPlayer").StarterPlayerScripts\n'
              'return s:FindFirstChild("' + ticket + '") and "RBX_COPY_OK" or "WRONG"')
    if "RBX_COPY_OK" not in json.dumps(client.execute(session, source)):
        raise ValueError("La ventana no contiene la copia de ensayo indicada.")
    def console():
        return json.dumps(client.call("get_console_output", session), ensure_ascii=False)
    if marker in console():
        raise ValueError("Hay resultados previos en la consola. Prepara otra copia.")
    try:
        client.play(session, True)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            logs = console()
            if re.search(r'(?i)\b(?:MessageError|ScriptError|error|stack begin|assertion failed)\b', logs):
                raise ValueError("Studio notificó un error. Revisa la consola local.")
            if marker in logs:
                image = Path(mcp.save_image(client.call("screen_capture", session))["image"])
                return dict(image=image.name, sha256=tc.sha(image.read_bytes()), log_digest=tc.sha(logs.encode()))
            time.sleep(0.5)
        raise ValueError("Studio no confirmó el arranque a tiempo.")
    finally:
        client.play(session, False)


def run(args):
    if args.action == "prepare":
        print(gp.encode(prepare()), "Abre build/" + PLACE + " en Studio.")
        return
    with control(args.studio_id):
        current = checked()
        path = q.OUT / REPORT
        path.unlink(missing_ok=True)
        with mcp.Studio() as client:
            evidence = play(client, args.studio_id, current["ticket"], 45)
        if current != checked():
            raise ValueError("La copia cambió durante la prueba.")
        q.save(path, dict(current, **evidence, scope="startup", manual="pending"))
        print("Arranque observado. Evidencias en build/" + REPORT)


def parser(sub):
    p = sub.add_parser("rehearsal", help="Comprobar escena, red e interfaz y capturar la pantalla")
    p.add_argument("action", choices=("prepare", "run"))
    p.add_argument("--studio-id")
    p.set_defaults(handler=run)
