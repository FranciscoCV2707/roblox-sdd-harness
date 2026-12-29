"""Historial privado de lugares. El repositorio bare no toca el índice ni las ramas del proyecto."""
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

from . import gameplan as gp, rebirthxml, toolchain as tc

BRANCHES = ("a", "b", "c", "d", "e", "f", "final")
CONFIG = b"[core]\n\trepositoryformatversion = 0\n\tbare = true\n"
HEAD = b"ref: refs/heads/base\n"
ZERO = "0" * 40


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _oid(value):
    _need(isinstance(value, str) and re.fullmatch("[a-f0-9]{40}", value), "Usa el SHA completo de Git.")
    return value


def _repo(folder, create=False):
    folder = Path(folder)
    _need(folder.is_absolute() and folder.resolve() == folder, "Usa una carpeta local absoluta sin enlaces.")
    repo = gp.local(folder, "variants.git")
    if create and not repo.exists():
        folder.mkdir(parents=True, exist_ok=True)
        # Estructura mínima de un bare. No cargar plantillas, filtros ni ajustes del equipo.
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            staged = Path(tmp)
            (staged / "refs/heads").mkdir(parents=True)
            (staged / "objects").mkdir()
            (staged / "HEAD").write_bytes(HEAD)
            (staged / "config").write_bytes(CONFIG)
            staged.rename(repo)
    _need(repo.is_dir(), "El experimento no tiene historial. Registra una revisión primero.")
    for root, dirs, files in os.walk(repo, onerror=_fail):
        for name in dirs + files:
            path = Path(root) / name
            try:
                data = path.lstat()
            except FileNotFoundError:
                # Git retira archivos de bloqueo al confirmar otra transacción.
                continue
            _need(not stat.S_ISLNK(data.st_mode) and not getattr(data, "st_file_attributes", 0) & 1024
                  and (stat.S_ISDIR(data.st_mode) or (stat.S_ISREG(data.st_mode) and data.st_nlink == 1)),
                  "Hay un enlace o archivo especial en el historial.")
    for name, expected in (("HEAD", HEAD), ("config", CONFIG)):
        path = repo / name
        _need(path.is_file() and path.stat().st_size == len(expected) and path.read_bytes() == expected,
              "Se modificó la configuración del historial de variantes.")
    _need(all(not (repo / path).exists() for path in ("objects/info/alternates", "commondir", "info/grafts",
                                                         "config.worktree", "shallow")),
          "El historial debe ser autónomo y local.")
    return repo


def _fail(exc):
    raise ValueError("No se pudo comprobar el historial de variantes.") from exc


def _git(repo, *args, data=b""):
    git = shutil.which("git")
    _need(git, "Instala Git para usar el historial opcional de variantes.")
    env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TMP", "TEMP", "TMPDIR")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="", GIT_AUTHOR_NAME="Roblox SDD",
               GIT_COMMITTER_NAME="Roblox SDD", GIT_AUTHOR_EMAIL="variants@localhost.invalid",
               GIT_COMMITTER_EMAIL="variants@localhost.invalid")
    proc = subprocess.run([git, "--no-pager", "--git-dir=.", "-c", "core.hooksPath=/dev/null",
                           "-c", "gc.auto=0", *args], cwd=repo, env=env, input=data,
                          capture_output=True, timeout=60, check=False)
    _need(proc.returncode == 0, "Git no pudo completar la operación local. Revisa el historial y la concurrencia.")
    return proc.stdout


def _heads(repo):
    result = {}
    out = _git(repo, "for-each-ref", "--format=%(refname) %(objectname) %(objecttype) %(symref)", "--count=7")
    for row in out.decode("ascii").splitlines():
        name, oid, kind, target = row.split(" ", 3)
        branch = name.removeprefix("refs/heads/")
        _need(name == "refs/heads/" + branch and branch in ("base", *BRANCHES) and kind == "commit"
              and not target, "El repositorio contiene referencias ajenas al experimento.")
        result[branch] = _oid(oid)
    _need(not result or "base" in result, "Falta la base común del historial.")
    return result


def _meta(raw):
    return gp.encode(dict(schema=1, bytes=len(raw), sha256=tc.sha(raw))).encode()


