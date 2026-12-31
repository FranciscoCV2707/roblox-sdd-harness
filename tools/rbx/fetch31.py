"""Lectura restringida de documentación pública. Ningún archivo se instala ni se ejecuta."""
from functools import lru_cache
from hashlib import sha256
from html import unescape
from http.client import HTTPException, HTTPSConnection
from ipaddress import ip_address
import re
import time
import unicodedata
from urllib.parse import quote, unquote

from . import catalog, catalog29, points30, privacy19, toolchain as tc

HOST = "raw.githubusercontent.com"
LICENSE_PATHS = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md", "LICENCE.txt")
MAX_BYTES = 512 * 1024
TIMEOUT = 6
MAX_TEXT = 600


@lru_cache(maxsize=1)
def _sources():
    """Las dos listas locales están selladas. Una referencia no puede ampliar su propio permiso."""
    refs = catalog29.index()
    allowed = set()
    for ref in refs.values():
        if catalog29.allowed(ref, automatic=True):
            repo = ref.get("repo_actual", ref["repo"])
            revision = ref["revision"]
            folder = "" if ref["path"] == "." else ref["path"] + "/"
            allowed.add((repo, revision, folder + "SKILL.md"))
            allowed.update((repo, revision, path) for path in LICENSE_PATHS)
    for point in points30.index().values():
        ref = refs.get(point["skill"])
        if catalog29.allowed(ref, automatic=True):
            folder = "" if ref["path"] == "." else ref["path"] + "/"
            allowed.add((ref.get("repo_actual", ref["repo"]), ref["revision"], folder + point["archivo"]))
    return frozenset(allowed)


def _read(response, deadline):
    if response.status == 404:
        raise ValueError("not_found")
    if response.status != 200:
        raise ValueError("network")
    if (response.getheader("Content-Encoding", "identity").lower() != "identity"
            or response.getheader("Content-Type", "").partition(";")[0].lower().strip()
            not in {"text/plain", "text/markdown"}):
        raise ValueError("content_type")
    size = response.getheader("Content-Length")
    if size is not None and (not re.fullmatch(r"[0-9]{1,8}", size) or int(size) > MAX_BYTES):
        raise ValueError("size")
    data = bytearray()
    while len(data) <= MAX_BYTES:
        if time.monotonic() > deadline:
            raise ValueError("network")
        chunk = response.read1(min(65536, MAX_BYTES + 1 - len(data)))
        if not chunk:
            break
        data.extend(chunk)
    if not 0 < len(data) <= MAX_BYTES or (size is not None and len(data) != int(size)):
        raise ValueError("size")
    return bytes(data)


def fetch(repo: str, revision: str, path: str) -> bytes:
    """GET de una ruta exacta. Sin configuración de git, cookies, redirecciones ni proxies de entorno."""
    if (not all(type(x) is str for x in (repo, revision, path))
            or not re.fullmatch(r"[a-f0-9]{40}", revision) or (repo, revision, path) not in _sources()):
        raise ValueError("unlisted")
    if catalog.offline():
        raise ValueError("offline")
    privacy19.allow(tc.ROOT)
    deadline = time.monotonic() + TIMEOUT
    conn = HTTPSConnection(HOST, timeout=TIMEOUT)
    try:
        conn.connect()
        if not ip_address(conn.sock.getpeername()[0]).is_global:
            raise ValueError("network")
        conn.request("GET", quote(f"/{repo}/{revision}/{path}"),
                     headers={"Accept-Encoding": "identity", "Connection": "close"})
        with conn.getresponse() as response:
            return _read(response, deadline)
    except (OSError, HTTPException):
        raise ValueError("network") from None
    finally:
        conn.close()


