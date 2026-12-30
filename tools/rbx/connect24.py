"""Puente MCP stdio de una plaza pública. El cliente controla el MCP externo."""
import argparse
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

from . import (authors23, build17, fusion16, gameplan as gp, jobqueue, mcpserver, privacy19,
               rebirthxml, ropilotbudget, source17, studio24, toolchain as tc, variants16 as v)


CLIENTS = {"promptblox": ("codex", "claude"), "ropilot": ("codex",), "opencode": ("opencode",)}
TOOLS = [
    dict(name=name, description=desc, inputSchema=dict(type="object", properties={}, additionalProperties=False))
    for name, desc in (
        ("tournament_status", "Consulta la fase de esta plaza sin iniciar ni repetir el encargo."),
        ("tournament_task", "Recibe una sola vez el objetivo público autorizado y el destino local."),
        ("tournament_finish", "Confirma el fin de la edición y entrega la copia local para revisión."),
    )
]
PROJECT = gp.encode({"name": "Juego", "tree": {
    "$className": "DataModel",
    "ReplicatedStorage": {"Shared": {"$path": "src/shared"}},
    "ServerScriptService": {"Server": {"$path": "src/server"}},
    "StarterPlayer": {"StarterPlayerScripts": {"$className": "StarterPlayerScripts",
                                             "Client": {"$path": "src/client"}}},
}}).encode()
AREAS = ("server", "shared", "client")


def _read(path, maximum):
    """Leer un único archivo regular estable. No seguir enlaces ni abrir FIFOs."""
    gp.local(path.parent, path.name)
    before = path.lstat()
    v.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= maximum,
              "Archivo vacío, enlazado, especial o demasiado grande.")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        v.require(os.path.samestat(before, opened) and opened.st_nlink == 1, "Archivo sustituido.")
        data = stream.read(maximum + 1)
    after = path.lstat()
    v.require(os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns
              and after.st_nlink == 1 and len(data) == after.st_size == before.st_size,
              "El archivo está cambiando.")
    return data


def _files(root, author):
    """Validar la lista completa antes de construir una copia en un directorio limpio."""
    root = gp.local(root.parent, root.name)
    expected = set() if author == "promptblox" else {"src", source17.PROJECT}
    found = {p.name for p in root.iterdir()}
    v.require(found in (expected, expected | {"Juego.rbxlx"}), "Archivos inesperados en la entrega.")
    files = {}
    if expected:
        v.require(_read(root / source17.PROJECT, 4096) == PROJECT, "No modifiques el proyecto Rojo.")
        src = gp.local(root, "src")
        v.require({p.name for p in src.iterdir()} == set(AREAS), "Árbol Rojo no permitido.")
        for area in AREAS:
            seen = set()
            for path in gp.local(src, area).iterdir():
                name = path.relative_to(root).as_posix()
                stub = path.name.partition(".")[0].casefold()
                v.require(len(files) < 256 and len(name) <= 160 and source17.SOURCE.fullmatch(name)
                          and not gp.RESERVED.match(path.name) and stub not in seen and stub != "init",
                          "Usa scripts Luau con nombres sencillos y únicos.")
                seen.add(stub)
                files[name] = _read(path, 1024**2)
                v.require(sum(map(len, files.values())) <= 16 * 1024**2, "Demasiados datos en Luau.")
                files[name].decode("utf8")
    if "Juego.rbxlx" in found:
        v.require(not files, "Elige una sola entrega XML o Rojo.")
        return _read(root / "Juego.rbxlx", rebirthxml.MAX_BYTES)
    v.require(files, "Falta la entrega.")
    with tempfile.TemporaryDirectory(prefix="torneo-") as tmp:
        clean = Path(tmp).resolve()
        tc.write(clean / source17.PROJECT, PROJECT)
        for area in AREAS:
            (clean / "src" / area).mkdir(parents=True)
        for name, raw in files.items():
            tc.write(gp.local(clean, name), raw)
        tc.run("rojo", "build", str(clean / source17.PROJECT), "-o", str(clean / "Juego.rbxlx"),
               capture=True, capture_errors=True)
        raw = _read(clean / "Juego.rbxlx", rebirthxml.MAX_BYTES)
        build17.inspect_sources(raw, files)
        return raw


