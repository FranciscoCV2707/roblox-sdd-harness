"""Registro local de referencias públicas. Sin modelos, descargas implícitas por tema ni scripts."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from threading import Event
import time

from . import catalog, catalog29, fetch31, gameplan as gp, jobqueue, points30, privacy19, toolchain as tc

FORMAT = 1
ROOT = ".agent-team/knowledge31/"


def _key(ref):
    return ref.get("repo_actual", ref["repo"]), ref["revision"], ref["licencia"]


def _path(ref, filename):
    return ("" if ref["path"] == "." else ref["path"] + "/") + filename


@lru_cache(maxsize=1)
def _catalog():
    # Un documento puede resolver varios puntos. La selección del juego nunca sale a la red.
    refs = catalog29.index()
    books = defaultdict(lambda: defaultdict(set))
    links = {}
    for name, ref in refs.items():
        if catalog29.allowed(ref, automatic=True):
            books[_key(ref)][_path(ref, "SKILL.md")].add("")
    for pid, point in points30.index().items():
        ref = refs.get(point["skill"])
        if catalog29.allowed(ref, automatic=True):
            path = _path(ref, point["archivo"])
            section = point["seccion"] or ""
            books[_key(ref)][path].add(section)
            links[point["skill"], pid] = (path, section)
    return refs, books, links


def _location(key):
    return gp.local(tc.ROOT, ROOT + gp.digest([FORMAT, *key]) + ".json")


def _save(key, data):
    record = dict(data=data, digest=gp.digest([key, data]))
    tc.write(_location(key), gp.encode(record).encode())


def _load(key):
    path = _location(key)
    if not path.exists():
        return None
    try:
        if path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError
        record = gp.read(path)
        data = record["data"]
        if (record["digest"] != gp.digest([key, data]) or not isinstance(data, dict)
                or data.get("status") not in ("verified", "quarantine")):
            raise ValueError
        return data
    except (OSError, TypeError, KeyError, ValueError, RecursionError):
        return dict(status="corrupt")


def _valid(key, record):
    if record.get("status") != "verified":
        return False
    try:
        license_text = record["notice"].encode()
        return (record["sha256"] == tc.sha(license_text) and record["path"] in fetch31.LICENSE_PATHS
                and fetch31.license_id(license_text) == key[2])
    except (KeyError, ValueError, AttributeError):
        return False


def _license(group, read):
    for path in fetch31.LICENSE_PATHS:
        try:
            raw = read(path)
        except ValueError as exc:
            if str(exc) == "not_found":
                continue
            raise
        if fetch31.license_id(raw) != group[2]:
            raise ValueError("license")
        return dict(status="verified", path=path, notice=raw.decode("utf-8"), sha256=tc.sha(raw))
    raise ValueError("license_missing")


def _document(raw, sections, expected_license):
    # La fuente completa no se almacena. Si el analizador rechaza el documento no queda texto.
    digest = tc.sha(raw)
    extracts = {}
    for section in sorted(sections):
        try:
            result = fetch31.extract(raw, section, expected_license=expected_license)
            text = result["text"]
            if digest != result["sha256"] or len(text.encode()) > fetch31.MAX_TEXT:
                raise ValueError("integrity")
            extracts[section] = dict(status="verified", text=text, warnings=result["warnings"])
        except ValueError as exc:
            extracts[section] = dict(status="quarantine", reason=str(exc)[:48])
    return dict(sha256=digest, sections=extracts,
                status="verified" if any(x["status"] == "verified" for x in extracts.values()) else "quarantine")


def _sync_group(group, paths, retry, stop, deadline):
    repo, revision, _ = group
    counts = Counter()

    def read(path):
        if stop.is_set() or time.monotonic() > deadline:
            raise ValueError("deferred")
        counts["requests"] += 1
        try:
            return fetch31.fetch(repo, revision, path)
        except ValueError as exc:
            if str(exc) in ("network", "offline"):
                stop.set()
            raise

    def obtain(key, create):
        prior = _load(key)
        if prior and not (retry and prior.get("status") != "verified"):
            counts["cached"] += 1
            return prior
        try:
            result = create()
        except (ValueError, OSError) as exc:
            if isinstance(exc, OSError) or str(exc) in ("deferred", "network", "offline"):
                counts["deferred"] += 1
                return {}
            result = dict(status="quarantine", reason=str(exc)[:48])
        _save(key, result)
        return result

    try:
        license_info = obtain(group, lambda: _license(group, read))
        if _valid(group, license_info):
            for path, sections in paths.items():
                key = (*group, path, sorted(sections))
                obtain(key, lambda: _document(read(path), sections, group[2]))
    except (OSError, ValueError):
        counts["unavailable"] += 1
    return counts


def sync(*, retry=False):
    """Solo setup y game knowledge --sync sincronizan los documentos públicos fijados."""
    totals = Counter(requests=0, cached=0, deferred=0)
    if not catalog.offline():
        try:
            privacy19.allow(tc.ROOT)
        except ValueError:
            return dict(totals, offline=True)
        _, books, _ = _catalog()
        stop = Event()
        deadline = time.monotonic() + 180
        with jobqueue.exclusive("knowledge31.lock"), ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(_sync_group, group, paths, retry, stop, deadline)
                    for group, paths in books.items()]
            for job in jobs:
                totals.update(job.result())
        return dict(totals, offline=stop.is_set())
    return dict(totals, offline=True)


class Registry:
    """Instantánea de lectura por plan. Las fichas propias funcionan aunque falte el almacén."""
    def __init__(self):
        self.refs, self.books, self.links = _catalog()
        self.records = {}

    def read(self, key):
        marker = gp.digest(key)
        if marker not in self.records:
            try:
                self.records[marker] = _load(key) or dict(status="pending")
            except (OSError, ValueError):
                self.records[marker] = dict(status="unavailable")
        return self.records[marker]

    def lookup(self, name, point=""):
        ref = self.refs[name]
        if not catalog29.allowed(ref, automatic=True):
            return dict(status="explicit" if catalog29.allowed(ref) else "blocked")
        group = _key(ref)
        license_info = self.read(group)
        if not _valid(group, license_info):
            return dict(status="quarantine" if license_info.get("status") == "verified"
                        else license_info.get("status", "corrupt"), reason=license_info.get("reason", "license"))
        path, section = self.links.get((name, point), (_path(ref, "SKILL.md"), ""))
        key = (*group, path, sorted(self.books[group][path]))
        doc = self.read(key)
        if doc.get("status") != "verified":
            detail = doc.get("sections", {})
            cause = detail.get(section) if isinstance(detail, dict) else None
            return dict(status=doc.get("status", "corrupt"),
                        reason=cause.get("reason") if isinstance(cause, dict) else doc.get("reason", "document"))
        sections = doc.get("sections")
        if not isinstance(sections, dict) or not isinstance(sections.get(section), dict):
            return dict(status="corrupt", reason="cache")
        part = sections[section]
        if part.get("status") != "verified":
            return dict(status="quarantine", reason=part.get("reason", "section"))
        try:
            # Volver a filtrar incluso un fragmento almacenado. Nunca usar datos libres como rutas.
            text = part["text"]
            if fetch31.extract(text.encode(), expected_license=ref["licencia"])["text"] != text:
                raise ValueError
            privacy19.check(tc.ROOT, text, template=True)
            return dict(status="verified", text=text, path=path, section=section,
                        sha256=doc["sha256"], revision=ref["revision"], license_sha256=license_info["sha256"])
        except (ValueError, AttributeError, KeyError):
            return dict(status="quarantine", reason="filter")

    def documents(self):
        """Todas las rutas fijadas, incluidas las referencias secundarias. Sin cuerpos ni rutas locales."""
        files, sections = Counter(), Counter()
        for group, paths in self.books.items():
            license_info = self.read(group)
            ok = _valid(group, license_info)
            for path, requested in paths.items():
                if not ok:
                    files["no_license"] += 1
                    sections["no_license"] += len(requested)
                    continue
                data = self.read((*group, path, sorted(requested)))
                files[data["status"]] += 1
                parts = data.get("sections", {})
                for heading in requested:
                    part = parts.get(heading) if isinstance(parts, dict) else None
                    sections[part.get("status", "corrupt") if isinstance(part, dict) else data["status"]] += 1
        return dict(files=dict(files), sections=dict(sections))

    def inventory(self):
        rows = {}
        for name, ref in self.refs.items():
            result = self.lookup(name)
            rows[name] = dict(area=ref["area"], license=ref["licencia"], local=True,
                              **{k: v for k, v in result.items() if k != "text"})
        return rows
