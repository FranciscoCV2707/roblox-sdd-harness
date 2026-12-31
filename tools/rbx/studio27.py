"""Ensayos de Play con sondas e interacciones declarativas. No acepta Luau del plan."""
from pathlib import Path
import re
import secrets
import subprocess
import time

from . import (evaluation25, gameplan as gp, govern15, jobqueue, live26, pilot13, playtest,
               play28, review29, rebirthxml, rehearsal, studio23, studio28, studio_mcp, studio_test, toolchain as tc,
               variants16 as v, visual24, worldkit)


STEPS_GUIDE = play28.STEPS_GUIDE


def validate_steps(steps):
    return play28.validate(steps, validate_probe)


def validate_probe(probe):
    """Solo propiedades escalares de objetos visibles desde el cliente de prueba."""
    v.require(isinstance(probe, dict) and set(probe) == {"path", "property", "equals"},
              "Cada sonda requiere path, property y equals.")
    path, prop, value = probe["path"], probe["property"], probe["equals"]
    parts = path.split("/") if isinstance(path, str) and len(path) <= 256 else []
    v.require(2 <= len(parts) <= 12 and parts[0] in ("Workspace", "ReplicatedStorage", "PlayerGui")
              and all(p.isprintable() and 0 < len(p) <= 96 and p == p.strip()
                      and p not in (".", "..") and "\\" not in p for p in parts),
              "Usa una ruta directa bajo Workspace, ReplicatedStorage o PlayerGui.")
    text = isinstance(value, str) and value.isprintable() and len(value) <= 256
    number = type(value) in (int, float) and -1e12 <= value <= 1e12
    flag = type(value) is bool
    v.require((prop == "ClassName" and text and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,95}", value))
              or (prop == "Text" and text)
              or (prop in ("Visible", "Enabled", "Active", "Anchored", "CanCollide") and flag)
              or (prop == "Value" and (text or flag or number))
              or (prop == "Transparency" and number and 0 <= value <= 1),
              "Propiedad o valor de sonda no admitido. Comprueba el tipo de equals.")
    return probe


# Los identificadores de caso nunca entran en Luau. Cada fila contiene datos con
# claves fijas. No se llama a módulos del juego ni se devuelve texto del jugador.
CLIENT = play28.RESOLVE + """
assert(run:IsRunning() and run:IsClient())
local player = assert(game:GetService("Players").LocalPlayer)
local roots = {Workspace=workspace, ReplicatedStorage=game:GetService("ReplicatedStorage"),
    PlayerGui=player:FindFirstChildOfClass("PlayerGui")}
local function matches(spec)
    local parts = string.split(spec.path, "/")
    local node = roots[parts[1]]
    for i = 2, #parts do
        node = resolve(node, parts[i])
    end
    if not node then return false end
    local value = node[spec.property]
    if type(value) == "number" and type(spec.equals) == "number" then
        return math.abs(value-spec.equals) < 0.00001
    end
    return value == spec.equals
end
local cases = {}
for i, spec in cmd do
    local ok, answer = pcall(matches, spec)
    cases[i] = ok and answer == true
end
local function inspect(result)
""" + live26.PROBE + """
end
local report = inspect(function(data) return data end)
-- Los menús de GameUI cubren la partida con un fondo. El límite de HUD
-- aplica durante el juego, no a las pantallas modales.
local menu = false
if roots.PlayerGui and roots.PlayerGui.GetChildren then
    for _, layer in roots.PlayerGui:GetChildren() do
        if layer.IsA and layer:IsA("ScreenGui") and layer.Enabled then
            local backdrop = layer:FindFirstChild("Backdrop")
            if (string.sub(layer.Name, 1, 10) == "HarnessUI_" and backdrop and backdrop:IsA("Frame")
                and backdrop.BackgroundTransparency < 1) or layer:GetAttribute("Menu") == true then
                menu = true
            end
        end
    end
end
local performance = nil
if profileRequested and run.PreRender then
""" + review29.PROFILE + """
    if ok then performance = perf end
end
return result({cases=cases, layout=report.layout, menu=menu, performance=performance})
"""


