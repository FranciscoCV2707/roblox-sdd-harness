"""Regresiones de las tres plantillas locales con Luau CLI o Lune. Ninguna cuenta de IA."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

from . import gameplan as gp, hybrid14, meter14, perf14, quick14, scaffold, toolchain as tc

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


def simulate(game, rounds=100, seed=42, *, tools=None, fresh=True, cache=False):
    if (game not in MODULES or type(rounds) is not int or not 1 <= rounds <= 500
            or type(seed) is not int or not 0 <= seed <= 2147483645):
        raise ValueError("Usa de 1 a 500 rondas y una semilla de 0 a 2147483645.")
    code = faro() if game == "cooperativo" else read("sim/" + game)
    with tempfile.TemporaryDirectory(prefix="rbx-sim-") as folder:
        root = Path(folder).resolve()
        for name in MODULES[game]:
            (root / (name + ".luau")).write_text(read(f"playable/{game}/{name}"), encoding="utf-8")
        (root / "Spawn.luau").write_text(scaffold.SHARED, encoding="utf-8")
        body = f'local rounds = {rounds}\nmath.randomseed({seed})\n' + code + '\nprint("OK")\n'
        (root / "run.luau").write_text(body, encoding="utf-8")
        cmd = hybrid14.command(root / "run.luau", root=root, resolve=tools.need if tools else None)
        hit = False
        if cache:
            files = {path.name: path for path in root.glob("*.luau")}
            key = tools.key(cmd, files)
            slot, hit = quick14.marker(game, key, fresh)
        if not hit:
            proc = meter14.run(cmd, cwd=root, capture_output=True, timeout=60)
            if proc.returncode or proc.stdout.strip() != b"OK":
                raise ValueError("Fallo en " + game + " · " + proc.stderr.decode("utf-8", "replace")[:600])
            if cache:
                tools.confirm(cmd)
                tc.write(slot, key)
    return dict(game=game, rounds=rounds, seed=seed, passed=True, studio="pending",
                cached=hit, engine=quick14.engine(cmd),
                **{"cooperativo": {"matches": rounds + 1, "replacements": 1},
                   "obby": {"laps": rounds * 8}, "creativo": {"edits": rounds * 644}}[game])


def parser(sub):
    cmd = sub.add_parser("stress", help="Simular las plantillas en Luau CLI o Lune sin abrir Studio")
    cmd.set_defaults(handler=run)
    cmd.add_argument("--game", choices=tuple(MODULES) + ("all",), default="all")
    count = cmd.add_mutually_exclusive_group()
    count.add_argument("--rounds", type=int, help="Rondas por plantilla (1 a 500)")
    count.add_argument("--full", action="store_true", help="100 rondas nuevas por plantilla")
    cmd.add_argument("--fresh", action="store_true", help="Recalcular y renovar la caché")
    cmd.add_argument("--seed", type=int, default=42)
    cmd.add_argument("--json", action="store_true")


commands = parser


def batch(games, rounds, seed, *, fresh, tools=None, cache=True):
    tools = tools or quick14.Batch()

    def one(game):
        return simulate(game, rounds, seed, fresh=fresh, tools=tools, cache=cache)

    count = min(len(games), perf14.workers())
    if count <= 1:
        return [one(game) for game in games]
    with ThreadPoolExecutor(max_workers=count) as pool:
        return list(pool.map(one, games))


def display(reports):
    for row in reports:
        origin = "caché" if row["cached"] else "ejecutado"
        print(row["game"], "·", row["rounds"], "rondas ·", row["engine"], "·", origin, "· Studio pendiente")


def run(args):
    games = tuple(MODULES) if args.game == "all" else (args.game,)
    rounds = args.rounds if args.rounds is not None else (100 if args.full else perf14.rounds())
    reports = batch(games, rounds, args.seed, fresh=args.fresh or args.full)
    if args.json:
        print(json.dumps(reports))
    else:
        display(reports)
