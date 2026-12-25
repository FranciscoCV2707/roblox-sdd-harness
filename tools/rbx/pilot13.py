"""Pruebas por controles de una copia aislada de produce. Nunca publica ni activa el catálogo."""
import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from . import (audioplan as ap, gameplan as gp, jobqueue, optimize, playtest, studio_mcp,
               studio_test, toolchain as tc)

SCRIPTS = Path(__file__).resolve().parents[1] / "venue"
GENRES = ("restaurant", "tycoon", "horror")
POLL = """
assert(run:IsRunning() and run:IsServer())
local channel = game:GetService("ServerScriptService"):WaitForChild(ticket, 10)
local raw = channel:GetAttribute("Report")
if raw then return raw end
return result({waiting=true})
"""
MULTI = """
assert(not run:IsRunning())
local completed = game:GetService("StudioTestService"):ExecuteMultiplayerTestAsync(__CLIENTS__, ticket)
assert(type(completed) == "string", "Falta el informe multijugador")
return completed
"""


def _route(genre, target):
    if genre == "restaurant" and 1 <= target <= 30:
        return ["Seat1", "Order", "Stove1", "Serve", "Collect"] * target
    if genre == "tycoon" and 3 <= target <= 6:
        return ["Rack1", "Rack2", "Tech", "Upgrade"] + [f"Rack{i}" for i in range(3, target+1)]
    if genre == "horror":
        return ["Fuse1", "Fuse2", "Fuse3", "Panel", "Exit"]
    raise ValueError("Objetivo de partida fuera de rango.")


def _rel(path):
    return path.relative_to(tc.ROOT).as_posix()


def _prepare(place, genre, players, capture, mobile, ticket, clients=None):
    path = tc.ROOT / place
    if (path.resolve() != path or path.name != "game.rbxlx" or
            path.parent.parent.parent != tc.ROOT / "build/produce" or genre not in GENRES
            or not isinstance(ticket, str) or not re.fullmatch(r"Pilot_[0-9a-f]{32}", ticket)):
        raise ValueError("Selecciona el game.rbxlx local generado por produce y su género.")
    src = path.read_bytes()
    home = path.parent
    cfg = gp.local(home, "config.json")
    build = gp.local(home, "build.json")
    config, manifest = gp.read(cfg), gp.read(build)
    seal = gp.read(gp.local(home, "checkpoint.json"))
    digest = tc.sha(src)
    files = seal.get("files", {})
    if (seal.get("seal") != gp.digest([seal.get("binding"), files, seal.get("result")])
            or files.get("game.rbxlx") != digest or files.get("config.json") != tc.sha(cfg.read_bytes())
            or files.get("build.json") != tc.sha(build.read_bytes()) or manifest.get("place_sha256") != digest
            or manifest.get("sales") is not False or manifest.get("published") is not False
            or config.get("venue") != genre or type(config.get("target")) is not int
            or type(players) is not int or type(config.get("players")) is not int
            or not 1 <= players <= config["players"] <= 8):
        raise ValueError("El lugar, género o número de participantes no corresponden al diseño.")
    target = 5 if genre == "horror" else config["target"]
    route = _route(genre, target)
    count = min(players, 2) if clients is None else clients
    if type(count) is not int or not 1 <= count <= min(8, players, len(route)):
        raise ValueError("Cada cliente necesita una plaza declarada y al menos una acción propia.")
    if mobile and count > 2:
        raise ValueError("Usa escritorio para probar más de dos clientes.")
    profile = f"{'phone' if mobile else 'desktop'}-{count}-{'images' if capture else 'noimages'}"
    out = gp.local(tc.ROOT, "build/pilot13/" + digest[:24] + "/" + profile)
    copy = gp.local(out, ticket + ".rbxlx")
    root = ET.fromstring(src)
    storage = root.find("./Item[@class='ReplicatedStorage']")
    if storage is None:
        raise ValueError("Falta ReplicatedStorage.")
    folder = ET.SubElement(storage, "Item", {"class": "Folder", "referent": "Marker_" + ticket})
    ET.SubElement(ET.SubElement(folder, "Properties"), "string", name="Name").text = ticket
    server = root.find("./Item[@class='ServerScriptService']")
    clients = root.find("./Item[@class='StarterPlayer']/Item[@class='StarterPlayerScripts']")
    if server is None or clients is None:
        raise ValueError("Faltan los scripts de la partida.")
    timeout = 100 + 15 * len(route) + 10 * max(0, count - 2)
    params = dict(ticket=ticket, genre=genre, route=route, target=target, mobile=mobile, timeout=timeout, clients=count)
    for parent, kind, file in [(server, "Script", "PilotServer.luau"),
                               (clients, "LocalScript", "PilotClient.luau")]:
        code = gp.local(SCRIPTS, file).read_text(encoding="utf-8")
        code = code.replace("__PILOT_CONFIG__", json.dumps(params, separators=(",", ":")))
        studio_test.add(parent, kind, ticket if kind == "Script" else "Client_" + ticket, code)
    data = ET.tostring(root, encoding="utf-8")
    return dict(**params, copy=_rel(copy), copy_sha256=tc.sha(data), place_sha256=digest,
                design_sha256=gp.digest(config), capture=capture,
                evidence=_rel(out / "result.json"), driver_sha256=gp.digest(
                    [POLL, MULTI, playtest.GUARD, playtest.EDIT, playtest.PHONE, playtest.RESTORE])), data


