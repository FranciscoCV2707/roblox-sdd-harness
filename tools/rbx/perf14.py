"""Perfiles locales del proceso. No abrir sesiones, instalar software ni enviar telemetría."""
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from . import govern15, hybrid14, limits14, meter14, observe15, toolchain as tc


PROFILES = {
    "ultraeco": dict(percent=15, workers=1, rounds=5),
    "eco": dict(percent=25, workers=1, rounds=10),
    "balanceado": dict(percent=50, workers=2, rounds=50),
    "rendimiento": dict(percent=85, workers=4, rounds=100),
}
HEAVY = frozenset(("game", "tournament", "model", "sound", "polish", "gamekit", "opengame", "economy", "mcp", "variants", "rebirth", "forgegui", "autoproduce","pilot13", "quick", "stress", "check", "test", "verify", "build", "audit",
                   "lint", "format-check", "typecheck", "release-check", "produce",
                   "create", "production", "factory", "playable", "lab", "audio", "art", "ui", "assets"))
# Conflicts are scoped to the working tree. Producer commands have their own locks.
GROUPS = {"quick": "simulation", "stress": "simulation", "test": "suite", "check": "suite",
          "verify": "suite", "release-check": "release", "build": "suite",
          "typecheck": "suite", "lint": "lint", "audit": "audit", "format-check": "style"}
THREADS = ("RAYON_NUM_THREADS", "TOKIO_WORKER_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")


def local(rel):
    from .gameplan import local as check
    return check(tc.ROOT, rel)


def config():
    return local(".agent-team/power.json")


def latest():
    return local("build/performance/latest.json")


def save(path, data):
    tc.write(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())


def _requested(override=None):
    if override:
        return override
    if os.getenv("RBX_ACTIVE_PROFILE") in PROFILES:
        return os.environ["RBX_ACTIVE_PROFILE"]
    path = config()
    if not path.exists():
        return "eco" if sys.platform == "win32" else "balanceado"
    try:
        name = json.loads(path.read_bytes())["power"]
        if name in PROFILES or name == "auto":
            return name
    except (ValueError, TypeError, KeyError):
        pass
    raise ValueError("Perfil local inválido. Restáuralo con perf set eco.")


def selected(override=None):
    requested = _requested(override)
    return govern15.automatic() if requested == "auto" else requested


def workers():
    return PROFILES[os.environ.get("RBX_ACTIVE_PROFILE", "balanceado")]["workers"]


def rounds():
    return PROFILES[selected()]["rounds"]


def _thread_limit(key, count):
    try:
        current = int(os.getenv(key, "0"))
    except ValueError:
        current = 0
    return str(min(current, count) if current > 0 else count)