def _handoff(folder, slot, options, *, status=False):
    """Releer el expediente y comprobar los permisos en cada llamada, también al reconectar."""
    from . import tournament24 as tour
    privacy19.allow(tc.ROOT)
    v.require(folder == tour.home(folder.name) and slot in v.ALL_SLOTS, "Plaza o torneo inválidos.")
    state = tour.load(folder)
    job = state["jobs"].get(slot, {})
    author = job.get("author")
    v.require(state.get("mode") == "diversity" and state.get("private") is False
              and "turn" not in job and job.get("status") == "waiting" and re.fullmatch("[0-9a-f]{32}", job.get("request", ""))
              and options.client in CLIENTS.get(author, ()), "No hay una plaza pública compatible en espera.")
    v.require(options.included is True and options.no_overage is True,
              "Confirma la cuota incluida y los cargos adicionales desactivados en ambas cuentas.")
    v.require(options.allowance is (author == "promptblox") and
              (author == "ropilot" or options.actions is None and options.studio_id is None),
              "Confirma --allowance solo en PromptBlox. Las Actions y Studio son de RoPilot.")
    limit = job.get("allowance", 0)
    amount = options.actions if options.actions is not None else limit
    if author == "ropilot":
        v.require(type(limit) is int and limit >= 0 and type(amount) is int and amount > 0
                  and (not limit or amount <= limit), "Elige --actions dentro de la cuota de la plaza.")
        if options.studio_id is not None:
            info = studio24.binding(folder, slot)
            v.require(options.studio_id and info.get("studio_id") == options.studio_id
                      and (status or info["phase"] == "open") and info["request"] == job["request"]
                      and info["slot"] == slot, "La copia de Studio no está abierta para esta plaza.")
        elif gp.local(folder, f"studio/{slot}.json").exists():
            v.require(studio24.binding(folder, slot)["phase"] == "prepared",
                      "Usa la copia de Studio ya vinculada.")
    text = tour.brief(state, slot)
    privacy19.check(tc.ROOT, text)
    return state, job, text, amount


def _authorize(state, job, options, amount):
    authors23._authorize(state, job, options)
    if job["author"] == "ropilot":
        authors23._authorize(state, dict(author=options.client), options)
        quote = ropilotbudget.quote(tc.ROOT, "actions", job["request"], str(amount), 0)
        v.require(quote["fits_budget"], "Reserva repetida o Actions insuficientes en ropilot configure.")
    declaration = gp.local(tc.ROOT, ".agent-team/availability-" + options.client + ".json")
    return gp.read(declaration)["until"]


def _pin(folder, slot, job, text, options, until):
    return gp.digest(dict(id=folder.name, slot=slot, job=job, brief=text, options=vars(options), until=until))


def config(folder, slot, client, *, included=False, no_overage=False, allowance=False, actions=None, studio_id=None):
    """Configuración por encargo. No instalar, reservar, conectar ni copiar la consigna."""
    options = argparse.Namespace(client=client, included=included, no_overage=no_overage, allowance=allowance,
                                 actions=actions, studio_id=studio_id)
    state, job, text, amount = _handoff(folder, slot, options)
    until = _authorize(state, job, options, amount)
    pin = _pin(folder, slot, job, text, options, until)
    v.require(not receipt(folder, job) and not _dest(folder, slot).exists(), "Plaza ya iniciada.")
    args = ["-E", "-s", "-X", "utf8", str(tc.ROOT / "harness.py"), "tournament-mcp", folder.name, slot,
            "--client", client, "--included", "--no-overage", "--serve", "--pin", pin, "--until", str(until)]
    if allowance:
        args += ["--allowance"]
    if actions is not None:
        args += ["--actions", str(actions)]
    if studio_id is not None:
        args += ["--studio-id", studio_id]
    name = f"tournament_{slot}_{pin[:10]}"
    if client == "codex":
        return (f"[mcp_servers.{name}]\ncommand = " + json.dumps(sys.executable, ensure_ascii=False)
                + "\ntool_timeout_sec = 240\nargs = " + json.dumps(args, ensure_ascii=False) + "\n")
    if client == "opencode":
        return {"mcp": {"servers": {name: dict(type="local", protocol="legacy", command=[sys.executable, *args])}}}
    return {"mcpServers": {name: dict(command=sys.executable, args=args)}}


