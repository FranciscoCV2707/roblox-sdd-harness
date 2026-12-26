"""Prueba optativa de replicación en una copia local, con Chrrxs por stdio."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import time

from . import gameplan as gp, jobqueue, studio_mcp, toolchain as tc


PACKAGE = "@chrrxs/robloxstudio-mcp"
VERSION = "3.7.0"
INSTANCE = re.compile(r"instance:[a-z0-9]{3}-[a-z0-9]{3}")
GROUP = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)
PLAY = "multiplayer_playtest"
PROBES = {
    "edit": """local run = game:GetService("RunService")
return {localEdit = run:IsStudio() and not run:IsRunning() and game.PlaceId == 0 and game.GameId == 0}
""",
    "server": """assert(run:IsServer() and not run:IsClient() and not players.LocalPlayer)
assert(storage:GetAttribute(key) == nil)
storage:SetAttribute(key, marker)
return {roster = roster, marker = storage:GetAttribute(key)}
""",
    "client": """assert(run:IsClient() and not run:IsServer() and players.LocalPlayer)
while storage:GetAttribute(key) == nil and os.clock() < deadline do task.wait(0.1) end
local received = storage:GetAttribute(key)
assert(received == marker)
storage:SetAttribute(key, "local")
return {roster = roster, user = players.LocalPlayer.UserId, marker = received,
        isolated = storage:GetAttribute(key) == "local"}
""",
    "team": """assert(run:IsClient() and not run:IsServer() and players.LocalPlayer)
local player = players.LocalPlayer
repeat
    local root = player:FindFirstChildOfClass("PlayerGui")
    local dashboard = root and root:FindFirstChild("TeamDashboard")
    local toggle = dashboard and dashboard:IsA("ScreenGui") and dashboard:FindFirstChild("TeamToggle")
    local label = toggle and toggle:IsA("TextButton") and toggle:FindFirstChild("TeamCount")
    local count = label and label:IsA("TextLabel") and tonumber(string.match(label.Text, "%d+") or "")
    local mode = player:GetAttribute("HarnessProfileMode")
    local status = player:GetAttribute("HarnessProfileStatus")
    if (count == args.clients and mode == "mock" and status == "ready") or os.clock() >= deadline then
        return {user = player.UserId, marker = marker, count = count, mode = mode, status = status}
    end
    task.wait(0.1)
until false
""",
    "verify": """assert(run:IsServer() and not run:IsClient() and not players.LocalPlayer)
