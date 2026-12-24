"""Recorridos por entradas de Studio sobre una demo local y aislada de la interfaz."""
from collections import deque
import json
from pathlib import Path
import re
import tempfile
import time

from tools.art import pixels
from . import (art, artbridge, artcapture, eyes, gameplan as gp, jobqueue, metrics, studio_mcp,
               toolchain as tc, uiclient, uiexternal, uiqa, uispec, uistudio)


class TourStudio(studio_mcp.Studio):
    """Solo este controlador descubre las dos herramientas de entrada."""
    allowed = studio_mcp.ALLOWED | {"user_mouse_input", "user_keyboard_input"}

    def properties(self, name):
        if name in self.tools and name in ("user_mouse_input", "user_keyboard_input"):
            return self.tools[name]["properties"]
        return super().properties(name)


def controls(client, mode):
    name = "user_" + mode + "_input"
    props = client.properties(name)
    actions = props.get("actions", {})
    item = actions.get("items", {})
    fields = item.get("properties", {})
    needs = ({"action": ("keyPress",), "key_code": ("F6", "Return")} if mode == "keyboard" else
             {"action": ("mouseButtonClick",), "mouse_button": ("left",), "instance_path": ()})
    if ("studio_id" not in props or actions.get("type") != "array" or set(item.get("required", [])) - needs.keys()
            or any(k not in fields or set(values) - set(fields[k].get("enum", values)) for k, values in needs.items())
            or set(client.tools[name].get("required", [])) - {"studio_id", "actions", "datamodel_type"}
            or "Client" not in props.get("datamodel_type", {}).get("enum", ["Client"])):
        raise ValueError(f"Firma no compatible para {name}. No se enviaron entradas.")
    return name, ({"datamodel_type": "Client"} if "datamodel_type" in props else {})


# El único comportamiento habilitado fuera de la navegación son eventos locales de la demo.
def safe(item):
    if item.get("to"):
        return True
    action = item.get("action", "")
    return bool(re.fullmatch(r"(?:inspect|equip|select|mark|track|view|preview|effects|motion|notices)(?:-[a-z0-9-]+)?",
                             action) and not re.search("buy|purchase|checkout|robux|reward|grant|claim|compr|pagar",
                                                       item["id"] + " " + action))


def path(pages, start, goal):
    queue, visited = deque([(start, [])]), {start}
    while queue:
        screen, trail = queue.popleft()
        if screen == goal:
            return trail
        for item in pages[screen]["items"]:
            dest = item.get("to")
            if dest and dest not in visited:
                visited.add(dest)
                queue.append((dest, trail + [item["id"]]))


def automatic(pages, start):
    # Prefiere una acción observable y un regreso a la pantalla inicial.
    candidates = []
    for key, page in pages.items():
        there, back = path(pages, start, key), path(pages, key, start)
        if there is None or back is None:
            continue
        action = next((i for i in page["items"] if i.get("action") and safe(i)), None)
        trail = there + ([action["id"]] if action else []) + back
        if 1 <= len(trail) <= 12:
            candidates.append((action is None, not there, key != "inventory", len(trail), trail))
    return min(candidates)[-1] if candidates else []


def itinerary(spec, steps):
    pages = {s["id"]: s for s in spec["screens"]}
    screen = spec["start"]
    keys = steps if steps is not None else automatic(pages, screen)
    if not 1 <= len(keys) <= 12:
        raise ValueError("Indica de 1 a 12 botones consecutivos con --steps.")
    trail = []
    for key in keys:
        item = next((i for i in pages[screen]["items"] if i["id"] == key), None)
        if not item or not safe(item):
            raise ValueError(f"En {screen} solo se admite navegación o acciones locales de prueba. Revisa --steps.")
        dest = item.get("to", screen)
        trail.append(dict(screen=screen, button=key, expected=dest, action=item.get("action", "")))
        screen = dest
    return trail