def _record(folder, job):
    v.require(re.fullmatch("[0-9a-f]{32}", job["request"]), "Petición inválida.")
    return gp.local(folder, "mcp/" + job["request"] + ".json")


def receipt(folder, job):
    """Registro local del intercambio, sin afirmar el origen real ni el consumo del proveedor."""
    path = _record(folder, job)
    if not path.exists():
        return None
    v.require(path.lstat().st_nlink == 1, "Recibo enlazado.")
    data = v.read_json(path, 4096)
    seal = data.pop("seal", None)
    v.require(seal == gp.digest(data) and data["request"] == job["request"] and data["author"] == job["author"]
              and data["client"] in CLIENTS.get(job["author"], ()) and data["phase"] in ("issued", "delivered")
              and (data["phase"] == "issued" or re.fullmatch("[0-9a-f]{64}", data["sha256"])),
              "Recibo MCP alterado o ajeno a la plaza.")
    return data


def _save(folder, job, data):
    tc.write(_record(folder, job), gp.encode(dict(data, seal=gp.digest(data))).encode())


def _dest(folder, slot):
    return gp.local(folder, f"inbox/{slot}.rbxlx")


def _task(job, text, out, options, amount):
    author = job["author"]
    result = dict(author=author, brief=text, extra_cents=0, retries=0,
                  rules="Solo este encargo. Detente si hay cargos o dudas sobre la cuota. "
                        "No publiques, no ejecutes scripts ni envíes rutas locales. Al finalizar usa tournament_finish.")
    if author == "ropilot":
        result.update(max_actions=amount, reservation=job["request"])
    if options.studio_id:
        return dict(result, studio_id=options.studio_id,
                    delivery="Edita solo la copia local vinculada con RoPilot. Conserva el marcador de la plaza.")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    if author == "promptblox":
        return dict(result, output=str(out / "Juego.rbxlx"),
                    delivery="Crea un juego nuevo en PromptBlox y descarga su XML en este destino local.")
    tc.write(out / source17.PROJECT, PROJECT)
    for area in AREAS:
        (out / "src" / area).mkdir(parents=True)
    return dict(result, output=str(out),
                delivery="Solo en esta carpeta. Escribe Juego.rbxlx o scripts .luau directamente en src/server, "
                         "src/shared y src/client. No modifiques default.project.json ni agregues otros archivos.")


@contextmanager
def _exclusive(folder):
    """El vigilante puede estar compilando otra plaza. Esperar antes de tocar el turno."""
    with ExitStack() as locks:
        deadline = time.monotonic() + 5
        while True:
            try:
                locks.enter_context(jobqueue.exclusive("tournament-" + folder.name + ".lock"))
                break
            except ValueError as exc:
                if str(exc) != "Otro coordinador nativo ya tiene la cola." or time.monotonic() >= deadline:
                    raise
                time.sleep(.1)
        yield


