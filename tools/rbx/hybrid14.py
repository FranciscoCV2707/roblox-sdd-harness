"""Usa el Luau CLI local para lógica pura. Lune conserva los casos con API de motor."""
import os
from pathlib import Path
import re
import subprocess

from . import meter14, toolchain as tc


# Solo importaciones literales y relativas de módulos sin extensión. Si la
# resolución depende del entorno o de código generado, conserva el motor previo.
_TOKEN = re.compile(r"""
    --(?!\[=*\[)[^\r\n]*                          # comentario de una línea
    | "(?:[^"\\\r\n]|\\[^\r\n])*" | '(?:[^'\\\r\n]|\\[^\r\n])*'
    | \brequire\s*\(\s*(?P<quote>['"])
      (?P<module>(?:\./|(?:\.\./)+)[\w -]+(?:/[\w -]+)*)(?P=quote)\s*\)
    | (?P<other>['"\x60] | \[=*\[ | @lune/
        | \b(?:require|_G|loadstring|getfenv|setfenv|warn|task|Instance|Enum|Vector3|CFrame)\b
        | \b(?:game|script|workspace)\s*[.:\[] )
""", re.VERBOSE)


def mode():
    engine = os.environ.get("ROBLOX_ENGINE", "auto").strip().lower()
    if engine not in ("auto", "luau", "lune"):
        raise ValueError("ROBLOX_ENGINE debe ser auto, luau o lune.")
    return engine


def find_luau():
    """Busca solo el ejecutable explícito. Evita la carpeta del juego y .cmd/.bat."""
    for entry in os.get_exec_path():
        folder = Path(entry)
        if not folder.is_absolute():
            continue
        exe = folder / tc.executable("luau")
        try:
            if (exe.is_file() and os.access(exe, os.X_OK)
                    and not exe.is_relative_to(tc.ROOT) and not exe.resolve().is_relative_to(tc.ROOT)):
                return str(exe)
        except (OSError, RuntimeError):
            continue
    return None


def compatible(path, *, root=None):
    """Reconoce un subconjunto conservador. No es una caja de seguridad."""
    entry = tc.ROOT / path
    if root is None:
        root = entry.parents[2] if entry.parts[-3:-1] == ("tests", "luau") else entry.parent
    root = tc.ROOT / root
    seen, active = set(), set()
    budget = 4 * 1024 * 1024

    def visit(source):
        nonlocal budget
        if source in seen:
            return True
        if (source in active or len(active) >= 64 or len(seen) >= 512
                or not source.is_relative_to(root) or source.suffix != ".luau"
                or not source.is_file() or source.resolve() != source):
            return False
        budget -= source.stat().st_size
        if budget < 0:
            return False
        text = source.read_text(encoding="utf-8")
        active.add(source)
        for token in _TOKEN.finditer(text):
            if token["other"]:
                return False
            if not token["module"]:
                continue
            stem = Path(os.path.abspath(source.parent / token["module"]))
            if (not stem.is_relative_to(root) or stem.exists() or stem.with_suffix(".lua").exists()
                    or not visit(stem.with_suffix(".luau"))):
                return False
        active.remove(source)
        seen.add(source)
        return True

    try:
        return visit(entry)
    except (OSError, RuntimeError, ValueError):
        return False


def command(path, *, root=None, resolve=None):
    engine = mode()
    cli = find_luau() if engine != "lune" else None
    if (cli or engine == "luau") and compatible(path, root=root):
        if not cli:
            raise ValueError("Falta Luau CLI en PATH. Usa ROBLOX_ENGINE=auto para permitir Lune.")
        return [cli, str(tc.ROOT / path)]
    return [(resolve or tc.need)("lune"), "run", str(tc.ROOT / path)]


def run_tests(path, *, timeout=120):
    """Un fallo del ejecutor elegido nunca se reintenta en otro motor."""
    return meter14.run(command(path), cwd=tc.ROOT, check=True, timeout=timeout,
                       text=True, encoding="utf-8", stdout=subprocess.PIPE).stdout