# Solo se insertan un ID del contrato validado y una variante de luz de catálogo.
# No usamos Navigate:Fire, ni activamos BindableEvents, ni asignamos el foco.
READ = r'''local run = game:GetService("RunService")
if not (run:IsStudio() and run:IsClient() and run:IsRunning() and game.PlaceId == 0 and game.GameId == 0) then
    return "NOT_LOCAL_CLIENT"
end
local player = game:GetService("Players").LocalPlayer
local gui = player and player:WaitForChild("PlayerGui", 3)
local ui = gui and gui:WaitForChild("HarnessUI_@ID@", 3)
if not ui or not ui.Enabled then return "MISSING_UI" end
@LIGHT@
local elapsed = 0
for i = 1, 5 do elapsed += run.RenderStepped:Wait() end
local scroll = ui.Backdrop.Panel.Content
local items = scroll.Items
local focus = game:GetService("GuiService").SelectedObject
if focus and focus.Parent ~= items then return "FOCUS_ELSEWHERE" end
if game:GetService("UserInputService"):GetFocusedTextBox() then return "TEXT_FOCUS" end
local clipped, visible = 0, {}
for _, obj in ui:GetDescendants() do
    if obj:IsA("TextLabel") and obj.Visible and obj.Parent.Visible and not obj.TextFits then clipped += 1 end
    if obj:IsA("TextButton") and obj.Parent == items and obj.Visible and obj.Active then
        local p = obj.AbsolutePosition - scroll.AbsolutePosition
        local b = p + obj.AbsoluteSize
        if p.X >= 0 and p.Y >= 0 and b.X <= scroll.AbsoluteSize.X + 1 and b.Y <= scroll.AbsoluteSize.Y + 1 then
            visible[obj.Name] = true
        end
    end
end
local view = workspace.CurrentCamera.ViewportSize
local data = game:GetService("HttpService"):JSONEncode({
    layout = ui.Snapshot:Invoke(), focus = focus and focus.Name or "", visible = visible,
    count = ui:GetAttribute("InputCount") or 0, last = ui:GetAttribute("LastInput") or "",
    action = ui:GetAttribute("LastActionId") or "", clipped = clipped,
    viewport = {view.X, view.Y}, frame_ms = elapsed * 200
})
return "TOUR_" .. string.gsub(data, ".", function(c) return string.format("%02x", string.byte(c)) end) .. "_END"'''


def read_state(client, args, spec, field, light="default"):
    lighting = {"day": 'game:GetService("Lighting").ClockTime = 13',
                "night": 'game:GetService("Lighting").ClockTime = 0', "default": ""}[light]
    program = READ.replace("@ID@", spec["id"]).replace("@LIGHT@", lighting)
    result = client.call("execute_luau", args.studio_id, datamodel_type="Client", **{field: program})
    hits = re.findall(r"\bTOUR_([a-f0-9]{2,32768})_END\b", json.dumps(result))
    if len(hits) != 1:
        raise ValueError("No se pudo leer la demo durante la partida. Revisa la ventana, el foco y --delay.")
    try:
        state = json.loads(bytes.fromhex(hits[0]), object_pairs_hook=metrics.unique)
    except RecursionError:
        raise ValueError("Respuesta de Studio demasiado anidada.") from None
    if (not isinstance(state, dict) or set(state) != {"layout", "visible", "count", "clipped", "focus", "last",
                                                     "action", "viewport", "frame_ms"}
            or not isinstance(state["layout"], dict)
            or state["visible"] != [] and not isinstance(state["visible"], dict)
            or any(type(state.get(k)) is not int or state[k] < 0 for k in ("count", "clipped"))
            or any(not isinstance(state.get(k), str) for k in ("focus", "last", "action"))
            or not isinstance(state.get("viewport"), list) or len(state["viewport"]) != 2
            or any(type(n) not in (float, int) or not 0 < n <= 65536 for n in state["viewport"] + [state.get("frame_ms")])):
        raise ValueError("La medición del cliente es inválida.")
    layout = state["layout"]
    if (set(layout) != {"screen", "width", "height", "canvasHeight", "items"}
            or not isinstance(layout["items"], list) or not isinstance(layout["screen"], str)
            or any(not isinstance(row, dict) or set(row) != {"id", "x", "y", "width", "height", "fits"}
                   or not isinstance(row["id"], str) or type(row["fits"]) is not bool for row in layout["items"])):
        raise ValueError("La captura no incluye Snapshot.")
    return state


def trigger(client, args, spec, field, control, before, step):
    name, extra = control
    button = step["button"]

    def send(**event):
        client.call(name, args.studio_id, actions=[event], **extra)

    if args.input == "mouse":
        if not isinstance(before["visible"], dict) or before["visible"].get(button) is not True:
            raise ValueError("El botón no cabe en el área visible. Prueba --input keyboard o ajusta la composición.")
        target = f'LocalPlayer.PlayerGui.HarnessUI_{spec["id"]}.Backdrop.Panel.Content.Items.{button}'
        send(action="mouseButtonClick", mouse_button="left", instance_path=target)
        return 1
    seen = set()
    focus = before["focus"]
    while focus != button:
        if focus in seen or len(seen) >= 24:
            raise ValueError("El foco no alcanza el botón mediante F6.")
        seen.add(focus)
        send(action="keyPress", key_code="F6")
        state = read_state(client, args, spec, field)
        if state["count"] != before["count"] or state["layout"]["screen"] != step["screen"]:
            raise ValueError("El foco produjo una activación inesperada.")
        focus = state["focus"]
    send(action="keyPress", key_code="Return")
    return len(seen) + 1


