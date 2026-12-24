"""Prueba local de dos clientes en una copia de QA ligada a una compilación verificada."""
import json
import math
from pathlib import Path
import re
import secrets
import xml.etree.ElementTree as ET

from . import quality as q, toolchain as tc
from .studio_mcp import Studio

SCRIPTS = tc.ROOT / "tools/studio"
PICO = SCRIPTS / "pico.luau"
QA = "studio-test.rbxlx"
DRIVER = "studio-driver.luau"
META = "studio-test.json"
BINDING = """end
    prompt.Triggered:Connect(qaTrigger)
    if game:GetService("RunService"):IsStudio() and game.PlaceId == 0 then
        local callback = Instance.new("BindableFunction")
        callback.Name = "QA_" .. name
        callback.OnInvoke = qaTrigger
        local station = Instance.new("ObjectValue")
        station.Name = "Station"
        station.Value = base
        station.Parent = callback
        callback.Parent = game:GetService("ServerStorage")
    end
end
"""


def suite(config):
    if isinstance(config, list):
        config = {"tests": config}
    if config.get("playable") == "cooperativo":
        return "Faro"
    if "adapters" in config:
        settings = config["adapters"]
        if not isinstance(settings, dict) or settings.get("studio", "game") not in ("custom", "base", "game", "pico"):
            raise ValueError("Elige un adaptador válido en adapters.studio.")
        if settings.get("studio") == "custom":
            checks(config)
        return settings.get("studio", "game").capitalize()
    if "PICO-R6" in config["tests"]:
        return "Pico"
    return "Base" if "BASE-R1" in config["tests"] else "Game"


