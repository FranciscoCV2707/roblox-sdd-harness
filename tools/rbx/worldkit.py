"""Build a standalone Rojo course from structured game objectives, without executing supplied code."""
import json
from pathlib import Path
import re
import shutil
import tempfile

from . import gameplan as gp

TEMPLATES = Path(__file__).resolve().parents[1] / "worldkit"
KINDS = ("collect", "craft", "build", "combat", "race", "survive", "dialogue", "quest", "trade", "drive",
         "puzzle", "stealth")
PROJECT = {"name": "Course", "tree": {
    "$className": "DataModel",
    "ReplicatedStorage": {"Shared": {"$path": "src/shared"}},
    "ServerScriptService": {"Server": {"$path": "src/server"}},
    "StarterPlayer": {"StarterPlayerScripts": {"$className": "StarterPlayerScripts",
                                                "Client": {"$path": "src/client"}}}}}


def integer(n, lo, hi):
    if type(n) is not int or not lo <= n <= hi:
        raise ValueError(f"Usa un entero entre {lo} y {hi}.")
    return n


def label(text, size, empty=False):
    if not isinstance(text, str) or not text.isprintable() or len(text) > size or not (empty or text.strip()):
        raise ValueError("Usa texto visible y breve para el mundo.")
    return text


def normalize(spec):
    if (type(spec["cooperative"]) is not bool or not isinstance(spec["goals"], list)
            or not 1 <= len(spec["goals"]) <= 128):
        raise ValueError("Configura cooperative y entre uno y 128 objetivos.")
    palette = {k: spec["palette"][k] for k in ("sky", "ground", "accent", "secondary", "ink")}
    if not all(isinstance(raw, str) and re.fullmatch("[0-9a-fA-F]{6}", raw) for raw in palette.values()):
        raise ValueError("Colores hexadecimales de seis dígitos.")
    goals, ids, balance = [], set(), 0
    for g in spec["goals"]:
        key = label(g["id"], 64)
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key) or key in ids or g["kind"] not in KINDS:
            raise ValueError("Objetivo repetido o mecánica desconocida.")
        ids.add(key)
        cost, grant = (integer(g.get(k, 0), 0, 10000) for k in ("cost", "grant"))
        if balance < cost:
            raise ValueError("Faltan materiales para completar " + key)
        balance += grant-cost
        goals.append(dict(id=key, label=label(g["label"], 65), kind=g["kind"], count=integer(g["count"], 1, 30),
                          reward=integer(g["reward"], 0, 10000), cost=cost, grant=grant,
                          line=label(g.get("line", ""), 300, True), requires=label(g.get("requires",""), 24, True)))
    return dict(title=label(spec["title"], 128), seed=integer(spec["seed"], 0, 2**32-1),
                palette=palette, players=integer(spec["players"], 1, 16), cooperative=spec["cooperative"],
                goals=goals, reset_seconds=integer(spec["reset_seconds"], 1, 300))


def _literal(obj, level=0):
    if not isinstance(obj, (dict, list)):
        return json.dumps(obj, ensure_ascii=False)
    pad = "\t"*level
    rows = ([(k + " = ", v) for k, v in obj.items()] if isinstance(obj, dict) else [("", v) for v in obj])
    return "{\n" + "".join(pad+"\t"+name+_literal(row, level+1)+",\n" for name, row in rows) + pad + "}"


def build(spec, out):
    from . import hud17
    config = normalize(spec)
    path = Path(out).absolute()
    if path.resolve() != path or (path.exists() and (not path.is_dir() or any(path.iterdir()))):
        raise ValueError("Usa un directorio vacío sin enlaces para la compilación de juego.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        stage = Path(temp) / "world"
        for directory in ("src/client", "src/shared", "src/server", "tests/luau"):
            (stage/directory).mkdir(parents=True)
        for dest, filenames in [("src/server", ["Main.server", "World", "Art", "Hooks", "Rules"]),
                                ("tests/luau", ["run"])]:
            for name in filenames:
                file = f"{name}.luau"
                shutil.copyfile(gp.local(TEMPLATES, file), stage/dest/file)
        client = gp.local(TEMPLATES, "HUD.client.luau").read_text(encoding="utf8")
        (stage/hud17.FILES["campaign"]).write_bytes(hud17.standalone("campaign", client, spec).encode())
        (stage/"src/shared/Config.luau").write_bytes(("--!strict\nreturn " + _literal(config) + "\n").encode())
        (stage/"default.project.json").write_bytes(gp.encode(PROJECT).encode())
        if path.exists():
            path.rmdir()
        stage.rename(path)
    return dict(goals=len(config["goals"]), actions=sum(g["count"] for g in config["goals"]),
                score=sum(g["reward"] for g in config["goals"]), kinds=sorted({g["kind"] for g in config["goals"]}),
                tests=[f"WORLD-R{i}" for i in range(1, 6)], studio="pending")
