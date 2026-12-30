"""Secuencias de prueba declarativas. Solo se envían entradas al cliente local verificado."""
import re
import time

from . import studio23, uitour, variants16 as v


STEPS_GUIDE = """
Para probar una interacción de juego usa mode studio, probe final y una lista opcional steps.
Máximo 8 casos interactivos en todo el plan. Cada uno empieza en Play nuevo en ambos dispositivos.
De 1 a 8 pasos de una sola clave. Admite {"click":"PlayerGui/HUD/Jump"}, {"key":"Space"},
{"wait_ms":300} y {"probe":{"path":"Workspace/Gate","property":"CanCollide","equals":false}}.
Incluye al menos una entrada real. Teclas W A S D E F Q R Space. Espera de 1 a 2000 ms,
hasta 5000 ms acumulados. Todos los resultados deben cumplirse y al menos una sonda posterior
a una entrada debe pasar de falsa al comienzo a verdadera. Usa controles visibles, identificables
por Name o atributo Id, UIId o ItemId (letras ASCII, dígitos, _ y -). En GameUI usa
PlayerGui/HarnessUI_<key>/Backdrop/Panel/Content/Items/<id> para el botón y añade /Text para su texto.
Sin compras, enlaces ni chat. El clic de ratón en teléfono emulado no acredita un toque físico.
"""

KEYS = ("W", "A", "S", "D", "E", "F", "Q", "R", "Space")
TARGET = re.compile(r"PlayerGui(?:/[a-zA-Z0-9_-]{1,96}){2,11}")
UNSAFE = re.compile(r"purchase|checkout|robux|premium|subscribe|donate|buy|comprar?|pagar?|gamepass|"
                    r"marketplace|chat|teleport|invite|external|touchgui|coregui", re.I)


def validate(steps, validate_probe):
    v.require(isinstance(steps, list) and 1 <= len(steps) <= 8, "Usa entre 1 y 8 pasos por interacción.")
    inputs = wait = 0
    for step in steps:
        v.require(isinstance(step, dict) and len(step) == 1, "Cada paso debe indicar una sola acción.")
        name, value = next(iter(step.items()))
        if name == "probe":
            validate_probe(value)
        elif name == "wait_ms":
            v.require(type(value) is int and 1 <= value <= 2000, "Usa una espera de 1 a 2000 ms.")
            wait += value
        elif name == "key":
            v.require(value in KEYS, "Tecla no autorizada para Studio.")
            inputs += 1
        elif name == "click":
            v.require(isinstance(value, str) and len(value) <= 256 and TARGET.fullmatch(value)
                      and not UNSAFE.search(value), "Usa una ruta de botón de juego bajo PlayerGui sin compras.")
            inputs += 1
        else:
            raise ValueError("Solo se admiten pasos click, key, probe o wait_ms.")
    v.require(inputs and wait <= 5000, "Incluye una entrada real y limita la espera total a 5000 ms.")
    return steps


# La búsqueda usa los nombres reales de Roblox. Un atributo solo sirve si identifica
# un único hijo y su Name tampoco es ambiguo en la ruta que resolverá Studio MCP.
RESOLVE = """
local function resolve(node, key)
    if not node then return nil end
    local found = nil
    local children = node:GetChildren()
    for _, child in children do
        if child.Name == key or (child.GetAttribute and (child:GetAttribute("Id") == key
            or child:GetAttribute("UIId") == key or child:GetAttribute("ItemId") == key)) then
            if found then return nil end
            found = child
        end
    end
    if found then
        for _, sibling in children do
            if sibling ~= found and sibling.Name == found.Name then return nil end
        end
    end
    return found
end
"""

