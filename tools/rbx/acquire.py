"""Descargar archivos glTF de Poly Haven y reunir sus dependencias en un GLB local."""
import datetime
import json
import struct
import hashlib
from pathlib import Path
import shutil

from . import catalog as c, quality, toolchain as tc

INBOX = tc.ROOT / "build" / "imports"


def validate(blob):
    if not 28 < len(blob) <= c.MAX or struct.unpack_from("<4sII", blob) != (b"glTF", 2, len(blob)):
        raise ValueError("Se requiere GLB 2.0 y hasta 48 MiB")
    n, tag = struct.unpack_from("<I4s", blob, 12)
    if tag != b"JSON" or n > 8_000_000 or n % 4 or n + 28 > len(blob):
        raise ValueError("Cabecera JSON inválida")
    data = json.loads(blob[20:20+n])
    length, kind = struct.unpack_from("<I4s", blob, 20+n)
    if (kind != b"BIN\0" or length + n + 28 != len(blob) or not data.get("meshes")
            or len(data["buffers"]) != 1 or not 0 <= length - data["buffers"][0]["byteLength"] <= 3
            or data["asset"]["version"] != "2.0"):
        raise ValueError("Geometría o binario GLB incompletos")
    if "BULK DOWNLOADS ARE NOT ALLOWED" in str(data.get("asset", {})).upper():
        raise ValueError("El proveedor devolvió un aviso en lugar del modelo")
    def walk(obj):
        if isinstance(obj, dict):
            if "uri" in obj:
                raise ValueError("Se rechazan dependencias externas")
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)
    walk(data)
    return len(data["meshes"])


def polyhaven(key):
    if not c.ID.fullmatch(key):
        raise ValueError("ID fuera de catálogo")
    files = json.loads(c.get("https://api.polyhaven.com/files/" + key, 2_000_000))
    item = files.get("gltf", {}).get("1k", {}).get("gltf")
    if not item:
        raise ValueError("Sin variante glTF 1K. Revisa la ficha.")
    parts = {}
    def part(name, meta):
        url, size = meta["url"], meta["size"]
        if (not url.startswith("https://dl.polyhaven.org/file/ph-assets/Models/") or
                type(size) is not int or not 0 < size <= c.MAX - sum(x["bytes"] for x in parts.values())
                or name in parts or len(parts) >= 32):
            raise ValueError("Origen, tamaño o número de dependencias inválido")
        raw = c.get(url, size)
        if len(raw) != size or hashlib.md5(raw, usedforsecurity=False).hexdigest() != meta["md5"]:
            raise ValueError("El archivo difiere del índice de Poly Haven")
        parts[name] = {"sha256": tc.sha(raw), "bytes": size, "url": url}
        return raw

    doc = json.loads(part("model.gltf", item))
    if len(doc["buffers"]) != 1 or len(doc.get("images", [])) > 28:
        raise ValueError("Se requiere un buffer y hasta 28 imágenes")
    deps = item["include"]
    uri = doc["buffers"][0].pop("uri")
    buf = bytearray(part(uri, deps[uri]))
    if len(buf) != doc["buffers"][0]["byteLength"]:
        raise ValueError("Longitud del buffer inválida")
    for image in doc.get("images", []):
        uri = image.pop("uri")
        body = part(uri, deps[uri])
        if not body.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
            raise ValueError("Textura no reconocida")
        image["mimeType"] = "image/jpeg" if body[0] == 255 else "image/png"
        buf.extend(bytes(-len(buf) % 4))
        image["bufferView"] = len(doc["bufferViews"])
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(buf), "byteLength": len(body)})
        buf.extend(body)
    doc["buffers"][0]["byteLength"] = len(buf)
    buf.extend(bytes(-len(buf) % 4))
    meta = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    meta += b" " * (-len(meta) % 4)
    glb = (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(buf), len(meta), b"JSON")
           + meta + struct.pack("<I4s", len(buf), b"BIN\0") + buf)
    return glb, parts


