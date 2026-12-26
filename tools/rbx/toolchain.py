"""Bootstrap opt-in. Download from upstream and compare release hashes before extraction."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path

from . import meter14

ROOT = Path(__file__).resolve().parents[2]
VERSION = "18.0.0"


def cache_path():
    # A linked Git worktree can read its primary checkout's pinned downloads.
    if (ROOT / ".git").is_file() and not (ROOT / ".rbx").exists() and shutil.which("git"):
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                cwd=ROOT, stdout=subprocess.PIPE, text=True, timeout=10)
        if common.returncode == 0:
            shared = Path(common.stdout.strip()).parent / ".rbx"
            if shared.is_dir():
                return shared
    return ROOT / ".rbx"


def host_key():
    arch = platform.machine().lower()
    if arch in ("amd64", "x86_64"):
        arch = "x86_64"
    return platform.system().lower() + "-" + arch


CACHE = cache_path() / host_key()
LOCK = json.loads(Path(__file__).with_name("tools.lock.json").read_text(encoding="utf-8"))
TYPES = "globalTypes.d.luau"
BINARIES = [key for key in LOCK if key != TYPES]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def executable(name):
    return name + (".exe" if os.name == "nt" else "")


def fetch(item):
    url = item["url"]
    if not url.startswith(("https://github.com/", "https://raw.githubusercontent.com/")):
        raise ValueError("Origen inesperado en el manifiesto")
    print("Descargando", url, flush=True)
    with urllib.request.urlopen(url, timeout=75) as response:
        data = response.read(96 * 1024 * 1024)
    if sha(data) != item["sha256"]:
        raise ValueError(f"El SHA-256 no coincide. Se descartó {url}")
    return data


def unpack(data, filename):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = [m for m in archive.infolist() if m.filename.split("/")[-1] == filename]
        if len(members) != 1 or members[0].file_size > 192 * 1024 * 1024:
            raise ValueError(f"Archivo inesperado para {filename}")
        return archive.read(members[0])


def setup(types_only=False):
    if CACHE.parent.parent != ROOT:
        raise ValueError("Ejecuta setup en la copia principal, donde se guardan las herramientas.")
    system = platform.system()
    if not types_only and (
        platform.machine().lower() not in ("x86_64", "amd64")
        or system not in ("Linux", "Windows", "Darwin")
    ):
        raise ValueError("Instala los binarios nativos en PATH y usa setup --types-only.")
    for name, item in LOCK.items():
        if name == TYPES:
            if not types_ready():
                old = CACHE.parent / TYPES
                data = old.read_bytes() if old.is_file() else b""
                write(CACHE / TYPES, data if sha(data) == item["sha256"] else fetch(item))
        elif not types_only:
            asset = item["platforms"][system]
            archive = CACHE / "downloads" / (name + ".zip")
            if not archive.is_file() or sha(archive.read_bytes()) != asset["sha256"]:
                legacy = CACHE.parent / "downloads" / archive.name
                data = legacy.read_bytes() if legacy.is_file() else b""
                write(archive, data if sha(data) == asset["sha256"] else fetch(asset))
            target = CACHE / "bin" / executable(name)
            binary = unpack(archive.read_bytes(), target.name)
            if not target.is_file() or target.read_bytes() != binary:
                write(target, binary)
            target.chmod(0o755)
            need(name)
            print("OK", name, item["version"])
    print("Tipos de Roblox verificados.")


def types_ready():
    path = CACHE / TYPES
    return path.is_file() and sha(path.read_bytes()) == LOCK[TYPES]["sha256"]


# Cache only derived hashes and successful version probes. Check both file
# contents on every lookup, including replacements with preserved timestamps.
_guard = threading.Lock()


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(512 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@lru_cache(maxsize=32)
def _expected(archive, expected, filename):
    data = archive.read_bytes()
    if sha(data) != expected:
        raise ValueError("Cambió el archivo durante la validación.")
    return sha(unpack(data, filename))


def _resolve(name):
    own = CACHE / "bin" / executable(name)
    if own.is_file():
        item = LOCK[name]["platforms"].get(platform.system())
        archive = CACHE / "downloads" / (name + ".zip")
        if not item or not archive.is_file() or file_sha(archive) != item["sha256"]:
            raise ValueError(f"Falta archivo verificado de {name}. Repite setup.")
        digest = file_sha(own)
        with _guard:
            if _expected(archive, item["sha256"], own.name) != digest:
                raise ValueError(f"Binario alterado para {name}. Repite setup.")
        return str(own), digest
    return shutil.which(name), None


def resolve(name):
    return _resolve(name)[0]


@lru_cache(maxsize=32)
def _check_version(name, path, version, digest):
    text = subprocess.check_output([path, "--version"], text=True, timeout=15, cwd=ROOT)
    if not re.search(r"(?<![\d.])" + re.escape(version) + r"(?![\d.])", text):
        raise ValueError(f"{name} requiere {version}. Repite setup.")


def need(name):
    path, digest = _resolve(name)
    if not path:
        raise ValueError(f"Falta {name}. Ejecuta python harness.py setup.")
    with _guard:
        # PATH may contain a shim whose target changes independently of its file.
        probe = _check_version if digest else _check_version.__wrapped__
        probe(name, path, LOCK[name]["version"], digest)
    return path


def run(name, *args, capture=False, capture_errors=False, timeout=120):
    from .perf14 import workers
    if name == "selene" and "--num-threads" not in args:
        args = ("--num-threads", str(workers()), *args)
    return meter14.run(
        [need(name), *args], cwd=ROOT, check=True, timeout=timeout,
        text=True, encoding="utf-8", stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture_errors else None,
    ).stdout
