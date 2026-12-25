"""Medición de máscaras alineadas. El color y el fondo nunca definen la silueta."""
from pathlib import Path
import subprocess
import sys
import tempfile

from tools.art import pixels
from . import meter14, art, artsource, artstage, gameplan as gp, toolchain as tc


def validate(b):
    spec = b["target"]
    if (not isinstance(spec, dict) or set(spec) != {"image", "view", "min_iou"}
            or spec["image"] not in b["references"] or spec["view"] not in ("front", "side", "back", "top")
            or type(spec["min_iou"]) not in (float, int) or not 0 <= spec["min_iou"] <= 1):
        raise ValueError("target requiere image registrada, view ortográfica y min_iou de 0 a 1.")


def measure(reference, actual, overlay=None):
    w, h, ref = pixels.load(reference)
    u, v, img = pixels.load(actual)
    if (w, h) != (u, v) or w != h or w > 1024 or w < 64:
        raise ValueError("Renderiza al mismo tamaño que la guía cuadrada, entre 64 y 1024.")
    a, b = [bytes(x >= 128 for x in rgba[3::4]) for rgba in (ref, img)]
    if any(not min(mask) < max(mask) for mask in (a, b)):
        raise ValueError("Usa una silueta con fondo transparente y figura visible.")
    delta = []
    for i in range(10):
        start, end = (h*i//10)*w, (h*(i+1)//10)*w
        delta.append(round((sum(b[start:end])-sum(a[start:end]))/(end-start), 4))
    common = sum(i & j for i, j in zip(a, b))
    union = sum(a) + sum(b) - common
    if overlay:
        colors = (b"\x14\x1a\x26\xff", b"\xfc\x92\x59\xff", b"\x55\xcb\xdd\xff", b"\xdf\xe3\xf1\xff")
        rgba = bytearray()
        for i, j in zip(a, b):
            rgba.extend(colors[2*i+j])
        tc.write(overlay, pixels.png(w, h, rgba))
    return dict(iou=round(common/union, 6), missing=sum(a)-common, excess=sum(b)-common,
                band_fill_delta=delta)


def evaluate(path, spec, overlay=None):
    data = measure(art.local(spec["image"]), gp.local(path, spec["view"]+".png"), overlay)
    return dict(**data, **spec, passed=data["iou"] >= spec["min_iou"])


def companion(checkout, ref, actual, dest):
    source = artsource.pin(1)
    artsource.checked(source, checkout, "LICENSE")
    script = artsource.checked(source, checkout, "skills/blender-image-to-3d/scripts/compose_review.py")
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        file = Path(tmp)/"compose_review.py"
        tc.write(file, script)
        cmd = [sys.executable, "-I", str(file), "--ref", str(ref), "--render", str(actual),
               "--out", str(dest/"sheet.png"), "--measure", "--no-crop", "--gameplay-px", "128"]
        result = meter14.run(cmd, cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        if result.returncode:
            raise ValueError("Revisa Pillow en Python. " + result.stderr[-500:].decode("utf8", "replace"))
    return dict(ref=source["ref"], normalized=gp.read(dest/"sheet.json"))


def match(args):
    path, info = artstage.current(args.id)
    spec = info["direction"]["brief"].get("target")
    if not spec:
        raise ValueError("Define target en brief.json y vuelve a renderizar.")
    dest = Path(tempfile.mkdtemp(prefix="match-", dir=path))
    report = evaluate(path, spec, dest/"overlay.png")
    if args.game_skills:
        report["comparison"] = companion(args.game_skills, art.local(spec["image"]), path/(spec["view"]+".png"), dest)
    report.update(output=dest.relative_to(tc.ROOT).as_posix(), revision=path.name)
    art.save(dest/"result.json", report)
    return report


def options(command):
    p = command("match", "Comparar la silueta con una referencia alineada", match)
    p.add_argument("--game-skills", metavar="CLON")
    p.set_defaults(strict_art=True)