def read_glb(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > c.MAX:
        raise ValueError("Se requiere archivo local de hasta 48 MiB")
    return path.read_bytes()


def receipt(record):
    fields = {k: v for k, v in record.items() if k != "receipt"}
    return tc.sha(json.dumps(fields, sort_keys=True, separators=(",", ":")).encode())


def store(root, row, blob, parts, change):
    key = row["id"]
    if row["kind"] != "model" or not c.ID.fullmatch(key) or c.policy(row["license"]) != "candidate":
        raise ValueError("Falta una ficha CC0 válida")
    meshes = validate(blob)
    record = dict(row, sha256=tc.sha(blob), bytes=len(blob), files=parts, change=change, meshes=meshes,
                  retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  status="pending-review")
    record["receipt"] = receipt(record)
    dest = root / key
    dest.mkdir(parents=True, exist_ok=False)
    try:
        tc.write(dest / "model.glb", blob)
        quality.save(dest / "license.json", record)
    except Exception:
        shutil.rmtree(dest)
        raise
    return record


def audit(path, rows):
    if path.is_symlink() or (path / "license.json").is_symlink():
        raise ValueError("Enlace en la biblioteca")
    row = rows.get(path.name)
    record = quality.read(path / "license.json")
    # La huella detecta ediciones accidentales. No es una firma del proveedor.
    if record.get("receipt") != receipt(record) or record["status"] not in ("pending-review", "reviewed", "local-copy"):
        raise ValueError(f"Registro alterado o antiguo en {path.name}. Verifica de nuevo su origen.")
    blob = read_glb(path / "model.glb")
    if (not row or row["kind"] != "model" or c.policy(record["license"]) != "candidate" or record["sha256"] != tc.sha(blob)
            or any(record[k] != row[k] for k in ("id","license","author","source","evidence","provider","kind"))
            or record["meshes"] != validate(blob) or record["bytes"] != len(blob)):
        raise ValueError(f"Ficha o archivo alterado en {path.name}")
    return record


def run(args):
    rows, warnings = c.index(getattr(args, "online", False))
    from . import library
    shared = library.records(library.home())
    if args.asset_action == "search":
        if not 1 <= args.limit <= 50:
            raise ValueError("El límite va de 1 a 50")
        local = c.search(args.query, shared.values(), args.low_poly, args.limit)
        matches = [{k: r[k] for k in ("id", "name", "triangles", "license", "status", "source")} for r in local]
        matches += c.search(args.query, (r for k, r in rows.items() if k not in shared),
                            args.low_poly, args.limit - len(matches))
        report = {"matches": matches,
                  "warnings": warnings, "indexed": len(rows), "policy": "CC0-1.0"}
    elif args.asset_action == "fetch":
        if args.id in shared and not args.file:
            result = library.transfer(args.id, library.home(), INBOX, shared, "local-copy")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if args.id not in rows and args.id.startswith("ph-") and not c.offline():
            rows, warnings = c.index(True)
        row = rows.get(args.id)
        if not row:
            raise ValueError("ID desconocido. Usa assets search --online.")
        if row["kind"] != "model":
            raise ValueError(f"Revisa la ficha multimedia en {row['source']}. Solo se importan GLB.")
        if args.file:
            if not args.confirm_source:
                raise ValueError("Comprueba procedencia y licencia y añade --confirm-source")
            blob, parts, change = read_glb(args.file), {}, "GLB aportado tras revisar la ficha"
        elif row["method"] == "api":
            blob, parts = polyhaven(args.id[3:])
            change = "glTF 1K empaquetado como GLB con texturas"
        else:
            raise ValueError(f"Descarga individual desde {row['source']}. Repite con --file archivo.glb --confirm-source.")
        report = store(INBOX, row, blob, parts, change)
    else:
        rows.update(shared)
        report = {"imports": [audit(x, rows) for x in sorted(INBOX.iterdir())] if INBOX.exists() else [],
                  "candidates": len(rows), "warnings": warnings}
    print(json.dumps(report, ensure_ascii=False, indent=2))


def register(actions):
    p = actions.add_parser("search", help="Buscar recursos CC0 por nombre y etiquetas")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--low-poly", action="store_true")
    p.add_argument("--cc0", action="store_true", help="Filtro obligatorio, activo por defecto")
    m = p.add_mutually_exclusive_group()
    m.add_argument("--online", action="store_true", help="Actualizar los índices públicos")
    m.add_argument("--offline", action="store_true")
    p.set_defaults(handler=run)
    p = actions.add_parser("fetch", help="Preparar un modelo para revisión en build/imports")
    p.add_argument("id")
    p.add_argument("--file", type=Path)
    p.add_argument("--confirm-source", action="store_true")
    p.set_defaults(handler=run)
    p = actions.add_parser("licenses", help="Comprobar procedencia y cambios en los archivos descargados")
    p.add_argument("--audit", action="store_true", help="Volver a validar cada archivo, activo por defecto")
    p.set_defaults(handler=run)
