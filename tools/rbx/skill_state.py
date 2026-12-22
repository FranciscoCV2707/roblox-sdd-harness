"""Registro local por tarea compartido entre worktrees de un mismo proyecto."""
import json
from pathlib import Path
import re
import subprocess
import time

from . import toolchain as tc

AGENTS = ("claude", "codex", "opencode", "antigravity")
SENSITIVE = re.compile(
    r"(?i)\.env\b|\.ssh\b|private key|(?:api[ _-]?key|token|secret|contrase[nñ]a|password)\s*[:=]"
    r"|\b(?:contrase[nñ]a|secreto|clave(?: privada)?|authorization|credencial|password|secret|api key|token)\b"
    r"|bearer\s+|[a-z0-9_-]{32,}|(?:gh[pousr]_|github_pat_|sk-)[a-z0-9_-]{8,}"
)


def directory(root=tc.ROOT):
    base = root
    if (root / ".git").is_file():
        info = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                              cwd=root, capture_output=True, text=True, timeout=5, check=True)
        base = Path(info.stdout.strip()).parent
    cache = base / ".harness-cache" / "roblox-skills"
    if cache.resolve() != cache:
        raise ValueError("Revisa los enlaces en .harness-cache.")
    return cache


def feature_hash(row):
    # El directorio separa los repositorios. La huella cambia si varía el alcance de la tarea.
    keys = ("id", "external_id", "name", "description", "acceptance_criteria", "files_affected", "depends_on")
    return tc.sha(json.dumps([row.get(k) for k in keys], sort_keys=True).encode())


def valid(note):
    return (isinstance(note, str) and 1 <= len(note) <= 280 and note.strip() and
            note.isprintable() and not SENSITIVE.search(note))


def handoff(folder, row, agent, note):
    if agent not in AGENTS or not valid(note):
        raise ValueError("Usa un apunte de 1 a 280 caracteres en una línea, sin secretos ni claves.")
    path = folder / f"{feature_hash(row)}-{agent}.json"
    tc.write(path, json.dumps({"time": int(time.time()), "note": note.strip()}).encode())


def recalls(folder, row):
    latest = []
    for agent in AGENTS:
        path = folder / f"{feature_hash(row)}-{agent}.json"
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 4096:
                continue
            data = json.loads(path.read_bytes())
            if valid(data["note"]) and 0 <= time.time() - data["time"] < 7 * 86400:
                latest.append((data["time"], agent, data["note"]))
        except (KeyError, ValueError, OSError, TypeError, RecursionError):
            continue
    return [dict(agent=agent, note=note) for _, agent, note in sorted(latest, reverse=True)[:2]]


def record(folder, row, role, agent, result, metadata):
    # Una instantánea por rol y agente. No se almacenan el prompt, el código ni las respuestas.
    data = {"time": int(time.time()), "role": role, "agent": agent,
            "skills": result["selected"], "estimated_tokens": result["estimated_tokens"],
            "context_tokens": result["context_tokens"], "deferred": result["deferred"],
            "search": {m["topic"]: m["status"] for m in metadata}}
    path = folder / f"{feature_hash(row)}-{role}-{agent}.summary.json"
    tc.write(path, json.dumps(data).encode())


def history(folder, row):
    summaries = []
    for path in folder.glob(feature_hash(row) + "-*.summary.json"):
        if path.is_symlink() or path.stat().st_size > 4096:
            continue
        try:
            data = json.loads(path.read_bytes())
            if isinstance(data, dict) and type(data.get("time")) is int:
                summaries.append(data)
        except (ValueError, OSError, RecursionError):
            continue
    return {"sessions": sorted(summaries, key=lambda x: x["time"], reverse=True),
            "notes": recalls(folder, row)}
