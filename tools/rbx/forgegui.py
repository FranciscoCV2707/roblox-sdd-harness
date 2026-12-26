"""ForgeGUI opcional. El flujo local no abre una sesión ni lee credenciales."""
import json
from pathlib import Path
import re

from . import forgebudget, gameplan as gp, toolchain as tc


def database(root):
    return gp.local(root, ".agent-team/forgegui/budget.sqlite3")


def bind(root, asset_id, name, roblox_id, member=None, reviewed=False):
    """Vincular solo un ID ya disponible en Roblox a un archivo local verificado."""
    from . import forgeassets
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,47}", name) or gp.RESERVED.match(name):
        raise ValueError("Usa un nombre de módulo de hasta 48 caracteres sin espacios.")
    if not re.fullmatch("[1-9][0-9]{0,18}", roblox_id) or int(roblox_id) >= 2**63:
        raise ValueError("Se necesita un ID decimal de Roblox válido.")
    doc = forgeassets.verify(root, asset_id)
    rows = [r for r in doc["files"] if member is None or r["name"] == member]
    if len(rows) != 1:
        raise ValueError("Indica un archivo del lote con --file.")
    row = rows[0]
    quality = row["visual"]["status"]
    if quality == "reject" or (quality == "review" and not reviewed):
        raise ValueError("Recurso rechazado o pendiente de revisión visual.")
    rel = f"src/shared/ForgeAssets/{name}.luau"
    path = gp.local(root, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    # El nombre de archivo y cualquier texto del proveedor se excluyen del código.
    text = (f'--!strict\n-- ForgeGUI · {asset_id} · {row["sha256"]}\n'
            f'return "rbxassetid://{roblox_id}"\n')
    with path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(text)
    return dict(module=rel, sha256=row["sha256"], rights="pending", published=False, studio="pending")


def register(sub):
    group = sub.add_parser("forgegui", help="Recursos opcionales, presupuesto y revisión visual")
    cmd = group.add_subparsers(dest="forge_action", required=True)
    group.set_defaults(handler=cli)
    p = cmd.add_parser("status", help="Presupuesto local sin consultar la cuenta")
    p.add_argument("--request", help="Mostrar también el consumo de una solicitud")
    p = cmd.add_parser("configure", help="Límites mensuales UTC de esta copia")
    p.add_argument("mode", choices=("off", "free", "paid"))
    p.add_argument("--credits", type=int, default=0, help="Créditos mensuales")
    p.add_argument("--cents", type=int, default=0, help="Centavos de USD mensuales")
    p.add_argument("--per-credits", type=int, help="Créditos máximos por solicitud")
    p.add_argument("--per-cents", type=int, help="Centavos máximos por solicitud")
    p = cmd.add_parser("import", help="Importar un PNG, GLB o ZIP local y evaluarlo")
    p.add_argument("asset_id")
    p.add_argument("source", type=Path)
    p.add_argument("--reference", type=Path)
    p.add_argument("--request", help="Solicitud local asociada al archivo exportado")
    p = cmd.add_parser("evaluate", help="Revisar una captura o imagen PNG local")
    p.add_argument("source", type=Path)
    p.add_argument("--reference", type=Path)
    p = cmd.add_parser("verify", help="Recalcular las huellas y la evaluación de un lote")
    p.add_argument("asset_id")
    for name in ("verify", "import", "evaluate"):
        cmd.choices[name].add_argument("--strict", action="store_true", help="Fallar también si requiere revisión")
    p = cmd.add_parser("bind", help="Generar un ModuleScript para un ID de Roblox ya publicado")
    p.add_argument("asset_id")
    p.add_argument("--name", required=True, help="Nombre nuevo del módulo")
    p.add_argument("--roblox-id", required=True)
    p.add_argument("--file", help="Nombre de archivo dentro del lote")
    p.add_argument("--reviewed", action="store_true", help="Ya revisé las advertencias visuales de este recurso")


def run(root, args):
    db = database(root)
    action = args.forge_action
    if action == "configure":
        return forgebudget.configure(db, args.mode, args.credits, args.cents, args.per_credits, args.per_cents)
    if action == "status":
        report = forgebudget.status(db)
        if args.request:
            report["request"] = forgebudget.entry(db, args.request)
        return report
    if action == "evaluate":
        from . import forgevision
        return forgevision.evaluate(args.source, args.reference)
    if action == "bind":
        return bind(root, args.asset_id, args.name, args.roblox_id, args.file, args.reviewed)
    from . import forgeassets
    if action == "import":
        if args.request:
            forgebudget.entry(db, args.request)
        return forgeassets.import_asset(root, args.asset_id, args.source, reference=args.reference,
                                        request_id=args.request)
    return forgeassets.verify(root, args.asset_id)


def cli(args):
    result = run(tc.ROOT, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("status") == "reject" or (getattr(args, "strict", False) and result["status"] != "pass"):
        raise SystemExit(1)
