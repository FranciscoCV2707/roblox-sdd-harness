"""Importación local de ForgeGUI y Rebirth. No publica ni concede permisos."""
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import re
import shutil
import stat
import tempfile
import zipfile
import zlib

from tools.art import pixels
from . import forgemesh, forgevision, gameplan as gp, meshcheck, toolchain as tc

MIB = 1024 ** 2
MAX_TOTAL = 64 * MIB
MAX_ENTRIES = 32
LIMITS = {"png": forgevision.MAX_BYTES, "glb": 48 * MIB}
STATUS = ("pass", "review", "reject")
PROVIDERS = {"forgegui": ("ForgeGUI", "ForgeAssets"), "rebirth": ("Rebirth", "RebirthAssets")}


def _need(ok, why):
    if not ok:
        raise ValueError(why)


def folder_for(root, key, *, provider="forgegui"):
    _need(isinstance(provider, str) and provider in PROVIDERS, "Proveedor de recursos desconocido.")
    _need(isinstance(key, str) and re.fullmatch("[a-z][a-z0-9-]{0,47}", key)
          and not gp.RESERVED.match(key), "Usa un ID de hasta 48 letras minúsculas, números y guiones.")
    return gp.local(Path(root).absolute(), f"assets/{provider}/{key}")


def _local(path, limit):
    path = Path(path).absolute()
    _need(not path.is_symlink() and path.resolve() == path and path.is_file()
          and 0 < path.stat().st_size <= limit, "Archivo ausente, vacío, enlazado o demasiado grande.")
    return path


def _name(name):
    parts = name.split("/")
    _need(len(name) <= 200 and all(
        re.fullmatch(r"[\w-][\w ().-]{0,95}", p) and not p.endswith((" ", "."))
        and not gp.RESERVED.match(p.split(".")[0].rstrip()) for p in parts),
        "Ruta inválida o nombre reservado en la exportación.")
    return parts[-1]


def _kind(name):
    return Path(name).suffix[1:].lower()


def _unpack(folder, raw):
    # ZipFile materializa el directorio central antes de permitir contar las entradas.
    end = raw.rfind(b"PK\x05\x06", max(0, len(raw) - 65557))
    _need(20 <= end <= len(raw) - 22 and raw[end-20:end-16] != b"PK\x06\x07"
          and int.from_bytes(raw[end+12:end+16], "little") <= 256 * 1024,
          "ZIP incompleto, ZIP64 o índice de más de 256 KiB.")
    # Nunca usamos extractall. Todas las rutas se validan y se conservan solo los nombres.
    try:
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            _need(len(entries) <= MAX_ENTRIES and sum(i.file_size for i in entries) <= MAX_TOTAL,
                  "Máximo 32 entradas y 64 MiB expandidos en el ZIP.")
            names = set()
            for item in entries:
                _need(item.filename == item.orig_filename and not item.flag_bits & 1
                      and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                      "Entrada ZIP cifrada, ambigua o con compresión no admitida.")
                name = _name(item.filename.removesuffix("/"))
                mode = stat.S_IFMT(item.external_attr >> 16)
                if item.is_dir():
                    _need(mode in (0, stat.S_IFDIR) and not item.file_size, "Directorio ZIP inválido.")
                    continue
                _need(mode in (0, stat.S_IFREG) and name.casefold() not in names
                      and 0 < item.file_size <= LIMITS.get(_kind(name), 0),
                      "Solo archivos PNG o GLB regulares, sin enlaces, duplicados ni exceso de tamaño.")
                names.add(name.casefold())
                with archive.open(item) as src, (folder / name).open("xb") as output:
                    shutil.copyfileobj(src, output, length=128 * 1024)
                    _need(output.tell() == item.file_size, "Contenido ZIP incompleto.")
    except (zipfile.BadZipFile, RuntimeError, EOFError, zlib.error) as exc:
        raise ValueError("ZIP incoherente o truncado.") from exc


@lru_cache(maxsize=32)
def _visual(path, sha256):
    # En ui production cada variante vuelve a comprobar los bytes de la misma imagen.
    # La caché vive en este proceso y guarda solo métricas, nunca imágenes o referencias.
    result = forgevision.evaluate(path)
    _need(tc.file_sha(path) == sha256, "La imagen cambió durante la revisión.")
    return result


