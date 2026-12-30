"""Dos ensayos locales de Play con sondas declarativas. No acepta Luau del plan."""
import json
from pathlib import Path
import re
import secrets
import subprocess
import time

from . import (evaluation25, gameplan as gp, govern15, jobqueue, live26, pilot13, playtest,
               rebirthxml, rehearsal, studio23, studio_mcp, studio_test, toolchain as tc,
               variants16 as v, visual24, worldkit)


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
CLIENT = """
assert(run:IsRunning() and run:IsClient())
local player = assert(game:GetService("Players").LocalPlayer)
local roots = {Workspace=workspace, ReplicatedStorage=game:GetService("ReplicatedStorage"),
    PlayerGui=player:FindFirstChildOfClass("PlayerGui")}
local function matches(spec)
    local parts = string.split(spec.path, "/")
    local node = roots[parts[1]]
    for i = 2, #parts do
        if not node then return false end
        local found = nil
        for _, child in node:GetChildren() do
            if child.Name == parts[i] then
                if found then return false end
                found = child
            end
        end
        node = found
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
return result({cases=cases, layout=report.layout})
"""


def _verified(place, digest):
    v.require(place.resolve() == place and place.is_file() and place.stat().st_nlink == 1
              and 0 < place.stat().st_size <= rebirthxml.MAX_BYTES and tc.file_sha(place) == digest,
              "Falta el lugar verificado o cambió.")


def _copy(folder, place, marker, digest):
    v.require(isinstance(marker, str) and re.fullmatch("[0-9a-f]{64}", marker)
              and place == gp.local(folder, "Juego.rbxlx") and not str(place).startswith(("//", "\\\\")),
              "Usa la compilación local y su huella.")
    _verified(place, digest)
    raw = place.read_bytes()
    root, _ = rebirthxml._tree(raw)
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


def _console(client, sid):
    logs = client.call("get_console_output", sid)
    v.require(isinstance(logs, (str, list, dict)), "Falta la consola de Studio.")
    text = json.dumps(logs, ensure_ascii=False)
    signals = re.findall(r'(?i)\b(?:MessageError|ScriptError|error|stack begin|assertion failed|'
                         r'attempt to (?:index|call)|not a valid member|infinite yield possible)\b(?!":)', text)
    # Solo se conservan ámbitos reconocidos y números de línea, nunca rutas o mensajes.
    trace = re.findall(r"\b(ServerScriptService|PlayerScripts|PlayerGui|ReplicatedStorage)"
                       r"[.\w -]{0,120}(?:['\"]?, Line |:)([1-9]\d{0,5})\b", text) if signals else []
    return dict(console_sha256=tc.sha(text.encode()), error_signals=len(signals),
                locations=[f"{scope} · línea {int(line)}" for scope, line in dict.fromkeys(trace)][:4])


def _capture(client, sid, info, probes, folder, row):
    response = _invoke(client, sid, info, "Client", CLIENT, list(probes.values()))
    cases = response.get("cases")
    if probes:
        v.require(isinstance(cases, list) and len(cases) == len(probes)
                  and all(type(value) is bool for value in cases), "Respuesta de sonda incompleta.")
    row.update(layout=live26.analyze(response.get("layout")), cases=dict(zip(probes, cases or [])))
    studio23.check_window(client, sid, info, running=True)
    row.update(_console(client, sid))
    gp.local(tc.ROOT, "build")
    image = Path(studio_mcp.save_image(client.call("screen_capture", sid))["image"])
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


def _round(client, sid, info, screen, seconds, probes, folder, row):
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
            _capture(client, sid, info, probes, folder, row)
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


def _evaluate(folder, report, probes):
    rows = report["captures"]
    diagnostics = report["diagnostics"]
    incomplete = False
    for screen, row in rows.items():
        visual = row["visual"] = evaluation25._frame(gp.local(folder, row["image"]), row["image_sha256"],
                                                     {}, "game", screen)
        layout = row["layout"]
        if visual["status"] in ("unsupported", "invalid") or layout["status"] in ("unavailable", "partial"):
            incomplete = True
            diagnostics.append(f"{screen} · Repite la toma con PNG y PlayerGui completos.")
        if visual["status"] == "reject":
            diagnostics.append(f"{screen} · Fotograma vacío o uniforme. Revisa la cámara y el arranque.")
        if row["error_signals"]:
            trace = " · ".join(row["locations"]) or "Revisa Output de cliente y servidor."
            diagnostics.append(f"{screen} · {row['error_signals']} señales de error en consola. {trace}")
        if layout.get("metrics", {}).get("text_unfit"):
            diagnostics.append(f"{screen} · Hay textos sin espacio. Amplía las etiquetas o permite varias líneas.")
        failed = [key for key, passed in row["cases"].items() if not passed]
        if failed:
            diagnostics.append(f"{screen} · Revisa la ruta y el estado inicial de las sondas {', '.join(failed)}.")
    if (rows["desktop"]["image_sha256"] == rows["mobile"]["image_sha256"]
            and rows["desktop"]["visual"]["status"] != "reject"):
        incomplete = True
        diagnostics.append("Capturas idénticas. Comprueba el emulador antes de repetir la prueba.")
    if not incomplete:
        report["cases"] = {key: all(row["cases"][key] for row in rows.values()) for key in probes}
        report["status"] = "failed" if diagnostics else "passed"


def check(folder: Path, place: Path, marker: str, *, execute: bool, seconds: int = 4,
          probes=None, expected_sha256=None) -> dict:
    """El llamador aporta el digest del build verificado, nunca el del XML de un proveedor."""
    report = dict(status="pending", diagnostics=[], captures={}, cases={}, executed=False,
                  approved=False, published=False, billing=False, human_playtest="pending")
    if execute is not True:
        return report
    probes = {} if probes is None else probes
    stage = "Revisa las sondas, la huella de la compilación local y su marcador."
    try:
        v.require(type(seconds) is int and 1 <= seconds <= 30 and isinstance(probes, dict)
                  and len(probes) <= 64 and all(isinstance(k, str) and re.fullmatch("[A-Za-z0-9_.-]{1,96}", k)
                                               for k in probes), "Parámetros de Studio inválidos.")
        for probe in probes.values():
            validate_probe(probe)
        with jobqueue.exclusive("studio-capture.lock"):
            copy = _copy(folder, place, marker, expected_sha256)
            report.update(place_sha256=expected_sha256, seconds=seconds)
            stage = "Comprueba Studio MCP en Windows o macOS, su sesión y los recursos locales."
            govern15.ready("studio", attempts=1)
            _verified(copy, expected_sha256)
            v.require(pilot13._launch(copy) is not None, "Falta Studio.")
            with studio_mcp.Studio() as client:
                stage = "Identifica una única ventana de la copia local con el marcador correcto en Edit."
                sid = pilot13._select(client, copy)
                with rehearsal.control(sid):
                    info = dict(marker=marker)
                    studio23.check_window(client, sid, info)
                    report["executed"] = True
                    for screen in ("desktop", "mobile"):
                        stage = f"{screen} · Comprueba ventana, Play y emulador antes de reintentar."
                        _verified(copy, expected_sha256)
                        _verified(place, expected_sha256)
                        row = report["captures"][screen] = {}
                        _round(client, sid, info, screen, seconds, probes, folder, row)
                    _verified(copy, expected_sha256)
                    _verified(place, expected_sha256)
        stage = "Revisa los archivos de captura y su integridad."
        _evaluate(folder, report, probes)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError, subprocess.SubprocessError):
        report["diagnostics"].append(stage)
    return report
