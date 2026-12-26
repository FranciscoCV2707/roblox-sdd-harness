"""Política local de salida. Los informes contienen categorías, nunca los valores detectados."""
from collections import Counter
from html import unescape
import os
import re
import unicodedata
from urllib.parse import unquote

from . import gameplan as gp, parts16, rebirthxml

_PATTERNS = {
    "credential": r"""\b(?:[\w]*api[-_ ]?key|(?:access|refresh|auth)[-_ ]?token|(?:[a-z]+_)?secret|password|passwd|contrase[nñ]a|clave|authorization|x-api-key)["']?\s*[:=]\s*(?:["'][^"'\r\n]+|[a-z0-9_./+~-]{3,})""",
    "token-value": r"""\btoken["']?\s*[:=]\s*["']?[a-z0-9_./+~-]{8,}""",
    "token": r"\b(?:bearer\s+[\w.~-]{5,}|(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-)[\w-]{8,}|AKIA[A-Z0-9]{16}|eyJ[\w-]+\.[\w-]+\.[\w-]+)",
    "signed-url": r"[?&](?:signature|sig|token|access_token|key|x-amz-signature|x-goog-signature)=",
    "url-login": r"\b(?:https?|ftp|postgres(?:ql)?|mysql|redis)://[^/\s:]+:[^/\s]+@",
    "cookie": r"\.ROBLOSECURITY|_\|WARNING:-DO-NOT-SHARE-THIS",
    "private-key": r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
    "webhook": r"(?:discord(?:app)?\.com/api/(?:v\d+/)?webhooks/|hooks\.slack\.com/services/)",
    "email": r"[\w.+-]{1,64}@[\w.-]{1,200}\.[a-z]{2,24}\b",
    "user-id": r"""\buser[-_ ]?id["']?\s*[:=]\s*["']?[0-9]{3,}""",
    "personal-data": r"\b(?:phone|telefono|teléfono|celular|curp|rfc)\s*[:=]\s*['\"+ ]*[a-z0-9-]{5,}",
}
_SECRETS = {k: re.compile(pattern, re.I) for k, pattern in _PATTERNS.items()}
# En StringValue la etiqueta y el valor se guardan como propiedades separadas.
_CREDENTIAL_NAME = re.compile(
    r"(?:apikey|accesstoken|authtoken|refreshtoken|apitoken|bottoken|sessiontoken|privatekey|"
    r"accesskey|authorization|secret|password|passwd|contrase[nñ]a|claveprivada|roblosecurity|webhook)$"
    r"|^(?:token|clave|credential|credencial)$"
)
# Para instrucciones de salida, tampoco se admiten referencias indirectas a documentos externos.
_LINK = re.compile(r"(?:https?|file|rbxassetid|ftp)://|(?:^|\s)(?:www\.|[a-z]:[\\/]|/(?:home|Users)/)", re.I)
_SOURCE = re.compile(r"\b(?:local\s+(?:function\s+)?[a-z_][\w]*\s*(?:=|\()|game\s*:\s*getservice\s*\("
                     r"|function\s+[\w.:]+\s*\(|return\s*\{|require\s*\(|serverstorage\b|serverscriptservice\.)", re.I)
_IP = re.compile(r"rules|mechanic|mec[aá]nica|balance|econom[ií]a|payout|reward|progress|datastore|profilestore|monetiz|inventor|anti[-_]?cheat", re.I)
_MARK = re.compile(r"@(?:private|confidential|privado)|\b(?:confidential|confidencial|secreto comercial)\b", re.I)


def _norm(s):
    return unicodedata.normalize("NFKC", s).casefold()