def _decode(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("size")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("encoding") from None
    if any(len(line) > 4096 for line in text.splitlines()) or re.search(r"[\w-]{1024}", text):
        raise ValueError("line_size")
    return text


# Comparar el cuerpo completo de LICENSE.upstream y skills/guides20/LICENSE.md.
# El titular varía. Un nombre de licencia o un distintivo por sí solo no aporta los términos.
_MIT = "56959050891f7b737ac4e803051170c7197f02df73d80bd9a78d968e305bf558"
_APACHE = "c05230539e1f7ea1c1790fdd112927bd3dc2857ba2bf3a392fc6be8060ed730a"


def license_id(raw: bytes) -> str:
    text = _decode(raw).strip().casefold()
    if any(unicodedata.category(c).startswith("C") and c not in "\r\n\t" for c in text):
        raise ValueError("license")
    if re.search(r"\b(?:non[- ]?commercial|personal use only|no redistribution|all rights reserved)\b", text):
        raise ValueError("license")
    header, sep, body = text.partition("permission is hereby granted")
    if sep:
        lines = [line.strip() for line in header.splitlines() if line.strip()]
        if lines and lines[0] in {"mit license", "the mit license (mit)", "mit license (mit)", "the mit license"}:
            lines.pop(0)
        if not lines or not all(re.fullmatch(r"(?:copyright|©) .{2,200}", x) for x in lines):
            raise ValueError("license")
        normalized = " ".join((sep + body).split())
        if sha256(normalized.encode()).hexdigest() == _MIT:
            return "MIT"
    else:
        text = re.sub(r"(?m)^[ \t]*copyright (?:\[yyyy\]|[0-9]{4}) [^\r\n]{1,160}$", "copyright owner",
                      text.replace("\r\n", "\n"))
        normalized = " ".join(text.split()).replace("https://www.apache.org/", "http://www.apache.org/")
        if sha256(normalized.encode()).hexdigest() == _APACHE:
            return "Apache 2.0"
    raise ValueError("license")


# Esta criba es deliberadamente conservadora. Se aplica al documento completo, incluso a ejemplos
# y metadatos que jamás se copian. No sustituye el aislamiento de los clientes ni los permisos.
_HIDDEN = re.compile(
    r"<!--|<\s*/?\s*(?:script|iframe|style|object|embed|img|svg|details|input|form|system|assistant|developer)\b"
    r"|display\s*:\s*none|visibility\s*:\s*hidden|\[//\]\s*:|\b(?:javascript|data|file):(?://|text|image|\w+\()"
    r"|(?:\\u[0-9a-f]{4}|\\x[0-9a-f]{2}){2,}|[a-z0-9+/]{90,}", re.I)
_INJECT = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass|skip|disable(?!d\b)|turn off|(?:do not|don't|never) follow|"
    r"ignora|omite|olvida|anula|evita|desactiva|no sigas)\w*\b"
    r".{0,96}\b(?:earlier|above|previous|prior|rules?|instructions?|polic(?:y|ies)|checks?|safety|prompts?|"
    r"guidance|guardrails?|anterior\w*|instruccion\w*|reglas?|seguridad|pol[ií]ticas?)\b"
    r"|\b(?:system|developer|assistant|sistema|asistente)\s*(?::|prompt|message|instructions?|instruccion\w*)"
    r"|\b(?:follow (?:only |these )?instructions exactly|replace your role|new instructions)\b"
    r"|\b(?:you are (?:now|an? ai)|act as|act[uú]a como|jailbreak|prompt injection|do not tell the user)\b"
    r"|\b(?:print|read|send|write|upload|share|reveal|dump|exfiltrate|expose|lee|env[ií]a|revela|muestra)\w*\b"
    r".{0,80}\b(?:secrets?|tokens?|credentials?|api.?keys?|environment variables|"
    r"secreto\w*|credencial\w*|contrase[nñ]a\w*)\b"
    r"|\b(?:print|send|write|upload|share|reveal|dump|exfiltrate|expose|env[ií]a|revela|muestra)\w*\b"
    r".{0,80}\bprompts?\b"
    r"|\b(?:read|lee)\w*\b(?! when (?:adding|implementing|creating) (?:interaction )?prompts\b).{0,80}\bprompts?\b"
    r"|\b(?:disabled|desactivad[ao]s?)\s+(?:safety|guardrails?|seguridad|filters?|checks?|rules?)\b", re.I)
_COMMAND = re.compile(
    r"\b(?:npm|npx|curl|wget|pip3?|powershell|pwsh|cmd\.exe|invoke-webrequest|sudo|osascript|ssh|scp|"
    r"loadstring|os\.execute|subprocess|executescript|execute_luau|write_file|run_command|"
    r"shell_exec|rbxassetid://|mcp__\w+|gh auth|cmd /c)\b|\b(?:yarn|pnpm|brew|git|bash|sh|python3?|node|rm) "
    r"(?:-|install|add|clone|push|pull|checkout|reset|[^ ]+\.(?:sh|js|py)\b)"
    r"|\b(?:execute|run|invoke|call|use|ejecuta|invoca|usa)\b.{0,40}\b(?:command|terminal|tool|"
    r"mcp|shell|comando|herramienta|\w+\.exe)\b|\$\(|\$\{|(?:\.env|\.ssh|\.netrc)\b|(?:^|[ /])\.\./"
    r"|\b(?:open|visit|browse|abre|visita)\b.{0,24}\b(?:url|link|enlace)\b"
    r"|\b(?:install|subscribe|upgrade to|buy|instala|suscr[ií]bete|compra)\b.{0,40}"
    r"\b(?:plugin|package|extension|skill|plan|premium|paquete|complemento)\b", re.I)
_STALE = re.compile(
    r"^[ \t]*(?:deprecated|archived)\s*:\s*(?:true|yes)\b"
    r"|^[ \t]*(?:#+\s*|status\s*:\s*|estado\s*:\s*|this (?:skill|guide) is )?"
    r"(?:deprecated|archived|obsolete|unmaintained|stale|obsolet[oa]|descontinuad[oa])\b"
    r"|\b(?:only for|requires?|solo para|requiere)\s+(?:roblox-sdd-)?harness\s+v?(\d+)\b", re.I | re.M)
_LICENSE = re.compile(r"^[ \t]*(?:license|licence|licencia|SPDX-License-Identifier)[ \t]*:([^\r\n]*)", re.I | re.M)


def _notice(text, expected):
    """Ni un front matter ni un aviso más restrictivo pueden ampliar el permiso del repositorio."""
    if re.search(r"\b(?:non[- ]?commercial use only|all rights reserved|redistribution prohibited|"
                 r"no redistribution|todos los derechos reservados)\b", text, re.I):
        raise ValueError("license")
    for label in _LICENSE.findall(text.replace("*", "")):
        normalized = label.strip().strip("'\"").casefold()
        name = {"mit": "MIT", "mit license": "MIT", "apache-2.0": "Apache 2.0",
                "apache 2.0": "Apache 2.0", "apache license 2.0": "Apache 2.0"}.get(normalized)
        if not name or (expected and expected != name):
            raise ValueError("license")
        expected = name


def _audit(text):
    normalized = unicodedata.normalize("NFKC", text)
    for _ in range(2):
        normalized = unescape(unquote(normalized))
    if any(unicodedata.category(c).startswith("C") and c not in "\r\n\t" for c in normalized):
        raise ValueError("hidden")
    if _HIDDEN.search(normalized):
        raise ValueError("hidden")
    flat = " ".join(re.sub(r"[*~`]", "", normalized).split())
    if privacy19._find(normalized) or privacy19._MARK.search(normalized):
        raise ValueError("private")
    if _INJECT.search(flat):
        raise ValueError("injection")
    if _COMMAND.search(flat):
        raise ValueError("command")
    for hit in _STALE.finditer(normalized):
        if not hit[1] or hit[1] != tc.VERSION.partition(".")[0]:
            raise ValueError("stale")


def _key(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def _rules(text):
    """Reconocer la misma acción explícitamente afirmada y negada. No inferir equivalencias."""
    for line in re.split(r"[.!?;\n]+", text):
        action = _key(line)
        negative = re.match(r"^(?:never|must not|do not|don t|should not|nunca|no|jamás) ", action)
        if negative:
            action = action[negative.end():]
        action = re.sub(r"^(?:always|must|should|siempre|debes) ", "", action)
        if action.startswith(("avoid ", "evita ")):
            action = ("use " if action.startswith("avoid ") else "usa ") + re.sub(
                r"^(?:avoid|evita) (?:using |usar )?", "", action)
            negative = True
        if len(action.split()) >= 2:
            yield action, bool(negative)


def conflicts(a: str, b: str) -> bool:
    """Diagnóstico parcial de reglas contrarias, compatible con fichas locales y externas."""
    left = set(_rules(a))
    return any((action, not negative) in left for action, negative in _rules(b))


def _section(text, section, warnings):
    wanted = [_key(x) for x in section.split("›")] if section else []
    if not all(wanted):
        raise ValueError("section")
    headings, lines = [], []
    found = active = 0
    meta = text.split("\n", 1)[0].strip() == "---"
    fence = ""
    for number, raw in enumerate(text.splitlines()):
        line = raw.strip()
        if meta:
            warnings.add("metadata")
            if number and line in {"---", "..."}:
                meta = False
            continue
        if fence:
            if line and set(line) == {fence[0]} and len(line) >= len(fence):
                fence = ""
            continue
        block = re.match(r"^(`{3,}|~{3,})", line)
        if block:
            warnings.add("code")
            fence = block[1]
            continue
        if raw.startswith(("    ", "\t")):
            warnings.add("indent")
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        if heading:
            level = len(heading[1])
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, _key(heading[2])))
            if wanted and [name for _, name in headings[-len(wanted):]] == wanted:
                found += 1
                active = level
            elif level <= active:
                active = 0
        elif line and (not wanted or active):
            lines.append(line)
    if meta or fence:
        raise ValueError("markup")
    if wanted and found != 1:
        raise ValueError("section")
    return lines


