"""Fuentes permitidas. Solo se consultan índices públicos sin enviar el texto del juego."""
import json
import os
from pathlib import Path
import re
import time
import unicodedata
import urllib.parse
import urllib.request

from . import toolchain as tc

CC0 = "CC0-1.0"
PH = "Poly Haven"
ACG = "ambientCG"
PAGES = {PH: "https://polyhaven.com/a/", ACG: "https://ambientcg.com/a/"}
LICENSES = {PH: "https://polyhaven.com/license", ACG: "https://docs.ambientcg.com/license/"}
ID = re.compile(r"[a-zA-Z0-9_-]{1,90}")
API = {PH: "https://api.polyhaven.com/assets?t=models",
       ACG: "https://ambientcg.com/api/v3/assets?type=3d-model&limit=100&include=tags"}
CACHE = tc.ROOT / ".harness-cache" / "catalog"
MAX = 48 * 1024 * 1024
CURATED = [
    ("server-rack-42u", "Rack de servidores 42U", "rack server gabinete servidor", "Innerscene",
     "https://www.innerscene.com/tools/library/3d-parts/server-rack-42u-600-x-1200-mm-e7dc881a"),
    ("server-2u", "Servidor 2U", "server datacenter rack", "Innerscene",
     "https://www.innerscene.com/tools/library/3d-parts/2u-rack-server-33db6db8"),
    ("monitor", "Monitor LCD", "pc screen computadora", "Kenney", "https://poly.pizza/m/V5Qo141OcB"),
    ("keyboard", "Teclado", "pc keyboard computadora", "Kenney", "https://poly.pizza/m/vsqTUPFSw6"),
    ("desk", "Escritorio", "desk mesa ciber", "Quaternius", "https://poly.pizza/m/V86Go2rlnq"),
    ("computer", "Computadora", "computer pc gaming", "CreativeTrio", "https://poly.pizza/m/7KNoiQlSxi"),
    ("terminal", "Terminal futurista", "computer pc sci-fi", "Quaternius", "https://poly.pizza/m/emxvTSMKnt"),
    ("furniture", "Ultimate Furniture Pack", "muebles silla mesa", "Quaternius",
     "https://quaternius.com/packs/ultimatefurniture.html"),
    ("interior", "Ultimate House Interior Pack", "muebles interiores puertas", "Quaternius",
     "https://quaternius.com/packs/ultimatehomeinterior.html"),
]


def offline():
    return any(os.environ.get(k, "").lower() in ("1", "true", "yes")
               for k in ("RBX_ASSETS_OFFLINE", "RBX_SKILLS_OFFLINE"))


def policy(license_id):
    if license_id == CC0:
        return "candidate"
    if license_id in {"PDM-1.0", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-SA-4.0", "CC-BY-SA-3.0"}:
        return "review"
    return "blocked"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirección de catálogo no permitida")


def get(url, limit):
    if offline():
        raise ValueError("Modo sin conexión activo")
    host = urllib.parse.urlsplit(url)
    if host.scheme != "https" or host.netloc not in {"api.polyhaven.com", "dl.polyhaven.org", "ambientcg.com"}:
        raise ValueError("Servidor fuera de la lista de fuentes")
    req = urllib.request.Request(url, headers={"User-Agent": f"RobloxSDDHarness/{tc.VERSION} (asset browser)"})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=15) as response:
        data = response.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("Descarga vacía o demasiado grande")
    return data


def online_entry(provider, key, row):
    if not ID.fullmatch(key):
        raise ValueError("ID externo inválido")
    prefix = "ph-" if provider == PH else "acg-"
    author = ", ".join(row.get("authors", {})) or provider
    count = row.get("polycount")
    return dict(id=prefix + key, name=str(row.get("name", key))[:110], author=author[:200],
                source=PAGES[provider] + key, evidence=LICENSES[provider], provider=provider,
                tags=" ".join(row.get("tags", []) + row.get("categories", []))[:520],
                low_poly=count <= 3000 if type(count) is int and count > 0 else None,
                license=CC0, method="api" if provider == PH else "manual", kind="model")


def remote(provider, refresh=False):
    path = CACHE / ("ph.json" if provider == PH else "ambient.json")
    warning = None
    if refresh and not offline() and (not path.is_file() or time.time() - path.stat().st_mtime >= 86400):
        try:
            blob = get(API[provider], 5_000_000)
            parse(provider, blob)
            tc.write(path, blob)
        except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
            warning = f"{provider} · sin actualización ({type(exc).__name__})"
    if not path.is_file():
        return [], warning
    try:
        if path.is_symlink() or path.stat().st_size > 5_000_000:
            raise ValueError()
        return parse(provider, path.read_bytes()), warning
    except (ValueError, KeyError, OSError, TypeError, AttributeError):
        return [], f"{provider} · índice inválido"


def parse(provider, data):
    def compatible(row):
        # Una excepción por ficha prevalece sobre la licencia general del sitio.
        return all(row[k] in (CC0, "CC0", "https://creativecommons.org/publicdomain/zero/1.0/")
                   for k in ("license", "licenseId", "license_url", "licenseUrl") if k in row)
    rows = json.loads(data)
    if provider == PH:
        return [online_entry(PH, k, v) for k, v in rows.items() if v.get("type") == 2 and compatible(v)]
    return [online_entry(ACG, row["id"], row) for row in rows["assets"] if compatible(row)]


def curated():
    for key, name, tags, author, url in CURATED:
        yield dict(id=key, name=name, tags=tags, author=author, source=url, evidence=url,
                   provider=urllib.parse.urlsplit(url).hostname, kind="model", license=CC0,
                   low_poly=True if 'poly.pizza/' in url else None, method="manual")


def index(refresh=False):
    from . import media
    rows, warnings = [*curated(), *media.entries()], []
    for provider in API:
        extra, warning = remote(provider, refresh)
        rows.extend(extra)
        if warning:
            warnings.append(warning)
    return {r["id"]: r for r in rows if policy(r["license"]) == "candidate"}, warnings


def words(value):
    text = unicodedata.normalize("NFKD", value.casefold()).encode("ascii", "ignore").decode()
    return set(re.findall(r"[a-z0-9]+", text)) - {"el", "de", "para", "la", "un", "una", "3d"}


def search(query, rows, low=False, limit=8):
    terms = words(query)
    results = []
    for r in rows:
        if policy(r["license"]) != "candidate" or low and r["low_poly"] is not True:
            continue
        main = words(r["id"] + " " + r["name"])
        score = 3 * len(main & terms) + len(words(r["tags"]) & terms)
        if score or not terms:
            results.append((-score, r["id"], r))
    return [r for _, _, r in sorted(results)[:limit]]
