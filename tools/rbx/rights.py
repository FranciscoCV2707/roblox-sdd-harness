"""Cruce local de recursos y declaraciones humanas. Nunca concede licencias ni publica."""
from datetime import date
from html import escape
import json
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from . import catalog, gameplan as gp, toolchain as tc


REGISTRY = "compliance/asset-registry.json"
OBSERVED = "build/observed-assets.json"
REPORT = "build/compliance/"
ID = re.compile(r"(?:rbxassetid://|https?://(?:[\w-]+\.)?roblox\.com/(?:v1/)?asset/?\?id=)([1-9][0-9]{0,19})(?!\d)", re.I)
PROPERTY = re.compile(r"""\b(?:MeshId|TextureID|SoundId|AnimationId|Image|Texture)\s*=\s*["']?([1-9][0-9]{0,19})\b""", re.I)
NUMERIC = re.compile(r"(?:LoadAsset|GetObjects|fromId)\s*\(\s*(\d+)\s*\)")
LICENSES = {"own", "CC0-1.0", "CC-BY-4.0", "OFL-1.1", "MIT", "CreatorStore", "AI", "contract"}
PERMISSIONS = ("commercial", "roblox", "third_party_checked")
TYPES = {".luau", ".lua", ".json", ".gltf", ".rbxmx", ".rbxlx", ".mtl", ".obj"}
DYNAMIC = re.compile(r'(?i)rbxassetid://(?![0-9])|LoadAsset\s*\(\s*[^0-9\s]|GetObjects\s*\(\s*[^\s"\']')


def local(name):
    return gp.local(tc.ROOT, name)


def text(value):
    return isinstance(value, str) and value.isprintable() and value.strip().lower() not in (
        "", "-", "todo", "pendiente", "unknown", "n/a", "tbd", "desconocido")


def link(value):
    if not text(value):
        return False
    url = urlsplit(value)
    return bool(url.scheme == "https" and url.hostname and not url.username and not url.password)


def collect(blockers, audio_credits=None):
    """No evalúa scripts, no resuelve URLs y no importa activos."""
    inventory, dynamic, audio = {}, set(), {}

    def record(key, origin, digest):
        item = inventory.setdefault(key, {"sha256": digest, "origins": []})
        if origin not in item["origins"]:
            item["origins"].append(origin)

    def scan(data, origin):
        if "-- HarnessAudio/" in data:
            from . import audiorights
            if origin != "build/game.rbxlx" and origin.lower().endswith((".rbxmx", ".rbxlx")):
                model = ET.fromstring(data)
                sources = [node.text for node in model.iter() if node.text and "-- HarnessAudio/" in node.text]
                if not sources:
                    blockers.append("Etiqueta de audio fuera del código del modelo.")
                for source in sources:
                    audiorights.project_check(source, blockers, audio)
            else:
                audiorights.project_check(data, blockers, audio)
        for number in ID.findall(data) + NUMERIC.findall(data) + PROPERTY.findall(data):
            uri = "rbxassetid://" + number
            record(uri, origin, tc.sha(uri.encode()))
        if (DYNAMIC.search(data) or re.search(
                r"""(?i)rbxassetid(?!://)|rbxthumb://|GetObjects\s*\(|(?:MeshId|TextureID|SoundId|AnimationId|\.Image|\.Texture)\s*=\s*[A-Za-z_]""",
                data)):
            dynamic.add(origin)

    place = local("build/game.rbxlx")
    build = ""
    if not place.is_file():
        blockers.append("Falta build/game.rbxlx. Ejecuta verify.")
    else:
        raw = place.read_bytes()
        tree = ET.fromstring(raw)
        if tree.tag != "roblox" or tree.find(".//Item") is None:
            raise ValueError("Lugar de Roblox inválido.")
        build = tc.sha(raw)
        for node in tree.iter():
            if node.text:
                scan(node.text, "build/game.rbxlx")
                if node.tag in ("url", "uri") and not node.text.startswith("rbxasset://") and not ID.fullmatch(node.text):
                    dynamic.add("build/game.rbxlx")
                if node.get("name") in ("MeshId", "TextureID", "SoundId", "AnimationId", "Image", "Texture"):
                    if re.fullmatch("[1-9][0-9]{0,19}", node.text):
                        scan("rbxassetid://" + node.text, "build/game.rbxlx")

    roots = [local("assets"), local("src")]
    for usage in sorted(local("build/imports").glob("*/usage.json")):
        roots.append(local(usage.parent.relative_to(tc.ROOT).as_posix()))
    for folder in roots:
        for source in sorted(folder.rglob("*")):
            rel = source.relative_to(tc.ROOT).as_posix()
            path = local(rel)
            if not path.is_file() or rel == "assets/pipeline.json":
                continue
            if folder.parent.name == "imports" and path.name in ("license.json", "usage.json"):
                continue
            if path.stat().st_size > 192 * 1024 * 1024:
                blockers.append(f"{rel} supera el límite de revisión de 192 MiB.")
                continue
            blob = path.read_bytes()
            record(rel, rel, tc.sha(blob))
            if path.suffix.lower() in TYPES:
                scan(blob.decode("utf-8-sig", errors="replace"), rel)

            if path.suffix.lower() == ".gltf":
                gltf = gp.read(path)
                for entry in gltf.get("buffers", []) + gltf.get("images", []):
                    uri = entry.get("uri", "")
                    if not uri or uri.startswith("data:"):
                        continue
                    if "://" in uri or "\\" in uri or ".." in uri.split("/") or uri.startswith("/"):
                        dynamic.add(rel)
                        continue
                    dependency = (path.parent / uri).relative_to(tc.ROOT).as_posix()
                    inventory[rel].setdefault("dependencies", []).append(dependency)
    observation = local(OBSERVED)
    if observation.exists():
        doc = gp.read(observation)
        if doc.get("build_sha256") != build:
            blockers.append("Las observaciones de Studio corresponden a otra compilación.")
        if not isinstance(doc.get("ids"), list):
            raise ValueError("Falta ids en " + OBSERVED)
        for uri in doc["ids"]:
            if not isinstance(uri, str) or not ID.fullmatch(uri):
                raise ValueError("ID observado inválido.")
            scan(uri, OBSERVED)
    if audio_credits is not None:
        for _, _, _, notices in audio.values():
            audio_credits.extend(notices)
    return build, inventory, sorted(dynamic)


