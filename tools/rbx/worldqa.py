"""Ejercicio de la ronda completa en una copia de Studio no publicada."""
import json
import math
from pathlib import Path
import re
import secrets
import xml.etree.ElementTree as ET

from . import audioplan as ap, gameplan as gp, gameplay, studio_test, toolchain as tc, worldkit
from .studio_mcp import Studio

SCRIPTS = Path(__file__).resolve().parents[1] / "worldqa"
REPORT = "studio-result.json"
DEFAULTS = dict(min_fps=24, max_memory_mb=0, max_frame_ms=0)


def _patch(tree, kind, before, after):
    matches = [p for p in tree.findall(f".//Item[@class='{kind}']/Properties/*[@name='Source']")
               if before in (p.text or "")]
    if len(matches) != 1 or matches[0].text.count(before) != 1:
        raise ValueError("Cambió el controlador del juego. Revisa el adaptador de Studio.")
    matches[0].text = matches[0].text.replace(before, after)


def _bundle(spec, project, ticket):
    if not isinstance(ticket, str) or not re.fullmatch(r"Course_[0-9a-f]{32}", ticket):
        raise ValueError("ID de prueba inválido.")
    config = worldkit.normalize(spec)
    count = min(2, config["players"])
    timeout = 90 + config["reset_seconds"] + sum(3 + g["count"] * (4 if g["kind"] == "drive" else 2)
                                                for g in config["goals"])
    original = gp.local(project, "game.rbxlx").read_bytes()
    report = gp.local(project, "mechanics.json")
    rooms = gameplay.route(spec)["available"] if report.exists() else []
    probes = [g["requires"] for g in config["goals"] if g["requires"]]
    if report.exists() and gp.read(report)["available"] != rooms:
        raise ValueError("Las actividades no corresponden al diseño.")
    if set(probes) - set(rooms):
        raise ValueError("Faltan actividades para completar las misiones.")
    root = ET.fromstring(original)
    server = root.find("./Item[@class='ServerScriptService']")
    clients = root.find("./Item[@class='StarterPlayer']/Item[@class='StarterPlayerScripts']")
    if server is None or clients is None:
        raise ValueError("Falta ServerScriptService o StarterPlayerScripts.")

    def source(name):
        text = gp.local(SCRIPTS, name).read_text(encoding="utf-8")
        return text.replace("__TICKET__", ticket).replace("__COUNT__", str(count)).replace("__LIMIT__", str(timeout))

    _patch(root, "Script", "prompt.Triggered:Connect(function(player: Player)", "local function qaHandler(player: Player)")
    _patch(root, "Script", "\n\tend)\nend\n\nlocal function join(player: Player)",
           "\n" + source("trigger.inc").rstrip() + "\n\nlocal function join(player: Player)")
    simulated = ('game:GetService("RunService"):IsStudio() and game.PlaceId == 0 and game.GameId == 0'
                 f' and game:GetService("ReplicatedStorage"):FindFirstChild("{ticket}") ~= nil')
    _patch(root, "LocalScript", "throttle:FireServer(seat.ThrottleFloat > 0.1)",
           f"throttle:FireServer(({simulated}) or seat.ThrottleFloat > 0.1)")
    studio_test.add(server, "Script", ticket, source("server.luau"))
    studio_test.add(clients, "LocalScript", "Telemetry_" + ticket, source("client.luau"))
    copy = ET.tostring(root, encoding="utf-8")
    driver = source("driver.luau").encode()
    meta = dict(ticket=ticket, design_sha256=gp.digest(spec), place_sha256=tc.sha(original),
                qa_sha256=tc.sha(copy), driver_sha256=tc.sha(driver), goals=len(config["goals"]),
                players=count, timeout=timeout, rooms=rooms, simulated_milestones=probes, studio="pending")
    return meta, copy, driver


def prepare(spec, project_dir, dest):
    dest = Path(dest).absolute()
    if dest.resolve() != dest or (dest.exists() and any(dest.iterdir())):
        raise ValueError("Usa una carpeta vacía y local para la copia de Studio.")
    meta, copy, driver = _bundle(spec, Path(project_dir).absolute(), "Course_" + secrets.token_hex(16))
    tc.write(dest / "copy.rbxlx", copy)
    tc.write(dest / "driver.luau", driver)
    ap.save(dest / "session.json", meta)
    return meta


def _checked(dest):
    spec = gp.read(gp.local(dest.parent, "design.json"))
    session = gp.read(gp.local(dest, "session.json"))
    meta, copy, driver = _bundle(spec, dest.parent / "world", session["ticket"])
    if (session != meta or gp.local(dest, "copy.rbxlx").read_bytes() != copy
            or gp.local(dest, "driver.luau").read_bytes() != driver):
        raise ValueError("La compilación, la copia o el diseño cambiaron. Genera otra ejecución.")
    return meta, worldkit.normalize(spec), driver.decode()


def _number(value):
    return type(value) in (int, float) and 0 <= value < 1e12 and math.isfinite(value)


def _limits(limits):
    if not isinstance(limits, dict) or set(limits) != set(DEFAULTS) or not all(map(_number, limits.values())):
        raise ValueError("Límites de Studio inválidos.")


def _matches(actual, expected):
    return isinstance(actual, dict) and all(type(actual.get(k)) is type(v) and actual[k] == v
                                            for k, v in expected.items())


