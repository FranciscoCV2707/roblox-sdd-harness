"""Los tratamientos 3D generan propuestas aisladas, nunca reemplazan el GLB del proyecto."""
from pathlib import Path
import re
import subprocess
import tempfile

from tools.art import pixels
from . import meter14, perf14, art, artstage, gameplan as gp, meshcheck, toolchain as tc


def config_file(rel):
    path = art.local(rel)
    if path.suffix.lower() != ".json" or path.stat().st_size > 262144:
        raise ValueError("Elige una configuración JSON de hasta 256 KiB.")
    return gp.read(path)


def finishes(rel):
    data = config_file(rel) if rel else {}
    files = {}
    if not isinstance(data, dict) or len(data) > 64:
        raise ValueError("Se requiere un objeto con hasta 64 materiales.")
    for name, patch in data.items():
        if not name.isprintable() or not name.strip() or not isinstance(patch, dict) or not patch:
            raise ValueError("Indica el nombre exacto de cada material y sus ajustes.")
        for field, value in patch.items():
            if field == "color":
                if not isinstance(value, str) or not re.fullmatch("#[A-Fa-f0-9]{6}", value) or "color_map" in patch:
                    raise ValueError("Elige color #RRGGBB o color_map.")
            elif field in ("roughness", "metallic"):
                if type(value) not in (int, float) or not 0 <= value <= 1 or "mr_map" in patch:
                    raise ValueError("Elige factores de 0 a 1 o mr_map.")
            elif field in ("color_map", "normal_map", "mr_map"):
                src = art.local(value)
                if src.suffix.lower() != ".png" or src.stat().st_size > 8*1024**2:
                    raise ValueError("Usa mapas PNG de hasta 8 MiB.")
                w, h, rgba = pixels.load(src)
                if max(w, h) > 2048:
                    raise ValueError("Reduce el lado máximo del mapa a 2048.")
                raw = pixels.png(w, h, rgba)
                key = tc.sha(raw) + ".png"
                files[key] = raw
                patch[field] = key
                if sum(map(len, files.values())) > 32*1024**2 or len(files) > 24:
                    raise ValueError("Reduce los mapas de entrada a 24 y 32 MiB en total.")
            else:
                raise ValueError("Ajuste PBR desconocido · " + field)
    return data, files


def execute(key, worker, config, files, *, candidate=None):
    if worker not in ("surface", "puppet"):
        raise ValueError("Tratamiento desconocido.")
    direction = art.direction(key)
    raw, mesh = art.intake(direction) if candidate is None else (candidate, meshcheck.inspect(candidate))
    if mesh["skinned"] or mesh["animations"]:
        raise ValueError("Usa una copia estática sin animaciones ni esqueleto previo.")
    tool = art.local("tools/art/" + worker + ".py")
    engine = artstage.blender()
    root = art.folder(key, True)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage = Path(temp)
        tc.write(stage / "source.glb", raw)
        for name, content in files.items():
            if not re.fullmatch("[a-f0-9]{64}\\.png", name) or tc.sha(content) != name[:-4]:
                raise ValueError("Mapa de material incorrecto.")
            tc.write(stage / name, content)
        art.save(stage / "settings.json", config)
        out = stage / "output"
        out.mkdir()
        cmd = [engine, "-b", "--factory-startup", "--disable-autoexec", "-t", str(perf14.workers()),
               "--python-exit-code", "1", "-P", str(tool), "--", str(stage)]
        process = meter14.run(cmd, cwd=stage, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
        if process.returncode:
            raise ValueError("Blender · " + (process.stdout + process.stderr)[-1600:].decode("utf8", "replace"))
        report = gp.read(gp.local(out, "report.json"))
        target = gp.local(out, worker + ".glb")
        if target.stat().st_size > 64*1024**2:
            raise ValueError("Salida mayor de 64 MiB.")
        model = meshcheck.inspect(target.read_bytes())
        if (report["after"]["triangles"] != model["triangles"] or report["after"]["degenerate"]
                or report["after"]["reversed"] or model["triangles"] > direction["brief"]["max_triangles"]):
            raise ValueError("Revisa geometría, orientación o presupuesto antes de usar esta variante.")
        if worker == "puppet" and not (model["skinned"] and model["animations"]):
            raise ValueError("El GLB perdió la animación o el esqueleto.")
        if model["textures"] < mesh["textures"] and not config.get("materials"):
            raise ValueError("La reexportación perdió texturas. Revisa el original.")
        files_out = {p.name: art.fingerprint(p) for p in out.iterdir() if p.is_file()}
        if worker + ".blend" not in files_out:
            raise ValueError("Falta la fuente editable.")
        receipt = dict(direction=direction["digest"], source=mesh["sha256"], config=config,
                       worker=art.fingerprint(tool), outputs=files_out, studio="pending", approved=False)
        art.save(out / "receipt.json", receipt)
        dest = Path(tempfile.mkdtemp(dir=root, prefix=worker + "-"))
        out.rename(dest / "preview")
    return dict(output=(dest / "preview").relative_to(tc.ROOT).as_posix(), model=model, report=report,
                installed=False, studio="pending")


def run(args):
    data, files = finishes(args.finish)
    return execute(args.id, "surface", dict(materials=data, quads=args.quads,
                                            bake_color=getattr(args, "bake_color", None)), files)


def options(command):
    p = command("surface", "Preparar UV, acabados PBR y una copia editable con cuadriláteros", run)
    p.add_argument("--finish", metavar="ACABADOS.json", help="Materiales y ajustes por nombre")
    p.add_argument("--quads", action="store_true", help="Unir triángulos planos compatibles en el archivo de Blender")
    p.add_argument("--bake-color", type=int, choices=(128, 256, 512, 1024, 2048),
                   help="Hornear un atlas de albedo adicional al tamaño indicado")