def draft(sha, inventory):
    return dict(schema=1, build_sha256=sha, reviewed_by="", reviewed_on="", runtime_reviewed=False,
                dynamic_notes="", declared_ids=[], assets={
                    key: dict(sha256=row["sha256"], author="", source="", license="", proof="", modifications="",
                              credit="", dependencies=row.get("dependencies", []), **{k: False for k in PERMISSIONS})
                    for key, row in inventory.items()})


def check_row(key, row, item, inventory):
    if not isinstance(row, dict):
        return "falta la ficha"
    if row.get("sha256") != item["sha256"]:
        return "cambió la huella"
    license_id = row.get("license")
    if not isinstance(license_id, str) or license_id not in LICENSES:
        return "licencia desconocida o no comercial"
    if not all(text(row.get(k)) for k in ("author", "source", "proof", "modifications")):
        return "faltan autor, origen, evidencia o modificaciones"
    if not all(row.get(k) is True for k in PERMISSIONS):
        return "faltan derechos comerciales, permisos de plataforma o revisión de terceros"
    if license_id != "own" and not link(row["source"]):
        return "falta el enlace HTTPS de origen"
    if license_id in {"CC0-1.0", "CC-BY-4.0", "MIT", "OFL-1.1"} and not link(row["proof"]):
        return "falta el enlace HTTPS a la licencia"
    if license_id in {"CC-BY-4.0", "MIT", "OFL-1.1"} and not text(row.get("credit")):
        return "faltan créditos y avisos"
    if license_id == "AI" and not all(text(row.get(k)) for k in ("model", "plan", "terms", "references")):
        return "falta procedencia de generación"
    if license_id == "CreatorStore" and not text(row.get("experience")):
        return "falta confirmar permisos para esta experiencia"
    if key.startswith("rbxassetid://") and not text(row.get("revision")):
        return "falta versión o evidencia fechada del activo remoto"
    deps = row.get("dependencies")
    if not isinstance(deps, list) or not all(isinstance(k, str) and k != key and k in inventory for k in deps):
        return "dependencias no declaradas en el inventario"
    if not set(item.get("dependencies", [])).issubset(deps):
        return "la ficha no incluye todos los archivos referenciados"