def validate(data, meta, config, limits):
    _limits(limits)
    if not isinstance(data, dict) or data.get("ticket") != meta["ticket"]:
        raise ValueError("Resultado de otra sesión de Studio.")
    if "error" in data:
        return ["Studio · " + str(data["error"])[:360]]
    if not _matches(data, dict(players=meta["players"], victory=True, reset=True)):
        return ["Faltan jugadores, victoria o reinicio de ronda."]
    steps, clients = data.get("steps"), data.get("clients")
    if not isinstance(steps, list) or len(steps) != len(config["goals"]):
        return ["Faltan objetivos en la prueba de Studio."]
    if not isinstance(clients, list) or len(clients) != meta["players"]:
        return ["Faltan muestras de clientes."]
    errors, score, items = [], 0, 0
    rooms = meta.get("rooms", [])
    if rooms:
        actual = data.get("rooms")
        if (not isinstance(actual, dict) or set(actual) != set(rooms)
                or any(type(n) is not int or not 1 <= n <= 100000 for n in actual.values())):
            errors.append("Faltan salas preparadas o mediciones de piezas.")
        if not _matches(data, dict(simulated=len(meta["simulated_milestones"]))):
            errors.append("Número de hitos simulados incorrecto.")
    for i, (step, goal) in enumerate(zip(steps, config["goals"]), 1):
        score += goal["reward"]
        items += goal["grant"] - goal["cost"]
        if not _matches(step, dict(index=i, score=score, inventory=items, actions=goal["count"])):
            errors.append("Progreso incorrecto en " + goal["id"])
    for slot, sample in enumerate(clients, 1):
        active = config["cooperative"] or slot == 1
        expected = dict(slot=slot, hud=1, visible=True, sawWin=active, winScore=score if active else 0,
                        round=2 if active else 1, objective=1, score=0, inventory=0)
        if not _matches(sample, expected):
            errors.append(f"Cliente {slot} · HUD, aislamiento o reinicio incorrectos.")
            continue
        if (type(sample.get("frames")) is not int or sample["frames"] < 60
                or any(not _number(sample.get(k)) or sample[k] == 0
                       for k in ("fps", "memoryMb", "worstFrameMs", "latencyMs"))):
            errors.append(f"Cliente {slot} · telemetría incompleta.")
            continue
        if sample["fps"] < limits["min_fps"]:
            errors.append(f"Cliente {slot} · FPS insuficientes.")
        for key, limit in [("memoryMb", "max_memory_mb"), ("worstFrameMs", "max_frame_ms")]:
            if limits[limit] and sample[key] > limits[limit]:
                errors.append(f"Cliente {slot} · excede {key}.")
    return errors


def evidence(qa_dir):
    dest = Path(qa_dir).absolute()
    meta, config, _ = _checked(dest)
    path = gp.local(dest.parent, REPORT)
    if not path.exists():
        return dict(meta, passed=False, origin=None, errors=[])
    if path.stat().st_size > 262144:
        raise ValueError("Informe de Studio demasiado grande.")
    result = gp.read(path)
    if (not isinstance(result, dict) or set(result) != {"binding", "origin", "observed", "limits"}
            or result["binding"] != gp.digest(meta) or result["origin"] not in ("import", "mcp")):
        raise ValueError("El informe de Studio no corresponde a la compilación.")
    errors = validate(result["observed"], meta, config, result["limits"])
    return dict(meta, **result, errors=errors, passed=not errors) | {"studio": "failed" if errors else "observed"}


def register(cmds):
    cmd = cmds.add_parser("studio", help="Comprobar una entrega local con StudioTestService")
    cmd.add_argument("qa_dir")
    source = cmd.add_mutually_exclusive_group()
    source.add_argument("--execute", action="store_true")
    source.add_argument("--import-result")
    cmd.add_argument("--studio-id")
    for name, cutoff in DEFAULTS.items():
        cmd.add_argument("--" + name.replace("_", "-"), type=float, default=cutoff)


def run(args):
    if not args.qa_dir or ":" in args.qa_dir or args.qa_dir.startswith(("/", "\\")):
        raise ValueError("Utiliza la ruta relativa de qa_dir.")
    dest = gp.local(tc.ROOT, args.qa_dir)
    if not dest.is_relative_to(tc.ROOT / "build/production") or dest.parent == tc.ROOT / "build/production":
        raise ValueError("Selecciona una copia de QA dentro de build/production.")
    if bool(args.execute) != bool(args.studio_id):
        raise ValueError("--execute requiere --studio-id ID y viceversa.")
    if not args.execute and not args.import_result:
        return evidence(dest)
    meta, _, driver = _checked(dest)
    limits = {k: getattr(args, k) for k in DEFAULTS}
    _limits(limits)
    if args.execute:
        with Studio() as client:
            client.require_local_edit(args.studio_id)
            # A failed or interrupted rerun must not retain a previous pass.
            interrupted = dict(ticket=meta["ticket"], error="La ejecución aún no devolvió resultados.")
            ap.save(dest.parent / REPORT, dict(binding=gp.digest(meta), origin="mcp", observed=interrupted,
                                               limits=limits))
            response = client.execute(args.studio_id, driver, timeout=meta["timeout"] + 60)
    else:
        response = ap.local_file(args.import_result, limit=65536).read_text(encoding="utf-8-sig")
    data = studio_test.extract(response)
    if data.get("ticket") != meta["ticket"] or _checked(dest)[0] != meta:
        raise ValueError("La sesión o la compilación cambió durante la prueba.")
    report = dict(binding=gp.digest(meta), origin="mcp" if args.execute else "import", observed=data, limits=limits)
    if len(json.dumps(report, indent=2, allow_nan=False).encode()) > 262143:
        raise ValueError("Informe de Studio demasiado grande.")
    ap.save(dest.parent / REPORT, report)
    return evidence(dest)
