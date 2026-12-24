"""Presupuestos de una escena en varias parcelas. Las mediciones requieren un informe de Studio."""
import json
import math
from pathlib import Path

from . import optimize, studio_test, toolchain as tc

TARGETS = {
    "low": dict(parts=500, collidable=200, neon=100, peak_nearby_parts=300, triangles=75000,
                texture_mib=32, mesh_instances=150, min_fps=30, max_memory_mb=850, max_frame_ms=65),
    "mobile": dict(parts=1500, collidable=600, neon=300, peak_nearby_parts=700, triangles=185000,
                   texture_mib=96, mesh_instances=500, min_fps=30, max_memory_mb=1300, max_frame_ms=50),
    "desktop": dict(parts=4000, collidable=1600, neon=800, peak_nearby_parts=1800, triangles=450000,
                    texture_mib=256, mesh_instances=1200, min_fps=60, max_memory_mb=2500, max_frame_ms=35),
}

ADVICE = {
    "parts": "Simplifica decoraciones repetidas por estación.",
    "collidable": "Limita las colisiones a superficies y obstáculos necesarios.",
    "neon": "Reduce los indicadores luminosos repetidos por módulo.",
    "peak_nearby_parts": "Divide la zona más densa y mide el recorrido en Studio.",
    "triangles": "Reduce triángulos por copia con assets optimize --lod.",
    "texture_mib": "Reduce la resolución o reutiliza texturas.",
    "mesh_instances": "Revisa la cantidad de submallas y copias.",
    "min_fps": "Mide el tiempo de fotograma en el equipo objetivo.",
    "max_memory_mb": "Mide la memoria antes y después de cada reaparición.",
    "max_frame_ms": "Localiza el pico en MicroProfiler durante el mismo recorrido.",
}


def numeric(x):
    return type(x) in (int, float) and -1e9 <= x <= 1e9


def limits(target, changes=None):
    params = TARGETS[target].copy()
    if changes is not None:
        if not isinstance(changes, dict) or any(k not in params or not numeric(v) or v <= 0
                                                for k, v in changes.items()):
            raise ValueError("Perfil inválido. Indica umbrales conocidos con números positivos.")
        params.update(changes)
    return params


def over(metrics, budget):
    return {k: dict(value=v, limit=budget[k], recommendation=ADVICE[k])
            for k, v in metrics.items() if k in budget
            and (v < budget[k] if k == "min_fps" else v > budget[k])}


def boxes(scene):
    parts = scene.get("parts")
    if (type(scene.get("schema")) is not int or scene["schema"] != 1
            or not isinstance(parts, list) or not 1 <= len(parts) <= 5000):
        raise ValueError("Usa scene.json de scene create con hasta 5000 piezas.")
    for part in parts:
        for field in ("size", "position"):
            v = part.get(field)
            if (not isinstance(v, list) or len(v) != 3 or not all(numeric(n) for n in v)
                    or (field == "size" and min(v) <= 0)):
                raise ValueError(f"Geometría inválida en {field}.")
        if (type(part.get("collidable")) is not bool or part.get("triangles") != 12
                or part.get("material") not in ("SmoothPlastic", "Neon")):
            raise ValueError("Pieza fuera del esquema de bloques nativos.")
        yield (*part["position"], *(n / 2 for n in part["size"]))


