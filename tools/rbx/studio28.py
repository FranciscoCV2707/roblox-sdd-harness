"""Evaluación local de Play. Las salidas están limitadas a métricas, código de regla y rutas verificadas."""
import json
import re

from . import live26, privacy19, rebirthxml, toolchain as tc, variants16 as v


SCOPES = ("ServerScriptService", "ReplicatedStorage", "PlayerScripts", "PlayerGui")
TRACE = re.compile(r"\b(" + "|".join(SCOPES) + r")((?:\.[A-Za-z_][A-Za-z0-9_-]{0,95}){0,16})"
                   r"""(?:['"]?,\s*Line\s+|:)([1-9][0-9]{0,5})\b""")
FAULT = re.compile(
    r"\b(?:MessageError|ScriptError|assertion failed|syntax error|runtime error|not a valid member|"
    r"attempt to (?:index|call|perform|concatenate|compare|iterate|modify)|invalid argument #\d+|"
    r"division by zero|stack overflow|requested module experienced an error|failed to load module)\b"
    r"|\berror\s+(?:count|rate)\s*[:=]?\s*(?:[1-9]\d*|0\.0*[1-9])"
    r"|(?:^|\[|\s-\s)(?:error|fatal)(?:\b|\])", re.I)
ZERO = re.compile(r"\b(?:no\s+errors?|error(?:s|\s+(?:rate|count))?\s*[:=]?\s*0(?:\.0+)?(?![\d.])|"
                  r"0\s*%?\s*errors?\b|error\s*[:=]\s*(?:none|false|null|nil)\b)", re.I)


def scripts(root):
    """Extraer rutas del XML de Rojo que acaba de comprobar el llamador."""
    names = set()

    def visit(parent, prefix):
        for node in parent.findall("Item"):
            kind, name, _ = rebirthxml._item(node)
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,95}", name):
                continue
            path = (prefix + "." if prefix else "") + name
            if path == "StarterPlayer.StarterPlayerScripts":
                path = "PlayerScripts"
            if len(path) > 220 or privacy19._find(path) or privacy19._MARK.search(path):
                continue
            if kind in rebirthxml.SCRIPTS and path.startswith(tuple(scope + "." for scope in SCOPES)):
                names.add(path)
            visit(node, path)

    visit(root, "")
    return names


def _entries(logs, depth=0):
    """Un registro estructurado es un evento aunque contenga varios síntomas y una traza."""
    v.require(depth <= 12, "Consola de Studio demasiado anidada.")
    if isinstance(logs, str):
        if logs.lstrip().startswith(("{", "[")):
            try:
                value = json.loads(logs)
            except ValueError:
                pass
            else:
                yield from _entries(value, depth+1)
                return
        for line in logs.splitlines():
            yield "", line
    elif isinstance(logs, list):
        for row in logs:
            yield from _entries(row, depth+1)
    elif isinstance(logs, dict):
        data = {str(k).lower().replace("_", ""): val for k, val in logs.items()}
        level = next((str(data[k]).lower().split(".")[-1] for k in
                      ("messagetype", "severity", "level", "type") if k in data), "")
        parts = [data[k] for k in ("message", "text", "trace", "stack", "output", "content", "log", "result")
                 if isinstance(data.get(k), str)]
        if any(type(data.get(k)) in (int, float) and data[k] > 0 for k in ("errorrate", "errorcount")):
            level = "error"
        if data.get("error") and str(data["error"]).strip().lower() not in ("false", "0", "none", "null"):
            level = "error"
            if isinstance(data["error"], str):
                parts.append(data["error"])
        if parts or level in ("error", "messageerror", "scripterror", "fatal"):
            yield level, "\n".join(parts)
        for val in data.values():
            if isinstance(val, (dict, list)):
                yield from _entries(val, depth+1)


def console(logs, known=()):
    v.require(isinstance(logs, (str, list, dict)), "Falta la consola de Studio.")
    count = warnings = 0
    in_trace = False
    locations, lines = [], []
    for level, entry in _entries(logs):
        typed = level in ("error", "messageerror", "scripterror", "fatal")
        warning = level in ("warning", "messagewarning", "warn") or "infinite yield possible" in entry.lower()
        if not typed and (warning or level in ("messageoutput", "messageinfo", "info", "debug")):
            warnings += int(warning)
            in_trace = False
            continue
        text = ZERO.sub("", entry.strip())
        is_error = typed or bool(FAULT.search(text))
        if is_error:
            count += 1
            in_trace = True
        elif not (in_trace and re.match(r"""(?:.*?\bStack Begin\b|(?:\d[:.\d]*\s+)?Script ['"])""", text, re.I)):
            in_trace = False
            continue
        for match in TRACE.finditer(entry):
            scope, tail, line = match.groups()
            path = scope + tail
            # Nunca copiar nombres de jugadores, mensajes ni rutas arbitrarias al informe o al siguiente agente.
            if path not in known:
                path = scope
            elif path not in locations and len(locations) < 4:
                locations.append(path)
            label = f"{path} · línea {line}"
            if label not in lines and len(lines) < 4:
                lines.append(label)
    digest = tc.sha(json.dumps(logs, ensure_ascii=False).encode())
    return dict(console_sha256=digest, error_signals=count, warning_signals=warnings, locations=locations, lines=lines)


def layout_errors(layout, menu):
    metrics = layout.get("metrics", {})
    findings = [f"{metrics[name]} {label}. {tip}" for name, (label, tip) in live26.ISSUES.items()
                if metrics.get(name)]
    if not menu and metrics.get("coverage_pct", 0) > 20:
        findings.append(f"El HUD cubre aproximadamente {metrics['coverage_pct']} %. Reduce el HUD al 20 % o menos.")
    return findings
