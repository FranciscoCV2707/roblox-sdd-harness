"""Cliente mínimo de Studio por stdio. La CLI nunca acepta código ni destinos remotos."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time

from . import toolchain

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_LINE = 12 * 1024 * 1024
ALLOWED = {"list_roblox_studios", "get_studio_state", "start_stop_play",
           "get_console_output", "screen_capture", "execute_luau"}


def command():
    if sys.platform == "win32":
        app = Path(os.environ["LOCALAPPDATA"]) / "Roblox" / "mcp.bat"
        if app.is_file():
            return [str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe"),
                    "/d", "/c", r".\mcp.bat"]
    elif sys.platform == "darwin":
        app = Path("/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP")
        if app.is_file():
            return [str(app)]
    raise ValueError("No se encontró Studio MCP. Abre Studio y habilita el servidor local en Windows o macOS.")


class Studio:
    """Un solo transporte y una sola petición en vuelo. Un timeout nunca reintenta una acción."""

    allowed = ALLOWED

    def __init__(self, argv=None, timeout=20, *, cwd=None, env=None):
        self.cwd = cwd
        self.env = env
        self.argv = argv
        self.timeout = timeout
        self.tools = {}
        self.messages = queue.Queue(maxsize=64)
        self.serial = 0

    def _listen(self):
        try:
            while True:
                line = self.proc.stdout.readline(MAX_LINE + 1)
                if not line or len(line) > MAX_LINE:
                    break
                self.messages.put_nowait(line)
        except (OSError, ValueError, queue.Full):
            pass
        try:
            self.messages.put_nowait(None)
        except queue.Full:
            pass

    def _send(self, **data):
        line = json.dumps(dict(jsonrpc="2.0", **data), allow_nan=False).encode()
        self.proc.stdin.write(line + b"\n")
        self.proc.stdin.flush()

    def request(self, method, params, timeout=None):
        self.serial += 1
        self._send(id=self.serial, method=method, params=params)
        deadline = time.monotonic() + (timeout or self.timeout)
        while True:
            try:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise queue.Empty
                line = self.messages.get(timeout=left)
            except queue.Empty:
                raise ValueError(f"Sin respuesta MCP para {method}. Revisa el estado del servidor antes de reintentar.")
            if line is None:
                raise ValueError("Se cerró el servidor MCP o la respuesta supera 12 MiB.")
            data = json.loads(line)
            if not isinstance(data, dict) or data.get("jsonrpc") != "2.0":
                raise ValueError("Mensaje MCP inválido.")
            if "method" in data:
                if "id" in data:
                    if data["method"] == "ping":
                        self._send(id=data["id"], result={})
                    else:
                        self._send(id=data["id"], error={"code": -32601, "message": "Method not supported"})
                continue
            if data.get("id") != self.serial or "error" in data or not isinstance(data.get("result"), dict):
                raise ValueError(f"Respuesta MCP inválida o error en {method}.")
            return data["result"]

    def __enter__(self):
        args = self.argv or command()
        cwd = Path(os.environ["LOCALAPPDATA"]) / "Roblox" if not self.argv and sys.platform == "win32" else None
        self.proc = subprocess.Popen(args, cwd=self.cwd or cwd, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        self.reader = threading.Thread(target=self._listen, daemon=True)
        self.reader.start()
        try:
            hello = self.request("initialize", {"protocolVersion": VERSIONS[0], "capabilities": {},
                                 "clientInfo": {"name": "roblox-sdd-harness", "version": toolchain.VERSION}})
            if hello.get("protocolVersion") not in VERSIONS or "tools" not in hello.get("capabilities", {}):
                raise ValueError("Versión o capacidades MCP incompatibles.")
            self._send(method="notifications/initialized")
            params = {}
            for _ in range(16):
                answer = self.request("tools/list", params)
                for item in answer["tools"]:
                    if item["name"] in self.allowed:
                        self.tools[item["name"]] = item["inputSchema"]
                if not answer.get("nextCursor"):
                    return self
                params = {"cursor": answer["nextCursor"]}
            raise ValueError("Catálogo MCP demasiado largo.")
        except BaseException:
            self.close()
            raise

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=2)
        self.reader.join(timeout=1)
        if not self.reader.is_alive():
            self.proc.stdout.close()

    def __exit__(self, *_):
        self.close()

    def properties(self, name):
        if name not in self.tools or name not in ALLOWED:
            raise ValueError(f"Studio MCP no ofrece {name}. Revisa studio-mcp tools.")
        return self.tools[name].get("properties", {})

    def call(self, name, session=None, *, timeout=None, **arguments):
        props = self.properties(name)
        if name != "list_roblox_studios":
            if not session or len(session) > 200 or not session.isprintable() or "studio_id" not in props:
                raise ValueError("Se necesita un studio_id explícito y un servidor compatible.")
            arguments["studio_id"] = session
        if set(self.tools[name].get("required", [])) - arguments.keys() or arguments.keys() - props.keys():
            raise ValueError(f"Parámetros incompatibles con {name}. Revisa studio-mcp tools.")
        result = self.request("tools/call", {"name": name, "arguments": arguments}, timeout)
        if result.get("isError"):
            raise ValueError(f"Falló {name}. Revisa el identificador y la consola de Studio.")
        if name == "screen_capture":
            return result.get("content", [])
        if result.get("structuredContent") is not None:
            return result["structuredContent"]
        text = "\n".join(x["text"] for x in result.get("content", []) if x.get("type") == "text")
        try:
            return json.loads(text)
        except ValueError:
            return text

    def execute(self, session, source, *, timeout=None, model="Edit"):
        if model not in ("Edit", "Client", "Server"):
            raise ValueError("Modelo de Studio desconocido.")
        props = self.properties("execute_luau")
        field = next((x for x in ("code", "luau", "source", "script") if x in props), None)
        if field is None or model not in props.get("datamodel_type", {}).get("enum", [model]) or "datamodel_type" not in props:
            raise ValueError(f"El servidor no permite seleccionar {model} de forma explícita.")
        return self.call("execute_luau", session, timeout=timeout, datamodel_type=model, **{field: source})

    def require_local_edit(self, session):
        self.call("get_studio_state", session)
        value = self.execute(session, """local run = game:GetService("RunService")