@contextmanager
def environment(changes):
    old = {k: os.environ.get(k) for k in changes}
    os.environ.update(changes)
    try:
        yield
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@contextmanager
def execution(args):
    light = (args.cmd == "forgegui" and args.forge_action not in
             ("import", "evaluate", "verify", "bind", "generate", "poll"))
    if args.cmd == "game":
        light = args.game_action in ("doctor", "status", "audit", "catalog", "checkpoints", "models", "points", "knowledge")
    if args.cmd == "tournament":
        light = args.action in ("status", "task", "doctor")
    if args.cmd == "rebirth":
        light = args.rebirth_action in ("status", "configure", "expense", "reconcile")
    if args.cmd == "mcp":
        light = args.mcp_action in ("status", "config")
        if args.mcp_action == "serve" and args.measure:
            raise ValueError("Mide cada operación por separado, fuera de la sesión MCP.")
    kit_work = args.cmd == "kit" and getattr(args, "kit_work", False)
    if args.cmd not in HEAVY and not kit_work or light:
        if args.measure or args.power or args.engine:
            raise ValueError("Estas opciones son para pruebas, compilación y generación.")
        yield
        return
    from . import jobqueue
    with ExitStack() as stack:
        group = GROUPS.get(args.cmd)
        if args.cmd == "quick" and getattr(args, "level", None):
            group = "suite"
        if args.cmd == "factory" and args.action == "build":
            group = "suite"
        if group:
            try:
                stack.enter_context(jobqueue.exclusive("power-" + group + ".lock"))
            except ValueError as exc:
                if "Otro coordinador" not in str(exc):
                    raise
                raise ValueError(f"Ya hay una tarea de {group} en este proyecto. Espera a que termine.") from exc
        # No reservar el único turno de Windows mientras un servidor MCP espera entrada.
        server = kit_work or (args.cmd == "mcp" and args.mcp_action == "serve") or args.cmd in ("game", "tournament")
        owned = False if server else stack.enter_context(govern15.pool())
        profile = args.power
        if ((args.cmd == "game" or kit_work) and not profile and not config().exists()
                and os.getenv("RBX_ACTIVE_PROFILE") not in PROFILES):
            profile = "auto"
        name = selected(profile)
        limits = PROFILES[name]
        engine = args.engine or hybrid14.mode()
        changes = dict(RBX_ACTIVE_PROFILE=name, ROBLOX_ENGINE=engine)
        if owned:
            changes["RBX_POOL_OWNER"] = str(os.getpid())
        if args.cmd in ("verify","release-check") or getattr(args, "level", None) == "full":
            changes["RBX_FRESH_MEDIA"] = "1"
        changes.update({k: _thread_limit(k, limits["workers"]) for k in THREADS})
        if args.cmd != "mcp" and any(getattr(args, field, False) for field in ("open", "studio_test", "studio_qa", "execute_team", "execute")):
            info = dict(method="interactive", applied=False, hard_cap=False,
                        warnings=["Se conservan los hilos del perfil sin limitar la CPU de Studio o los agentes."])
        elif os.getenv("RBX_POWER_INHERITED") == "1":
            info = dict(method="inherited", applied=False, hard_cap=False, warnings=[])
        else:
            info = limits14.apply(limits["percent"], name in ("eco","ultraeco"))
            if name in ("eco","ultraeco"):
                info["eco_qos"] = govern15.qos()
            changes["RBX_POWER_INHERITED"] = "1"
        info.update(ram_target_mib=govern15.RAM[name], shared_slot=owned)
        args.runtime_limits = info
        for warning in info["warnings"]:
            print("Perfil · " + warning, file=sys.stderr)
        if args.measure:
            dest = latest()
            temp = stack.enter_context(tempfile.TemporaryDirectory(prefix="rbx-perf-"))
            log = Path(temp).resolve() / "samples.jsonl"
            changes["RBX_MEASURE_FILE"] = str(log)
        stack.enter_context(environment(changes))
        trace = stack.enter_context(observe15.session(args.measure))
        start, cpu = time.perf_counter(), time.process_time()
        success = False
        try:
            yield
            success = True
        finally:
            if args.measure:
                report = dict(parent=os.getppid(), at_ns=time.time_ns(), command=args.cmd, initial_profile=name,
                              profile=selected(), limits=info, engine=engine, success=success,
                              workers=workers(), **observe15.finish(trace), seconds=time.perf_counter()-start,
                              harness_cpu_seconds=time.process_time()-cpu, **meter14.summary(log))
                try:
                    save(dest, report)
                    observe15.remember(report)
                except OSError:
                    print("No se pudo guardar el informe local de rendimiento.", file=sys.stderr)


def build_then_open(argv):
    """El lanzador de Windows abre Studio fuera del Job que compila el proyecto."""
    command = [sys.executable, "-X", "utf8", str(tc.ROOT / "harness.py"), *argv]
    job = subprocess.run(command, cwd=tc.ROOT, stdout=subprocess.PIPE,
                         env={**os.environ, "RBX_DEFER_OPEN": "1"})
    sys.stdout.write(job.stdout.decode("utf-8"))
    if job.returncode:
        raise SystemExit(job.returncode)
    result = json.loads(job.stdout)
    place = local(result["place"])
    if (not place.is_relative_to(tc.ROOT / "build") or place.name not in ("game.rbxlx","Juego.rbxlx")
            or tc.file_sha(place) != result["place_sha256"]):
        raise ValueError("El lugar generado cambió o está fuera de build.")
    os.startfile(str(place))