local received = storage:GetAttribute(key)
storage:SetAttribute(key, nil)
return {roster = roster, marker = received}
""",
}
RUNTIME = """local run = game:GetService("RunService")
assert(run:IsStudio() and run:IsRunning() and game.PlaceId == 0 and game.GameId == 0)
local args = game:GetService("StudioTestService"):GetTestArgs()
assert(args.harness18 == "@MARKER@")
local marker = args.harness18
local key = "Harness18_" .. marker
local players = game:GetService("Players")
local storage = game:GetService("ReplicatedStorage")
local deadline = os.clock() + 8
while #players:GetPlayers() < args.clients and os.clock() < deadline do task.wait(0.1) end
local roster = {}
for _, player in players:GetPlayers() do table.insert(roster, player.UserId) end
table.sort(roster)
"""


class Failure(ValueError):
    """Mensajes locales que pueden incluirse en el informe."""


def require(condition, message):
    if not condition:
        raise Failure(message)


def _object(raw):
    def unique(pairs):
        data = dict(pairs)
        require(len(data) == len(pairs), "Hay campos JSON duplicados.")
        return data

    require(isinstance(raw, str) and len(raw) <= 262144, "Respuesta de prueba ausente o demasiado grande.")
    data = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(data, dict), "Se esperaba un objeto de prueba.")
    return data


class Bridge(studio_mcp.Studio):
    """Transporte común. El catálogo y las firmas de Chrrxs son distintos a los de Studio."""
    allowed = {"get_connected_instances", PLAY, "execute_luau", "get_request_status"}

    def invoke(self, name, **args):
        require(name in self.allowed and name in self.tools, "Faltan herramientas MCP de Chrrxs.")
        schema = self.tools[name]
        require(set(schema.get("required", [])) <= args.keys() <= schema.get("properties", {}).keys(),
                "Firma incompatible de Chrrxs.")
        result = self.request("tools/call", {"name": name, "arguments": args}, timeout=45)
        data = result.get("structuredContent")
        if data is None:
            blocks = result.get("content")
            require(isinstance(blocks, list) and len(blocks) == 1 and blocks[0].get("type") == "text",
                    "Respuesta MCP inesperada.")
            data = _object(blocks[0]["text"])
        require(isinstance(data, dict), "Se esperaba un objeto MCP.")
        if result.get("isError"):
            # Chrrxs convierte success=false en isError, incluso si el grupo quedó en marcha.
            partial = (name == PLAY and args.get("action") == "start" and data.get("success") is False)
            deferred = name == "get_request_status" and data.get("result", {}).get("success") is False
            # Una consulta válida puede arrastrar el error de una partida anterior. _idle
            # comprueba los roles, el grupo y la copia local antes de autorizar otro inicio.
            prior_failure = (name == PLAY and args.get("action") == data.get("action") == "status"
                             and data.get("success") is True and data.get("phase") == "failed")
            require(partial or deferred or prior_failure, "Falló la herramienta MCP. Revisa la consola local.")
        return data

    def lifecycle(self, instance, action, **params):
        data = self.invoke(PLAY, instance_id=instance, action=action, **params)
        if data.get("state") == "pending":
            key = data.get("requestId")
            require(isinstance(key, str) and re.fullmatch(r"multiplayer_playtest-[a-fA-F0-9-]{36}", key),
                    "No se reconoce la solicitud pendiente.")
            deadline = time.monotonic() + 150
            for _ in range(20):
                require(data.get("tool") == PLAY and data.get("action") == action and time.monotonic() < deadline,
                        "La solicitud diferida cambió o venció.")
                data = self.invoke("get_request_status", request_id=key, wait_ms=10000)
                require(data.get("requestId") == key and data.get("tool") == PLAY and data.get("action") == action,
                        "El resultado diferido pertenece a otra operación.")
                if data.get("state") != "pending":
                    require(data.get("state") == "settled" and data.get("outcome") == "result",
                            "Se desconoce el resultado de la operación.")
                    data = data["result"]
                    break
            else:
                raise Failure("La prueba sigue pendiente. Revisa Studio antes de repetirla.")
        require(data.get("action") == action, "Acción de Studio inesperada.")
        return data

    def probe(self, instance, name, marker, target):
        source = PROBES[name]
        if name != "edit":
            require(re.fullmatch("[a-f0-9]{32}", marker), "Identificador de prueba inválido.")
            source = RUNTIME.replace("@MARKER@", marker) + source
        data = self.invoke("execute_luau", instance_id=instance, target=target, code=source)
        require(data.get("success") is True, "No se pudo comprobar el contexto de Studio.")
        return _object(data.get("returnValue"))


def _bridge(path):
    require(path and not str(path).startswith(("//", chr(92) * 2)), "Indica la carpeta local con --bridge.")
    folder = path.absolute()
    package = gp.local(folder, "package.json")
    entry = gp.local(folder, "dist/index.js")
    require(package.is_file() and package.stat().st_size <= 65536 and entry.is_file(),
            "Falta el paquete instalado localmente de Chrrxs.")
    manifest = gp.read(package)
    require(manifest.get("name") == PACKAGE and manifest.get("version") == VERSION
            and manifest.get("bin", {}).get("robloxstudio-mcp") == "dist/index.js",
            "Usa el paquete de Chrrxs y plugin compatibles con " + VERSION + ".")
    node = shutil.which("node.exe" if os.name == "nt" else "node")
    require(node and Path(node).is_absolute(), "Instala Node.js 22 o superior.")
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "LOCALAPPDATA", "PATH"}}
    env.update(ROBLOX_STUDIO_HOST="127.0.0.1", ROBLOX_STUDIO_TEST_WINDOW_CLEANUP="off",
               ROBLOX_STUDIO_BROKER_IDLE_EXIT_MS="0", ROBLOX_STUDIO_MCP_RESPONSE_BUDGET_MS="25000")
    return Bridge([node, str(entry)], cwd=folder, env=env)


def _instances(bridge, instance=None):
    # El plugin reintenta la conexión al arrancar el puente, con pausas de hasta cinco segundos.
    deadline = time.monotonic() + 10
    while True:
        rows = bridge.invoke("get_connected_instances")["instances"]
        ids = [row["id"] for row in rows if "edit" in row.get("peers", {})
               and isinstance(row.get("id"), str) and INSTANCE.fullmatch(row["id"])]
        if (ids and (instance is None or instance in ids)) or time.monotonic() >= deadline:
            return ids
        time.sleep(0.5)


def _idle(bridge, instance):
    status = bridge.lifecycle(instance, "status")
    require(status.get("success") is True and status.get("phase") in ("idle", "completed", "failed")
            and status.get("roles") == ["edit"] and not status.get("multiplayerGroupId")
            and not status.get("testWindows") and not status.get("unansweredTestWindows"),
            "La ventana no está libre. Revisa si ya hay una partida en curso.")
    require(bridge.probe(instance, "edit", None, "edit").get("localEdit") is True,
            "Se requiere una copia local sin publicar en modo edición.")


def _check(bridge, instance, clients, marker, group, report):
    status = bridge.lifecycle(instance, "status")
    roles = [f"client-{n}" for n in range(1, clients + 1)]
    require(status.get("success") is True and status.get("multiplayerGroupId") == group
            and status.get("phase") == "running" and status.get("playerCount") == clients
            and sorted(status.get("roles", [])) == sorted(["server", "edit", *roles])
            and not status.get("unresponsiveClients"), "Grupo incompleto o clientes sin respuesta.")
    report["stage"] = "server"
    server = bridge.probe(instance, "server", marker, "server")
    roster = server.get("roster")
    require(server.get("marker") == marker and isinstance(roster, list) and len(roster) == clients
            and all(type(uid) is int for uid in roster) and len(set(roster)) == clients,
            "La lista del servidor no contiene las identidades esperadas.")
    seen = set()
    for role in roles:
        report["stage"] = role
        data = bridge.probe(instance, "client", marker, role)
        uid = data.get("user")
        require(type(uid) is int and uid in roster and uid not in seen and data.get("roster") == roster
                and data.get("isolated") is True and data.get("marker") == marker,
                "El cliente no coincide con el servidor o falló la replicación.")
        if report["expect_team"]:
            report["stage"] = role + "-team"
            team = bridge.probe(instance, "team", marker, role)
            require(team.get("marker") == marker and type(team.get("user")) is int and team["user"] == uid
                    and team.get("count") == clients and team.get("mode") == "mock" and team.get("status") == "ready",
                    "No se verificaron el contador de equipo y el perfil temporal listo en este cliente.")
            report["verified_team_clients"] += 1
        seen.add(uid)
        report["verified_clients"] += 1
    report["stage"] = "isolation"
    after = bridge.probe(instance, "verify", marker, "server")
    require(after.get("marker") == marker and after.get("roster") == roster,
            "Cambió la lista o la marca del servidor durante la prueba.")


def _end(bridge, instance, group):
    status = bridge.lifecycle(instance, "status")
    require(status.get("success") is True and status.get("multiplayerGroupId") == group,
            "Cambió el grupo. No se solicitó el cierre.")
    result = bridge.lifecycle(instance, "end", timeout=30)
    require(result.get("success") is True and result.get("multiplayerGroupId") == group
            and result.get("teardownConfirmed") is True, "Studio no confirmó el cierre del grupo.")
    _idle(bridge, instance)


def _session(bridge, instance, clients, report):
    require(_instances(bridge, instance).count(instance) == 1, "El identificador de edición no está conectado.")
    _idle(bridge, instance)
    marker = report["run_id"]
    report.update(stage="start", teardown="unknown")
    started = bridge.lifecycle(instance, "start", numPlayers=clients, ready_timeout_s=90,
                               testArgs=dict(harness18=marker, clients=clients))
    group = started.get("multiplayerGroupId")
    require(isinstance(group, str) and GROUP.fullmatch(group), "No se confirmó el grupo de la prueba.")
    report["group"] = group
    try:
        require(started.get("success") is True, "No respondieron todos los participantes al iniciar.")
        _check(bridge, instance, clients, marker, group, report)
        report["stage"] = "end"
    finally:
        if started.get("teardownConfirmed") is not True:
            _end(bridge, instance, group)
        report["teardown"] = "confirmed"
    report.update(passed=True, stage="done")


def run(args):
    require(not args.expect_team or (args.execute and args.local_copy),
            "La prueba de equipo requiere --execute y --local-copy.")
    require(2 <= args.clients <= 8, "Usa entre 2 y 8 clientes.")
    if not args.execute and not args.list:
        return dict(mode="plan", executed=False, clients=args.clients, bridge=PACKAGE + "@" + VERSION,
                    checks=["local_edit", "identities", "replication", "client_isolation", "teardown"])
    require(args.bridge, "Indica la carpeta del paquete local con --bridge.")
    if args.list:
        with _bridge(args.bridge) as bridge:
            return dict(mode="list", executed=False, instances=_instances(bridge))
    require(args.local_copy and args.instance_id and INSTANCE.fullmatch(args.instance_id),
            "Confirma --local-copy e indica el ID de la ventana con --instance-id.")
    start = time.monotonic()
    report = dict(mode="studio", version=tc.VERSION, bridge=PACKAGE + "@" + VERSION, clients=args.clients,
                  run_id=secrets.token_hex(16), instance=args.instance_id, verified_clients=0,
                  expect_team=args.expect_team, verified_team_clients=0,
                  at=datetime.now(timezone.utc).isoformat(), probe_sha256=gp.digest([RUNTIME, PROBES]),
                  passed=False, teardown="not_started", stage="connect")
    path = gp.local(tc.ROOT, "build/multistudio/" + report["run_id"] + ".json")
    with jobqueue.exclusive("multistudio18.lock"):
        try:
            with _bridge(args.bridge) as bridge:
                report["stage"] = "edit"
                _session(bridge, args.instance_id, args.clients, report)
        except Exception as exc:
            report.update(passed=False, reason=str(exc) if isinstance(exc, Failure) else
                          "Error del puente o respuesta no compatible. Revisa Studio.")
        finally:
            report["elapsed_ms"] = round((time.monotonic() - start) * 1000)
            if report["teardown"] == "unknown":
                report["warning"] = "Cierre no comprobado. Inspecciona Studio antes de volver a iniciar."
            tc.write(path, gp.encode(report).encode())
    return dict(report, report=path.relative_to(tc.ROOT).as_posix())


def cli(args):
    result = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("passed") is False:
        raise SystemExit(1)


def register(sub):
    cmd = sub.add_parser("multistudio", allow_abbrev=False, help="Probar replicación y aislamiento en Studio")
    action = cmd.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="Listar identificadores de edición conectados")
    action.add_argument("--execute", action="store_true", help="Ejecutar la partida de prueba local")
    cmd.add_argument("--local-copy", action="store_true", help="Confirmar que revisaste la copia aislada")
    cmd.add_argument("--expect-team", action="store_true", help="Exigir panel de equipo y perfiles mock listos")
    cmd.add_argument("--bridge", type=Path, help="Carpeta instalada de @chrrxs/robloxstudio-mcp")
    cmd.add_argument("--clients", type=int, choices=range(2, 9), default=2)
    cmd.add_argument("--instance-id", help="Ventana de edición de Chrrxs")
    cmd.set_defaults(handler=cli)
