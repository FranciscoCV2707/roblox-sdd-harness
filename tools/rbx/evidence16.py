"""Capturas y observaciones ligadas a una compilación, sin modificar la partida."""
import base64
import json
from pathlib import Path
import tempfile

from . import forgevision, gameplan as gp, rebirthwork, score16, toolchain as tc, variants16 as v


def register(add):
    p = add("probe", "Preparar un LocalScript de medición y una plantilla para el recorrido de prueba")
    p.add_argument("slot", choices=(*v.ALL_SLOTS, "final"))
    p = add("metrics", "Comprobar y asociar las muestras de rendimiento al XML")
    p.add_argument("slot", choices=(*v.ALL_SLOTS, "final"))
    p.add_argument("measurements", type=Path)
    p = add("evidence", "Evaluar un PNG o registrar la valoración humana de una pieza")
    p.add_argument("slot", choices=(*v.ALL_SLOTS, "final"))
    p.add_argument("component")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--capture", type=Path)
    source.add_argument("--mcp-result", type=Path, metavar="FILE",
                        help="Importar el resultado JSON de tools/call con una imagen PNG en base64")
    source.add_argument("--studio-id", help="Capturar una copia local en edición mediante Studio MCP")
    p.add_argument("--reference", type=Path)
    p.add_argument("--quality", type=int, help="Valoración humana de 0 a 100")
    p.add_argument("--clear", action="store_true", help="Retirar la evidencia de esta pieza")


def latest(state, key):
    entry = state["evidence"].get(key, {})
    v.require(not entry or entry["place_sha256"] == state["slots"][key]["sha256"],
              "Hay evidencia de una versión distinta.")
    return entry


def verified_png(folder, digest):
    path = v.file(folder, digest, ".png")
    v.require(path.is_file() and path.stat().st_size <= forgevision.MAX_BYTES and tc.file_sha(path) == digest,
              "Captura o referencia alterada. Vuelve a registrar la evidencia.")
    return path


def _mcp_png(path):
    """Leer un único resultado de captura. Nunca interpretar instrucciones del bloque de texto."""
    def unique(items):
        data = dict(items)
        v.require(len(data) == len(items), "El JSON contiene campos duplicados.")
        return data

    v.require(not str(path).startswith(("//", chr(92)*2)), "Usa un archivo local.")
    v.require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
              "Usa un archivo MCP local sin enlaces.")
    limit = 4 * ((forgevision.MAX_BYTES + 2) // 3)
    raw = rebirthwork._file(path, limit + 65536)
    # Los caracteres estructurales no forman parte de base64. Limitar también la estructura
    # antes del análisis para no convertir un documento enorme en millones de objetos.
    v.require(sum(raw.count(k) for k in (b"{", b"[", b",")) <= 1024,
              "El resultado contiene demasiados bloques.")
    try:
        doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Se esperaba un único resultado MCP en JSON UTF-8.") from exc
    v.require(isinstance(doc, dict), "El resultado MCP debe ser un objeto.")
    if "jsonrpc" in doc:
        v.require(set(doc) == {"jsonrpc", "id", "result"} and doc["jsonrpc"] == "2.0"
                  and type(doc["id"]) in (str, int), "La respuesta JSON-RPC falló o está incompleta.")
        doc = doc["result"]
    v.require(isinstance(doc, dict) and set(doc) <= {"content", "isError"}
              and doc.get("isError", False) is False and isinstance(doc.get("content"), list),
              "Se esperaba el resultado correcto de tools/call.")
    encoded = None
    for block in doc["content"]:
        v.require(isinstance(block, dict), "Bloque MCP inválido.")
        if block.get("type") == "text":
            v.require(set(block) == {"type", "text"} and isinstance(block["text"], str),
                      "Bloque de texto MCP inválido.")
            continue
        v.require(set(block) == {"type", "mimeType", "data"} and block["type"] == "image"
                  and block["mimeType"] == "image/png" and isinstance(block["data"], str)
                  and encoded is None, "Pide una sola imagen PNG sin enlaces ni otros recursos.")
        encoded = block["data"]
    v.require(encoded and len(encoded) <= limit and len(raw) - len(encoded) <= 65536,
              "Falta el PNG o se superó el límite de imagen o de metadatos.")
    try:
        image = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ValueError("La captura MCP no es base64 válido.") from exc
    v.require(len(image) <= forgevision.MAX_BYTES and base64.b64encode(image).decode("ascii") == encoded,
              "Captura MCP demasiado grande o base64 no canónico.")
    return image


def run(folder, state, args):
    slot = args.slot
    v.require(slot in state["slots"], "Genera primero la variante o fusión que quieras medir.")
    digest = state["slots"][slot]["sha256"]
    v.content(folder, digest)
    data = state["evidence"].setdefault(slot, dict(place_sha256=digest, components={}))
    latest(state, slot)
    if args.variant_action == "probe":
        dest = gp.local(folder, f"measure/{slot}/{digest}")
        template = dict(place_sha256=digest, device="", scenario="", seed=42, samples=[])
        tc.write(gp.local(dest, "Medir.luau.txt"), score16.probe(digest).encode())
        tc.write(gp.local(dest, "Plantilla.json"), gp.encode(template).encode())
        return dict(slot=slot, place_sha256=digest, directory=v.location(dest), studio="pending",
                    installed=False, samples_minimum=3)
    if args.variant_action == "metrics":
        doc = score16.metrics(v.read_json(args.measurements, 131072), digest)
        from . import privacy19
        privacy19.check(tc.ROOT, doc["device"], doc["scenario"])
        data["metrics"] = doc
        v.save(folder, state)
        before = latest(state, "a").get("metrics")
        return dict(slot=slot, metrics=doc, regressions=score16.regressions(before, doc),
                    baseline_available=before is not None, approved=False)
    v.require(args.component in state["contract"]["components"], "El componente no figura en el contrato.")
    capture = args.capture or args.studio_id or args.mcp_result
    v.require(not args.reference or capture, "Indica --capture, --mcp-result o --studio-id para comparar la referencia.")
    v.require(args.clear != bool(capture or args.quality is not None),
              "Usa una captura, una valoración o --clear por separado.")
    item = data["components"].get(args.component, {})
    if args.clear:
        data["components"].pop(args.component, None)
        item = {}
    else:
        if args.quality is not None:
            v.require(0 <= args.quality <= 100, "La valoración debe estar entre 0 y 100.")
            item["quality"] = args.quality
        if capture:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                if args.capture:
                    image, origin = args.capture, "local"
                else:
                    temp = Path(tmp).resolve()
                    image = temp / "captura.png"
                    if args.mcp_result:
                        tc.write(image, _mcp_png(args.mcp_result))
                        origin = "mcp-result"
                    else:
                        rebirthwork._capture(args, temp)
                        origin = "studio"
                result = score16.visual(image, args.reference)
                for path, field in ((image, "sha256"), (args.reference, "reference_sha256")):
                    if path:
                        digest_png = v.store(folder, rebirthwork._file(path, forgevision.MAX_BYTES), ".png")
                        v.require(digest_png == result[field], "La imagen cambió durante el registro.")
                item.update(visual=result, capture=origin)
        data["components"][args.component] = item
    v.save(folder, state)
    return dict(slot=slot, place_sha256=digest, component=args.component, evidence=item,
                automatic_approval=False)
