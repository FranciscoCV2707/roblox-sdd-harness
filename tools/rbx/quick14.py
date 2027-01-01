"""Caché auxiliar de éxito. Nunca publica TAP, compilaciones o evidencia de entrega."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import threading

from . import hybrid14, impact, meter14, perf14, quality, toolchain as tc


class Batch:
    """Una instantánea de herramientas por lote corto de pruebas."""

    def __init__(self):
        self._guard = threading.Lock()
        self._bins = {}
        self._identity = {}

    def need(self, name):
        with self._guard:
            if name not in self._bins:
                self._bins[name] = tc.need(name)
            return self._bins[name]

    def confirm(self, cmd):
        if tc.file_sha(Path(cmd[0])) != self._identity[cmd[0]]:
            raise ValueError("El ejecutor cambió durante la prueba. Repite la ejecución.")

    def key(self, command, files):
        binary = command[0]
        with self._guard:
            if binary not in self._identity:
                self._identity[binary] = tc.file_sha(Path(binary))
            identity = self._identity[binary]
        digest = hashlib.sha256()
        for value in (tc.VERSION, tc.host_key(), engine(command), identity):
            digest.update(value.encode() + b"\0")
        for name, path in sorted(files.items()):
            digest.update(name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        return digest.hexdigest().encode()


def engine(command):
    return "lune" if len(command) == 3 else "luau"


def marker(name, key, fresh):
    # Bounded to one entry per scenario. Clear the old result *before* rerunning.
    path = perf14.local(f"build/performance/cache/{name}.sha256")
    if not fresh and path.is_file() and path.stat().st_size == len(key) and path.read_bytes() == key:
        return path, True
    path.unlink(missing_ok=True)
    return path, False


def dependencies():
    entry = "tests/luau/run.luau"
    graph = impact.analyze(tc.ROOT, [entry])
    files = {name: tc.ROOT / name for name in [*graph["files"], "rbx.json", "default.project.json"]}
    # In particular, Lune scripts reading arbitrary files cannot safely use a cached TAP.
    return files, not graph["broad"] and hybrid14.compatible(entry, root=tc.ROOT)


def suite(batch, fresh, *, collect=None, cache_name="suite"):
    files, reusable = dependencies()
    cmd = hybrid14.command("tests/luau/run.luau", root=tc.ROOT, resolve=batch.need)
    key = batch.key(cmd, files)
    marker_path, hit = marker(cache_name, key, fresh or not reusable)
    if not hit:
        output = meter14.run(cmd, cwd=tc.ROOT, check=True, timeout=120,
                             text=True, encoding="utf-8", stdout=subprocess.PIPE).stdout
        quality.parse_tap(output, quality.plan()["tests"])
        after, safe = dependencies()
        if batch.key(cmd, after) != key or safe != reusable:
            raise ValueError("El código cambió durante quick. Repite la prueba.")
        batch.confirm(cmd)
        if collect is not None:
            collect.append(output)
        if reusable:
            tc.write(marker_path, key)
    return dict(engine=engine(cmd), cached=hit, cacheable=reusable, inputs=sorted(files))


def run(args):
    if getattr(args, "level", None):
        from . import testing33
        return testing33.run(args)
    from . import stress
    with redirect_stdout(io.StringIO()):
        quality.validate_source()
    batch = Batch()
    tests = suite(batch, args.fresh)
    games = stress.batch(tuple(stress.MODULES), perf14.rounds(), 42, fresh=args.fresh, tools=batch)
    from . import runner15
    python = runner15.checks(getattr(args,"python",[]), args.fresh)
    if args.json:
        print(json.dumps(dict(suite=tests, python=python, simulations=games, full=False, studio="pending")))
    else:
        print("Luau ·", tests["engine"], "·", "caché" if tests["cached"] else "ejecutado")
        stress.display(games)
        for row in python:
            print(row["module"], "·", "caché" if row["cached"] else "ejecutado")
        print("Revisión parcial. Ejecuta verify antes de entregar.")