def bench():
    """Misma carga sin caché para comparar perfiles en el propio equipo."""
    from . import jobqueue
    rows = []
    with jobqueue.exclusive("power-bench.lock"):
        for name in PROFILES:
            cmd = [sys.executable, "-X", "utf8", "harness.py", "--power", name, "--measure",
                   "stress", "--json", "--fresh", "--rounds", "50"]
            start = time.time_ns()
            run = subprocess.run(cmd, cwd=tc.ROOT, capture_output=True, timeout=300)
            if run.returncode:
                raise ValueError(run.stderr.decode("utf-8", "replace")[-600:])
            data = json.loads(run.stdout)
            result = json.loads(latest().read_bytes())
            if (result.get("parent") != os.getpid() or result.get("at_ns", 0) < start
                    or result.get("profile") != name or result.get("command") != "stress"
                    or not result["success"] or result["calls"] != 3
                    or len(data) != 3 or any(r["cached"] or r["rounds"] != 50 or not r["passed"] for r in data)):
                raise ValueError("Medición incompleta o reemplazada por otra ejecución. Repite perf bench.")
            tools = list(result["tools"].values())
            complete = all(t["measured"] == t["calls"] for t in tools)
            cpu = result["harness_cpu_seconds"] + sum(t["cpu_seconds"] or 0 for t in tools)
            rows.append(dict(profile=name, seconds=round(result["seconds"], 4),
                             cpu_seconds=round(cpu, 4) if complete else None,
                             peak_tool_mib=max((t["peak_mib"] for t in tools if t["peak_mib"] is not None), default=None),
                             tools=sorted(result["tools"]), limits=result["limits"]))
        report = dict(rounds_per_game=50, seed=42, platform=tc.host_key(), results=rows)
        save(local("build/performance/bench.json"), report)
        print(json.dumps(report, indent=2, ensure_ascii=False))


def describe(args):
    if args.action == "game":
        print(json.dumps(observe15.benchmark(args), indent=2))
        return
    if args.action == "history":
        print(json.dumps(observe15.history(), indent=2))
        return
    if args.action == "set":
        if not args.name:
            raise ValueError("Indica auto, ultraeco, eco, balanceado o rendimiento.")
        save(config(), {"power": args.name})
    elif args.name:
        raise ValueError("Solo perf set recibe un perfil.")
    if args.action == "bench":
        return bench()
    if args.action == "report":
        if not latest().is_file():
            raise ValueError("Ejecuta --measure quick antes de pedir un informe.")
        data = json.loads(latest().read_bytes())
    else:
        name = selected()
        data = dict(profile=name, requested=_requested(), ram_target_mib=govern15.RAM[name], **PROFILES[name], engine=hybrid14.mode(),
                    luau_on_path=bool(hybrid14.find_luau()), platform=tc.host_key())
    print(json.dumps(data, indent=2, ensure_ascii=False))


def register(cli, sub):
    cli.add_argument("--power", choices=(*PROFILES,"auto"), help="Perfil de esta ejecución")
    cli.add_argument("--engine", choices=("auto", "luau", "lune"), help="Ejecutor para pruebas portables")
    cli.add_argument("--measure", action="store_true", help="Guardar tiempos, CPU y memoria por herramienta")
    p = sub.add_parser("perf", help="Configurar el perfil local o consultar la última medición")
    p.add_argument("action", nargs="?", choices=("status", "set", "report", "bench", "game", "history"), default="status")
    p.add_argument("name", nargs="?", choices=(*PROFILES,"auto"))
    p.add_argument("--example",choices=("restaurant","tycoon","horror"),default="restaurant")
    p.add_argument("--render",action="store_true")
    p.set_defaults(handler=describe)
    from . import quick14
    fast = sub.add_parser("quick", help="Validar fuentes, pruebas Luau y simulaciones incrementales")
    fast.add_argument("--level", choices=("edit","module","integration","stage","full"),
                      help="Comprobación incremental de un proyecto o kit. full ejecuta verify.")
    fast.add_argument("--fresh", action="store_true", help="Ignorar la caché y renovar éxitos")
    fast.add_argument("--python", action="append", default=[], help="Módulo Python, por ejemplo test_stress")
    fast.add_argument("--json", action="store_true")
    fast.set_defaults(handler=quick14.run)
