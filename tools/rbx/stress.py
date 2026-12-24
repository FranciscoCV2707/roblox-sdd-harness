"""Regresiones de las tres plantillas locales con Lune. Ninguna cuenta de IA."""
import json
from pathlib import Path
import subprocess
import tempfile

from . import gameplan as gp, scaffold, toolchain as tc

MODULES = {
    "cooperativo": ("Cabins", "Dials", "Signals"),
    "obby": ("Checkpoints", "Laps"),
    "creativo": ("Garden", "History", "GardenMode"),
}


def read(name):
    return gp.local(tc.ROOT, "tools/" + name + ".luau").read_text(encoding="utf-8")


def segment(text, start, end):
    if text.count(start) != 1 or text.count(end) != 1 or text.index(end) <= text.index(start):
        raise ValueError("Cambió el controlador de QA. Revisa el simulador de Faro.")
    return text[text.index(start):text.index(end)]


def faro():
    # El mismo escenario y las mismas acciones de cliente de la copia instrumental de Studio.
    world = read("playable/World")
    client = read("studio/client")
    server = read("playable/cooperativo/Round.server").replace("local World = require(script.Parent.World)", "")
    for name in MODULES["cooperativo"]:
        server = server.replace(f"require(script.Parent.{name})", f'require("./{name}")')
    parts = {
        "WORLD": segment(world.replace('local Spawn = require(game:GetService("ReplicatedStorage").Shared.Spawn)', ''),
                         "local World", "function World.open").replace(".Parent = workspace", ".Parent = world"),
        "LIMIT": segment(world, "function World.limit", "return World"),
        "CLIENT": segment(client, "local remote", "measure.OnClientInvoke"),
        "SERVER": server,
        "SCENARIO": read("studio/faro"),
    }
    source = read("sim/faro")
    for marker, value in parts.items():
        if source.count("-- " + marker) != 1:
            raise ValueError("Marcador de simulación inválido · " + marker)
        source = source.replace("-- " + marker, value)
    return source


def simulate(game, rounds=100, seed=42):
    if (game not in MODULES or type(rounds) is not int or not 1 <= rounds <= 500
            or type(seed) is not int or not 0 <= seed <= 2147483645):
        raise ValueError("Usa de 1 a 500 rondas y una semilla de 0 a 2147483645.")
    code = faro() if game == "cooperativo" else read("sim/" + game)
    with tempfile.TemporaryDirectory(prefix="rbx-sim-") as folder:
        root = Path(folder)
        for name in MODULES[game]:
            (root / (name + ".luau")).write_text(read(f"playable/{game}/{name}"), encoding="utf-8")
        (root / "Spawn.luau").write_text(scaffold.SHARED, encoding="utf-8")
        body = f'local rounds = {rounds}\nmath.randomseed({seed})\n' + code + '\nprint("OK")\n'
        (root / "run.luau").write_text(body, encoding="utf-8")
        proc = subprocess.run([tc.need("lune"), "run", "run.luau"], cwd=root, capture_output=True, timeout=60)
        if proc.returncode or proc.stdout.strip() != b"OK":
            raise ValueError("Fallo en " + game + " · " + proc.stderr.decode("utf-8", "replace")[:600])
    return dict(game=game, rounds=rounds, seed=seed, passed=True, studio="pending",
                **{"cooperativo": {"matches": rounds + 1, "replacements": 1},
                   "obby": {"laps": rounds * 8}, "creativo": {"edits": rounds * 644}}[game])


def parser(sub):
    cmd = sub.add_parser("stress", help="Simular las plantillas en Lune sin abrir Studio")
    cmd.set_defaults(handler=run)
    cmd.add_argument("--game", choices=tuple(MODULES) + ("all",), default="all")
    cmd.add_argument("--rounds", type=int, default=100)
    cmd.add_argument("--seed", type=int, default=42)
    cmd.add_argument("--json", action="store_true")


commands = parser


def run(args):
    games = tuple(MODULES) if args.game == "all" else (args.game,)
    reports = [simulate(game, args.rounds, args.seed) for game in games]
    if args.json:
        print(json.dumps(reports))
    else:
        for report in reports:
            print(report["game"], "·", report["rounds"], "rondas simuladas · Studio pendiente")
