"""Descubrimiento de metadatos públicos. Nunca instala ni lee el cuerpo de una skill."""

from contextlib import ExitStack
import http.client
import json
from pathlib import Path
import re
import threading
import time
import urllib.request

from .toolchain import write

# La única entrada al URL sale de esta tabla. Varios oficios comparten una petición.
# Los primeros términos son más específicos. Se comparan palabras completas.
_SEARCH = {
    "luau": ("roblox", ("luau", "rojo", "tooling", "architecture")),
    "studio": ("roblox", ("studio", "tooling", "workflow", "mcp")),
    "modelado": ("blender", ("modeling", "geometry", "retopology", "export", "hardsurface")),
    "materiales": ("blender", ("materials", "pbr", "texturing", "texture", "uv")),
    "audio": ("roblox", ("audio", "music", "sound", "sfx")),
    "animacion": ("roblox", ("animation", "vfx", "characters", "rigging")),
    "ui": ("roblox", ("ui", "gui", "hud", "input", "camera")),
    "economia": ("roblox", ("economy", "tycoon", "simulator")),
    "red": ("roblox", ("networking", "multiplayer", "replication", "remotes")),
    "datos": ("roblox", ("datastores", "datastore", "data", "persistence")),
    "seguridad": ("roblox", ("security", "validation", "anticheat")),
    "pruebas": ("roblox", ("testing", "tests", "testez", "review", "tooling")),
    "rendimiento": ("roblox", ("performance", "optimization", "profiling")),
    "programacion": ("python", ("design", "style", "safety", "structure", "patterns")),
}
TOPICS = tuple(_SEARCH)
TTL = 7 * 24 * 3600
RETRY = 600
BRIEF_SECONDS = 5
REFRESH_SECONDS = 12
_LIMIT = 65536
_REPO = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,98}")
_NAME = re.compile(r"[a-z][a-z0-9-]{1,49}")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _metadata(items):
    """Lista blanca compartida por la red y la caché. Se descartan texto y enlaces libres."""
    if not isinstance(items, list):
        raise ValueError("Catálogo inválido")
    safe = {}
    for item in items[:64]:
        if not isinstance(item, dict):
            continue
        name, source, n = (item.get(k) for k in ("skillId", "source", "installs"))
        if (isinstance(name, str) and _NAME.fullmatch(name)
                and isinstance(source, str) and _REPO.fullmatch(source)
                and type(n) is int and 0 <= n <= 10**12):
            key = (source.lower(), name)
            if n > safe.get(key, {}).get("installs", -1):
                safe[key] = {"skillId": name, "source": source, "installs": n}
    if items and not safe:
        raise ValueError("Catálogo sin entradas válidas")
    return list(safe.values())


def _fetch(term, timeout):
    url = "https://skills.sh/api/search?q=" + term + "&limit=64"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
        data = response.read(_LIMIT + 1)
        if response.status != 200 or len(data) > _LIMIT:
            raise ValueError("Respuesta inesperada")
    value = json.loads(data)
    if not isinstance(value, dict) or value.get("query") != term:
        raise ValueError("Consulta inesperada")
    return _metadata(value.get("skills"))


def _rank(topic, items):
    """Puntaje de afinidad, no de confianza. Los installs solo desempatan términos similares."""
    term, keywords = _SEARCH[topic]
    result = []
    for row in items:
        name, source, n = row["skillId"], row["source"], row["installs"]
        words = set(name.split("-"))
        if term not in words:
            continue
        for index, keyword in enumerate(keywords):
            if keyword in words:
                result.append(dict(name=name, source=source, url="https://github.com/" + source,
                                   score=91 - 10 * index + min(9, n.bit_length() // 2), installs=n))
                break
    return sorted(result, key=lambda x: (-x["score"], -x["installs"], x["source"], x["name"]))[:3]


def _read(path, now):
    try:
        if path.is_symlink() or not path.is_file():
            return 0, 0, []
        with path.open("rb") as stream:
            raw = stream.read(_LIMIT + 1)
        if len(raw) <= _LIMIT:
            value = json.loads(raw)
            stamp, failure = value["stamp"], value["failure"]
            if all(type(t) is int and 0 <= t <= now for t in (stamp, failure)):
                return stamp, failure, _metadata(value["items"])
    except (OSError, TypeError, KeyError, ValueError, RecursionError):
        pass
    return 0, 0, []


def _release(lock):
    try:
        lock.unlink(missing_ok=True)
    except OSError:
        pass


def _query(term, seconds, replies):
    # Solo la hebra principal escribe en disco, incluso si DNS tarda más que el plazo.
    try:
        replies[term] = _fetch(term, seconds)
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        pass


def discover(topics, cache_dir, *, refresh=False, offline=False):
    """Un resultado por especialidad conocida. offline prevalece sobre refresh.

    fresh y cached indican éxito. Ante desconexión, error o búsqueda concurrente
    se ofrece stale si hay una respuesta anterior, u offline, error o busy sin datos.
    """
    topics = list(dict.fromkeys(t for t in topics if t in _SEARCH))
    cache = Path(cache_dir) / "skills-sh-v1"
    seconds = REFRESH_SECONDS if refresh else BRIEF_SECONDS
    deadline = time.monotonic() + seconds
    now = int(time.time())
    results, replies, pending = {}, {}, {}
    with ExitStack() as cleanup:
        for term in dict.fromkeys(_SEARCH[t][0] for t in topics):
            if cache.is_symlink() or cache.parent.is_symlink():
                results[term] = ("error", [])
                continue
            path = cache / (term + ".json")
            stamp, failure, items = _read(path, now)
            if stamp and now - stamp < (TTL if items else RETRY) and (offline or not refresh):
                results[term] = ("cached", items)
                continue
            if offline or (not refresh and failure and now - failure < RETRY):
                status = "offline" if offline else "error"
                results[term] = ("stale" if stamp else status, items)
                continue
            lock = path.with_suffix(".lock")
            try:
                cache.mkdir(parents=True, exist_ok=True)
                if lock.is_file() and now - lock.stat().st_mtime > 60:
                    lock.unlink(missing_ok=True)
                lock.touch(exist_ok=False)
                cleanup.callback(_release, lock)
                if not refresh:
                    # Otra sesión pudo terminar entre la primera lectura y el bloqueo.
                    current, failed, rows = _read(path, int(time.time()))
                    if current != stamp or failed != failure:
                        status = ("stale" if current else "error") if failed else "cached"
                        results[term] = (status, rows)
                        continue
                worker = threading.Thread(target=_query, args=(term, seconds, replies), daemon=True)
                worker.start()
                pending[term] = worker, path, stamp, items
            except FileExistsError:
                results[term] = ("stale" if stamp else "busy", items)
            except (OSError, RuntimeError):
                results[term] = ("stale" if stamp else "error", items)
        for term, (worker, path, stamp, items) in pending.items():
            worker.join(max(0, deadline - time.monotonic()))
            failure = int(time.time())
            if term in replies:
                items, stamp, failure = replies[term], failure, 0
                results[term] = ("fresh", items)
            else:
                results[term] = ("stale" if stamp else "error", items)
            try:
                write(path, json.dumps(dict(stamp=stamp, failure=failure, items=items)).encode())
            except OSError:
                pass
    output = []
    for topic in topics:
        status, rows = results[_SEARCH[topic][0]]
        output.append(dict(topic=topic, status=status, candidates=_rank(topic, rows)))
    return output
