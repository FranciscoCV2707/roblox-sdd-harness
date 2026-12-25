"""Bootstrap opt-in. Download from upstream and compare release hashes before extraction."""
from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "10.3.0"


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


def resolve(name):
    own = CACHE / "bin" / executable(name)
    if own.is_file():
        item = LOCK[name]["platforms"].get(platform.system())
        archive = CACHE / "downloads" / (name + ".zip")
        if not item or not archive.is_file() or sha(archive.read_bytes()) != item["sha256"]:
            raise ValueError(f"Falta archivo verificado de {name}. Repite setup.")
        if unpack(archive.read_bytes(), own.name) != own.read_bytes():
            raise ValueError(f"Binario alterado para {name}. Repite setup.")
        return str(own)
    return shutil.which(name)


def need(name):
    path = resolve(name)
    if not path:
        raise ValueError(f"Falta {name}. Ejecuta python harness.py setup.")
    text = subprocess.check_output([path, "--version"], text=True, timeout=15, cwd=ROOT)
    version = LOCK[name]["version"]
    if not re.search(r"(?<![\d.])" + re.escape(version) + r"(?![\d.])", text):
        raise ValueError(f"{name} requiere {version}. Repite setup.")
    return path


def run(name, *args, capture=False, capture_errors=False, timeout=120):
    return subprocess.run(
        [need(name), *args], cwd=ROOT, check=True, timeout=timeout,
        text=True, encoding="utf-8", stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture_errors else None,
    ).stdout