def dispatch(folder, slot, options, pin, until, name, arguments):
    """Una entrega, incluso con servidores simultáneos. El coordinador es el único dueño del estado."""
    from . import tournament24 as tour
    v.require(arguments == {} and name in {t["name"] for t in TOOLS}
              and folder == tour.home(folder.name), "Llamada inválida.")
    with _exclusive(folder):
        state, job, text, amount = _handoff(folder, slot, options, status=name == "tournament_status")
        v.require(pin == _pin(folder, slot, job, text, options, until), "Configuración caducada.")
        dest = _dest(folder, slot)
        out = gp.local(folder, "returns/" + job["request"])
        phase = "waiting"
        previous = receipt(folder, job)
        if previous:
            v.require(previous["pin"] == pin, "La plaza pertenece a otra sesión.")
            phase = previous["phase"]
        if name == "tournament_status":
            return dict(author=job["author"], phase=phase, inbox=dest.is_file(), account_checked=False)
        v.require(not dest.exists(), "Ya hay una entrega local.")
        if name == "tournament_task":
            v.require(phase == "waiting" and int(time.time()) < until
                      and _authorize(state, job, options, amount) == until, "Encargo ya emitido o cuota caducada.")
            result = _task(job, text, out, options, amount)
            if job["author"] == "ropilot":
                ropilotbudget.reserve(tc.ROOT, "actions", job["request"], str(amount), 0, included=True)
            record = dict(phase="issued", pin=pin, request=job["request"], author=job["author"], client=options.client)
            if job["author"] == "ropilot":
                record["actions"] = amount
            _save(folder, job, record)
            return result
        v.require(phase == "issued", "Primero recibe el encargo una vez.")
        if options.studio_id:
            data = studio24.save_draft(folder, slot, options.studio_id)
        else:
            data = _files(out, job["author"])
            info = rebirthxml.inspect(data)
            v.require(info["scripts"] and info["scripts"] == info["exportable"], "Faltan scripts identificables.")
            v.check_export(data)
            fusion16.check(data)
            studio24._write_once(dest, data)
        result = dict(phase="delivered", sha256=tc.sha(data), approved=False, published=False, executed=False)
        _save(folder, job, dict(previous, **result))
        return result


def cli(args):
    from . import tournament24 as tour
    folder = tour.home(args.id)
    options = argparse.Namespace(**{k: getattr(args, k) for k in
                                   ("client", "included", "no_overage", "allowance", "actions", "studio_id")})
    if not args.serve:
        v.require(args.pin is None and args.until is None, "Usa la configuración generada sin cambios.")
        result = config(folder, args.slot, **vars(options))
        print(result if isinstance(result, str) else gp.encode(result), end="")
        return
    v.require(args.pin and args.until, "Usa la configuración de esta plaza.")
    _, job, text, _ = _handoff(folder, args.slot, options, status=True)
    v.require(args.pin == _pin(folder, args.slot, job, text, options, args.until), "Configuración caducada.")

    def call(name, arguments):
        return dispatch(folder, args.slot, options, args.pin, args.until, name, arguments)

    mcpserver.serve(TOOLS, call, server_name="tournament-" + args.slot)


def register(sub):
    p = sub.add_parser("tournament-mcp", help="Conectar una sola plaza pública con un cliente local",
                       allow_abbrev=False)
    p.add_argument("id", metavar="ID")
    p.add_argument("slot", choices=v.ALL_SLOTS)
    p.add_argument("--client", required=True, choices=("codex", "claude", "opencode"))
    p.add_argument("--included", action="store_true", help="Cuota del cliente incluida y comprobada")
    p.add_argument("--no-overage", action="store_true", help="Cobros extra desactivados en ambas cuentas")
    p.add_argument("--allowance", action="store_true", help="Confirma cuota suficiente incluida en PromptBlox")
    p.add_argument("--actions", type=int, help="Máximo de Actions incluidas confirmado en RoPilot")
    p.add_argument("--studio-id", help="Copia de RoPilot ya abierta y vinculada a la plaza")
    p.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--pin", help=argparse.SUPPRESS)
    p.add_argument("--until", type=int, help=argparse.SUPPRESS)
    p.set_defaults(handler=cli)
