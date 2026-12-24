"""Intercala perfiles de prueba en Lune con un reloj virtual y una semilla fija."""
import json
from pathlib import Path
import subprocess
import tempfile

from . import toolchain as tc

MODULES = {
    "Pico": ("tools/studio/pico-bots", "src/server/Orders", "src/shared/Config"),
    "Custom": ("tests/luau/Bots",),
    "Base": ("src/shared/Spawn",),
}


def validate(players, rounds, seed):
    for value, high, key in ((players, 128, "players"), (rounds, 32, "rounds"), (seed, 2147483645, "seed")):
        low = 0 if key == "seed" else 1
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Usa --{key} entre {low} y {high}.")


def adapter(config):
    if isinstance(config, list):  # Lectores de la versión 2.0
        config = {"tests": config}
    if "adapters" in config:
        settings = config["adapters"]
        name = settings.get("bots") if isinstance(settings, dict) else None
        for suite in MODULES:
            if name == suite.lower():
                return suite
    elif "PICO-R6" in config["tests"]:
        return "Pico"
    elif "BASE-R1" in config["tests"]:
        return "Base"
    raise ValueError("Elige un adaptador de bots en rbx.json. Para tus reglas usa custom y tests/luau/Bots.luau.")


def decode(text, request, trace):
    rows = text.splitlines()
    if not rows:
        raise ValueError("Lune no devolvió resultados de bots.")
    summary = json.loads(rows.pop())
    total = request["players"] * request["rounds"]
    if (not isinstance(summary, dict) or not all(
            type(summary.get(k)) is type(v) and summary[k] == v for k, v in request.items())
            or any(type(summary.get(k)) is not int for k in ("completed", "events", "rejected"))
            or summary["completed"] != total or summary["events"] < total
            or not 0 <= summary["rejected"] < summary["events"]
            or len(rows) != (summary["events"] if trace else 0)):
        raise ValueError("Resumen de bots incompleto o de otra ejecución.")
    events = []
    for i, row in enumerate(rows, 1):
        event = json.loads(row)
        if (not isinstance(event, dict) or event.get("index") != i or type(event.get("accepted")) is not bool
                or type(event.get("player")) is not int or type(event.get("round")) is not int
                or not 1 <= event.get("player", 0) <= request["players"]
                or not 1 <= event.get("round", 0) <= request["rounds"]):
            raise ValueError(f"Evento de bots inválido en la posición {i}.")
        events.append(event)
    if trace and len({(e["round"], e["player"]) for e in events}) != total:
        raise ValueError("No se registró cada jugador en todas las rondas.")
    if trace and sum(not item["accepted"] for item in events) != summary["rejected"]:
        raise ValueError("La traza de rechazos no coincide con el resumen.")
    return summary, events


def simulate(players=16, rounds=2, seed=42, trace=False):
    validate(players, rounds, seed)
    suite = adapter(json.loads((tc.ROOT / "rbx.json").read_bytes()))
    for module in MODULES[suite]:
        source = tc.ROOT / (module + ".luau")
        if (not source.is_file() or source.resolve() != source or source.with_suffix(".lua").exists()
                or source.with_suffix("").exists()):
            raise ValueError(f"Falta el módulo local inequívoco del adaptador {suite} en {module}.luau")
    request = dict(suite=suite, players=players, rounds=rounds, seed=seed)
    # Solo interpolamos enteros validados y rutas literales internas. Lune resuelve
    # require desde un archivo, no desde stdin. El lanzador temporal queda fuera de Rojo.
    modules = ", ".join(f'require("../{path}")' for path in MODULES[suite])
    script = f'''local bots = require("../tools/studio/bots")
local serde = require("@lune/serde")
local function emit(event)
    if {str(bool(trace)).lower()} then print(serde.encode("json", event)) end
end
local result = bots.{suite}({players}, {rounds}, {seed}, emit, {modules})
print(serde.encode("json", result))
'''
    out = tc.ROOT / "build"
    out.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=out, suffix=".luau", delete=False) as handle:
        handle.write(script.encode())
    path = Path(handle.name)
    try:
        result = subprocess.run([tc.need("lune"), "run", str(path)], cwd=tc.ROOT,
                                text=True, encoding="utf-8", capture_output=True, timeout=60)
        if result.returncode:
            detail = (result.stderr or result.stdout)[-1400:]
            raise ValueError(f"Falló {suite} · seed={seed} players={players} rounds={rounds}\n{detail}")
        return decode(result.stdout, request, trace)
    finally:
        path.unlink(missing_ok=True)


def run(args):
    dest = tc.ROOT / "build/bots.json"
    dest.unlink(missing_ok=True)
    from . import quality
    code = quality.fingerprint()
    summary, trace = simulate(args.players, args.rounds, args.seed, args.trace)
    if code != quality.fingerprint():
        raise ValueError("El código cambió durante la simulación.")
    recorded = dict(summary, code=code, engine="Lune", studio="pending", trace=trace)
    tc.write(dest, (json.dumps(recorded, ensure_ascii=False) + "\n").encode())
    print(json.dumps(dict(summary, report="build/bots.json", engine="Lune", studio="pending")))
    return 0


def register(subparsers):
    cli = subparsers.add_parser("bots", help="Probar perfiles intercalados en Lune")
    cli.add_argument("--players", type=int, default=16)
    cli.add_argument("--rounds", type=int, default=2)
    cli.add_argument("--seed", type=int, default=42)
    cli.add_argument("--trace", action="store_true", help="Incluir cada evento en build/bots.json")
    cli.set_defaults(handler=run)
