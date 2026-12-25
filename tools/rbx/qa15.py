"""Perfiles virtuales sobre módulos puros de una entrega. No confundirlos con clientes de Studio."""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from . import commerceoffers, gameplan as gp, market13, toolchain as tc, worldkit

TOOLS = Path(__file__).resolve().parents[1]
SCENARIOS = {
    "beginner": "Aprender tras una acción prematura y completar la ruta.",
    "experienced": "Terminar la ruta a ritmo regular.",
    "competitive": "Enviar acciones rápidas y rechazar duplicados.",
    "explorer": "Alterar el orden o comprobar los límites de interacción.",
    "mobile": "Ensayar pulsaciones repetidas sobre las reglas.",
    "cooperative": "Intercalar acciones de dos participantes en un estado compartido.",
    "buyer": "Simular recibos duplicados y derechos de pases en memoria.",
    "disconnect": "Reintentar un guardado y reconectar sin duplicar premios.",
}


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _embedded(place, wanted):
    hashes = {}
    for _, node in ET.iterparse(place, events=("end",)):
        if node.tag != "Item":
            continue
        if node.get("class") == "ModuleScript":
            name = node.findtext("./Properties/*[@name='Name']")
            if name in wanted:
                _require(name not in hashes, "Módulo duplicado en el lugar.")
                text = node.findtext("./Properties/*[@name='Source']", "")
                hashes[name] = tc.sha(text.encode())
        node.clear()
    return hashes


def _snapshot(result, stage):
    place = gp.local(tc.ROOT, result["place"])
    _require(place.name == "game.rbxlx" and place.is_relative_to(tc.ROOT / "build")
             and result.get("sales") is False and result.get("published") is False,
             "Se requiere una entrega local con las ventas apagadas.")
    home = place.parent
    venue = home.parent.parent == tc.ROOT / "build/produce"
    _require(venue or home.name == "world" and home.parent.parent.parent == tc.ROOT / "build/production",
             "Estructura de entrega no reconocida.")
    seal = gp.read(gp.local(home, "checkpoint.json"))
    files = seal["files"]
    key = "place_sha256" if venue else "sha256"
    _require(seal["seal"] == gp.digest([seal["binding"], files, seal["result"]])
             and tc.file_sha(place) == files["game.rbxlx"] == result[key] == seal["result"][key],
             "El sello de la entrega no corresponde al lugar.")
    spec = gp.read(gp.local(home if venue else home.parent, "design.json"))
    catalog = None
    if venue:
        cfg_file = gp.local(home, "config.json")
        cfg = gp.read(cfg_file)
        _require(tc.file_sha(cfg_file) == files["config.json"] and cfg["venue"] in market13.TITLES
                 and cfg["difficulty"] in ("easy", "normal", "hard") and type(cfg["target"]) is int
                 and 1 <= cfg["target"] <= 30, "Configuración de partida alterada.")
        catalog = market13.catalog(spec)
    else:
        cfg = worldkit.normalize(spec)
        if spec["monetization"] != "free":
            catalog = commerceoffers.catalog(spec.get("store", commerceoffers.BASE))
    # Los campos extra de las campañas describen actividades opcionales. No se ejecuta Config.
    rendered = "--!strict\nreturn " + worldkit._literal(cfg) + "\n"
    source = gp.local(home, "src/shared/Config.luau")
    text = source.read_text(encoding="utf-8")
    _require(text == rendered or (not venue and text.startswith(rendered[:-2])),
             "El diseño difiere de los objetivos de la compilación.")
    modules = {"Rules": "venue" if venue else "worldkit"}
    persistent = spec.get("persistence", False)
    if persistent:
        modules["Profile"] = "commercekit"
    if catalog is not None:
        modules["Receipt"] = "commercekit"
    installed = _embedded(place, {*modules, "Config", "Offers", "Receipt", "Profile"})
    _require(installed.get("Config") == files["src/shared/Config.luau"] == tc.file_sha(source),
             "Config no coincide con el lugar.")
    _require(set(installed) == set(modules) | {"Config"} | ({"Offers"} if catalog else set()),
             "Las capacidades instaladas difieren del diseño.")
    if catalog:
        _require(installed["Offers"] == tc.sha(commerceoffers.content(catalog)),
                 "Catálogo distinto al revisado.")
    for name, folder in modules.items():
        filename = name + ".luau"
        source = gp.local(home, "src/server/" + filename)
        # Ejecutar únicamente plantillas locales conocidas que coincidan con lo instalado.
        canonical = gp.local(TOOLS / folder, filename).read_bytes()
        _require(tc.sha(canonical) == files["src/server/" + filename] == tc.file_sha(source) == installed[name],
                 f"El módulo {name} cambió. Vuelve a compilar.")
        tc.write(stage / filename, canonical)
    packet = dict(config=cfg, persistent=persistent, shop=bool(catalog),
                  products=[{"amount": v["amount"], "version": v["version"]} for v in (catalog or {}).get("products", [])],
                  passes=[{"key": v["key"]} for v in (catalog or {}).get("passes", [])])
    return packet, place


