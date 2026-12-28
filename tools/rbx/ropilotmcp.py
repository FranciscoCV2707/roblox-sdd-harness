"""Inventario MCP opcional de RoPilot. Solo metadatos, sin comandos ni lectura del juego."""
import http.client
import json
import os
import re
import time

from . import forgemcp, privacy19, toolchain as tc


_LIMIT = 2 * 1024**2
_LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost|\[::1\]):([1-9][0-9]{0,4})(/[a-zA-Z0-9._~/-]{0,511})?")


def endpoint():
    """Sin DNS, proxy, claves, parámetros ni descubrimiento por barrido de puertos."""
    match = _LOCAL.fullmatch(os.environ.get("ROPILOT_MCP_URL", ""))
    if not match or int(match[2]) > 65535 or "//" in (match[3] or ""):
        raise ValueError("Define ROPILOT_MCP_URL solo si tu cliente muestra una URL HTTP "
                         "local de RoPilot con puerto explícito, sin credenciales.")
    return ("::1" if match[1] == "[::1]" else "127.0.0.1"), int(match[2]), match[3] or "/"


def _messages(response, deadline):
    kind = response.headers.get_content_type()
    if kind == "application/json":
        data = response.read(_LIMIT + 1)
        if len(data) <= _LIMIT:
            yield json.loads(data)
    elif kind == "text/event-stream":
        left, parts = _LIMIT, []
        while left and time.monotonic() < deadline:
            line = response.readline(left + 1)
            left -= len(line)
            if left < 0:
                break
            if not line or line in (b"\n", b"\r\n"):
                if any(parts):  # Un evento SSE inicial vacío puede abrir la sesión.
                    yield json.loads(b"\n".join(parts))
                parts.clear()
                if not line:
                    break
            elif line.startswith(b"data:"):
                parts.append(line[5:].strip())
    raise ValueError


def _catalogue(host, port, path):
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    deadline = time.monotonic() + 15

    def request(method, params, number=None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError
        packet = dict(jsonrpc="2.0", method=method, params=params)
        if number is not None:
            packet["id"] = number
        connection = http.client.HTTPConnection(host, port, timeout=min(5, remaining))
        try:
            connection.request("POST", path, json.dumps(packet).encode(), headers.copy())
            with connection.getresponse() as response:
                if number is None:
                    if response.status != 202:
                        raise ValueError
                    return
                if response.status != 200:
                    raise ValueError
                if method == "initialize":
                    sid = response.headers.get("Mcp-Session-Id")
                    if sid is not None:
                        if not re.fullmatch("[!-~]{1,1024}", sid):
                            raise ValueError
                        headers["Mcp-Session-Id"] = sid
                for message in _messages(response, deadline):
                    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                        raise ValueError
                    if "method" in message and "id" not in message:
                        continue
                    if (type(message.get("id")) is not int or message["id"] != number
                            or "method" in message or "error" in message
                            or not isinstance(message.get("result"), dict)):
                        raise ValueError
                    return message["result"]
        finally:
            connection.close()

    hello = request("initialize", dict(protocolVersion=forgemcp.VERSIONS[0], capabilities={},
                    clientInfo={"name": "roblox-sdd-harness", "version": tc.VERSION}), 1)
    version = hello.get("protocolVersion")
    if version not in forgemcp.VERSIONS or not isinstance(hello["capabilities"].get("tools"), dict):
        raise ValueError
    headers["MCP-Protocol-Version"] = version
    request("notifications/initialized", {})
    names, cursors, params = set(), set(), {}
    for number in range(2, 14):
        page = request("tools/list", params, number)
        if not isinstance(page["tools"], list) or len(names) + len(page["tools"]) > 512:
            raise ValueError
        for item in page["tools"]:
            name = item["name"]
            if (not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", name) or name in names
                    or name == headers.get("Mcp-Session-Id") or name in cursors
                    or not isinstance(item["inputSchema"], dict)):
                raise ValueError
            names.add(name)
        cursor = page.get("nextCursor")
        if cursor is None:
            return sorted(names)
        if (not isinstance(cursor, str) or not 1 <= len(cursor) <= 2048
                or cursor in cursors or cursor in names):
            raise ValueError
        cursors.add(cursor)
        params = {"cursor": cursor}
    raise ValueError


def probe(root, *, connect=False, confirmed=False, private=False, no_extra_cost=False):
    if (connect is not True or confirmed is not True or private or no_extra_cost
            or os.getenv("RBX_ROPILOT_OFFLINE", "0").lower() not in ("", "0", "false", "no")):
        raise ValueError("La consulta requiere --connect --confirmed y permiso de conexión.")
    privacy19.allow(root)
    destination = endpoint()
    try:
        tools = _catalogue(*destination)
        privacy19.check(root, *tools)
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError,
            AttributeError, RecursionError):
        raise ValueError("No se pudo obtener el catálogo MCP local. Revisa RoPilot.") from None
    return dict(provider="ropilot", transport="streamable-http", connected=True, tool_count=len(tools),
                tools=tools, tools_called=False, account_checked=False, identity_verified=False)


def register(sub):
    cmd = sub.add_parser("ropilot-mcp", help="Descubrir herramientas del MCP local de RoPilot")
    group = cmd.add_subparsers(dest="ropilot_mcp_action", required=True)
    parser = group.add_parser("probe", allow_abbrev=False, help="Consultar solo el catálogo MCP")
    parser.add_argument("--connect", action="store_true", help="Permitir una conexión a ROPILOT_MCP_URL")
    parser.add_argument("--confirmed", action="store_true", help="He verificado la dirección en mi cliente")
    parser.add_argument("--private", action="store_true", help="Bloquear la conexión")
    parser.add_argument("--no-extra-cost", action="store_true", help="Bloquear la conexión")
    parser.set_defaults(handler=cli)


def cli(args):
    result = probe(tc.ROOT, connect=args.connect, confirmed=args.confirmed,
                   private=args.private, no_extra_cost=args.no_extra_cost)
    print(json.dumps(result, ensure_ascii=False, indent=2))
