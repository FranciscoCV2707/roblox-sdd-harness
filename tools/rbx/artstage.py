"""Render reproducible desde una copia exacta. Los borradores anteriores se conservan."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import art, gameplan as gp, meshcheck, toolchain as tc

VIEWS = ("front", "three", "side", "mobile")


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
        if name not in {v + ".png" for v in VIEWS} | {"report.json", "lod.glb", "lod.png"} or (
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


def render(args):
    d = art.direction(args.id)
    raw, mesh = art.intake(d)
    base = art.folder(args.id, True)
    base.mkdir(parents=True, exist_ok=True)
    if not (64 <= args.size <= 1024 and 0 <= args.ratio < 1):
        raise ValueError("Tamaño de 64 a 1024. Reducción entre 0 y 1 sin incluir 1.")
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        src, dest = Path(tmp)/"input.glb", Path(tmp)/"stage"
        src.write_bytes(raw)
        tool = art.local("tools/art/atelier.py")
        command = [blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", "4",
                   "--python-exit-code", "1", "-P", str(tool), "--", str(src), str(dest),
                   "--size", str(args.size), "--ratio", str(args.ratio)]
        proc = subprocess.run(command, cwd=tmp, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
        if proc.returncode:
            raise ValueError("Blender falló. " + (proc.stdout + proc.stderr)[-1300:].decode("utf8", "replace"))
        report = gp.read(dest / "report.json")
        names = ["report.json"] + [v + ".png" for v in VIEWS]
        if report["lod"]:
            lod = meshcheck.inspect((dest / "lod.glb").read_bytes())
            if not lod["triangles"] == report["lod"]["triangles"] < mesh["triangles"]:
                raise ValueError("El LOD no coincide con lo reimportado.")
            names.extend(["lod.glb", "lod.png"])
        size = report["bounds"]["size"]
        if size[0] <= 0:
            raise ValueError("El frente no tiene ancho. Orienta el GLB hacia +Z.")
        issues = list(mesh["issues"])
        for field, label in (("degenerate", "caras degeneradas"), ("reversed", "volúmenes invertidos")):
            if report[field]:
                issues.append(f"{report[field]} {label}")
        if report["triangles"] != mesh["triangles"]:
            issues.append("Revisa la diferencia de triángulos al importar.")
        info = dict(mesh=mesh, direction=d, report=report, issues=issues, tool=art.fingerprint(tool),
                    studs=[round(x / size[0] * d["brief"]["width_studs"], 4) for x in size],
                    files={n: art.fingerprint(dest / n) for n in names})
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
    p = command("render", "Renderizar cuatro vistas y probar una malla de fondo", render)
    p.add_argument("--size", type=int, default=384)
    p.add_argument("--ratio", type=float, default=.45)
