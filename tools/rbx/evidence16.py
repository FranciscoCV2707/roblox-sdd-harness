"""Capturas y observaciones ligadas a una compilación, sin modificar la partida."""
from pathlib import Path
import tempfile

from . import forgevision, gameplan as gp, rebirthwork, score16, toolchain as tc, variants16 as v


def register(add):
    p = add("probe", "Preparar un LocalScript de medición y una plantilla para el recorrido de prueba")
    p.add_argument("slot", choices=(*v.SLOTS, "final"))
    p = add("metrics", "Comprobar y asociar las muestras de rendimiento al XML")
    p.add_argument("slot", choices=(*v.SLOTS, "final"))
    p.add_argument("measurements", type=Path)
    p = add("evidence", "Evaluar un PNG o registrar la valoración humana de una pieza")
    p.add_argument("slot", choices=(*v.SLOTS, "final"))
    p.add_argument("component")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--capture", type=Path)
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
        data["metrics"] = doc
        v.save(folder, state)
        before = latest(state, "a").get("metrics")
        return dict(slot=slot, metrics=doc, regressions=score16.regressions(before, doc),
                    baseline_available=before is not None, approved=False)
    v.require(args.component in state["contract"]["components"], "El componente no figura en el contrato.")
    capture = args.capture or args.studio_id
    v.require(not args.reference or capture, "Indica --capture o --studio-id para comparar la referencia.")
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
                    image = args.capture
                else:
                    temp = Path(tmp).resolve()
                    rebirthwork._capture(args, temp)
                    image = temp / "captura.png"
                result = score16.visual(image, args.reference)
                for path, field in ((image, "sha256"), (args.reference, "reference_sha256")):
                    if path:
                        digest_png = v.store(folder, rebirthwork._file(path, forgevision.MAX_BYTES), ".png")
                        v.require(digest_png == result[field], "La imagen cambió durante el registro.")
                item.update(visual=result, capture="studio" if args.studio_id else "local")
        data["components"][args.component] = item
    v.save(folder, state)
    return dict(slot=slot, place_sha256=digest, component=args.component, evidence=item,
                automatic_approval=False)
