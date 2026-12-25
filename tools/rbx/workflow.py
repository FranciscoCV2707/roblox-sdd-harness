"""Reanudación por fase. Los productos se sellan antes de exponerlos a la etapa siguiente."""
from pathlib import Path
import tempfile
from . import audioplan as ap, gameplan as gp, toolchain as tc


def inventory(root):
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or p.resolve() != p:
            raise ValueError("No se admiten enlaces en una entrega.")
        if p.is_file() and p != root / "checkpoint.json":
            files[p.relative_to(root).as_posix()] = tc.sha(p.read_bytes())
    return files


def stage(base, name, inputs, produce):
    base.mkdir(parents=True, exist_ok=True)
    destination = gp.local(base, ap.slug(name))
    binding = gp.digest(inputs)
    if destination.exists():
        data = gp.read(gp.local(destination, "checkpoint.json"))
        if data["binding"] != binding or data["files"] != inventory(destination) or data["seal"] != gp.digest(
                [binding, data["files"], data["result"]]):
            raise ValueError("Cambió la fase " + name + ". Conserva la copia y utiliza otro nombre de ejecución.")
        return destination, data["result"], True
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        path = Path(tmp).resolve() / name
        path.mkdir()
        result = produce(path)
        files = inventory(path)
        if not files:
            raise ValueError("Fase sin productos · " + name)
        ap.save(path / "checkpoint.json", dict(binding=binding, files=files, result=result,
                                                seal=gp.digest([binding, files, result])))
        path.rename(destination)
    return destination, result, False


def root(plan, run):
    return gp.local(tc.ROOT, "build/production/" + plan["spec"]["id"] + "/" +
                    ap.slug(run) + "-" + plan["identity"][:12])
