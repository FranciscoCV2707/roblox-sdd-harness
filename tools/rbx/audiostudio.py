"""Compila por separado el mezclador del cliente. Nunca publica ni toca el lugar."""
import json
from pathlib import Path
import re
import tempfile
import wave

from . import audiofx, audioplan as ap, audiotake as at, derived15, gameplan as gp, toolchain as tc

TEMPLATE = ("Mixer.luau", "Start.client.luau", "default.project.json")


def config(doc, seconds, ids=None):
    plan = ap.validate(doc["plan"])
    if ids is not None and (set(ids) != set(doc["sources"]) or
                            any(not isinstance(value, str) or not re.fullmatch(r"rbxassetid://[1-9][0-9]{0,19}", value)
                                for value in ids.values())):
        raise ValueError("Se requieren los IDs de audio autorizados de la toma.")
    ids = ids or {}
    # Solo los nombres validados y las ganancias entran al código, nunca los textos del juego.
    def luau(data):
        if isinstance(data, list):
            return "{ " + ", ".join(luau(v) for v in data) + " }"
        if isinstance(data, dict):
            return "{ " + ", ".join('["' + ap.slug(k) + '"] = ' + luau(v) for k, v in sorted(data.items())) + " }"
        return json.dumps(data, allow_nan=False)

    data = dict(music={k: v for k, v in ids.items() if k in ap.STEMS},
                effects={k: v for k, v in ids.items() if k in plan["effects"]},
                ambient={k: True for k, kind in plan["effects"].items() if kind in audiofx.AMBIENT},
                states=plan["states"], initial=plan["initial"], duration=seconds, bpm=plan["bpm"])
    if plan.get("banks"):
        data["banks"] = plan["banks"]
    return ("--!strict\nreturn " + luau(data) + "\n").encode()


def tagged(root, doc, ids, tag):
    with wave.open(str(root / "base.wav")) as wav:
        seconds = wav.getnframes()/wav.getframerate()
    output = config(doc, seconds, ids)
    if ids is not None and not re.fullmatch(r"[a-z0-9_-]+/[a-z0-9_-]+/[a-f0-9]{64}", tag):
        raise ValueError("Falta la revisión comercial de audio.")
    output = output.replace(b"--!strict\n", ("--!strict\n-- HarnessAudio/" + tag + "\n").encode())
    return output


def build(root, doc, ids=None, tag="preview", *, reuse=False):
    output = tagged(root, doc, ids, tag)
    label = "runtime" if ids else "silent"
    assets = {file: gp.local(tc.ROOT, "tools/audio/" + file).read_bytes() for file in TEMPLATE}
    assets["AudioConfig.luau"] = output
    key = gp.digest({name: tc.sha(raw) for name, raw in assets.items()})[:16]
    target = gp.local(root, label + "-" + key)
    model = "AdaptiveAudio.rbxmx"
    preview = ids is None and tag == "preview"
    if preview:
        # El mezclador comercial nunca entra en la caché de ensayo.
        tool = tc.file_sha(Path(tc.need("rojo")))
        marker = derived15.Marker(root, doc, "preview", [target / file for file in (*assets, model)],
                                  [key, tool, tc.host_key()])
    cached = preview and marker.hit(force=not reuse)
    if not cached:
        _assemble(root, assets, model, target)
        if preview:
            marker.complete()
    return dict(model=(target/model).relative_to(tc.ROOT).as_posix(), sha256=at.digest(target/model),
                silent=ids is None, ids=len(ids or {}), studio="pending", published=False, installed=False,
                cached=cached)


def _assemble(root, assets, model, target):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        directory = Path(tmp) / "bundle"
        directory.mkdir()
        for file, raw in assets.items():
            (directory / file).write_bytes(raw)
        tc.run("rojo", "build", str(directory / "default.project.json"), "-o", str(directory / model), capture=True)
        if target.exists():
            for file in (*assets, model):
                if tc.file_sha(gp.local(target, file)) != tc.file_sha(directory/file):
                    raise ValueError("El paquete local cambió. Conserva tus ediciones fuera de " + target.name)
        else:
            directory.rename(target)