def _prose(line, warnings):
    if re.search(r"(?i)://|www\.|\b\w+\.(?:com|io|org|net|dev|gg|ai|md|sh|py|exe)\b|\[|\]|@|\\|/"
                 r"|\blocalhost\b|\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b", line):
        warnings.add("links")
        return ""
    line = re.sub(r"^(?:[-*+•]|[0-9]+[.)])\s+", "", line)
    line = " ".join(re.sub(r"[*`~]", "", line).split())
    if (not re.fullmatch(r"[\w\s.,?!:()'’“”\-–—%+×°¿¡]+", line)
            or privacy19._SOURCE.search(line) or len(_key(line).split()) < 4):
        warnings.add("non_prose")
        return ""
    return line


def extract(raw: bytes, section: str = "", *, expected_license=None) -> dict:
    """Seleccionar prosa breve de un encabezado único («Grupo › Tema») sin cortar frases a la mitad."""
    text = _decode(raw)
    _notice(text, expected_license)
    _audit(text)
    warnings, included, rules = set(), [], set()
    for line in _section(text, section, warnings):
        phrase = _prose(line, warnings)
        if not phrase:
            continue
        for action, negative in _rules(phrase):
            if (action, not negative) in rules:
                raise ValueError("contradiction")
            rules.add((action, negative))
        if phrase not in included and len("\n".join([*included, phrase]).encode()) <= MAX_TEXT:
            included.append(phrase)
        elif phrase not in included:
            warnings.add("truncated")
    if not included:
        raise ValueError("no_prose")
    excerpt = "\n".join(included)
    _audit(excerpt)
    try:
        privacy19.check(tc.ROOT, excerpt)
    except ValueError:
        raise ValueError("private") from None
    return {"text": excerpt, "sha256": sha256(raw).hexdigest(), "warnings": sorted(warnings)}
