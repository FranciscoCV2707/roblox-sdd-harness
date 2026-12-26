"""Dependencias opcionales de Roblox fijadas por commit y contenido. Nunca se ejecutan al instalar."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import gameplan as gp, jobqueue, toolchain as tc, variants16 as v

LOCK = Path(__file__).resolve().parents[1] / "oss/packages18.lock.json"
REPOS = {"ProfileStore": "MadStudioRoblox/ProfileStore", "Fusion": "dphfox/Fusion",
         "OnyxUI": "loneka/onyx-ui", "ColorUtils": "csqrl/colour-utils"}
UI = ("native", "fusion", "onyx")


def lock():
    doc = v.read_json(LOCK, 16384)
    v.require(set(doc) == set(REPOS) and all(
        row["repository"] == REPOS[key] and re.fullmatch("[0-9a-f]{40}", row["commit"])
        and re.fullmatch("[0-9a-f]{64}", row["sha256"]) for key, row in doc.items()),
        "Revisa las dependencias fijadas de Roblox.")
    return doc


def select(profiles, ui):
    v.require(ui in UI, "Elige native, fusion u onyx.")
    return (["ProfileStore"] if profiles else []) + ([] if ui == "native" else ["Fusion"]) + (
        ["ColorUtils", "OnyxUI"] if ui == "onyx" else [])


def cached(name, row):
    return gp.local(tc.ROOT, ".rbx/packages18/" + name + "/" + row["sha256"])


def _paths(root, name):
    paths = [gp.local(root, "LICENSE")]
    if name == "ProfileStore":
        return paths + [gp.local(root, "ProfileStore.luau")]
    src = gp.local(root, "src")
    for p in src.rglob("*"):
        v.require(not p.is_symlink() and p.resolve() == p, "No se admiten enlaces en los paquetes.")
        if p.is_file() and p.suffix in (".lua", ".luau") and not any(k in p.name for k in (".spec.", ".story.")):
            paths.append(p)
    return paths


def read(root, name, row):
    paths = _paths(root, name)
    v.require(len(paths) == row["files"], "Faltan módulos o sobran fuentes en " + name)
    files = {}
    for path in paths:
        v.require(path.is_file() and path.stat().st_size <= 1024**2, "Paquete incompleto · " + name)
        files[path.relative_to(root).as_posix()] = path.read_bytes()
    v.require(gp.digest({k: tc.sha(raw) for k, raw in files.items()}) == row["sha256"],
              "No coincide la huella de las fuentes o licencia de " + name)
    return files


def sources(names):
    doc = lock()
    result = {}
    for name in names:
        root = cached(name, doc[name])
        v.require(root.is_dir(), "Falta " + name + ". Consulta packages status y usa packages install.")
        result[name] = read(root, name, doc[name])
    return result


def _fetch(root, row):
    # Un árbol nuevo, sin scripts de usuario, sin submódulos, sin gestor de paquetes ni credenciales.
    env = {k: x for k, x in os.environ.items() if k not in
           ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_ASKPASS", "SSH_ASKPASS")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    def git(*args):
        result = subprocess.run(["git", "-c", "credential.helper=", "-c", "core.autocrlf=false",
                                 "-c", "core.hooksPath=" + str(root / ".git/no-hooks"), *args],
                                cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        v.require(result.returncode == 0, "No se pudo descargar " + row["repository"] +
                  ". Comprueba Git y la conexión o utiliza --source-dir.")
    git("init", "-q", "--template=")
    git("fetch", "-q", "--no-tags", "--depth=1", "--no-recurse-submodules",
        "https://github.com/" + row["repository"] + ".git", row["commit"])
    git("checkout", "-q", "--detach", row["commit"])


def install(names, source=None):
    doc = lock()
    v.require(names, "Selecciona --profiles o --ui fusion/onyx.")
    with jobqueue.exclusive("packages18.lock"):
        for name in names:
            row = doc[name]
            dest = cached(name, row)
            if dest.exists():
                read(dest, name, row)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                if source is None:
                    root = Path(tmp) / "git"
                    root.mkdir()
                    _fetch(root, row)
                else:
                    root = gp.local(source.absolute(), row["repository"].split("/")[1])
                files = read(root, name, row)
                stage = Path(tmp) / "cache"
                for key, data in files.items():
                    tc.write(stage / key, data)
                read(stage, name, row)
                stage.rename(dest)


def status():
    report = lock()
    for key, row in report.items():
        root = cached(key, row)
        row["installed"] = root.is_dir()
        if row["installed"]:
            read(root, key, row)
        row["verified"] = row["installed"]
    return dict(packages=report, billing=False, executed=False)


def register(sub):
    p = sub.add_parser("packages", help="Consultar o instalar módulos opcionales fijados por versión")
    p.set_defaults(handler=cli)
    actions = p.add_subparsers(dest="packages_action", required=True)
    actions.add_parser("status", help="Verificar las copias locales sin red")
    p = actions.add_parser("install", allow_abbrev=False, help="Preparar módulos en la caché del proyecto")
    p.add_argument("--profiles", action="store_true")
    p.add_argument("--ui", choices=UI, default="native")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--download", action="store_true", help="Descargar desde GitHub con Git")
    source.add_argument("--source-dir", type=Path, help="Carpeta local de repositorios en las revisiones fijadas")


def cli(args):
    if args.packages_action == "install":
        install(select(args.profiles, args.ui), args.source_dir)
    print(json.dumps(status(), ensure_ascii=False, indent=2))