def _validate(packet, samples):
    cfg = packet["config"]
    expected = set(SCENARIOS)
    if not packet["persistent"]:
        expected.remove("disconnect")
    if not packet["shop"]:
        expected.remove("buyer")
    if not cfg["cooperative"] or cfg["players"] < 2:
        expected.remove("cooperative")
    _require(isinstance(samples, dict) and set(samples) == expected, "Faltan perfiles en la ejecución local.")
    if cfg.get("venue"):
        actions = {"restaurant": cfg["target"] * 5, "tycoon": cfg["target"] + 2, "horror": 5}[cfg["venue"]]
    else:
        actions = sum(goal["count"] for goal in cfg["goals"])
        score = sum(goal["reward"] for goal in cfg["goals"])
    for name, row in samples.items():
        _require(isinstance(row, dict), "Métricas ausentes.")
        if name == "buyer":
            _require(all(type(row[k]) is int for k in ("purchases", "products", "passes", "credits"))
                     and row["purchases"] == 0 and row["products"] == len(packet["products"])
                     and row["passes"] == len(packet["passes"])
                     and row["credits"] == sum(o["amount"] for o in packet["products"]),
                     "La simulación de la tienda no concilia.")
        elif name == "disconnect":
            reward = cfg["winReward"] if cfg.get("venue") else cfg["goals"][0]["reward"]
            _require(row["saved_once"] is True and row["stale_write_rejected"] is True
                     and type(row["score"]) is int and row["score"] == reward,
                     "No se pudo comprobar la recuperación del progreso.")
        else:
            _require(type(row["actions"]) is int and row["actions"] == actions
                     and type(row["seconds"]) in (int, float) and 0 < row["seconds"] < math.inf
                     and type(row["score"]) is int and row["score"] >= 0
                     and type(row["rejected"]) is int and row["rejected"] >= 0
                     and isinstance(row["contributors"], list) and len(row["contributors"]) == 2
                     and all(type(n) is int and n >= 0 for n in row["contributors"])
                     and sum(row["contributors"]) == actions, "Recorrido incompleto.")
            if not cfg.get("venue"):
                _require(row["score"] == score, "La puntuación difiere del diseño.")
            if name == "cooperative" and row["actions"] > 1:
                _require(min(row["contributors"]) > 0, "Falta la segunda contribución.")
            if name in ("mobile", "competitive", "beginner", "explorer"):
                _require(row.get("rejected", 0) > 0, "Faltan controles negativos.")
    if cfg.get("venue"):
        _require(samples["beginner"].get("timeout_loss") is True, "No se comprobó el fin por tiempo.")


def evaluate(result):
    """Recibe el resultado de produce o create, sin modificar la carpeta sellada."""
    digest = result.get("place_sha256", result.get("sha256"))
    report = dict(place_sha256=digest, studio=result.get("studio", "pending"), profiles={},
                  blockers=[], pending=[], sessions=0, passed=False, simulated=True, purchases=0)
    try:
        with tempfile.TemporaryDirectory(prefix="rbx-qa-") as temp:
            stage = Path(temp).resolve()
            packet, place = _snapshot(result, stage)
            driver, payload = stage/"Profiles.luau", stage/"profiles.json"
            tc.write(driver, gp.local(TOOLS, "production/Profiles15.luau").read_bytes())
            tc.write(payload, gp.encode(packet).encode())
            log = tc.run("lune", "run", str(driver), str(payload), capture=True, capture_errors=True, timeout=45)
            samples = json.loads(log)
            _validate(packet, samples)
            _require(tc.file_sha(place) == digest, "El lugar cambió durante el ensayo.")
        for name, scenario in SCENARIOS.items():
            report["profiles"][name] = dict(scenario=scenario, result=samples.get(name),
                                             status="simulated" if name in samples else "not_applicable")
        report["sessions"] = len(samples)
        report["passed"] = True
        pending = report["pending"]
        if report["studio"] != "observed":
            pending.append("Probar controles, navegación y resultados en Studio.")
        if "cooperative" in samples:
            pending.append("Comprobar la sesión con todos los clientes del diseño y latencia real.")
        if "buyer" in samples:
            pending.append("Verificar catálogo, precios, permisos y recibos en el entorno autorizado.")
        if "disconnect" in samples:
            pending.append("Confirmar la reconexión con persistencia real en un entorno de prueba.")
        pending.append("Verificar controles táctiles y rendimiento en un teléfono físico.")
    except (KeyError, ValueError, TypeError, AttributeError, OSError, ET.ParseError, subprocess.SubprocessError) as exc:
        error = (exc.stderr or "") if isinstance(exc, subprocess.CalledProcessError) else str(exc)
        report["blockers"].append("QA local · " + (error or type(exc).__name__)[:300])
    return report