def baseline(args, steps):
    if not args.baseline:
        return None
    file = art.local(args.baseline)
    previous = uiexternal.document(file)
    if (previous.get("passed") is not True or previous.get("id") != args.id or previous.get("steps") != steps
            or previous.get("input") != args.input or previous.get("light") != args.light
            or not isinstance(previous.get("frames"), list) or len(previous["frames"]) != len(steps) + 1):
        raise ValueError("Usa una referencia válida del mismo diseño, recorrido, iluminación y entrada.")
    for n, frame in enumerate(previous["frames"]):
        image = gp.local(file.parent, f"{n:02}.png")
        if image.stat().st_size > 48*1024**2 or frame["image"]["sha256"] != art.fingerprint(image):
            raise ValueError("La imagen de referencia cambió.")
    return file, previous


def record(client, args, spec, result, dest, previous, state, elapsed, presses):
    frames = result["frames"]
    index = len(frames)
    file = dest / f"{index:02}.png"
    layout = state["layout"]
    review = uiqa.geometry(spec, layout)
    extra = {"datamodel_type": "Client"} if "datamodel_type" in client.properties("screen_capture") else {}
    blocks = client.call("screen_capture", args.studio_id, **extra)
    image = artbridge.image(blocks, file)
    pixels_report = eyes.inspect_views({"studio": file})
    frame = dict(**state, elapsed_ms=elapsed, inputs=presses, image=image, review=review,
                 pixels=pixels_report, capture=file.relative_to(tc.ROOT).as_posix())
    problems = review["issues"] + pixels_report["issues"]
    if min(image["width"], image["height"]) < 128:
        problems.append("Captura demasiado pequeña para revisar la pantalla.")
    if state["clipped"]:
        problems.append("Hay etiquetas visibles recortadas en el cliente.")
    if frames:
        if state["viewport"] != frames[0]["viewport"]:
            problems.append("Cambió el tamaño de la ventana durante el recorrido.")
        if (layout["screen"] != frames[-1]["layout"]["screen"]
                and image["sha256"] == frames[-1]["image"]["sha256"]):
            problems.append("Captura idéntica después de navegar a otra pantalla.")
    if previous:
        old = previous[1]["frames"][index]
        if state["viewport"] != old["viewport"]:
            problems.append("El área de prueba no coincide con la referencia.")
        else:
            reference = gp.local(previous[0].parent, file.name)
            if old["image"]["sha256"] != art.fingerprint(reference):
                raise ValueError("Cambió la referencia durante el recorrido.")
            diff = pixels.compare(reference, file, args.tolerance, args.max_percent, dest / f"diff-{index:02}.png")
            frame.update(comparison=diff, frame_delta_ms=state["frame_ms"] - old["frame_ms"])
            if not diff["passed"]:
                problems.append("La captura supera el porcentaje de cambio permitido.")
    result["issues"].extend(f"{index} · {error}" for error in problems)
    frames.append(frame)


def play(client, args, spec, result, dest, previous):
    session = args.studio_id
    control = controls(client, args.input)
    client.properties("screen_capture")
    props = client.properties("execute_luau")
    key = next((k for k in ("code", "luau", "source", "script") if k in props), None)
    if not key or "datamodel_type" not in props:
        raise ValueError("Studio debe permitir seleccionar el cliente de prueba.")
    artcapture.verify_window(client, session, result["marker"])
    source = client.execute(session, uistudio.INSPECT)
    if re.findall(r"\bUI_SOURCE_([0-9a-f]{64})\b", json.dumps(source)) != [result["client_sha256"]]:
        raise ValueError("Abre únicamente la demo local original, con su cliente de prueba sin cambios.")
    try:
        client.play(session, True)
    except (ValueError, OSError) as exc:
        raise ValueError("No se confirmó el inicio de la prueba. Revisa la ventana antes de reintentar.") from exc
    try:
        time.sleep(args.delay)
        before = read_state(client, args, spec, key, args.light)
        if before["layout"]["screen"] != spec["start"] or before["count"]:
            raise ValueError("Inicia el recorrido desde el inicio y sin intervención manual.")
        record(client, args, spec, result, dest, previous, before, 0, 0)
        for step in result["steps"]:
            start = time.monotonic()
            presses = trigger(client, args, spec, key, control, before, step)
            time.sleep(spec.get("style", {}).get("motion", 0) / 1000)
            after = read_state(client, args, spec, key)
            elapsed = round((time.monotonic() - start) * 1000, 2)
            record(client, args, spec, result, dest, previous, after, elapsed, presses)
            if (after["layout"]["screen"] != step["expected"] or after["count"] != before["count"] + 1
                    or after["last"] != step["button"] or after["action"] != step["action"]):
                result["issues"].append(f'{step["button"]} · falta una activación única con el destino y evento previstos.')
                break
            before = after
    finally:
        try:
            client.play(session, False)
        except (ValueError, OSError) as exc:
            raise ValueError("No se confirmó la parada. Comprueba la sesión y detén la simulación de Studio.") from exc