def _verified(place, digest):
    v.require(place.resolve() == place and place.is_file() and place.stat().st_nlink == 1
              and 0 < place.stat().st_size <= rebirthxml.MAX_BYTES and tc.file_sha(place) == digest,
              "Falta el lugar verificado o cambió.")


def _copy(folder, place, marker, digest, info=None):
    v.require(isinstance(marker, str) and re.fullmatch("[0-9a-f]{64}", marker)
              and place == gp.local(folder, "Juego.rbxlx") and not str(place).startswith(("//", "\\\\")),
              "Usa la compilación local y su huella.")
    _verified(place, digest)
    raw = place.read_bytes()
    root, _ = rebirthxml._tree(raw)
    if info is not None:
        info["scripts"] = studio28.scripts(root)
    stores = root.findall("./Item[@class='ReplicatedStorage']")
    v.require(len(stores) == 1, "ReplicatedStorage ambiguo.")
    names = [rebirthxml._item(child)[:2] for child in stores[0].findall("Item")]
    v.require([pair for pair in names if pair[1].startswith("SDD23_")] == [("Folder", "SDD23_" + marker)],
              "La compilación no tiene un único marcador válido.")
    # Un nombre nuevo evita reutilizar una ventana abierta con cambios sin guardar.
    copy = gp.local(folder, "studio27/qa-" + secrets.token_hex(12) + ".rbxlx")
    tc.write(copy, raw)
    _verified(copy, digest)
    return copy


def _invoke(client, sid, info, model, code, cmd=None):
    ticket = "SDD23_" + info["marker"]
    source = 'local ticket = "' + ticket + '"\n' + playtest.GUARD
    if cmd is not None:
        source += "local cmd = " + worldkit._literal(cmd) + "\n"
    reply = studio_test.extract(client.execute(sid, source + code, timeout=30, model=model))
    v.require(reply.get("ticket") == ticket and "error" not in reply, "Respuesta de otra sesión.")
    return reply


def _models(client, tool):
    catalog = getattr(client, "tools", None)
    if not isinstance(catalog, dict):
        return ()
    prop = catalog.get(tool, {}).get("properties", {}).get("datamodel_type")
    return prop.get("enum", ("Client", "Server")) if isinstance(prop, dict) else ()


def _console(client, sid, known=()):
    tool = "get_console_output"
    models = _models(client, tool)
    if "Client" in models and "Server" in models:
        logs = [client.call(tool, sid, datamodel_type=mode) for mode in ("Client", "Server")]
        v.require(all(isinstance(row, (str, list, dict)) for row in logs), "Falta la consola de Studio.")
    else:
        logs = client.call(tool, sid)
    return studio28.console(logs, known)


def _capture(client, sid, info, probes, folder, row, steps):
    def sample(goals, profile=False):
        code = "local profileRequested = " + ("true" if profile else "false") + "\n" + CLIENT
        reply = _invoke(client, sid, info, "Client", code, goals)
        cases = reply.get("cases")
        if goals:
            v.require(isinstance(cases, list) and len(cases) == len(goals)
                      and all(type(value) is bool for value in cases), "Respuesta de sonda incompleta.")
        return reply

    goals = list(probes.values())
    if steps:
        changed = play28.exercise(client, sid, info, steps, goals[0], row, _invoke,
                                  lambda values: sample(values)["cases"])
    response = sample(goals, profile=not steps)
    if not steps:
        row["performance"] = review29.performance(response.get("performance"))
    answers = dict(zip(probes, response["cases"])) if goals else {}
    if steps:
        key = next(iter(probes))
        answers[key] = answers[key] and changed
        row["interaction"]["observed_change"] |= answers[key]
    row.update(layout=live26.analyze(response.get("layout")), cases=answers, menu=response.get("menu") is True,
               game_ui="PlayerScripts.Client.GameUI" in info["scripts"])
    studio23.check_window(client, sid, info, running=True)
    row.update(_console(client, sid, info["scripts"]))
    gp.local(tc.ROOT, "build")
    options = {"datamodel_type": "Client"} if "Client" in _models(client, "screen_capture") else {}
    image = Path(studio_mcp.save_image(client.call("screen_capture", sid, **options))["image"])
    target = gp.local(folder, "studio27/" + image.name)
    tc.write(target, image.read_bytes())
    if target != image:
        image.unlink()
    row.update(image=target.relative_to(folder).as_posix(), image_sha256=tc.file_sha(target))