def _inspect(folder, reference=None):
    paths = sorted((p for p in folder.iterdir() if p.name != "manifest.json"), key=lambda p: p.name.casefold())
    _need(0 < len(paths) <= MAX_ENTRIES and len({p.name.casefold() for p in paths}) == len(paths),
          "Carpeta vacía, excesiva o con nombres duplicados.")
    if reference is not None:
        _need(sum(_kind(p.name) == "png" for p in paths) == 1, "La referencia requiere un único PNG.")
    total = area = 0
    rows = []
    for path in paths:
        name = _name(path.name)
        kind = _kind(name)
        _local(path, LIMITS.get(kind, 0))
        size = path.stat().st_size
        total += size
        _need(total <= MAX_TOTAL, "El conjunto supera 64 MiB.")
        row = dict(name=name, kind=kind, bytes=size)
        if kind == "png":
            with path.open("rb") as fp:
                w, h, _ = pixels.size(fp.read(33))
            area += w * h
            _need(area <= 16_000_000, "Máximo de 16 megapíxeles por conjunto.")
            sha = tc.file_sha(path)
            visual = forgevision.evaluate(path, reference) if reference else deepcopy(_visual(path, sha))
            row.update(sha256=sha, visual=visual)
        else:
            raw = path.read_bytes()
            mesh = meshcheck.inspect(raw)
            row.update(sha256=mesh["sha256"], mesh=mesh, visual=forgemesh.evaluate(raw, mesh))
            del raw
        rows.append(row)
    return rows


def _manifest(key, source, rows, request_id, reference_sha256, provider):
    _need(request_id is None or isinstance(request_id, str)
          and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", request_id), "Solicitud inválida.")
    _need(isinstance(source, dict) and set(source) == {"format", "sha256"}
          and isinstance(source["sha256"], str) and re.fullmatch("[0-9a-f]{64}", source["sha256"])
          and (source["format"] == "zip" or len(rows) == 1 and source["format"] == rows[0]["kind"]
               and source["sha256"] == rows[0]["sha256"]), "El origen no coincide con los recursos.")
    status = max((r["visual"]["status"] for r in rows), key=STATUS.index)
    doc = dict(schema=1, provider=provider, id=key, source=source, request_id=request_id,
               reference_sha256=reference_sha256, status=status, files=rows,
               rights="pending", approved=False, published=False)
    return dict(doc, receipt=gp.digest(doc))


def import_asset(root, asset_id, source, *, reference=None, request_id=None, provider="forgegui"):
    """Importa el lote completo o nada. Los rechazos visuales quedan para diagnóstico."""
    dest = folder_for(root, asset_id, provider=provider)
    _need(not dest.exists(), "Ese ID ya existe. Elige otro para no reemplazarlo.")
    kind = _kind(Path(source).name)
    _need(kind == "zip" or kind in LIMITS, "Usa un PNG, un GLB o un ZIP de esos formatos.")
    path = _local(source, LIMITS.get(kind, MAX_TOTAL))
    if reference is not None:
        reference = _local(reference, LIMITS["png"])
    raw = path.read_bytes()
    origin = dict(format=kind, sha256=tc.sha(raw))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent.parent) as temp:
        stage = Path(temp)
        if kind == "zip":
            _unpack(stage, raw)
        else:
            (stage / _name(path.name)).write_bytes(raw)
        del raw
        rows = _inspect(stage, reference)
        doc = _manifest(asset_id, origin, rows, request_id,
                        tc.sha(reference.read_bytes()) if reference else None, provider)
        (stage / "manifest.json").write_text(gp.encode(doc), encoding="utf8", newline="\n")
        try:
            stage.rename(dest)
        except OSError as exc:
            raise ValueError("No se pudo guardar el lote. Comprueba si ya existe ese ID.") from exc
    return doc


def verify(root, asset_id, reference=None, *, provider="forgegui"):
    """Recalcula los datos locales. La referencia privada solo deja métricas y huella."""
    folder = folder_for(root, asset_id, provider=provider)
    try:
        doc = gp.read(_local(folder / "manifest.json", MIB))
        ref = doc["reference_sha256"]
        if reference is not None:
            reference = _local(reference, LIMITS["png"])
            _need(tc.sha(reference.read_bytes()) == ref, "La referencia difiere de la importación original.")
        rows = _inspect(folder, reference)
        if ref is not None and reference is None:
            _need(isinstance(ref, str) and re.fullmatch("[0-9a-f]{64}", ref)
                  and sum(r["kind"] == "png" for r in rows) == 1, "Referencia inválida.")
            for i, row in enumerate(rows):
                if row["kind"] == "png":
                    comparison = doc["files"][i]["visual"]["reference"]
                    visual = row["visual"]
                    visual["reference"] = comparison
                    visual["status"] = max(visual["status"], comparison["status"], key=STATUS.index)
        expected = _manifest(asset_id, doc["source"], rows, doc["request_id"], ref, provider)
        _need(gp.digest(doc) == gp.digest(expected), "El manifiesto, los archivos o la evaluación cambiaron.")
        return expected
    except (KeyError, IndexError, TypeError, RecursionError) as exc:
        raise ValueError(f"Manifiesto de {PROVIDERS[provider][0]} incompleto o inválido.") from exc
