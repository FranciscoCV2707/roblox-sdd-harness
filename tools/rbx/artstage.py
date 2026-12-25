"""Render reproducible desde una copia exacta. Los borradores anteriores se conservan."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import meter14, perf14, art, gameplan as gp, meshcheck, toolchain as tc

VIEWS = ("front", "three", "side", "mobile")
EXTRA = ("back", "top", "other", "rear", "clay")


def blender():
    binary = shutil.which("blender")
    if not binary and os.name == "nt":
        location = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
        binary = next(iter(sorted(location.glob("Blender */blender.exe"), reverse=True)), None)
    if not binary:
        raise ValueError("Instala Blender y agrega blender al PATH. Prueba art inspect sin Blender.")
    return str(binary)


def record(key, revision):
    if not re.fullmatch("[0-9a-f]{24}", revision):
        raise ValueError("Identificador de revisión inválido.")
    path = gp.local(art.folder(key, True), revision)
    info = gp.read(gp.local(path, "record.json"))
    if gp.digest(info)[:24] != revision:
        raise ValueError("El registro de la revisión cambió.")
    for name, digest in info["files"].items():
        if name not in {v + ".png" for v in VIEWS + EXTRA} | {"report.json", "lod.glb", "lod.png"} or (
                art.fingerprint(gp.local(path, name)) != digest):
            raise ValueError("Exportación alterada. Repite art render.")
    return path, info


def current(key):
    d = art.direction(key)
    latest = gp.read(gp.local(art.folder(key, True), "current.json"))
    path, info = record(key, latest["revision"])
    if info["mesh"] != art.intake(d)[1] or info["direction"] != d:
        raise ValueError("Cambió el modelo o el encargo. Repite art render.")
    return path, info


def process(args, d, raw, mesh, dest, recipe=None):
    if not (64 <= args.size <= 1024 and 0 <= args.ratio < 1):
        raise ValueError("Tamaño de 64 a 1024. Reducción entre 0 y 1 sin incluir 1.")
    src = gp.local(dest.parent, dest.name + ".glb")
    tc.write(src, raw)
    tool = art.local("tools/art/atelier.py")
    command = [blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", str(perf14.workers()),
               "--python-exit-code", "1", "-P", str(tool), "--", str(src), str(dest),
               "--size", str(args.size), "--ratio", str(args.ratio)]
    if "geometry" in d["brief"]:
        rules = gp.local(dest.parent, dest.name + "-rules.json")
        art.save(rules, d["brief"]["geometry"])
        command.extend(["--rules", str(rules)])
    draft = None
    if args.ratio and recipe:
        from .artmake import simplified
        draft = simplified(recipe, args.ratio)
        if draft:
            candidate = gp.local(dest.parent, dest.name + "-light.glb")
            tc.write(candidate, draft)
            command.extend(["--designed", str(candidate)])
    proc = meter14.run(command, cwd=dest.parent, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
    if draft:
        candidate.unlink(missing_ok=True)
    if proc.returncode:
        raise ValueError("Blender falló. " + (proc.stdout + proc.stderr)[-1300:].decode("utf8", "replace"))
    report = gp.read(dest / "report.json")
    names = ["report.json"] + [v + ".png" for v in VIEWS + EXTRA]
    if report["lod"]:
        lod = meshcheck.inspect((dest / "lod.glb").read_bytes())
        if not lod["triangles"] == report["lod"]["triangles"] < mesh["triangles"]:
            raise ValueError("El LOD no coincide con lo reimportado.")
        names.extend(["lod.glb", "lod.png"])
    size = report["bounds"]["size"]
    if size[0] <= 0:
        raise ValueError("El frente no tiene ancho. Orienta el GLB hacia +Z.")
    issues = list(mesh["issues"]) + report["geometry"]["issues"]
    for field, label in (("degenerate", "caras degeneradas"), ("reversed", "volúmenes invertidos")):
        if report[field]:
            issues.append(f"{report[field]} {label}")
    if report["triangles"] != mesh["triangles"]:
        issues.append("Revisa la diferencia de triángulos al importar.")
    info = dict(mesh=mesh, direction=d, report=report, issues=issues, tool=art.fingerprint(tool),
                studs=[round(x / size[0] * d["brief"]["width_studs"], 4) for x in size],
                files={n: art.fingerprint(dest / n) for n in names})
    return info


def render(args):
    d = art.direction(args.id)
    raw, mesh = art.intake(d)
    base = art.folder(args.id, True)
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        dest = Path(tmp) / "stage"
        receipt = gp.local(art.folder(args.id), "generated.json")
        generated = gp.read(receipt) if receipt.is_file() else {}
        recipe = generated.get("recipe") if generated.get("sha256") == mesh["sha256"] else None
        info = process(args, d, raw, mesh, dest, recipe)
        report, issues = info["report"], info["issues"]
        revision = gp.digest(info)[:24]
        art.save(dest / "record.json", info)
        final = gp.local(base, revision)
        if not final.exists():
            dest.rename(final)
        record(args.id, revision)
        pointer = gp.local(base, "current.json")
        previous = gp.read(pointer) if pointer.exists() else {}
        before = previous.get("revision")
        art.save(pointer, dict(revision=revision, previous=before if before != revision else previous.get("previous")))
    return dict(revision=revision, path=final.relative_to(tc.ROOT).as_posix(), studs=info["studs"],
                issues=issues, warnings=mesh["warnings"]+report["warnings"], triangles=mesh["triangles"],
                lod=report["lod"], studio="pending")


def options(command):
    p = command("render", "Renderizar ocho vistas y arcilla y probar una malla de fondo", render)
    p.add_argument("--size", type=int, default=384)
    p.add_argument("--ratio", type=float, default=.45)
