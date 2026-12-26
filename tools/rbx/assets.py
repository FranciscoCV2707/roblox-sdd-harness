"""Flujo local de arte procedural y comparación de capturas."""
import json
from pathlib import Path

from tools.art import pipeline, pixels
from . import acquire, artwork, optimize, library


def audit():
    from . import forgeassets, gameplan as gp
    report = pipeline.audit()
    for provider in forgeassets.PROVIDERS:
        folder = gp.local(pipeline.ROOT, f"assets/{provider}")
        if not folder.exists():
            continue
        for item in sorted(folder.iterdir()):
            doc = forgeassets.verify(pipeline.ROOT, item.name, provider=provider)
            report[f"assets/{provider}/{item.name}"] = {
                k: doc[k] for k in ("receipt", "status", "rights", "published")
            }
    return report


def commands(sub):
    actions = sub.add_parser("assets", help="Modelos 3D y regresión visual").add_subparsers(
        required=True, dest="asset_action")
    acquire.register(actions)
    optimize.register(actions)
    library.register(actions)
    artwork.register(actions)
    p = actions.add_parser("audit", help="Comprobar fuentes, mallas y huellas del lote o de las referencias")
    p.add_argument("directory", type=Path, nargs="?")
    p.set_defaults(handler=_run)
    p = actions.add_parser("batch", help="Crear una serie de computadoras en una carpeta nueva")
    p.add_argument("--count", type=int, default=15, choices=range(1, 16))
    p.add_argument("--out", type=Path, default=Path("build/pcs"))
    p.add_argument("--blender", action="store_true", help="Exportar también GLB y PNG con Blender")
    p.set_defaults(handler=_run)
    p = actions.add_parser("switch", help="Crear un switch de 4 a 12 puertos con Bob")
    p.add_argument("--ports", type=int, default=6, choices=range(4, 13))
    p.add_argument("--out", type=Path, default=Path("build/switch"))
    p.set_defaults(handler=_run)
    p = actions.add_parser("export", help="Regenerar y reemplazar una referencia versionada")
    p.add_argument("kind", choices=("pc", "switch"))
    p.set_defaults(handler=_run)
    p = actions.add_parser("diff", help="Comparar capturas PNG de igual tamaño")
    p.add_argument("reference", type=Path)
    p.add_argument("actual", type=Path)
    p.add_argument("--tolerance", type=int, default=0, help="Diferencia admisible por canal de 0 a 255")
    p.add_argument("--max-percent", type=float, default=0, help="Porcentaje de píxeles distintos permitido")
    p.add_argument("--out", type=Path, help="Escribir un PNG nuevo con los cambios resaltados")
    p.set_defaults(handler=_run)


def _run(args):
    if args.asset_action == "audit":
        report = pipeline.audit(args.directory) if args.directory else audit()
    elif args.asset_action == "batch":
        report = pipeline.batch(args.out, args.count, args.blender)
    elif args.asset_action == "switch":
        report = pipeline.batch(args.out, ports=args.ports)
    elif args.asset_action == "export":
        report = pipeline.export(args.kind)
    else:
        report = pixels.compare(args.reference, args.actual, args.tolerance, args.max_percent, args.out)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if report.get("passed") is False:
        raise ValueError("Las diferencias visuales superaron el porcentaje permitido.")