def policy(root):
    """Ambas capas se acumulan. Un archivo mal formado obliga a corregir la configuración."""
    confidential = os.getenv("RBX_CONFIDENTIAL", "0").strip().lower() not in ("", "0", "false", "no")
    paths, terms = set(), set()
    for rel in ("privacy.json", ".agent-team/privacy.json"):
        path = gp.local(root, rel)
        if not path.exists():
            continue
        try:
            if not path.is_file() or path.stat().st_size > 65536:
                raise ValueError
            doc = gp.read(path)
            if (not isinstance(doc, dict) or not doc or set(doc) - {"confidential", "protected_paths", "protected_terms"}
                    or type(doc.get("confidential", False)) is not bool):
                raise ValueError
            confidential |= doc.get("confidential", False)
            for key, output in (("protected_paths", paths), ("protected_terms", terms)):
                entries = doc.get(key, [])
                if (not isinstance(entries, list) or len(entries) > 100 or
                        any(not isinstance(x, str) or not x.isprintable() or not x.strip()
                            or len(x) > 1024 or x.strip() != x for x in entries)):
                    raise ValueError
                if key == "protected_paths" and any("\\" in x or any(p in ("", ".", "..") for p in x.split("/"))
                                                    for x in entries):
                    raise ValueError
                output.update(_norm(x) for x in entries)
        except (OSError, ValueError, RecursionError):
            raise ValueError("Política de privacidad inválida. Revisa " + rel) from None
    return confidential, paths, terms


def allow(root):
    if policy(root)[0]:
        raise ValueError("Proyecto confidencial. Las operaciones externas están desactivadas.")


def _find(text):
    return {name for name, pattern in _SECRETS.items() if pattern.search(text)}


def check(root, *strings, allow_public_links=False, template=False):
    """Revisar el texto final, incluidas referencias y criterios SDD, antes de reservar o conectar."""
    _, paths, terms = policy(root)
    for value in strings:
        text = _norm(unescape(unquote(value)))
        if not (template or allow_public_links) and _SOURCE.search(text):
            raise ValueError("Usa un objetivo en lenguaje natural sin código de implementación.")
        if (_find(text) or _MARK.search(text) or (_LINK.search(text) and not allow_public_links)
                or any(x in text for x in terms | paths)):
            raise ValueError("Salida bloqueada. Revisa secretos, datos personales, enlaces y términos protegidos.")


def agent(root, prompt, *, workspace=False):
    """Los agentes interactivos pueden leer archivos fuera del mensaje. No se pueden aislar por pieza."""
    allow(root)
    if workspace and any(policy(root)[1:]):
        raise ValueError("El agente tendría acceso a archivos protegidos. Usa un proyecto aislado.")
    check(root, prompt, allow_public_links=True)


def restricted(path, paths):
    key = _norm(path) + "/"
    return any(key.startswith(p + "/") or (p + "/").startswith(key) for p in paths)


def report(root, raw, components=None):
    """Clasificar la copia local sin entregar código, datos ni nombres de instancias en el informe."""
    place = parts16._Place(raw)
    confidential, paths, terms = policy(root)
    counts, reasons, findings, marked = Counter(), {}, set(), set()
    for item in reversed(place.keys):
        path = place.keys[item]
        kind, label, props = rebirthxml._item(item)
        text = _norm("\n".join(t for prop in props.values() for t in prop.itertext()))
        marks = set()
        if kind in rebirthxml.SCRIPTS:
            marks.add("code")
        if path.split("/")[0] in ("ServerStorage", "ServerScriptService") or kind in parts16.PROTECTED:
            marks.add("server-or-channel")
        if _IP.search(path) or _IP.search(text):
            marks.add("mechanics")
        if restricted(path, paths) or _MARK.search(text) or any(t in text for t in terms):
            marks.add("protected")
            if _MARK.search(text):
                marked.add(path)
        hits = _find(text)
        if kind == "StringValue" and "Value" in props:
            key = "".join(char for char in _norm(label) if char.isalnum())
            if _CREDENTIAL_NAME.search(key) and "".join(props["Value"].itertext()).strip():
                hits.add("credential")
        if hits:
            marks.add("secret")
            findings |= hits
        counts.update(marks)
        for child in item.findall("Item"):
            marks.update(reasons[place.keys[child]])
        reasons[path] = marks
    rows = {}
    for key, row in (components or {}).items():
        marks = set(reasons.get(row["path"], ()))
        if (row.get("keep") or restricted(row["path"], paths)
                or any((row["path"] + "/").startswith(p + "/") for p in marked)):
            marks.add("protected")
        if confidential:
            marks.add("confidential")
        blocked = bool(findings or marks & {"confidential", "protected"})
        rows[key] = dict(classification="confidential" if marks else "visual", reasons=sorted(marks),
                         export="blocked" if blocked else "isolated-template")
    return dict(confidential=confidential, sensitive_counts=dict(counts), components=rows,
                secret_findings=sorted(findings), sent=False)