def tour(args):
    from . import ui
    file = art.local(args.design) if args.design else ui.source(args.id)
    spec = uispec.validate(uiexternal.document(file))
    if (spec["id"] != uispec.identifier(args.id) or args.input not in ("mouse", "keyboard")
            or args.light not in ("default", "day", "night") or not 0 <= args.delay <= 30
            or not 0 <= args.tolerance <= 255 or not 0 <= args.max_percent <= 100):
        raise ValueError("Revisa el identificador, entrada, espera o tolerancia indicados.")
    digest = gp.digest(spec)
    result = dict(id=args.id, digest=digest, marker="UI_" + digest[:32],
                  client_sha256=tc.sha(uiclient.render(spec).encode()), input=args.input, light=args.light,
                  steps=itinerary(spec, args.steps), preview=not args.execute, studio="pending",
                  approved=False, published=False, gameplay="pending", rights="pending")
    previous = baseline(args, result["steps"])
    if not args.execute:
        return result
    if not args.studio_id or not args.studio_id.strip() or not args.studio_id.isprintable() or len(args.studio_id) > 200:
        raise ValueError("Indica el --studio-id de la demo aislada antes de ejecutar.")
    with jobqueue.exclusive("studio-capture.lock"):
        build = ui.build(spec, studio=True)
        copy = art.local(build["place"])
        if build["digest"] != digest or art.fingerprint(art.local(build["client"])) != result["client_sha256"]:
            raise ValueError("El cliente recompilado difiere del diseño.")
        dest = Path(tempfile.mkdtemp(prefix="tour-", dir=copy.parent))
        report = dest / "tour.json"
        result.update(place_sha256=art.fingerprint(copy), passed=False, report=ui.relative(report),
                      frames=[], issues=[], baseline=args.baseline)
        try:
            with TourStudio() as client:
                simulated = client.argv is not None
                result["transport"] = "simulated" if simulated else "studio-mcp"
                result["capabilities"] = sorted(client.tools)
                if previous and previous[1].get("transport") != result["transport"]:
                    raise ValueError("Usa referencias del mismo entorno. No mezcles simulaciones y Studio.")
                play(client, args, spec, result, dest, previous)
            if (gp.digest(uiexternal.document(file)) != digest or art.fingerprint(copy) != result["place_sha256"]
                    or art.fingerprint(art.local(build["client"])) != result["client_sha256"]):
                raise ValueError("Cambió el diseño o la copia local durante el recorrido.")
            result["passed"] = not result["issues"] and len(result["frames"]) == len(result["steps"]) + 1
            result["studio"] = "pending" if simulated else ("demo-tested" if result["passed"] else "demo-failed")
        finally:
            art.save(report, result)
    return result


def run(args):
    result = tour(args)
    # La geometría y las métricas completas quedan disponibles dentro del informe.
    print(json.dumps({k: v for k, v in result.items() if k != "frames"}, ensure_ascii=False, indent=2))
    if result.get("passed") is False:
        raise SystemExit(1)


def options(cmds):
    p = cmds.add_parser("tour", help="Recorrer la demo local con entradas, mediciones y capturas de Studio")
    p.add_argument("id")
    p.add_argument("--design", help="Archivo design.json del candidato en lugar de ui/ID/ui.json")
    p.add_argument("--steps", nargs="+", help="De uno a doce identificadores de botón en orden")
    p.add_argument("--input", choices=("keyboard", "mouse"), default="keyboard")
    p.add_argument("--light", choices=("default", "day", "night"), default="default")
    p.add_argument("--baseline", help="Ruta de un tour.json anterior para comparar las imágenes")
    p.add_argument("--tolerance", type=int, default=12, help="Diferencia máxima por canal, de 0 a 255")
    p.add_argument("--max-percent", type=float, default=2, help="Porcentaje de píxeles distintos permitido")
    p.add_argument("--studio-id")
    p.add_argument("--delay", type=float, default=4)
    p.add_argument("--execute", action="store_true")
    p.set_defaults(handler=run)