if run:IsStudio() and not run:IsRunning() and game.PlaceId == 0 and game.GameId == 0 then
    return "RBX_LOCAL_EDIT_OK"
end
return "RBX_NOT_LOCAL_EDIT" """.strip())
        if not re.search(r"\bRBX_LOCAL_EDIT_OK\b", json.dumps(value)):
            raise ValueError("Abre una copia local sin publicar y detén la simulación.")

    def play(self, session, start):
        props = self.properties("start_stop_play")
        if start:
            self.require_local_edit(session)
        for key in ("is_start", "start", "is_playing", "play"):
            if key in props and props[key].get("type") == "boolean":
                return self.call("start_stop_play", session, **{key: start})
        for key in ("action", "mode", "command"):
            options = props.get(key, {}).get("enum", [])
            expected = ("start", "play") if start else ("stop",)
            for value in options:
                if value.lower() in expected:
                    return self.call("start_stop_play", session, **{key: value})
        raise ValueError("Firma de start_stop_play desconocida. Revisa studio-mcp tools.")


REFERENCE = {"skills": "list_roblox_skills", "skill": "get_roblox_skill", "best-practices": "get_best_practices"}
MAX_REFERENCE = 65536


def _selector(action, name, session):
    if action not in REFERENCE:
        raise ValueError("Consulta de Studio desconocida.")
    if action == "skill":
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}", name):
            raise ValueError("Indica --name con un identificador de studio-mcp skills.")
    elif name is not None:
        raise ValueError("--name solo corresponde a studio-mcp skill.")
    if session is not None and (not isinstance(session, str) or not 1 <= len(session) <= 200
                                or not session.isprintable() or not session.strip()):
        raise ValueError("Revisa --studio-id.")


class ReferenceStudio(Studio):
    """Sesión solo para leer referencias. No se heredan los permisos de control de Play."""
    allowed = frozenset(REFERENCE.values())

    def read(self, action, name=None, session=None):
        _selector(action, name, session)
        tool = REFERENCE[action]
        schema = self.tools.get(tool)
        if not isinstance(schema, dict) or schema.get("type", "object") != "object":
            raise ValueError(f"Studio MCP no ofrece una firma compatible para {tool}.")
        props, required = schema.get("properties", {}), schema.get("required", [])
        choices = {"name", "skill_name", "skill_id", "skill"} if action == "skill" else set()
        if (not isinstance(props, dict) or not isinstance(required, list)
                or not all(isinstance(field, str) and field in props for field in required)
                or props.keys() - choices - {"studio_id"}
                or len(choices.intersection(props)) != int(action == "skill")
                or {"$ref", "oneOf", "anyOf", "allOf", "if"}.intersection(schema)):
            raise ValueError(f"Parámetros incompatibles con la consulta {tool}.")
        args = {}
        if "studio_id" in required and session is None:
            raise ValueError("El servidor exige --studio-id. Consulta studio-mcp list.")
        if session is not None and "studio_id" not in props:
            raise ValueError("Esta consulta no admite --studio-id en tu versión de Studio.")
        for field, spec in props.items():
            value = session if field == "studio_id" else name
            if value is None:
                continue
            if (not isinstance(spec, dict) or spec.get("type") != "string"
                    or not isinstance(spec.get("enum", []), list)
                    or value not in spec.get("enum", [value]) or value != spec.get("const", value)):
                raise ValueError(f"El campo {field} no admite el valor solicitado.")
            args[field] = value
        answer = self.request("tools/call", dict(name=tool, arguments=args))
        if answer.get("isError"):
            raise ValueError(f"Falló la consulta {tool}.")
        data = answer.get("structuredContent")
        if data is None:
            blocks = answer.get("content")
            if (not isinstance(blocks, list) or not 1 <= len(blocks) <= 256 or
                    not all(isinstance(b, dict) and b.get("type") == "text"
                            and isinstance(b.get("text"), str) for b in blocks)):
                raise ValueError("Se requiere una respuesta textual de Studio.")
            data = "\n".join(b["text"] for b in blocks)
        # Escapar controles de terminal y conservar las instrucciones recibidas solo como datos.
        encoded = json.dumps(dict(tool=tool, untrusted=True, executed=False, data=data),
                             ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        if len(encoded) >= MAX_REFERENCE:
            raise ValueError("La respuesta JSON de Studio supera 64 KiB.")
        return encoded


def save_image(blocks):
    for block in blocks:
        if block.get("type") == "image":
            data = base64.b64decode(block["data"], validate=True)
            for prefix, ext in ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg")):
                if data.startswith(prefix):
                    path = toolchain.ROOT / "build" / f"viewport-{time.time_ns()}.{ext}"
                    toolchain.write(path, data)
                    return {"image": str(path)}
    raise ValueError("Studio no devolvió una captura PNG o JPEG.")


def run(args):
    name = getattr(args, "name", None)
    if args.action in REFERENCE:
        _selector(args.action, name, args.studio_id)
        with ReferenceStudio() as client:
            print(client.read(args.action, name, args.studio_id))
        return
    if name is not None:
        raise ValueError("--name solo corresponde a studio-mcp skill.")
    if args.action not in ("tools", "list") and not args.studio_id:
        raise ValueError("Primero usa studio-mcp list y después --studio-id ID.")
    with Studio() as client:
        if args.action == "tools":
            result = client.tools
        elif args.action == "list":
            result = client.call("list_roblox_studios")
        elif args.action in ("play", "stop"):
            result = client.play(args.studio_id, args.action == "play")
        elif args.action == "capture":
            result = save_image(client.call("screen_capture", args.studio_id))
        else:
            name = {"state": "get_studio_state", "console": "get_console_output"}[args.action]
            result = client.call(name, args.studio_id)
        print(json.dumps(result, ensure_ascii=True, indent=2))


def commands(sub):
    p = sub.add_parser("studio-mcp", help="Consultar y controlar una ventana local de Studio")
    p.add_argument("action", choices=("tools", "list", "state", "play", "stop", "console", "capture", *REFERENCE))
    p.add_argument("--name", help="Identificador de una guía incluida en Studio")
    p.add_argument("--studio-id")
    p.set_defaults(handler=run)