GUARD = RESOLVE + """
assert(run:IsRunning() and run:IsClient())
local service = game:GetService("GuiService")
local gui = game:GetService("Players").LocalPlayer:FindFirstChildOfClass("PlayerGui")
if not gui or service.MenuIsOpen or game:GetService("UserInputService"):GetFocusedTextBox() then
    return result({state="focus"})
end
if not cmd.click then
    return result({state=if service.SelectedObject then "focus" else "ready"})
end
local node = gui
local parts = string.split(cmd.click, "/")
local path = "PlayerGui"
for i = 2, #parts do
    node = resolve(node, parts[i])
    if not node then return result({state="target"}) end
    if not string.match(node.Name, "^[%w_%-]+$") then return result({state="target"}) end
    path ..= "/" .. node.Name
    if i == 2 and not (node:IsA("ScreenGui") and node.Enabled) then return result({state="target"}) end
    if node:IsA("GuiObject") and (not node.Visible or not node.Interactable
        or (node:IsA("CanvasGroup") and node.GroupTransparency >= 1)) then return result({state="target"}) end
end
if not (node:IsA("GuiButton") and node.Active) then return result({state="target"}) end
local function commercial(text)
    local lower = string.lower(text)
    for _, term in {"purchase","checkout","robux","premium","subscribe","donate","buy","compra",
        "pagar","gamepass","marketplace","chat","teleport","invite","external","r$","http"} do
        if string.find(lower, term, 1, true) then return true end
    end
    return false
end
if commercial(path) or (node:IsA("TextButton") and commercial(node.Text)) then
    return result({state="blocked"})
end
for _, child in node:GetDescendants() do
    if child:IsA("TextLabel") and commercial(child.Text) then return result({state="blocked"}) end
end
local safe = service:GetInsetArea(Enum.ScreenInsets.CoreUISafeInsets)
local p, s = node.AbsolutePosition, node.AbsoluteSize
if math.min(s.X,s.Y) < 44 or p.X < safe.Min.X or p.Y < safe.Min.Y
    or p.X+s.X > safe.Max.X or p.Y+s.Y > safe.Max.Y then return result({state="target"}) end
local hits = gui:GetGuiObjectsAtPosition(p.X+s.X/2, p.Y+s.Y/2)
if not hits[1] or not (hits[1] == node or hits[1]:IsDescendantOf(node)) then
    return result({state="target"})
end
return result({state="ready", path=path})
"""


def _tool(client, step):
    if "click" in step:
        return uitour.controls(client, "mouse")
    name = "user_keyboard_input"
    props = client.properties(name)
    actions = props.get("actions", {})
    item = actions.get("items", {})
    fields = item.get("properties", {})
    v.require("studio_id" in props and actions.get("type") == "array"
              and not set(item.get("required", [])) - {"action", "key_code"}
              and not set(client.tools[name].get("required", [])) - {"studio_id", "actions", "datamodel_type"}
              and "Client" in props.get("datamodel_type", {}).get("enum", ["Client"])
              and all(k in fields and value in fields[k].get("enum", [value])
                      for k, value in (("action", "keyPress"), ("key_code", step["key"]))),
              "Studio no admite las teclas solicitadas.")
    return name, ({"datamodel_type": "Client"} if "datamodel_type" in props else {})


def tools(client, sequences):
    for sequence in sequences.values():
        for step in sequence:
            if "click" in step or "key" in step:
                _tool(client, step)


def exercise(client, sid, info, steps, final, row, invoke, read):
    """Nunca reemitir una entrada incierta. Las esperas y consultas no activan el juego."""
    progress = row["interaction"] = dict(inputs=0, observed_change=False, steps=[])
    goals = [s["probe"] for s in steps if "probe" in s] + [final]
    baseline = read(goals)
    observation = 0
    for action in steps:
        name, value = next(iter(action.items()))
        step = dict(kind=name, status="pending")
        progress["steps"].append(step)
        if name == "wait_ms":
            time.sleep(value / 1000)
        elif name == "probe":
            if not read([value])[0]:
                step["status"] = "failed"
                return False
            if progress["inputs"] and not baseline[observation]:
                progress["observed_change"] = True
            observation += 1
        else:
            tool, extra = _tool(client, action)
            studio23.check_window(client, sid, info, running=True)
            result = invoke(client, sid, info, "Client", GUARD, action)
            if result.get("state") == "target":
                step["status"] = "failed"
                return False
            v.require(result.get("state") == "ready", "Entrada bloqueada en Studio.")
            if name == "click":
                path = result.get("path")
                v.require(isinstance(path, str) and len(path) <= 256 and TARGET.fullmatch(path)
                          and not UNSAFE.search(path), "Botón de juego no disponible.")
                event = dict(action="mouseButtonClick", mouse_button="left",
                             instance_path="LocalPlayer." + path.replace("/", "."))
            else:
                event = dict(action="keyPress", key_code=value)
            reply = client.call(tool, sid, actions=[event], **extra)
            v.require(reply is not False and not (isinstance(reply, dict) and
                      (reply.get("success") is False or reply.get("error"))),
                      "Studio no confirmó la entrada.")
            progress["inputs"] += 1
            time.sleep(.2)
        step["status"] = "done"
    return not baseline[-1] or progress["observed_change"]
