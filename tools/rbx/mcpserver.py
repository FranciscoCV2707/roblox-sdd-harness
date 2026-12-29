"""Servidor MCP local de catálogo fijo. Una sesión independiente por proceso stdio."""
from contextlib import redirect_stderr, redirect_stdout
import json
import math
import os
import re
import sys

from . import studio_mcp, toolchain


MAX_REQUEST = 1024 * 1024
MAX_RESPONSE = 4 * MAX_REQUEST


def _unique(items):
    data = dict(items)
    if len(data) != len(items):
        raise ValueError("Campos repetidos.")
    return data


def _finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Número no finito.")
    return number


def _integer(value):
    # El límite de dígitos no está disponible en todas las versiones de Python 3.10.
    if len(value) > 256:
        raise ValueError("Entero demasiado largo.")
    return int(value)


def _encode(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"))


def _error(number, code, message):
    return dict(jsonrpc="2.0", id=number, error=dict(code=code, message=message))


def _invalid(number):
    return _error(number, -32602, "Parámetros MCP inválidos.")


class _Session:
    def __init__(self, catalog, dispatch, server_name="roblox-sdd-harness"):
        self.server_name = server_name
        self.catalog = catalog
        self.names = {tool["name"] for tool in catalog}
        if len(self.names) != len(catalog) or not all(
                re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", name) for name in self.names):
            raise ValueError("Catálogo MCP inválido.")
        self.dispatch = dispatch
        self.version = None
        self.ready = False

    def call(self, name, arguments):
        # No exponer registros, trazas, rutas o secretos del adaptador al cliente.
        try:
            with (open(os.devnull, "w", encoding="utf-8") as quiet,
                  redirect_stdout(quiet), redirect_stderr(quiet)):
                data = self.dispatch(name, arguments)
            if not isinstance(data, dict):
                raise ValueError("Se esperaba un objeto.")
            result = dict(content=[dict(type="text", text=_encode(data))], isError=False)
            if self.version >= "2025-06-18":
                result["structuredContent"] = data
            return result
        except (Exception, SystemExit):
            text = "La herramienta falló. Revisa los parámetros y permisos en el harness."
            return dict(content=[dict(type="text", text=text)], isError=True)

    def handle(self, message):
        if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
                or not isinstance(message.get("method"), str)
                or "result" in message or "error" in message):
            return _error(None, -32600, "Solicitud MCP inválida.")
        method = message["method"]
        params = message.get("params", {})
        if "id" not in message:
            if (method == "notifications/initialized" and self.version
                    and isinstance(params, dict)):
                self.ready = True
            return None
        number = message["id"]
        if type(number) not in (int, str) or (isinstance(number, str) and len(number) > 256):
            return _error(None, -32600, "Identificador MCP inválido.")
        if not isinstance(params, dict):
            return _invalid(number)
        if method == "ping":
            result = {}
        elif method == "initialize":
            version = params.get("protocolVersion")
            info = params.get("clientInfo")
            if (self.version or not isinstance(version, str) or not version
                    or not isinstance(params.get("capabilities"), dict)
                    or not isinstance(info, dict) or not isinstance(info.get("name"), str)
                    or not isinstance(info.get("version"), str)):
                return _invalid(number)
            supported = studio_mcp.VERSIONS
            self.version = version if version in supported else supported[0]
            result = dict(protocolVersion=self.version, capabilities={"tools": {}},
                          serverInfo=dict(name=self.server_name, version=toolchain.VERSION))
        elif not self.ready:
            return _error(number, -32002, "Inicializa la sesión MCP.")
        elif method == "tools/list":
            if params.get("cursor") is not None:
                return _invalid(number)
            result = {"tools": self.catalog}
        elif method == "tools/call":
            name, arguments = params.get("name"), params.get("arguments", {})
            if (not isinstance(name, str) or name not in self.names
                    or not isinstance(arguments, dict)
                    or params.keys() - {"_meta", "name", "arguments"}):
                return _invalid(number)
            result = self.call(name, arguments)
        else:
            return _error(number, -32601, "Método MCP desconocido.")
        return dict(jsonrpc="2.0", id=number, result=result)


def _response(session, source, line):
    if len(line) > MAX_REQUEST:
        # Descartar también el resto de esta línea para que no forme otra solicitud.
        while line and not line.endswith(b"\n"):
            line = source.readline(MAX_REQUEST + 1)
        return _error(None, -32600, "Solicitud demasiado grande.")
    if not line.endswith(b"\n"):
        return _error(None, -32700, "Mensaje incompleto.")
    try:
        message = json.loads(line.decode("utf-8"), object_pairs_hook=_unique,
                             parse_float=_finite, parse_constant=_finite, parse_int=_integer)
        if b"\\u" in line:
            # json.loads admite secuencias sustitutas aisladas que no son UTF-8 válido.
            _encode(message).encode("utf-8")
    except (ValueError, RecursionError, OverflowError):
        return _error(None, -32700, "JSON inválido.")
    return session.handle(message)


def serve(catalog, dispatch, *, source=None, sink=None, server_name="roblox-sdd-harness"):
    """Procesar hasta EOF. Cada adaptador valida los argumentos de su herramienta."""
    source = sys.stdin.buffer if source is None else source
    sink = sys.stdout.buffer if sink is None else sink
    session = _Session(catalog, dispatch, server_name)
    try:
        while line := source.readline(MAX_REQUEST + 1):
            reply = _response(session, source, line)
            if reply is None:
                continue
            try:
                data = _encode(reply).encode("utf-8")
                if len(data) > MAX_RESPONSE:
                    raise ValueError("Respuesta demasiado grande.")
            except (TypeError, ValueError, RecursionError, OverflowError):
                error = _error(reply["id"], -32603, "Respuesta inválida o demasiado grande.")
                data = json.dumps(error).encode("ascii")
            sink.write(data + b"\n")
            sink.flush()
    except BrokenPipeError:
        return
