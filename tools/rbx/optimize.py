"""Optimización reproducible de utilería estática en una carpeta nueva."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from tools.art import pixels
from . import meter14, perf14

WORKER = Path(__file__).resolve().parents[1] / "art" / "simplify.py"
PROFILES = {"mobile": (1500, 512), "desktop": (6000, 1024)}
MAX_FILE = 64 * 1024 * 1024


def register(subparsers):
    p = subparsers.add_parser("optimize", help="Preparar un GLB estático con Blender")
    p.add_argument("input", type=Path, nargs="?", help="GLB, por defecto la PC de ejemplo")
    p.add_argument("--target", choices=PROFILES, default="mobile")
    p.add_argument("--triangles", type=int, help="Presupuesto total del modelo")
    p.add_argument("--lod", action="store_true", help="Generar una segunda versión más ligera")
    p.add_argument("--strip-interior", action="store_true", help="Quitar piezas interiores a sólidos convexos")
    p.add_argument("--preview", action="store_true", help="Renderizar y comparar ambos modelos")
    p.add_argument("--max-change", type=float, default=100, help="Máximo porcentaje de cambio con --preview")
    p.add_argument("--out", type=Path, default=Path("build/optimized"))
    p.set_defaults(handler=run)


def check(condition):
    if not condition:
        raise ValueError("Se requiere un GLB 2.0 estático con triángulos y recursos internos PNG/JPEG.")


def image_size(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
        return struct.unpack_from(">II", data, 16)
    # JPEG baseline, extendido o progresivo. Omitir segmentos hasta SOF.
    if data.startswith(b"\xff\xd8"):
        pos = 2
        while pos + 8 < len(data) and data[pos] == 255:
            if data[pos+1] in (192, 193, 194):
                h, w = struct.unpack_from(">HH", data, pos+5)
                return w, h
            pos += 2 + int.from_bytes(data[pos+2:pos+4], "big")
    check(False)


def object_pairs(pairs):
    result = dict(pairs)
    check(len(pairs) == len(result) and "uri" not in result)
    supported = ("KHR_lights_punctual", "KHR_texture_transform")
    for name in result.get("extensions", {}):
        check(name.startswith("KHR_materials_") or name in supported)
    return result


def at(items, index):
    check(type(index) is int and 0 <= index < len(items))
    return items[index]


def inspect(raw, strip_interior=False):
    """Subconjunto estático. Estas cotas previas no sustituyen la revisión de la fuente."""
    try:
        magic, version, total, size, kind = struct.unpack_from("<4sIII4s", raw)
        check(magic == b"glTF" and version == 2 and total == len(raw) <= MAX_FILE)
        check(kind == b"JSON" and 0 < size <= 8 * 1024 * 1024 and size % 4 == 0)
        doc = json.loads(raw[20:20+size].decode(), object_pairs_hook=object_pairs)
        n, kind = struct.unpack_from("<I4s", raw, 20+size)
        check(kind == b"BIN\0" and n == total-28-size and n % 4 == 0)
        check(len(doc["buffers"]) == 1 and 0 <= n - doc["buffers"][0]["byteLength"] <= 3)
        check(doc["asset"]["version"] == "2.0" and len(doc["scenes"]) == 1)
        check("BULK DOWNLOADS ARE NOT ALLOWED" not in str(doc["asset"]).upper())
        check(not doc.get("animations") and not doc.get("skins"))
        check(all(k.startswith("KHR_materials_") or k in ("KHR_lights_punctual", "KHR_texture_transform")
                  for k in doc.get("extensionsUsed", [])))
        if strip_interior:
            if any(m.get("alphaMode", "OPAQUE") != "OPAQUE"
                   or "KHR_materials_transmission" in m.get("extensions", {})
                   for m in doc.get("materials", [])):
                raise ValueError("Revisa materiales transparentes sin --strip-interior.")
        for view in doc["bufferViews"]:
            check(view["buffer"] == 0 and 0 <= view.get("byteOffset", 0)
                  < view.get("byteOffset", 0) + view["byteLength"] <= n)
        sizes = []
        for image in doc.get("images", []):
            check(image["mimeType"] in ("image/png", "image/jpeg"))
            view = at(doc["bufferViews"], image["bufferView"])
            start = 28 + size + view.get("byteOffset", 0)
            w, h = image_size(raw[start:start+view["byteLength"]])
            check(0 < w <= 8192 and 0 < h <= 8192)
            sizes.append([w, h])
            check(len(sizes) <= 64 and sum(a*b for a, b in sizes) <= 64*1024*1024)
        strides = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
        columns = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
        for a in doc["accessors"]:
            check(type(a["count"]) is int and 0 < a["count"] <= 6_000_000 and "sparse" not in a)
            view = at(doc["bufferViews"], a["bufferView"])
            width = columns[a["type"]] * strides[a["componentType"]]
            stride = view.get("byteStride", width)
            check(width <= stride <= 252 and a.get("byteOffset", 0) >= 0)
            check(a.get("byteOffset", 0) + (a["count"]-1)*stride + width <= view["byteLength"])
        counts = []
        for mesh in doc["meshes"]:
            triangles = 0
            for p in mesh["primitives"]:
                check(p.get("mode", 4) == 4 and not p.get("targets"))
                pos = at(doc["accessors"], p["attributes"]["POSITION"])
                check(pos["type"] == "VEC3" and pos["componentType"] == 5126)
                for ref in p["attributes"].values():
                    check(at(doc["accessors"], ref)["count"] == pos["count"])
                count = pos["count"]
                if "indices" in p:
                    indices = at(doc["accessors"], p["indices"])
                    check(indices["type"] == "SCALAR" and indices["componentType"] in (5121, 5123, 5125))
                    count = indices["count"]
                check(count % 3 == 0)
                triangles += count // 3
            counts.append(triangles)
        check(len(doc["nodes"]) <= 4096)
        parents = set()
        stack = [(i, 0) for i in doc["scenes"][0]["nodes"]]
        while stack:
            i, depth = stack.pop()
            check(type(i) is int and depth <= 128 and 0 <= i < len(doc["nodes"]) and i not in parents)
            parents.add(i)
            stack.extend((child, depth+1) for child in doc["nodes"][i].get("children", []))
        check(len(parents) == len(doc["nodes"]))
        instances = [node["mesh"] for node in doc["nodes"] if "mesh" in node]
        triangles = sum(at(counts, i) for i in instances)
        check(0 < triangles <= 2_000_000 and len(doc["nodes"]) <= 4096)
        return dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=total, triangles=triangles,
                    textures=sizes, meshes=len(set(instances)), instances=len(instances))
    except (IndexError, KeyError, TypeError, AttributeError, struct.error, RecursionError) as exc:
        raise ValueError("Estructura GLB incorrecta.") from exc


def optimize(source, out, target="mobile", triangles=None, lod=False, strip_interior=False,
             preview=False, max_change=100):
    default, resolution = PROFILES[target]
    budget = triangles if triangles is not None else default
    if not 12 <= budget <= 2_000_000 or not 0 <= max_change <= 100 or (max_change != 100 and not preview):
        raise ValueError("Presupuesto inválido o --max-change sin --preview.")
    if out.exists() or out.is_symlink():
        raise FileExistsError(f"Usa una carpeta nueva para la optimización: {out}")
    if source.suffix.lower() != ".glb" or not source.is_file() or source.stat().st_size > MAX_FILE:
        raise ValueError("Usa un archivo .glb de hasta 64 MiB.")
    raw = source.read_bytes()
    before = inspect(raw, strip_interior)
    blender = shutil.which("blender")
    if not blender:
        raise ValueError("Se necesita blender en PATH para assets optimize.")
    options = dict(target=target, budget=budget, resolution=resolution, lod=lod,
                   strip_interior=strip_interior, preview=preview)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp).resolve()
        (root / "source.glb").write_bytes(raw)
        (root / "options.json").write_text(json.dumps(options), encoding="utf-8")
        dest = root / "result"
        dest.mkdir()
        cmd = [blender, "-b", "--factory-startup", "--disable-autoexec", "-t", str(perf14.workers()),
               "--python-exit-code", "1", "--python", str(WORKER), "--", str(root)]
        result = meter14.run(cmd, cwd=root, capture_output=True, timeout=240)
        if result.returncode:
            raise ValueError("Blender falló. " + (result.stdout + result.stderr)[-1300:].decode(errors="replace"))
        report = json.loads((dest / "report.json").read_bytes())
        report.update(source=before, options=options, collision=inspect((dest / "collision.glb").read_bytes()))
        if report["collision"]["triangles"] != 12:
            raise ValueError("Caja de colisión incorrecta.")
        for level in report["levels"]:
            stats = inspect((dest / level["file"]).read_bytes())
            if stats["triangles"] > level["budget"] or any(max(s) > resolution for s in stats["textures"]):
                raise ValueError("La exportación supera el presupuesto de triángulos o texturas.")
            level.update(stats)
        if preview:
            diff = pixels.compare(dest / "before.png", dest / "after.png", 8, max_change, dest / "diff.png")
            if not diff["passed"]:
                raise ValueError(f"Cambio visual excesivo ({diff['percent']:.2f} %). Revisa con --max-change 100.")
            report["comparison"] = diff
        (dest / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        dest.rename(out)
        return report


def run(args):
    source = args.input or Path(__file__).resolve().parents[2] / "assets/pc-beige/pc.glb"
    report = optimize(source, args.out, args.target, args.triangles, args.lod, args.strip_interior,
                      args.preview, args.max_change)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0