def _wait(client, sid, info, running):
    """Esperar solo la transición del modelo. Nunca repetir Play, Stop o una edición."""
    for delay in (0, 1, 2, 4):
        if delay:
            time.sleep(delay)
        try:
            studio23.check_window(client, sid, info, running=running)
            return
        except ValueError as exc:
            transient = str(exc).startswith("Falló execute_luau") or (
                not running and str(exc) == "Abre una copia local sin publicar y detén la simulación.")
            if delay == 4 or not transient:
                raise


def _round(client, sid, info, screen, seconds, probes, folder, row, steps=None):
    studio23.check_window(client, sid, info)
    v.require(_invoke(client, sid, info, "Edit", visual24.DESKTOP).get("desktop") is True,
              "Desactiva la emulación previa.")
    phone = None
    if screen == "mobile":
        row["restore"] = "check_manually"
        reply = _invoke(client, sid, info, "Edit", playtest.PHONE)
        device = reply.get("device")
        v.require(reply.get("changed") is True and isinstance(device, str) and device.isprintable()
                  and 0 < len(device) <= 128, "No se pudo seleccionar un teléfono.")
        phone = device
    try:
        if phone:
            # Verificar sin cambiar el emulador por segunda vez.
            confirm = """assert(not run:IsRunning())
local simulator = game:GetService("StudioDeviceSimulatorService")
return result({selected=simulator:GetDeviceAsync() == cmd.device})
"""
            v.require(_invoke(client, sid, info, "Edit", confirm, {"device": phone}).get("selected") is True,
                      "No se confirmó el teléfono.")
        studio23.check_window(client, sid, info)
        row["play"] = "check_manually"
        client.play(sid, True)
        try:
            time.sleep(seconds)
            _wait(client, sid, info, True)
            _capture(client, sid, info, probes, folder, row, steps)
        finally:
            # Si cambió la ventana, nunca tocar la partida ajena.
            studio23.check_window(client, sid, info, running=True)
            client.play(sid, False)
            row["play"] = "stop_requested"
            _wait(client, sid, info, False)
            row["play"] = "stopped"
    finally:
        if phone:
            studio23.check_window(client, sid, info)
            reply = _invoke(client, sid, info, "Edit", playtest.RESTORE, {"device": phone})
            v.require(reply.get("restored") is True, "Revisa la emulación.")
            row["restore"] = "done"


def _evaluate(folder, report, rows, label):
    diagnostics = report["diagnostics"]
    incomplete = False
    for screen, row in rows.items():
        screen = label + screen
        visual = row["visual"] = evaluation25._frame(gp.local(folder, row["image"]), row["image_sha256"],
                                                     {}, "game", screen)
        layout = row["layout"]
        if visual["status"] in ("unsupported", "invalid") or layout["status"] in ("unavailable", "partial"):
            incomplete = True
            diagnostics.append(f"{screen} · Repite la toma con PNG y PlayerGui completos.")
        if visual["status"] == "reject":
            diagnostics.append(f"{screen} · Fotograma vacío o uniforme. Revisa la cámara y el arranque.")
        if row["error_signals"]:
            for path in row["locations"]:
                if path not in report["locations"]:
                    report["locations"].append(path)
            trace = " · ".join(row["lines"]) or "Revisa Output de cliente y servidor."
            diagnostics.append(f"{screen} · Errores de consola detectados ({row['error_signals']}). {trace}")
        if row["game_ui"] and layout["status"] == "empty":
            diagnostics.append(f"{screen} · La interfaz GameUI no muestra elementos visibles en PlayerGui.")
        for message in studio28.layout_errors(layout, row["menu"]):
            diagnostics.append(f"{screen} · {message}")
        failed = [key for key, passed in row["cases"].items() if not passed]
        if failed and "interaction" in row:
            trace = row["interaction"]
            if trace["steps"][-1]["status"] == "failed":
                reason = "no se confirmó el paso " + str(len(trace["steps"]))
            else:
                reason = "comprueba la sonda final y exige un cambio observable tras la entrada"
            diagnostics.append(f"{screen} · Interacción fallida. {reason}.")
        elif failed:
            diagnostics.append(f"{screen} · Revisa la ruta y el estado inicial de las sondas {', '.join(failed)}.")
    if (rows["desktop"]["image_sha256"] == rows["mobile"]["image_sha256"]
            and rows["desktop"]["visual"]["status"] != "reject"):
        incomplete = True
        diagnostics.append("Capturas idénticas. Comprueba el emulador antes de repetir la prueba.")
    return not incomplete


