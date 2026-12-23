"""Biblioteca elegida por el desarrollador. Nunca publica ni borra recursos."""
import json
import os
from pathlib import Path
import tempfile

from . import acquire, catalog, optimize, quality, toolchain as tc


def home():
    chosen = os.getenv("RBX_ASSET_LIBRARY")
    folder = Path(chosen).expanduser() if chosen else Path.home() / ".roblox-sdd" / "models"
    if not folder.is_absolute() or folder.is_symlink() or folder.resolve().is_relative_to(tc.ROOT.resolve()):
        raise ValueError("Usa una biblioteca absoluta fuera del proyecto y sin enlaces.")
    return folder


def check_key(key):
    if not catalog.ID.fullmatch(key) or key.casefold().split(".")[0] in {
            "con", "aux", "prn", "nul", *(f"{prefix}{n}" for n in range(10) for prefix in ("com", "lpt"))}:
        raise ValueError("ID de recurso inválido")


def entries(root):
    """La búsqueda usa solamente metadatos. Al usar el modelo se cotejan sus bytes."""
    if not root.is_dir():
        return []
    result = []
    for folder in sorted(root.iterdir()):
        path = folder / "license.json"
        try:
            check_key(folder.name)
            if folder.is_symlink() or path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
                continue
            item = quality.read(path)
            if item["id"] == folder.name and item["status"] == "reviewed" and allowed(item):
                result.append(item)
        except (ValueError, TypeError, KeyError, OSError, AttributeError):
            continue
    return result


def allowed(row):
    if (row["license"] != catalog.CC0 or row["kind"] != "model"
            or not all(isinstance(row[k], str) for k in ("author", "tags", "id", "source", "name"))
            or not row["author"].strip()):
        return False
    original = next((x for x in catalog.curated() if x["id"] == row["id"]), None)
    if original:
        return all(original[k] == row[k] for k in original)
    prefix = {"ph":catalog.PH, "acg":catalog.ACG}
    p, _, key = row["id"].partition("-")
    provider = prefix.get(p)
    return bool(provider and catalog.ID.fullmatch(key) and row["provider"] == provider
                and row["source"] == catalog.PAGES[provider] + key and row["evidence"] == catalog.LICENSES[provider])


def records(root):
    return {x["id"]: x for x in entries(root)}


def transfer(key, source, target, rows, status):
    check_key(key)
    if key not in rows or not allowed(rows[key]):
        raise ValueError("Falta una ficha compatible en el origen.")
    record = acquire.audit(source / key, rows)
    if status == "local-copy" and record["status"] != "reviewed":
        raise ValueError("Falta la revisión del modelo.")
    raw = acquire.read_glb(source / key / "model.glb")
    stats = optimize.inspect(raw)
    if stats["sha256"] != record["sha256"]:
        raise ValueError("El origen cambió durante la transferencia.")
    record.update(status=status, triangles=stats["triangles"], textures=stats["textures"])
    record["receipt"] = acquire.receipt(record)
    target.mkdir(exist_ok=True, parents=True)
    dest = target / key
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"Ya existe {key}. No se sobrescribió.")
    with tempfile.TemporaryDirectory(dir=target) as temp:
        stage = Path(temp) / "copy"
        stage.mkdir()
        tc.write(stage / "model.glb", raw)
        quality.save(stage / "license.json", record)
        stage.rename(dest)
    return record


def duplicates(root):
    groups = {}
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Selecciona una carpeta de modelos.")
    for path in sorted(root.rglob("*.glb")):
        if path.is_symlink() or not path.is_file():
            continue
        sha = tc.sha(acquire.read_glb(path))
        groups.setdefault(sha, []).append(path.relative_to(root).as_posix())
    return {k: v for k, v in groups.items() if len(v) > 1}


def usage(key, scene, root, rows):
    if not scene.isprintable() or not 1 <= len(scene.strip()) <= 80:
        raise ValueError("Nombre de escena inválido.")
    check_key(key)
    item = acquire.audit(root / key, rows)
    if item["status"] != "local-copy":
        raise ValueError("Registra el uso de una copia revisada con library use.")
    track = root / key / "usage.json"
    uses = quality.read(track) if track.is_file() else []
    use = dict(project=quality.plan()["name"], scene=scene, sha256=item["sha256"])
    if use not in uses:
        quality.save(track, [*uses, use])
    return use


def run(args):
    if args.asset_action == "duplicates":
        result = duplicates(args.path)
    else:
        library = home()
        shared = records(library)
        if args.action == "list":
            result = list(shared.values())
        elif args.action == "add":
            result = transfer(args.id, acquire.INBOX, library, catalog.index()[0], "reviewed")
        elif args.action == "use":
            result = transfer(args.id, library, acquire.INBOX, shared, "local-copy")
            if args.scene:
                result["usage"] = usage(args.id, args.scene, acquire.INBOX, shared)
        elif args.action == "track":
            result = usage(args.id, args.scene, acquire.INBOX, shared)
        else:
            result = []
            for path in sorted(library.iterdir()) if library.exists() else ():
                if path.name not in shared:
                    raise ValueError(f"Entrada no reconocida en la biblioteca · {path.name}")
                result.append(acquire.audit(path, shared))
    print(json.dumps(result, ensure_ascii=False, indent=2))


def register(actions):
    p = actions.add_parser("duplicates", help="Localizar GLB idénticos sin eliminarlos")
    p.add_argument("path", nargs="?", type=Path, default=tc.ROOT / "build")
    p.set_defaults(handler=run)
    p = actions.add_parser("library", help="Reutilizar modelos entre juegos")
    p.set_defaults(handler=run)
    commands = p.add_subparsers(dest="action", required=True)
    for name in ("list", "audit", "add", "use", "track"):
        command = commands.add_parser(name)
        if name not in ("list", "audit"):
            command.add_argument("id")
        if name == "add":
            command.add_argument("--reviewed", required=True, action="store_true",
                                 help="Confirmo que revisé autoría, licencia, contenido y marcas")
        if name in ("use", "track"):
            command.add_argument("--scene", required=name == "track")