def checks(config):
    names = config.get("adapters", {}).get("studio_checks")
    if (not isinstance(names, list) or not 1 <= len(names) <= 64
            or not all(isinstance(n, str) and re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,63}", n) for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("Indica de 1 a 64 comprobaciones únicas en adapters.studio_checks.")
    return names


def add(parent, kind, name, source):
    item = ET.SubElement(parent, "Item", {"class": kind, "referent": name})
    props = ET.SubElement(item, "Properties")
    ET.SubElement(props, "string", name="Name").text = name
    ET.SubElement(props, "string", name="Source").text = source
    return item


def instrument(root):
    # Reutiliza la misma función que escucha el ProximityPrompt. Solo en la copia temporal.
    needle = "prompt.Triggered:Connect(function(player)"
    handlers = [p for p in root.findall(".//Item[@class='Script']/Properties/*[@name='Source']")
                if needle in (p.text or "")]
    if len(handlers) != 1 or handlers[0].text.count(needle) != 1:
        raise ValueError("Cambió el manejador de la demo. Revisa el adaptador de pruebas de Pico.")
    source = handlers[0].text.rstrip()
    end = "\tend)\nend"
    if not source.endswith(end):
        raise ValueError("Cambió el final del manejador de Pico. Revisa el adaptador.")
    handlers[0].text = source[:-len(end)].replace(needle, "local function qaTrigger(player: Player)") + BINDING


def bundle(ticket):
    tree = ET.fromstring(q.PLACE.read_bytes())
    server = tree.find("./Item[@class='ServerScriptService']")
    clients = tree.find("./Item[@class='StarterPlayer']/Item[@class='StarterPlayerScripts']")
    if server is None or clients is None:
        raise ValueError("Falta ServerScriptService o StarterPlayerScripts.")
    if ticket.startswith("Pico_"):
        instrument(tree)
    controller = add(server, "Script", ticket, (SCRIPTS / "server.luau").read_text(encoding="utf-8"))
    if ticket.startswith("Faro_"):
        add(controller, "ModuleScript", "Scenario", (SCRIPTS / "faro.luau").read_text(encoding="utf-8"))
    if ticket.startswith(("Custom_", "Pico_")):
        path = PICO if ticket.startswith("Pico_") else q.ROOT / "tests/luau/Studio.luau"
        if not path.is_file() or path.resolve() != path or path.stat().st_size > 131072:
            raise ValueError(f"Falta el adaptador de Studio local de hasta 128 KiB en {path}")
        add(controller, "ModuleScript", "Scenario", path.read_text(encoding="utf-8"))
    add(clients, "LocalScript", "Telemetry_" + ticket, (SCRIPTS / "client.luau").read_text(encoding="utf-8"))
    driver = (SCRIPTS / "driver.luau").read_text(encoding="utf-8").replace("__TICKET__", ticket)
    return ET.tostring(tree, encoding="utf-8"), driver.encode()


def prepare():
    sheet = q.studio_sheet()
    ticket = suite(q.plan()) + "_" + secrets.token_hex(16)
    place, driver = bundle(ticket)
    meta = dict(ticket=ticket, code=sheet["code"], place=sheet["place"], qa=tc.sha(place))
    tc.write(q.OUT / QA, place)
    tc.write(q.OUT / DRIVER, driver)
    q.save(q.OUT / META, meta)
    return meta


def checked():
    sheet = q.studio_sheet()
    meta = q.read(q.OUT / META)
    prefix = suite(q.plan())
    if not re.fullmatch(prefix + "_[0-9a-f]{32}", meta["ticket"]):
        raise ValueError("ID de la sesión de prueba inválido.")
    place, driver = bundle(meta["ticket"])
    if (sheet["code"] != meta["code"] or sheet["place"] != meta["place"]
            or tc.sha(place) != meta["qa"] or place != (q.OUT / QA).read_bytes()
            or driver != (q.OUT / DRIVER).read_bytes()):
        raise ValueError("La compilación o la instrumentación cambió. Repite studio-test prepare.")
    return meta, driver.decode()


def extract(value):
    if isinstance(value, dict):
        if "ticket" in value:
            return value
        for key in ("result", "value", "output", "text"):
            if isinstance(value.get(key), (dict, str)):
                return extract(value[key])
    if isinstance(value, str):
        for start in [i for i, c in enumerate(value[:8192]) if c == "{"][:16]:
            try:
                data, _ = json.JSONDecoder().raw_decode(value[start:])
                if isinstance(data, dict) and "ticket" in data:
                    return data
            except ValueError:
                continue
    raise ValueError("No se encontró el JSON de EndTest. Revisa Output y la barra de comandos de Studio.")


def validate(data, ticket, min_fps=0, max_memory=0):
    if data.get("ticket") != ticket:
        raise ValueError("Resultados de otra copia de QA.")
    errors = []

    def require(ok, message):
        if not ok:
            errors.append(message)

    def equal(record, **wanted):
        return all(type(record.get(k)) is type(v) and record[k] == v for k, v in wanted.items())

    require("error" not in data, "Studio notificó una excepción o agotó el tiempo.")
    require(equal(data, players=2), "Falta un cliente.")
    if ticket.startswith(("Base_", "Pico_")):
        require(equal(data, respawned=True), "No se reemplazó el personaje.")
    elif ticket.startswith("Custom_"):
        wanted = checks(q.plan())
        actual = data.get("checks")
        require(isinstance(actual, dict) and set(actual) == set(wanted)
                and all(actual[name] is True for name in wanted),
                "Faltan comprobaciones del juego o hubo resultados incorrectos.")
    elif ticket.startswith("Faro_"):
        require(equal(data, victory=True, firstWaits=True, replay=True),
                "Fallo en la victoria o la revancha de Faro.")
    elif not ticket.startswith("Game_"):
        raise ValueError("Identificador de adaptador desconocido.")
    clients = data.get("clients")
    if not isinstance(clients, list) or len(clients) != 2 or not all(isinstance(c, dict) for c in clients):
        return errors + ["Faltan las mediciones de ambos clientes."]
    for i, client in enumerate(clients, 1):
        if not (equal(client, frames=60) and all(
            type(client.get(key)) in (int, float) and 0 < client[key] <= 1e9
            for key in ("fps", "memoryMb", "worstFrameMs")
        )):
            errors.append(f"Cliente {i} sin una muestra válida de 60 fotogramas.")
            continue
        if ticket.startswith("Faro_"):
            require(equal(client, hud=1), f"Cliente {i} sin un único panel de Faro.")
        require(client["fps"] >= min_fps, f"Cliente {i} por debajo de {min_fps} FPS.")
        if max_memory:
            require(client["memoryMb"] <= max_memory, f"Cliente {i} supera {max_memory} MB.")
    if ticket.startswith("Pico_"):
        require(equal(data, duplicateCredits=0, purchased=True, resumedStage="PC", hudAfterRespawn=1),
                "Error de reaparición, compra o cobro repetido.")
        require(equal(clients[0], stage="Fin", balance=0, sales=30, hud=1), "Estado final incorrecto en A.")
        require(equal(clients[1], stage="Antena", balance=0, sales=0, hud=1), "Estado incorrecto en B.")
    if ticket.startswith("Base_"):
        require(data.get("onPad") is True, "El avatar no reapareció sobre la plataforma.")
    return errors


def run(args):
    if not all(math.isfinite(n) and n >= 0 for n in (args.min_fps, args.max_memory_mb)):
        raise ValueError("Usa límites positivos o cero para registrar sin umbral.")
    if args.action == "prepare":
        prepare()
        print(f"Abre build/{QA} en Studio. No publiques la copia. Usa studio-mcp list antes de studio-test run.")
        return
    meta, driver = checked()
    if args.action == "run":
        if not args.studio_id:
            raise ValueError("Selecciona la copia de QA con --studio-id ID.")
        with Studio() as client:
            client.require_local_edit(args.studio_id)
            response = client.execute(args.studio_id, driver, timeout=150)
    else:
        if not args.file or not args.file.is_file() or args.file.stat().st_size > 65536:
            raise ValueError("Indica un archivo local de resultado de hasta 64 KiB con --file.")
        response = args.file.read_text(encoding="utf-8-sig")
    data = extract(response)
    if meta != checked()[0] or data.get("ticket") != meta["ticket"]:
        raise ValueError("La sesión o la compilación cambió en el transcurso de la prueba.")
    errors = validate(data, meta["ticket"], args.min_fps, args.max_memory_mb)
    report = dict(meta, origin=args.action, observed=data, errors=errors, manual="pending",
                  thresholds={"minFps": args.min_fps, "maxMemoryMb": args.max_memory_mb})
    # Evita JSON con infinitos, NaN y números no interoperables en informes importados.
    json.dumps(report, allow_nan=False)
    dest = q.OUT / f"studio-report-{meta['ticket']}.json"
    q.save(dest, report)
    print(f"Informe de Studio en {dest}. Prueba visual manual pendiente.")
    if errors:
        raise ValueError(" ".join(errors))
    for i, client in enumerate(data["clients"], 1):
        print(f"Cliente {i} · {client['fps']:.1f} FPS · {client['memoryMb']:.1f} MB · "
              f"peor fotograma {client['worstFrameMs']:.1f} ms")


def commands(sub):
    p = sub.add_parser("studio-test", help="Prueba en una copia local con dos clientes y mediciones")
    p.add_argument("action", choices=("prepare", "run", "import"))
    p.add_argument("--studio-id")
    p.add_argument("--file", type=Path)
    p.add_argument("--min-fps", type=float, default=0)
    p.add_argument("--max-memory-mb", type=float, default=0)
    p.set_defaults(handler=run)
