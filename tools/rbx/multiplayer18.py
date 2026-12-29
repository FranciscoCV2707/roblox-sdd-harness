"""Contención entre clientes simulados sobre las reglas exactas del generador. Sin ejecutar entradas externas."""
import json
from pathlib import Path
import subprocess
import tempfile

from . import (gameplan as gp, mechanics17, meter14, rebirthxml, toolchain as tc, triple17,
               variants16 as v, worldkit)

SCRIPT = Path(__file__).resolve().parents[1] / "integrations18/Multiplayer.luau"
RULE_PATH = "ServerScriptService/Server/Rules"


def scenario(project):
    if project.family == "venue":
        return {k: project.spec[k] for k in ("venue", "difficulty", "players", "target")}
    config = worldkit.normalize(project.spec)
    goals = [{k: row[k] for k in ("kind", "count", "reward", "cost", "grant")} for row in config["goals"]]
    return dict(goals=goals, players=config["players"], cooperative=config["cooperative"],
                reset_seconds=config["reset_seconds"])


def compile_rules(family, slot):
    root = "venue" if family == "venue" else "worldkit"
    source = mechanics17._template(root + "/Rules.luau")
    return mechanics17._compile(family, slot, {mechanics17.RULES:source}).encode()


def exercise(family, slot, config, clients, expected):
    clients = worldkit.integer(clients, 2, 8)
    code = compile_rules(family, slot)
    v.require(tc.sha(code) == expected, "Las reglas de " + slot + " no son las locales verificadas.")
    v.require((family == "venue") == ("venue" in config), "La modalidad no coincide con el escenario.")
    with tempfile.TemporaryDirectory(prefix="multi18-") as tmp:
        root = Path(tmp).resolve()
        tc.write(root/"Rules.luau", code)
        tc.write(root/"Multiplayer.luau", SCRIPT.read_bytes())
        tc.write(root/"scenario.json", gp.encode(dict(config=config,clients=clients)).encode())
        result = meter14.run([tc.need("lune"), "run", "Multiplayer.luau"], cwd=root, timeout=30,
                             stdin=subprocess.DEVNULL, capture_output=True)
        v.require(result.returncode == 0, "Falló la prueba de contención de " + slot + " · " +
                  result.stderr.decode("utf8","replace")[:500])
        report = json.loads(result.stdout)
    turns = report["turns"]
    shared = family == "venue" or config["cooperative"]
    expected_actions = turns if shared else turns * clients
    v.require(report["clients"] == clients and report["won"] is True and turns > 0
              and report["shared"] is shared and report["accepted"] == expected_actions
              and report["rejected"] == 2 * clients * turns - expected_actions
              and report["stale_snapshots"] == clients * turns and report["late_joins"] == 1
              and report["reconnects"] == int(shared), "El ensayo no concilia los turnos de los clientes.")
    return dict(report, rule_sha256=expected, slot=slot, passed=True)


def check(folder, state, clients):
    data = state.get("complete", {})
    v.require(triple17.local_projects(state) and "scenario" in data,
              "Genera un experimento local con la versión 18 o posterior. Las importaciones XML no se ejecutan.")
    rows = {}
    for slot in (*v.keys(state), "final"):
        if slot not in state["slots"]:
            continue
        entry = state["slots"][slot]
        source = slot if slot != "final" else entry.get("selection", {}).get("mecanicas","a")
        raw = v.content(folder, entry["sha256"])
        expected = data["candidates"][source]["files"][mechanics17.RULES]
        observed = rebirthxml.scripts(raw).get(RULE_PATH)
        v.require(observed and tc.sha(observed.encode()) == expected, "Difieren las reglas de la compilación.")
        if slot == "final":
            # La comprobación de la huella permite reutilizar el ensayo del módulo ya elegido.
            result = rows[source]
        else:
            original = data.get("controlled", {}).get("origins", {}).get(slot, {}).get("mecanicas", source)
            v.require(original in v.keys(state), "Origen de las reglas fuera del experimento.")
            result = exercise(data["family"], original, data["scenario"], clients, expected)
            if "controlled" in data:
                result.update(slot=slot, original_slot=original)
        rows[slot] = dict(result, place_sha256=entry["sha256"])
    return dict(versions=rows, clients=clients, passed=True, mode="lune", simulated=True,
                scenario_sha256=gp.digest(data["scenario"]), studio="pending", published=False, sent=False)


def run(folder, state, clients):
    report = check(folder, state, clients)
    path = gp.local(folder, "reports/" + gp.digest(report)[:20] + "/Multijugador.json")
    tc.write(path, gp.encode(report).encode())
    return dict(report, report=v.location(path))