def audit():
    blockers, credits, inventory, build, dynamic = [], [], {}, "", []
    notices = []
    doc = {}
    try:
        build, inventory, dynamic = collect(blockers, credits)
        if local(REGISTRY).is_file():
            doc = gp.read(local(REGISTRY))
        else:
            blockers.append("Falta " + REGISTRY)
        if doc.get("schema") != 1 or not isinstance(doc.get("assets"), dict):
            raise ValueError("Se requiere schema 1 y assets en el registro.")
        if doc.get("build_sha256") != build:
            blockers.append("Revisa y vincula la compilación actual.")
        if not text(doc.get("reviewed_by")) or doc.get("runtime_reviewed") is not True:
            blockers.append("Falta la revisión humana de los recursos en ejecución.")
        try:
            date.fromisoformat(doc.get("reviewed_on", ""))
        except (ValueError, TypeError):
            blockers.append("Falta la fecha ISO de revisión.")
        if dynamic and not text(doc.get("dynamic_notes")):
            blockers.append("Justifica las referencias dinámicas y declara sus IDs.")
        if not isinstance(doc.get("declared_ids"), list):
            raise ValueError("declared_ids debe ser una lista.")
        for uri in doc["declared_ids"]:
            if not isinstance(uri, str) or not re.fullmatch("rbxassetid://[1-9][0-9]{0,19}", uri):
                raise ValueError("ID dinámico inválido.")
            inventory.setdefault(uri, dict(sha256=tc.sha(uri.encode()), origins=["declarado"]))
        for key, item in sorted(inventory.items()):
            row = doc["assets"].get(key)
            error = check_row(key, row, item, inventory)
            if error:
                blockers.append(f"{key} · {error}")
            else:
                if text(row.get("credit")):
                    credits.append(f"{key} · {row['author']} · {row['license']} · {row['credit']}")
                if row["license"] != "own":
                    notices.append(f"{key} · {row['author']} · {row['license']} · {row['source']} · {row['modifications']}")
        for key in sorted(set(doc["assets"]) - set(inventory)):
            blockers.append(f"{key} · ya no forma parte del inventario")
    except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError, ET.ParseError) as exc:
        blockers.append(str(exc))
    alternatives = {}
    for key in inventory:
        if key.lower().endswith((".obj", ".fbx", ".glb", ".gltf")) and any(
                issue.startswith(key + " ·") for issue in blockers):
            query = key.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            alternatives[key] = [dict(id=r["id"], source=r["source"], status="review")
                                 for r in catalog.search(query, catalog.curated(), limit=3)]
    return dict(ready=not blockers, blockers=blockers, inventory=inventory, credits=credits, notices=notices,
                alternatives=alternatives,
                build_sha256=build, dynamic=dynamic, digest=gp.digest([build, inventory, doc, dynamic, blockers]))


def parser(sub):
    cmd = sub.add_parser("rights", help="Cruzar recursos con derechos de explotación")
    cmd.add_argument("action", choices=["inventory", "init", "check"], nargs="?", default="check")
    cmd.add_argument("--json", action="store_true")
    cmd.set_defaults(handler=run)


def export(result):
    data = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    tc.write(local(REPORT + "commercial-audit.json"), data.encode())
    for name, key, title in (("CREDITS", "credits", "Créditos declarados"),
                             ("THIRD_PARTY_NOTICES", "notices", "Material externo"),
                             ("pending-review", "blockers", "Revisión pendiente")):
        # Líneas de código para que los campos libres nunca activen imágenes ni enlaces.
        lines = "\n".join("    " + escape(line.replace("\n", " ").replace("\r", " "))
                          for line in result[key])
        tc.write(local(REPORT + name + ".md"), f"# {title}\n\n{lines}\n".encode())


def run(args):
    result = audit()
    if args.action == "init":
        issues = []
        sha, assets, _ = collect(issues)
        if issues:
            raise ValueError(" ".join(issues))
        path = local(REGISTRY)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as file:
            json.dump(draft(sha, assets), file, indent=2, ensure_ascii=False)
            file.write("\n")
        result = audit()
    if args.action == "check":
        export(result)
    if args.json or args.action == "inventory":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(len(result["inventory"]), "recursos ·", len(result["blockers"]), "pendientes")
        print("\n".join(result["blockers"]))
    if args.action == "check" and not result["ready"]:
        raise SystemExit(1)
