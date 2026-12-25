"""Tomas inmutables. El plan se copia al render para poder auditar versiones anteriores."""
from pathlib import Path
import tempfile

from . import audioedit, audiofx, audiogroove, audioplan as ap, audioscore, gameplan as gp, toolchain as tc


def folder(name, take):
    return gp.local(ap.folder(name), "takes/" + ap.slug(take))


def digest(path):
    path = gp.local(path.parent, path.name)
    if not path.is_file() or not 0 < path.stat().st_size < 20_000_000:
        raise ValueError("Archivo ausente, vacío o demasiado grande · " + path.name)
    return tc.sha(path.read_bytes())


def seal(root, plan, assets, source, extras=()):
    files = {name: digest(root / name) for name in [*(k + ".wav" for k in assets), *extras]}
    result = dict(schema=1, plan=plan, sources=assets, files=files, input=source)
    ap.save(root / "manifest.json", result)
    return result


def load(name, take):
    root = folder(name, take)
    doc = gp.read(gp.local(root, "manifest.json"))
    plan = ap.validate(doc["plan"])
    ids = set(doc["sources"])
    if (doc["schema"] != 1 or "base" not in ids
            or (plan.get("banks") and not set(plan["effects"]) <= ids)
            or not ids <= set(ap.STEMS).union(plan["effects"])
            or not {k + ".wav" for k in ids} <= set(doc["files"])
            or set(doc["files"]) - {k + ".wav" for k in ids} - {"score.json", "score.mid", "preview.wav"}):
        raise ValueError("Inventario de audio incoherente.")
    for file, sha in doc["files"].items():
        if digest(root / file) != sha:
            raise ValueError("Ha cambiado " + file + ". Conserva las ediciones en una toma distinta.")
    return root, doc


def summary(root, doc, reused=False):
    return dict(directory=root.relative_to(tc.ROOT).as_posix(), sha256=gp.digest(doc),
                files=list(doc["files"]), cached=reused, published=False, rights="pending")


def produce(name, take, plan, source, renderer):
    out = folder(name, take)
    if out.exists():
        root, doc = load(name, take)
        if doc["input"] != source or doc["plan"] != plan:
            raise ValueError("Ya existe otra versión. Elige --take con otro nombre.")
        return summary(root, doc, True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "output"
        stage.mkdir()
        assets, extras = renderer(stage)
        doc = seal(stage, plan, assets, source, extras)
        stage.rename(out)
    return summary(out, doc)


def render(name, take="main", variation=0, score=None, groove=None, variants=4, surfaces=()):
    plan = ap.validate(gp.read(gp.local(ap.folder(name), "plan.json")))
    if type(variation) is not int or not 0 <= variation <= 9999 or (score and variation) or (groove and (score or variation)):
        raise ValueError("Usa una variación de 0 a 9999 o una partitura editada.")
    plan["seed"] = (plan["seed"] + variation) % 2**32
    plan = audiofx.expand(plan, variants, surfaces)
    edited = audioedit.load(ap.local_file(score, limit=audioedit.MAX_BYTES)) if score else None
    if groove:
        path = ap.local_file(groove, ".wav", 1_100_000)
        fingerprint = digest(path)
        edited = audiogroove.interpret(plan, audiogroove.measure(path, plan["bpm"]))
        if digest(path) != fingerprint:
            raise ValueError("La interpretación cambió durante el análisis.")
    source = dict(engine="synth-3", variation=variation, score=gp.digest(edited) if edited is not None else None)

    if groove:
        source["performance_sha256"] = fingerprint

    def assemble(out):
        if edited is not None:
            audioedit.render(plan, edited, out)
        else:
            audioscore.render_music(plan, out)
        assets = {s: dict(origin="edited" if edited else "synth", engine=source["engine"]) for s in ap.STEMS}
        if groove:
            for item in assets.values():
                item["performance_sha256"] = fingerprint
        audiofx.render(plan, out)
        assets.update({name: dict(origin="synth", engine="fx-2", kind=kind)
                       for name, kind in plan["effects"].items()})
        return assets, ("preview.wav", "score.mid", "score.json")

    return produce(name, take, plan, source, assemble)


def options(cmd):
    cmd.add_argument("--take", default="main", help="Nombre de toma, por defecto main")
    cmd.add_argument("--variants", type=int, default=4, help="Tomas por efecto físico, de 1 a 12")
    cmd.add_argument("--surface", choices=audiofx.SURFACES, action="append", default=[],
                     help="Banco de pasos adicional por material, repetible")
    options = cmd.add_mutually_exclusive_group()
    options.add_argument("--variation", type=int, default=0)
    options.add_argument("--groove", help="WAV propio de percusión a tempo, 1, 2 o 4 compases")
    options.add_argument("--score", help="Partitura JSON editada")