def peak(boxes_, plots, radius):
    # Recorrido por el centro de la parcela. Las demás se distribuyen en el eje X.
    width = max(x + hx for x, _, _, hx, _, _ in boxes_) - min(x - hx for x, _, _, hx, _, _ in boxes_)
    back = min(z - hz for _, _, z, _, _, hz in boxes_)
    front = max(z + hz for _, _, z, _, _, hz in boxes_)
    route = [front + (back - front) * i / 16 for i in range(17)]
    counts = [0] * len(route)
    for plot in range(plots):
        offset = (plot - plots // 2) * (width + 8)
        for x, y, z, hx, hy, hz in boxes_:
            d2 = max(0, abs(x + offset) - hx) ** 2 + max(0, abs(y - 5) - hy) ** 2
            if d2 > radius ** 2:
                continue
            reach = math.sqrt(radius ** 2 - d2) + hz
            for i, camera in enumerate(route):
                if abs(z - camera) <= reach:
                    counts[i] += 1
    return max(counts), round(route[counts.index(max(counts))], 3)


def estimate(scene, plots=1, radius=24, mesh=None, copies=1):
    if (type(plots) is not int or not 1 <= plots <= 32 or not numeric(radius) or not 0 < radius <= 1024
            or type(copies) is not int or not 1 <= copies <= 500 or (mesh is None and copies != 1)):
        raise ValueError("Revisa parcelas (1–32), radio (0–1024] y copias de GLB (1–500).")
    geometry = list(boxes(scene))
    maximum, z = peak(geometry, plots, radius)
    parts = len(geometry) * plots
    detail = dict(parts=parts, triangles=parts * 12, mesh_instances=0, texture_mib=0,
                  peak_nearby_parts=maximum, peak_z=z,
                  collidable=sum(p["collidable"] for p in scene["parts"]) * plots,
                  neon=sum(p["material"] == "Neon" for p in scene["parts"]) * plots)
    if mesh:
        detail["triangles"] += mesh["triangles"] * plots * copies
        detail["mesh_instances"] = mesh["instances"] * plots * copies
        # Un solo conjunto de imágenes reutilizadas. RGBA8 con cadena completa de mipmaps.
        pixels = 0
        for w, h in mesh["textures"]:
            while True:
                pixels += w * h
                if w == h == 1:
                    break
                w, h = max(1, w // 2), max(1, h // 2)
        detail["texture_mib"] = pixels * 4 / (1024 ** 2)
    return detail


def observation(report):
    meta, _ = studio_test.checked()
    if (any(report.get(k) != v for k, v in meta.items())
            or report.get("errors") != [] or report.get("origin") not in ("run", "import")
            or studio_test.validate(report["observed"], meta["ticket"])):
        raise ValueError("Se necesita un informe de Studio válido de la copia de QA actual.")
    clients = report["observed"]["clients"]
    return dict(ticket=meta["ticket"], origin=report["origin"], min_fps=min(c["fps"] for c in clients),
                max_frame_ms=max(c["worstFrameMs"] for c in clients),
                max_memory_mb=max(c["memoryMb"] for c in clients))


def read(path, maximum):
    if not path.is_file() or path.stat().st_size > maximum:
        raise ValueError(f"Archivo ausente o fuera de tamaño permitido en {path}")
    return path.read_bytes()


def run(args):
    dest = tc.ROOT / "build/performance.json"
    if any(path and path.resolve() == dest.resolve()
           for path in (args.scene, args.mesh, args.profile, args.studio_report)):
        raise ValueError("No uses el informe de salida como entrada.")
    dest.unlink(missing_ok=True)
    raw = read(args.scene, 8 * 1024 * 1024)
    room = json.loads(raw)
    budget = limits(args.target)
    if args.profile:
        changes = json.loads(read(args.profile, 8192))
        if not isinstance(changes, dict):
            raise ValueError("Se necesita un objeto de umbrales.")
        budget = limits(args.target, changes)
    mesh = optimize.inspect(read(args.mesh, optimize.MAX_FILE)) if args.mesh else None
    estimates = estimate(room, args.plots, args.radius, mesh, args.copies)
    studio = observation(json.loads(read(args.studio_report, 131072))) if args.studio_report else None
    alerts = over(estimates, budget)
    if studio:
        alerts.update(over(studio, budget))
    report = dict(scene_sha256=tc.sha(raw), target=args.target, plots=args.plots, radius=args.radius,
                  mesh_sha256=mesh["sha256"] if mesh else None, copies_per_plot=args.copies if mesh else 0,
                  limits=budget, estimates=estimates, studio=studio, alerts=alerts, passed=not alerts)
    output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    tc.write(dest, (output + "\n").encode())
    print(output)
    if args.strict and alerts:
        raise ValueError("Se excedió el presupuesto de " + ", ".join(alerts))
    return 0


def register(subparsers):
    cli = subparsers.add_parser("performance", help="Estimar carga de parcelas y comprobar presupuestos")
    cli.add_argument("scene", type=Path, nargs="?", default=Path("build/scene/scene.json"))
    cli.add_argument("--target", choices=TARGETS, default="low")
    cli.add_argument("--plots", type=int, default=1)
    cli.add_argument("--radius", type=float, default=24)
    cli.add_argument("--mesh", type=Path, help="GLB adicional por parcela")
    cli.add_argument("--copies", type=int, default=1)
    cli.add_argument("--profile", type=Path, help="JSON con umbrales personalizados")
    cli.add_argument("--studio-report", type=Path, help="Informe de la última copia de QA")
    cli.add_argument("--strict", action="store_true", help="Fallar si se supera algún umbral")
    cli.set_defaults(handler=run)