def _tree(repo, raw):
    def blob(content):
        return _oid(_git(repo, "hash-object", "--no-filters", "-w", "--stdin", data=content).decode().strip())

    rows = f"100644 blob {blob(_meta(raw))}\tHuella.json\n100644 blob {blob(raw)}\tJuego.rbxlx\n"
    return _oid(_git(repo, "mktree", data=rows.encode()).decode().strip())


def _save(repo, raw, previous, cache):
    digest = tc.sha(raw)
    if digest not in cache:
        cache[digest] = _tree(repo, raw)
    tree = cache[digest]
    args = []
    if previous:
        current = _git(repo, "rev-parse", previous + "^{tree}").decode().strip()
        if current == tree:
            return previous
        args = ["-p", previous]
    return _oid(_git(repo, "commit-tree", tree, *args, "-m", "Lugar " + digest[:16]).decode().strip())


def record(folder: Path, base: bytes, variants: dict[str, bytes]) -> dict:
    """Guardar las ramas suministradas en una sola transacción con comprobación de las puntas."""
    _need(isinstance(variants, dict) and variants and variants.keys() <= set(BRANCHES),
          "Selecciona al menos una rama de A a F o final.")
    for raw in (base, *variants.values()):
        _need(isinstance(raw, bytes) and 0 < len(raw) <= rebirthxml.MAX_BYTES, "Tamaño de lugar inválido.")
    repo = _repo(folder, create=True)
    old = _heads(repo)
    cache = {}
    if old:
        origin = old["base"]
        # No almacenar una base equivocada como objeto huérfano ni mover la raíz del historial.
        actual = _git(repo, "rev-parse", origin + ":Juego.rbxlx", origin + ":Huella.json").splitlines()
        expected = [_git(repo, "hash-object", "--no-filters", "--stdin", data=raw).strip()
                    for raw in (base, _meta(base))]
        _need(actual == expected, "La base de Git cambió. Crea otro experimento.")
    else:
        origin = _save(repo, base, None, cache)
    new = dict(old, base=origin)
    for name, raw in variants.items():
        new[name] = _save(repo, raw, old.get(name, origin), cache)
    # Verificar también las ramas sin cambios impide mezclar dos instantáneas simultáneas.
    commands = []
    for name in ("base", *BRANCHES):
        before = old.get(name, ZERO)
        if before == new.get(name, ZERO):
            commands.append(f"verify refs/heads/{name} {before}\n")
        else:
            commands.append(f"update refs/heads/{name} {new[name]} {before}\n")
    _git(repo, "update-ref", "--no-deref", "--stdin", data="".join(commands).encode())
    return dict(repo=str(repo), base=origin, branches={k: v for k, v in new.items() if k != "base"})


def history(folder: Path, branch: str) -> list[str]:
    """IDs completos de la rama, del más reciente hacia su base."""
    _need(branch in ("base", *BRANCHES), "Rama de variantes inválida.")
    repo = _repo(folder)
    heads = _heads(repo)
    _need(branch in heads, "Todavía no se ha registrado esta rama.")
    rows = _git(repo, "rev-list", "--first-parent", "--max-count=4097", heads[branch]).decode().splitlines()
    _need(rows and len(rows) <= 4096 and rows[-1] == heads["base"], "Historial excesivo o sin base común.")
    return [_oid(row) for row in rows]


def read(folder: Path, branch: str, commit: str) -> bytes:
    """Leer el lugar sin checkout, sin filtros de Git ni ejecución del contenido."""
    _need(_oid(commit) in history(folder, branch), "La revisión no pertenece a la rama solicitada.")
    repo = gp.local(Path(folder), "variants.git")

    def blob(name, limit):
        obj = commit + ":" + name
        size = int(_git(repo, "cat-file", "-s", obj))
        _need(0 < size <= limit, "Objeto de Git fuera del límite.")
        data = _git(repo, "cat-file", "blob", obj)
        _need(len(data) == size, "Objeto de Git truncado.")
        return data

    raw = blob("Juego.rbxlx", rebirthxml.MAX_BYTES)
    _need(blob("Huella.json", 1024) == _meta(raw), "No coincide la huella del lugar guardado.")
    return raw
