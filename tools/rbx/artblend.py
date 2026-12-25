"""Convierte una fuente local de confianza y conserva separadas las propuestas."""
from pathlib import Path
import subprocess
import tempfile

from . import meter14, perf14, art, artstage, gameplan as gp, meshcheck, toolchain as tc


def extract(args):
    d = art.direction(args.id)
    src = art.local(args.file)
    if src.suffix.lower() != ".blend" or not src.is_file():
        raise ValueError("Selecciona un .blend del proyecto.")
    original = art.fingerprint(src)
    base = gp.local(art.folder(args.id, True), "exports")
    base.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base, prefix="export-"))
    cmd = [artstage.blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", str(perf14.workers()), str(src),
           "--python-exit-code", "1", "-P", str(art.local("tools/art/extract.py")), "--", str(dest),
           "repair" if args.repair else "inspect"]
    proc = meter14.run(cmd, cwd=dest, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
    if proc.returncode:
        raise ValueError((proc.stdout + proc.stderr)[-1200:].decode("utf8", "replace"))
    if art.fingerprint(src) != original:
        raise ValueError("Cambió la fuente durante la exportación.")
    report = gp.read(dest / "inspection.json")
    mesh = meshcheck.inspect((dest/"candidate.glb").read_bytes())
    issues = report["issues"]
    if mesh["triangles"] > d["brief"]["max_triangles"]:
        issues.append("Excede el presupuesto del encargo.")
    if mesh["triangles"] != report["imported"]["triangles"]:
        issues.append("Difiere el recuento de Blender y del GLB.")
    candidate = (dest/"candidate.glb").relative_to(tc.ROOT).as_posix()
    result = dict(source_sha256=original, direction=d["digest"], sha256=mesh["sha256"], candidate=candidate,
                  initial=report["initial"]["triangles"], final=mesh["triangles"], repaired=report["changed"],
                  issues=issues, passed=not issues, installed=False)
    art.save(dest/"export.json", result)
    return result


def options(command):
    p = command("blend", "Evaluar modificadores y reimportar una copia estática de Blender", extract)
    p.add_argument("file")
    p.add_argument("--repair", action="store_true", help="Intentar reparar contornos que retroceden")
    p.set_defaults(strict_art=True)
