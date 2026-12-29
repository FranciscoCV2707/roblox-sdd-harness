"""Acabado y revisión de GLB en un proceso desechable de Blender."""
from collections import Counter
import math
import os
from pathlib import Path
import subprocess
import tempfile

from tools.art import pixels
from . import art, artmatch, artstage, gameplan as gp, meshcheck, meter14, perf14, toolchain as tc


def engine():
    # Selección local para este comando. Nunca modificar el PATH del proyecto o de Studio.
    selected = os.environ.get("RBX_MODEL_BLENDER")
    # PATH admite directorios relativos. Fijar la ruta antes de cambiar a la carpeta efímera.
    path = Path(selected) if selected else Path(artstage.blender()).absolute()
    if (not path.is_absolute() or path.drive.startswith("\\\\")
            or path.name.lower() not in ("blender", "blender.exe") or not path.is_file()
            or not os.access(path, os.X_OK)):
        raise ValueError("Elige una ruta absoluta a un ejecutable local con RBX_MODEL_BLENDER.")
    return str(path)


def isolated_env(stage):
    # Conservar las rutas del sistema en Windows y los límites de CPU. Excluir credenciales,
    # configuración de extensiones y rutas de módulos heredadas de los agentes.
    keep = {"PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "OS",
            "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA", "PROCESSOR_ARCHITECTURE",
            "NUMBER_OF_PROCESSORS", "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", *perf14.THREADS}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    profile = stage / "profile"
    profile.mkdir(mode=0o700)
    for name in ("BLENDER_USER_RESOURCES", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                 "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "TEMP", "TMP", "TMPDIR"):
        env[name] = str(profile)
    return env


def options(args, mesh, brief):
    if args.ratio is not None and not .25 <= args.ratio <= .95:
        raise ValueError("Elige una proporción de triángulos de 0.25 a 0.95.")
    if args.density is not None and not 0 < args.density <= 65536:
        raise ValueError("Indica la densidad deseada en píxeles por stud.")
    if not 1 <= args.fps <= 60:
        raise ValueError("Usa de 1 a 60 fps.")
    if args.loop and not mesh["animations"]:
        raise ValueError("La prueba de cierre necesita un clip.")
    if mesh["animations"] and (mesh["animations"] != 1 or not mesh["skinned"]):
        raise ValueError("Reimporta un solo clip de esqueleto por GLB para medir las articulaciones.")
    if mesh["skinned"] and (args.ratio or args.quads or args.atlas):
        raise ValueError("Conserva el rig. Optimiza u hornea la malla estática antes de animar.")
    if mesh["triangles"] > 300000:
        raise ValueError("Divide el modelo en piezas de hasta 300 000 triángulos para esta revisión.")
    return dict(width=brief["width_studs"], atlas=args.atlas, resolution=args.resolution,
                density=args.density, ratio=args.ratio, quads=bool(args.quads or args.ratio),
                family=args.family, fps=args.fps, loop=args.loop, animated=bool(mesh["animations"]))


def histogram(path):
    _, _, data = pixels.load(path)
    return Counter(tuple(data[i+j] // 32 for j in range(3)) for i in range(0, len(data), 4)
                   if data[i+3] >= 128)


def compare(out, left, right, channel):
    """Las máscaras se comparan por posición y el color visible por distribución."""
    result = {}
    for view in ("front", "side"):
        a, b = [out / f"{label}-{view}.png" for label in (left, right)]
        stats = artmatch.measure(a, b, out / f"{channel}-{view}-diff.png")
        x, y = histogram(a), histogram(b)
        nx, ny = sum(x.values()), sum(y.values())
        stats["color_overlap"] = round(sum(min(x[k]/nx, y[k]/ny) for k in x.keys() & y.keys()), 4)
        result[view] = stats
    return result


def assess(out, mesh, budget, cfg, report):
    issues, warnings = [], list(mesh["warnings"])
    before, after = report["before"], report["after"]
    if before["triangles"] != mesh["triangles"]:
        raise ValueError("La geometría importada no corresponde al GLB.")
    if after["triangles"] > budget:
        issues.append("Supera los triángulos del encargo. Divide las piezas o ensaya una reducción.")
    if after["degenerate"] or after["reversed"]:
        issues.append("Corrige caras degeneradas o volúmenes invertidos.")
    if cfg["quads"] or cfg["atlas"]:
        path = gp.local(out, "candidate.glb")
        if path.stat().st_size > 64 * 1024**2:
            raise ValueError("La propuesta excede 64 MiB.")
        proposal = meshcheck.inspect(path.read_bytes())
        if (not (out / "candidate.blend").is_file() or proposal["triangles"] != after["triangles"]
                or proposal["textures"] < mesh["textures"]
                or any(after[k] < before[k] for k in ("meshes", "materials", "uv_meshes"))):
            raise ValueError("La reimportación alteró mallas, materiales, UV o texturas.")
        delta = max(math.dist(after["bounds"][k], before["bounds"][k]) for k in ("center", "size"))
        if delta > .05 * max(before["bounds"]["size"]):
            issues.append("La propuesta se desplazó o cambió de tamaño más del 5 %.")
        if cfg["ratio"] and after["triangles"] >= before["triangles"]:
            issues.append("No hubo reducción. Prueba un LOD manual.")
        if not cfg["ratio"] and after["triangles"] != before["triangles"]:
            issues.append("La retopología cambió el recuento de triángulos.")
        report["preservation"] = compare(out, "source", "result", "shape")
        if min(v["iou"] for v in report["preservation"].values()) < .95:
            issues.append("La silueta cambió. Revisa las diferencias o reduce menos.")
    if cfg["atlas"]:
        if not (out / "atlas.blend").is_file():
            raise ValueError("Falta la escena con las coordenadas del atlas.")
        for name in ("albedo", "normal", "ao"):
            w, h, _ = pixels.load(out / (name + ".png"))
            if w != h or w != cfg["atlas"]:
                raise ValueError("Tamaño incorrecto en el mapa " + name)
    density = report["texels"]
    if density["mapped_pct"] < 99:
        warnings.append("Hay superficie sin UV o con UV de área nula. Comprueba si usa una paleta.")
    if cfg["density"] and density["on_target_pct"] < 80:
        issues.append("Menos del 80 % de la superficie queda a ±25 % de la densidad pedida.")
    if cfg["family"]:
        report["family_views"] = compare(out, "family", "result", "family")
        if any(v["color_overlap"] < .45 or v["iou"] < .60 for v in report["family_views"].values()):
            warnings.append("Revisa el parentesco visual de frente y perfil. Considera diferencias intencionales.")
        if report["materials"] != report["family_materials"]:
            warnings.append("Las respuestas PBR difieren. Contrasta los mapas y los acabados con el encargo.")
    if cfg["animated"]:
        motion = report["motion"]
        if motion["bad_frames"]:
            issues.append("Hay aristas estiradas o comprimidas. Revisa los pesos en motion.bad_frames.")
        if motion["travel_studs"] < .00001 * cfg["width"]:
            issues.append("La animación no desplaza la geometría.")
        if cfg["loop"] and motion["closure_studs"] > .001 * cfg["width"]:
            issues.append("El final del clip no enlaza con la primera pose.")
    return issues, warnings


def run(args):
    direction = art.direction(args.id)
    brief = direction["brief"]
    if args.source is not None:
        if art.local(args.source).suffix.lower() != ".glb":
            raise ValueError("Usa un GLB local para la reimportación.")
        direction = dict(direction, brief=dict(brief, source=args.source))
    raw, mesh = art.intake(direction)
    cfg = options(args, mesh, brief)
    family, reference = None, None
    if args.family:
        family, reference = art.intake(art.direction(args.family))
        if reference["triangles"] > 300000:
            raise ValueError("Reduce la referencia a 300 000 triángulos.")
    worker = art.local("tools/art/finish21.py")
    binary = engine()
    root = art.folder(args.id, True)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        tc.write(stage / "source.glb", raw)
        if family:
            tc.write(stage / "family.glb", family)
        art.save(stage / "settings.json", cfg)
        out = stage / "output"
        out.mkdir()
        cmd = [binary, "-b", "--factory-startup", "--disable-autoexec", "--offline-mode",
               "-t", str(perf14.workers()), "--python-exit-code", "1", "-P", str(worker), "--", str(stage)]
        proc = meter14.run(cmd, cwd=stage, env=isolated_env(stage), timeout=300,
                           capture_output=True, stdin=subprocess.DEVNULL)
        if proc.returncode:
            detail = (proc.stdout + proc.stderr)[-1500:].decode("utf8", "replace")
            raise ValueError("Revisa Blender 4.3+ con glTF y Cycles. " + detail)
        report = gp.read(gp.local(out, "report.json"))
        issues, warnings = assess(out, mesh, brief["max_triangles"], cfg, report)
        report.update(issues=issues, warnings=warnings, passed=not issues, studio="pending", approved=False)
        art.save(out / "report.json", report)
        receipt = dict(direction=direction["digest"], source=mesh["sha256"], config=cfg,
                       family=reference["sha256"] if reference else None, worker=art.fingerprint(worker),
                       outputs={p.name: art.fingerprint(p) for p in out.iterdir() if p.is_file()},
                       approved=False, installed=False, studio="pending")
        art.save(out / "receipt.json", receipt)
        dest = Path(tempfile.mkdtemp(dir=root, prefix="model-")) / "preview"
        out.rename(dest)
    return dict(output=dest.relative_to(tc.ROOT).as_posix(), report=report, passed=not issues,
                installed=False, approved=False, studio="pending")


def register(sub):
    p = sub.add_parser("model", help="Revisar densidad, articulaciones, materiales y siluetas en Blender")
    p.add_argument("id", help="Encargo de art init")
    p.add_argument("--source", help="GLB relativo al proyecto, por ejemplo el resultado de art puppet")
    p.add_argument("--family", metavar="ID", help="Contrastar dos vistas con otro encargo")
    p.add_argument("--quads", action="store_true", help="Unir triángulos compatibles en una copia editable")
    p.add_argument("--ratio", type=float, help="Conservar aproximadamente esta fracción de triángulos (0.25–0.95)")
    p.add_argument("--atlas", type=int, choices=(128, 256, 512, 1024), help="Hornear albedo, normales y AO")
    p.add_argument("--resolution", type=int, default=1024, choices=(128, 256, 512, 1024, 2048, 4096),
                   help="Lado supuesto para medir las UV originales sin --atlas")
    p.add_argument("--density", type=float, help="Objetivo en píxeles por stud")
    p.add_argument("--fps", type=int, default=24, help="Frecuencia de muestreo del clip reimportado")
    p.add_argument("--loop", action="store_true", help="Exigir continuidad del final al inicio")
    p.set_defaults(handler=art.run, action=run, strict_art=True)