def _finish(folder, report, probes):
    initial = report["captures"]
    sessions = report["interactions"]
    complete = _evaluate(folder, report, initial, "")
    for case, rows in sessions.items():
        complete &= _evaluate(folder, report, rows, case + " · ")
    if complete:
        report["cases"] = {k: all(row["cases"][k] for row in sessions.get(k, initial).values()) for k in probes}
        report["status"] = "failed" if report["diagnostics"] else "passed"


def check(folder: Path, place: Path, marker: str, *, execute: bool, seconds: int = 4,
          probes=None, expected_sha256=None, steps=None) -> dict:
    """El llamador aporta el digest del build verificado, nunca el del XML de un proveedor."""
    report = dict(status="pending", diagnostics=[], locations=[], captures={}, interactions={}, cases={}, executed=False,
                  approved=False, published=False, billing=False, human_playtest="pending")
    if execute is not True:
        return report
    probes = {} if probes is None else probes
    steps = {} if steps is None else steps
    stage = "Revisa las sondas, la huella de la compilación local y su marcador."
    try:
        v.require(type(seconds) is int and 1 <= seconds <= 30 and isinstance(probes, dict)
                  and len(probes) <= 64 and all(isinstance(k, str) and re.fullmatch("[A-Za-z0-9_.-]{1,96}", k)
                                               for k in probes), "Parámetros de Studio inválidos.")
        for probe in probes.values():
            validate_probe(probe)
        v.require(isinstance(steps, dict) and len(steps) <= 8 and steps.keys() <= probes.keys(),
                  "Cada caso interactivo requiere una sonda final. Máximo 8 secuencias.")
        for sequence in steps.values():
            validate_steps(sequence)
        static = {k: p for k, p in probes.items() if k not in steps}
        info = dict(marker=marker)
        with jobqueue.exclusive("studio-capture.lock"):
            copy = _copy(folder, place, marker, expected_sha256, info)
            report.update(place_sha256=expected_sha256, seconds=seconds)
            stage = "Comprueba Studio MCP en Windows o macOS, su sesión y los recursos locales."
            govern15.ready("studio", attempts=1)
            _verified(copy, expected_sha256)
            v.require(pilot13._launch(copy) is not None, "Falta Studio.")
            transport = play28.uitour.TourStudio if steps else studio_mcp.Studio
            with transport() as client:
                if steps:
                    stage = "Comprueba la disponibilidad de entradas de ratón o teclado en Studio MCP."
                    play28.tools(client, steps)
                stage = "Identifica una única ventana de la copia local con el marcador correcto en Edit."
                sid = pilot13._select(client, copy)
                with rehearsal.control(sid):
                    studio23.check_window(client, sid, info)
                    report["executed"] = True
                    for case in (None, *steps):
                        if case is None:
                            rows, goals = report["captures"], static
                        else:
                            rows = report["interactions"][case] = {}
                            goals = {case: probes[case]}
                        for screen in ("desktop", "mobile"):
                            stage = f"{screen} · Comprueba ventana, Play y emulador antes de reintentar."
                            if case:
                                stage = f"{case} · {screen} · Verifica foco, control y seguridad de la entrada en Studio."
                            _verified(copy, expected_sha256)
                            _verified(place, expected_sha256)
                            row = rows[screen] = {}
                            _round(client, sid, info, screen, seconds, goals, folder, row, steps.get(case))
                    _verified(copy, expected_sha256)
                    _verified(place, expected_sha256)
        stage = "Revisa los archivos de captura y su integridad."
        _finish(folder, report, probes)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError, subprocess.SubprocessError):
        report["diagnostics"].append(stage)
    return report