class TimingError(ValueError):
    """Único fallo que permite ensayar la reducción de decoración."""


def _performance(clients):
    for i, row in enumerate(clients, 1):
        if row["fps"] < 24:
            raise TimingError(f"Cliente {i} por debajo de 24 FPS de media.")
        if row["p95_ms"] > 50 or row["p99_ms"] > 125 or row["stalls"] * 100 > row["frames"] * 3:
            raise TimingError(f"Cliente {i} con intervalos de cuadro inestables.")


def validate(meta, data, count, *, thresholds=True):
    """No aceptar victoria, progreso compartido ni calidad a partir de un mero envío de entradas."""
    if not isinstance(data, dict) or data.get("ticket") != meta["ticket"]:
        raise ValueError("La sesión de Studio no coincide.")
    if "error" in data:
        raise ValueError("Studio · " + str(data["error"])[:280])
    expected = dict(genre=meta["genre"], players=count, route=meta["route"], progress=meta["target"],
                    target=meta["target"], won=True, errors=0)
    clients = data.get("clients")
    if (any(type(data.get(k)) is not type(v) or data[k] != v for k, v in expected.items())
            or not isinstance(clients, list) or len(clients) != count):
        raise ValueError("Falta la ruta, el resultado del servidor o hay errores de ejecución.")
    for i, row in enumerate(clients):
        actions = len(meta["route"][i::count])
        if (not isinstance(row, dict) or row.get("visible") is not True
                or any(type(row.get(k)) is not int for k in ("actions", "inputs", "errors", "wins", "frames",
                                                              "stalls", "memory_samples"))
                or row["actions"] != actions or row["inputs"] < actions + 1 or row["errors"] != 0
                or row["wins"] != 1 or row["frames"] < 30 or any(
                    type(row.get(k)) not in (int, float) or not math.isfinite(row[k]) or row[k] <= 0
                    for k in ("fps", "worst_ms", "p50_ms", "p95_ms", "p99_ms", "first_mb", "peak_mb", "last_mb"))
                or not 0 <= row["stalls"] <= row["frames"] or row["memory_samples"] < 2
                or not row["p50_ms"] <= row["p95_ms"] <= row["p99_ms"] <= row["worst_ms"]
                or max(row["first_mb"], row["last_mb"]) > row["peak_mb"]):
            raise ValueError(f"Cliente {i+1} sin participación, HUD, rendimiento o victoria comprobados.")
    if thresholds:
        _performance(clients)


