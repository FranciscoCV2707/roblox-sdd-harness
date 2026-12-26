"""ForgeGUI MCP por Streamable HTTP. Destino fijo y sin reintentos ni publicación."""
from __future__ import annotations

import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import toolchain as tc

# Producción, según plugins/forgegui-roblox-builder/.mcp.json de elwinhe/forgegui-plugins.
HOST = "azyjlkhpdgafuobyxoax.supabase.co"
ENDPOINT = f"https://{HOST}/functions/v1/forgegui-mcp"
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
GENERATORS = {"gui": "generation_gui", "image": "generation_image", "model": "generation_model_3d"}
ALLOWED = frozenset(GENERATORS.values()) | {"generation_status"}
MAX_MESSAGE = 12 * 1024**2
TIMEOUT = 45


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _messages(response):
    """Leer SSE hasta el resultado, incluso si la conexión sigue abierta."""
    kind = response.headers.get_content_type()
    if kind == "application/json":
        data = response.read(MAX_MESSAGE + 1)
        if len(data) <= MAX_MESSAGE:
            yield json.loads(data)
    elif kind == "text/event-stream":
        left, deadline, parts = MAX_MESSAGE, time.monotonic() + TIMEOUT, []
        while left > 0 and time.monotonic() < deadline:
            line = response.readline(left + 1)
            left -= len(line)
            if left < 0:
                break
            if not line or line in (b"\n", b"\r\n"):
                if parts:
                    yield json.loads(b"\n".join(parts))
                    parts.clear()
                if not line:
                    break
            elif line.startswith(b"data:"):
                parts.append(line[5:].strip())
    raise ValueError("MCP sin resultado válido dentro del límite.")


def _open(opener, request):
    try:
        return opener.open(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise ValueError(f"ForgeGUI HTTP {exc.code}. Comprueba conexión, saldo y permisos.") from None
    except (OSError, http.client.HTTPException, ValueError):
        raise ValueError("No se pudo conectar a ForgeGUI.") from None


class Client:
    def __init__(self):
        key = os.environ.get("FORGEGUI_API_KEY", "")
        if not re.fullmatch(r"[!-~]{1,4096}", key):
            raise ValueError("Define FORGEGUI_API_KEY en el entorno local, nunca en el proyecto.")
        self.headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"}
        self.opener = urllib.request.build_opener(NoRedirect())
        self.serial = 0
        self.tools = {}

    def _rpc(self, method, params, *, notify=False):
        self.serial += 1
        body = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            body["id"] = self.serial
        req = urllib.request.Request(ENDPOINT, json.dumps(body, allow_nan=False).encode(), self.headers)
        with _open(self.opener, req) as res:
            if notify:
                return
            if method == "initialize":
                sid = res.headers.get("Mcp-Session-Id")
                if sid is not None:
                    if not re.fullmatch(r"[!-~]{1,1024}", sid):
                        raise ValueError("Sesión MCP inválida.")
                    self.headers["Mcp-Session-Id"] = sid
            try:
                for message in _messages(res):
                    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                        break
                    if "method" in message and "id" not in message:
                        continue
                    if (type(message.get("id")) is int and message["id"] == self.serial
                            and "error" not in message and isinstance(message.get("result"), dict)):
                        return message["result"]
                    break
            except (OSError, ValueError, RecursionError, http.client.HTTPException):
                pass
        raise ValueError(f"Respuesta MCP inválida o interrumpida en {method}.")

    def discover(self):
        hello = self._rpc("initialize", dict(protocolVersion=VERSIONS[0], capabilities={},
                          clientInfo={"name": "roblox-sdd-harness", "version": tc.VERSION}))
        version = hello.get("protocolVersion")
        if version not in VERSIONS or "tools" not in hello.get("capabilities", {}):
            raise ValueError("El servidor no ofrece una versión compatible de MCP con herramientas.")
        self.headers["MCP-Protocol-Version"] = version
        self._rpc("notifications/initialized", {}, notify=True)
        params = {}
        for _ in range(12):
            page = self._rpc("tools/list", params)
            for row in page.get("tools", []):
                if row["name"] in ALLOWED and isinstance(row.get("inputSchema"), dict):
                    self.tools[row["name"]] = row["inputSchema"]
            if not page.get("nextCursor"):
                return self.tools
            params = {"cursor": page["nextCursor"]}
        raise ValueError("Catálogo MCP demasiado largo.")

    def validate(self, name, arguments):
        if name not in ALLOWED or name not in self.tools:
            raise ValueError("La herramienta solicitada no está disponible con esta cuenta.")
        schema = self.tools[name]
        props = schema.get("properties", {})
        if not set(schema.get("required", [])) <= arguments.keys() <= props.keys():
            raise ValueError("Faltan parámetros o cambiaron las opciones. Revisa forgegui probe.")
        for key, value in arguments.items():
            rule = props[key]
            if ("enum" in rule and value not in rule["enum"]) or (
                    isinstance(value, str) and not rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", 8192)):
                raise ValueError(f"Parámetro incompatible con ForgeGUI: {key}.")

    def call(self, name, arguments):
        self.validate(name, arguments)
        result = self._rpc("tools/call", dict(name=name, arguments=arguments))
        data = result.get("structuredContent")
        content = result.get("content", [])
        if not isinstance(data, dict):
            for item in content:
                if item.get("type") == "text":
                    try:
                        data = json.loads(item["text"])
                    except (ValueError, RecursionError):
                        continue
                    if isinstance(data, dict):
                        break
        data = dict(data) if isinstance(data, dict) else {}
        if result.get("isError") or data.get("error_code") or data.get("upgrade_url"):
            if data.get("error_code") == "insufficient_credits" or data.get("upgrade_url"):
                raise ValueError("Saldo insuficiente en ForgeGUI. Revisa tu cuenta.")
            raise ValueError("ForgeGUI rechazó la operación. Comprueba el estado del trabajo.")
        return data, content


def download(url):
    """Solo HTTPS del almacenamiento del proveedor. Sin bearer, redirección ni URL en errores."""
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != HOST or not parts.path.startswith("/storage/v1/object/")
            or parts.fragment or len(url) > 8192):
        raise ValueError("Descarga externa no autorizada. Exporta e importa el archivo local.")
    req = urllib.request.Request(url, headers={"Accept": "image/png, model/gltf-binary, application/zip"})
    with _open(urllib.request.build_opener(NoRedirect()), req) as res:
        data = res.read(48 * 1024**2 + 1)
    if len(data) > 48 * 1024**2:
        raise ValueError("Archivo remoto demasiado grande.")
    return data
