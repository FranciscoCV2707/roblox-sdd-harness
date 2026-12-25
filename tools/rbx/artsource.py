"""Adaptadores opcionales de revisiones conocidas. Sin descargas ni rutas de importación externas."""
import hashlib
from pathlib import Path
import subprocess
import tempfile

from . import meter14, perf14, art, artstage, gameplan as gp, toolchain as tc


def pin(index):
    return gp.read(art.local("tools/art/sources.json"))[index]


def checked(source, checkout, name):
    root = Path(checkout).expanduser().resolve(strict=True)
    meta = next(e for e in source["entries"] if e["path"] == name)
    path = gp.local(root, name)
    if not path.is_file() or path.stat().st_size > meta["bytes"] * 2:
        raise ValueError("Falta o cambió " + name + " en " + source["ref"])
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("Contenido distinto del fijado en " + source["ref"] + " para " + name)
    return data


def modeler(args):
    source = pin(0)
    checked(source, args.checkout, "LICENSE")
    script = checked(source, args.checkout, "scripts/check_geometry.py")
    d = art.direction(args.id)
    raw, mesh = art.intake(d)
    root = gp.local(art.folder(args.id, True), "modeler")
    root.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="check-", dir=root))
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        work = Path(tmp)
        tc.write(work/"check_geometry.py", script)
        tc.write(work/"input.glb", raw)
        cmd = [artstage.blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", str(perf14.workers()),
               "--python-exit-code", "1", "-P", str(art.local("tools/art/second.py")), "--", str(work)]
        proc = meter14.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, cwd=work, timeout=240)
        if proc.returncode:
            raise ValueError((proc.stdout+proc.stderr)[-1000:].decode("utf8", "replace"))
        data = gp.read(work/"audit.json")
    art.save(dest/"audit.json", dict(ref=source["ref"], sha256=mesh["sha256"], data=data))
    return dict(ref=source["ref"], path=(dest/"audit.json").relative_to(tc.ROOT).as_posix(),
                issues=data["errors"], warnings=data["warnings"], passed=not data["errors"])


def options(command):
    p = command("modeler", "Segunda revisión con Blender Modeler local verificado", modeler)
    p.add_argument("checkout")
    p.set_defaults(strict_art=True)