def _launch(copy):
    pair = playtest.binaries()
    if sys.platform not in ("win32", "darwin"):
        return None
    if pair:
        app = pair[0]
    elif sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        # Hay instalaciones con mcp.bat, sin StudioMCP.exe junto a Studio.
        versions = Path(os.environ["LOCALAPPDATA"])/"Roblox/Versions"
        programs = [p for p in versions.glob("*/RobloxStudioBeta.exe")
                    if p.resolve()==p and p.is_file() and not p.is_relative_to(tc.ROOT)]
        if not programs:
            return None
        app = max(programs, key=lambda p:p.stat().st_mtime)
    else:
        return None
    studio_mcp.command()
    return subprocess.Popen([str(app), "-localPlaceFile", str(copy)], cwd=app.parent,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _select(client, copy):
    """El archivo único y el ticket de Edit son obligatorios, incluso si solo hay una ventana."""
    for _ in range(75):
        rows = client.call("list_roblox_studios")
        if isinstance(rows, dict):
            rows = rows.get("studios", rows.get("instances", []))
        if not isinstance(rows, list):
            raise ValueError("Studio no devolvió una lista de ventanas verificable.")
        found = []
        for row in rows:
            if not isinstance(row, dict) or row.get("headless") or row.get("mode", "Edit") != "Edit":
                continue
            file = row.get("file", row.get("file_path", row.get("filename")))
            name = row.get("name", row.get("studio_name"))
            if ((isinstance(file, str) and Path(file) in (copy, Path(copy.name))) or
                    (not file and name in (copy.name, copy.stem))):
                found.append(row.get("studio_id", row.get("id", row.get("studioId"))))
        if found:
            if len(found) != 1 or not isinstance(found[0], str) or not found[0]:
                raise ValueError("Hay varias ventanas de la misma prueba o el ID es inválido.")
            return found[0]
        time.sleep(1)
    raise ValueError("No se identificó la copia en Studio. Revisa Inicio de sesión y MCP.")


def _shot(client, session):
    image = Path(studio_mcp.save_image(client.call("screen_capture", session))["image"])
    return dict(path=_rel(image), sha256=tc.sha(image.read_bytes()))


def _admit(clients):
    if clients <= 2:
        return
    from . import budget13, govern15, perf14
    power = perf14.selected()
    allowed = {"balanceado": 4, "rendimiento": 8}.get(power, 2)
    if clients > allowed:
        raise ValueError(f"El perfil {power} admite hasta {allowed} clientes en este piloto.")
    info, commit = budget13._resources(), govern15.commit_free()
    needed = 2048 + 1024 * clients
    ram = info.get("free_ram_mib")
    if (ram is None or ram < needed or (commit is not None and commit < needed)
            or (sys.platform == "win32" and commit is None)):
        raise ValueError(f"Se requieren {needed} MiB de margen para {clients} clientes de Studio.")


def _exercise(client, copy, report):
    session = _select(client, copy)
    ticket = report["ticket"]

    def call(model, code, cmd=None, timeout=30):
        return playtest.invoke(client, session, ticket, model, code, cmd, timeout)

    def edit():
        if tc.sha(copy.read_bytes()) != report["copy_sha256"]:
            raise ValueError("Cambió la copia de QA.")
        client.require_local_edit(session)
        if call("Edit", playtest.EDIT).get("edit") is not True:
            raise ValueError("No se pudo confirmar el ticket de esta ventana.")

    edit()
    phone = None
    started = False
    try:
        if report["mobile"]:
            phone = call("Edit", playtest.PHONE)
            if not isinstance(phone.get("device"), str) or type(phone.get("changed")) is not bool:
                raise ValueError("No hay teléfono emulado.")
            report["device"] = phone["device"]
        client.play(session, True)
        started = True
        end = time.monotonic() + report["timeout"] + 30
        for delay in (1, 2, 3, 5, 8):
            time.sleep(delay)
            try:
                row = call("Server", POLL)
                break
            except ValueError as exc:
                if delay == 8 or not str(exc).startswith("Falló execute_luau"):
                    raise
        while row.get("waiting") is True:
            if time.monotonic() > end:
                raise ValueError("El piloto no terminó dentro del plazo.")
            time.sleep(1)
            row = call("Server", POLL)
        validate(report, row, 1, thresholds=False)
        report["solo"] = row
        if report["capture"]:
            report["image"] = _shot(client, session)
    finally:
        try:
            if started:
                client.play(session, False)
        finally:
            if phone and phone.get("changed") is True:
                if call("Edit", playtest.RESTORE, dict(device=phone["device"])).get("restored") is not True:
                    raise ValueError("Revisa la emulación del dispositivo.")
    if report["clients"] > 1:
        edit()
        _admit(report["clients"])
        script = MULTI.replace("__CLIENTS__", str(report["clients"]))
        row = call("Edit", script, timeout=report["timeout"] + 75)
        validate(report, row, report["clients"], thresholds=False)
        report["coop"] = row


def _check(place, genre, players, capture, mobile, report, clients=None):
    meta, data = _prepare(place, genre, players, capture, mobile, report.get("ticket"), clients)
    if (any(type(report.get(k)) is not type(v) or report[k] != v for k, v in meta.items())
            or gp.local(tc.ROOT, meta["copy"]).read_bytes() != data):
        raise ValueError("La evidencia del piloto pertenece a otra versión del juego.")
    validate(meta, report.get("solo"), 1, thresholds=False)
    if meta["clients"] > 1:
        validate(meta, report.get("coop"), meta["clients"], thresholds=False)
    if mobile and not report.get("device"):
        raise ValueError("Falta acreditar la sesión táctil.")
    if capture:
        image = report.get("image", {})
        path = image.get("path", "")
        if not isinstance(path, str) or not re.fullmatch(r"build/viewport-\d+[.](png|jpg)", path):
            raise ValueError("Falta la captura.")
        raw = gp.local(tc.ROOT, path).read_bytes()
        if (len(raw) < 64 or tc.sha(raw) != image.get("sha256") or min(optimize.image_size(raw)) < 100
                or not raw.endswith((b"IEND\xae\x42\x60\x82", b"\xff\xd9"))):
            raise ValueError("La captura está incompleta o cambió.")
    # Recoger la captura y validar todas las sesiones antes de permitir correcciones.
    _performance(report["solo"]["clients"])
    if meta["clients"] > 1:
        _performance(report["coop"]["clients"])


def evidence(place, genre, players=1, *, capture=True, mobile=False, clients=None):
    meta, _ = _prepare(place, genre, players, capture, mobile, "Pilot_"+"0"*32, clients)
    path = gp.local(tc.ROOT, meta["evidence"])
    if not path.exists():
        return dict(studio="pending", passed=False, errors=[], evidence=meta["evidence"])
    report = gp.read(path)
    if report.get("studio") != "observed" or report.get("errors") != [] or report.get("passed") is not True:
        return dict(report, passed=False)
    _check(place, genre, players, capture, mobile, report, clients)
    return report


def run(place, genre, execute=False, *, players=1, capture=True, mobile=False, clients=None):
    meta, data = _prepare(place, genre, players, capture, mobile, "Pilot_"+secrets.token_hex(16), clients)
    report = dict(meta, studio="pending", passed=False, errors=[], solo=None, coop=None,
                  billing=False, published=False)
    copy = gp.local(tc.ROOT, meta["copy"])
    tc.write(copy, data)
    if not execute:
        return report
    path = gp.local(tc.ROOT, meta["evidence"])
    with jobqueue.exclusive("playtest.lock"):
        ap.save(path, report)
        try:
            _admit(meta["clients"])
            child = _launch(copy)
            if child is None:
                report["errors"] = ["Ejecuta en Windows o macOS con Studio y MCP instalados."]
            else:
                with studio_mcp.Studio() as client:
                    _exercise(client, copy, report)
                _check(place, genre, players, capture, mobile, report, clients)
                report.update(studio="observed", passed=True)
        except TimingError as exc:
            report.update(studio="failed", quality_issue="timing", errors=[str(exc)])
        except (ValueError, OSError, AttributeError, TypeError, KeyError, subprocess.SubprocessError) as exc:
            report.update(studio="failed", errors=[str(exc)[:420]])
        ap.save(path, report)
    return report


def cli(args):
    slots = args.players if args.players is not None else (args.clients or 1)
    report = run(args.place, args.genre, args.execute, players=slots, mobile=args.mobile, clients=args.clients)
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    if args.execute and not report["passed"]:
        raise SystemExit(1)


def register(sub):
    cmd = sub.add_parser("pilot13", help="Jugar una copia de produce en Studio, con controles y sin compras")
    cmd.add_argument("place", type=Path)
    cmd.add_argument("--genre", required=True, choices=GENRES)
    cmd.add_argument("--players", type=int, help="Plazas del diseño. Ensayo predeterminado de hasta dos clientes")
    cmd.add_argument("--clients", type=int, choices=range(1, 9), help="Cantidad explícita para la ronda multijugador")
    cmd.add_argument("--execute", action="store_true")
    cmd.add_argument("--mobile", action="store_true")
    cmd.set_defaults(handler=cli)
