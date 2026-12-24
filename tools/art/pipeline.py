"""Exportación de lote y auditoría de modelos sin modificar el juego ni subir recursos."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import build, inspect_mesh, pixels
from .build import ROOT, require
from tools.rbx.toolchain import write

# Gabinete, frontal, marco, teclado, vidrio, fósforo y acentos.
COLORS = (
    ("E7CC99", "FFE5BA", "B4966E", "F3E0B8", "113D45", "75FFD2", "268981", "FF6838"),
    ("677990", "A4BCC7", "354760", "EAF9FF", "162452", "6DF4FF", "0B6698", "FC595D"),
    ("C87192", "F9C0CF", "8B446B", "FDEDD2", "472250", "FFF297", "8660A7", "E43C65"),
    ("383344", "585469", "8F869B", "988BA6", "160D28", "F68CFF", "6E55AE", "71E4D3"),
    ("123D46", "3F7E88", "13374B", "94CBD1", "0B2836", "FFB436", "4ACCB6", "F07142"),
)
SCHEMES = ("Marfil", "Nube", "Sakura", "Eclipse", "Abismo")
SURFACES = ("shell", "front", "rim", "keys", "glass", "phosphor", "teal", "orange")
SCRIPTS = ("tools/art/build.py", "tools/art/pipeline.py", "tools/art/preview.py")
PC = "assets/pc-beige"
BOB = "tools/integrations"
TRACKED = ROOT / "assets/pipeline.json"


def variant(source, index):
    require(0 <= index < 15, "Elige una de las 15 variantes.")
    form, palette = divmod(index, len(COLORS))
    model = deepcopy(source)
    model["name"] = SCHEMES[palette] + ("_Retro", "_Compacta", "_Panorama")[form]
    model["palette"].update({k: "#" + v for k, v in zip(SURFACES, COLORS[palette])})
    # Conserva el plano de apoyo y la pendiente relativa de las teclas.
    scales = ((1, 1, 1), (0.88, 0.84, 0.92), (1.15, 0.92, 0.90))[form]
    width, depth, height = scales
    for profile in model["profiles"]:
        for ring in profile["rings"]:
            ring[:] = [round(n*k, 6) for n, k in zip(ring, [depth, height, width, height, min(width, height)])]
    for block in model["blocks"]:
        for key in ("origin", "step", "size"):
            if key in block:
                block[key] = [round(n*k, 6) for n, k in zip(block[key], scales)]
        if "slope" in block:
            block["slope"] *= height / depth
    return model


def _hash(path):
    require(not path.is_symlink() and path.is_file(), f"Falta el archivo local {path.name}.")
    content = path.read_bytes()
    if path.suffix not in (".png", ".glb"):
        content = content.replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()


def _inspect(folder, kind, ports=6):
    sources, files = {}, []
    if kind == "switch":
        sources[f"{BOB}/switch.pipe"] = _hash(ROOT / BOB / "switch.pipe")
        files = ["switch.glb", "switch.png"]
        model, output = None, "switch"
    elif kind in ("pc", "obj"):
        scripts = SCRIPTS if kind == "pc" else SCRIPTS[:2]
        sources = {s: _hash(ROOT / s) for s in scripts}
        model = json.loads((folder / "model.json").read_bytes())
        expected, count = build.generate(model)
        require(all((folder / n).read_text(encoding="utf-8") == v for n, v in expected.items()),
                f"OBJ/MTL desactualizado en {folder.name}.")
        files = ["model.json", "pc.obj", "pc.mtl"]
        output = "pc"
        if kind == "pc":
            files.extend(["pc.glb", "preview.png"])
    else:
        raise ValueError("Tipo de exportación desconocido.")
    row = dict(kind=kind, sources=sources, files={s: _hash(folder / s) for s in files})
    if kind == "obj":
        row["mesh"] = {"triangles": count, "budget": model["budget"]}
        require(not any((folder / n).exists() for n in ("pc.glb", "preview.png")), "Derivados sin verificar.")
    else:
        if kind == "switch":
            require(type(ports) is int and 4 <= ports <= 12, "Número de puertos fuera de rango.")
            row["ports"] = ports
        row["mesh"] = inspect_mesh.inspect(folder / f"{output}.glb", model=model, ports=ports)
        with (folder / files[-1]).open("rb") as stream:
            w, h, _ = pixels.size(stream.read(33))
        row["preview"] = [w, h]
    return row


def _write(path, data):
    write(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def _verify(row, folder, kind):
    expected = _inspect(folder, kind, row.get("ports", 6))
    for section in ("sources", "files"):
        for name, digest in expected[section].items():
            require(row[section].get(name) == digest, f"Exportación desactualizada en {folder.name} por {name}.")
    require(row == expected, f"Métricas o archivos alterados en {folder.name}.")


def audit(directory=None):
    """Las rutas se deducen del tipo de lote. El manifiesto no puede fijar rutas arbitrarias."""
    if directory is None:
        rows = json.loads(TRACKED.read_bytes())
        require(set(rows) == {PC, BOB}, "Falta una exportación de referencia.")
        require(rows[BOB]["ports"] == 6, "El switch de referencia requiere seis puertos.")
        for key, kind in ((PC, "pc"), (BOB, "switch")):
            _verify(rows[key], ROOT / key, kind)
    else:
        batch = json.loads((directory / "pipeline.json").read_bytes())
        kind, rows = batch["kind"], batch["assets"]
        require(kind in ("obj", "pc", "switch") and 1 <= len(rows) <= 15, "Lote no compatible.")
        expected = ({"switch"} if kind == "switch" else {f"pc-{i+1:02}" for i in range(len(rows))})
        require(set(rows) == expected, "Faltan variantes.")
        for name, row in rows.items():
            path = directory / name
            require(not path.is_symlink(), "Enlace no permitido en el lote.")
            _verify(row, path, kind)
    return {name: row["mesh"] for name, row in rows.items()}


def _run(program, args):
    binary = shutil.which(program)
    require(binary, f"Instala {program} en PATH o usa el lote OBJ sin exportador.")
    # El modelo se construye localmente con la receta del proyecto.
    subprocess.run([binary, *map(str, args)], timeout=240, check=True, stdout=subprocess.DEVNULL)


def _generate(folder, kind, model=None, ports=6, draft=False):
    folder.mkdir()
    if kind == "switch":
        require(type(ports) is int and 4 <= ports <= 12, "Elige entre 4 y 12 puertos.")
        _run("bob", ["eval", "--json", "--scene", "--set", f"ports={ports}",
                     "--out", folder / "switch.glb", "--render", folder / "switch.png",
                     ROOT / BOB / "switch.pipe"])
    else:
        if draft:
            _write(folder / "model.json", model)
        else:
            shutil.copyfile(build.MODEL, folder / "model.json")
        for name, contents in build.generate(model)[0].items():
            (folder / name).write_bytes(contents.encode())
        if kind == "pc":
            _run("blender", ["-b", "--factory-startup", "--disable-autoexec", "-t", "4",
                             "--python-exit-code", "1", "-P", ROOT / SCRIPTS[-1], "--", folder,
                             *(["--draft"] if draft else [])])
    return _inspect(folder, kind, ports)


def batch(out, count=15, blender=False, ports=None):
    require(not out.exists() and not out.is_symlink(), "El directorio de salida debe ser nuevo.")
    require(type(count) is int and 1 <= count <= 15, "Elige entre 1 y 15 variantes.")
    out.parent.mkdir(parents=True, exist_ok=True)
    kind = "switch" if ports is not None else ("pc" if blender else "obj")
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".lote-") as tmp:
        folder = Path(tmp).resolve() / "lote"
        folder.mkdir()
        if kind == "switch":
            rows = {"switch": _generate(folder / "switch", kind, ports=ports)}
        else:
            source = json.loads(build.MODEL.read_bytes())
            rows = {f"pc-{i+1:02}": _generate(folder / f"pc-{i+1:02}", kind, variant(source, i), draft=True)
                    for i in range(count)}
        _write(folder / "pipeline.json", {"kind": kind, "assets": rows})
        report = audit(folder)
        folder.rename(out)
    return report


def export(kind):
    """Actualiza solo la entrada regenerada y verificada, tras finalizar el render."""
    require(kind in ("pc", "switch"), "Referencia desconocida.")
    key = PC if kind == "pc" else BOB
    tracked = json.loads(TRACKED.read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve() / "reference"
        model = json.loads(build.MODEL.read_bytes()) if kind == "pc" else None
        row = _generate(folder, kind, model)
        for name in row["files"]:
            if name != "model.json":
                write(ROOT / key / name, (folder / name).read_bytes())
        tracked[key] = row
        _write(TRACKED, tracked)
    return row["mesh"]
