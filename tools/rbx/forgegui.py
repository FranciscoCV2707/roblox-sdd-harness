"""ForgeGUI opcional. El flujo local no abre una sesión ni lee credenciales."""
import json
from pathlib import Path
import re

from . import forgebudget, gameplan as gp, toolchain as tc


def database(root):
    return gp.local(root, ".agent-team/forgegui/budget.sqlite3")


def bind(root, asset_id, name, roblox_id, member=None, reviewed=False, *, provider="forgegui"):
    """Vincular solo un ID ya disponible en Roblox a un archivo local verificado."""
    from . import forgeassets
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,47}", name) or gp.RESERVED.match(name) or name.lower() == "init":
        raise ValueError("Usa un nombre de módulo de hasta 48 caracteres sin espacios.")
    if not re.fullmatch("[1-9][0-9]{0,18}", roblox_id) or int(roblox_id) >= 2**63:
        raise ValueError("Se necesita un ID decimal de Roblox válido.")
    doc = forgeassets.verify(root, asset_id, provider=provider)
    rows = [r for r in doc["files"] if member is None or r["name"] == member]
    if len(rows) != 1:
        raise ValueError("Indica un archivo del lote con --file.")
    row = rows[0]
    quality = row["visual"]["status"]
    if quality == "reject" or (quality == "review" and not reviewed):
        raise ValueError("Recurso rechazado o pendiente de revisión visual.")
    label, folder = forgeassets.PROVIDERS[provider]
    rel = f"src/shared/{folder}/{name}.luau"
    path = gp.local(root, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    if any(p.name.casefold() == path.name.casefold() for p in path.parent.iterdir()):
        raise FileExistsError("Ya hay un módulo con ese nombre.")
    # El nombre de archivo y cualquier texto del proveedor se excluyen del código.
    text = (f'--!strict\n-- {label} · {asset_id} · {row["sha256"]}\n'
            f'return "rbxassetid://{roblox_id}"\n')
    with path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(text)
    return dict(module=rel, sha256=row["sha256"], rights="pending", published=False, studio="pending")


def register_assets(cmd):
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
    p.add_argument("--reference", type=Path, help="Volver a comparar con la referencia original")
    for name in ("verify", "import", "evaluate"):
        cmd.choices[name].add_argument("--strict", action="store_true", help="Fallar también si requiere revisión")
    p = cmd.add_parser("bind", help="Generar un ModuleScript para un ID de Roblox ya publicado")
    p.add_argument("asset_id")
    p.add_argument("--name", required=True, help="Nombre nuevo del módulo")
    p.add_argument("--roblox-id", required=True)
    p.add_argument("--file", help="Nombre de archivo dentro del lote")
    p.add_argument("--reviewed", action="store_true", help="Ya revisé las advertencias visuales de este recurso")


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
    register_assets(cmd)

    cmd.add_parser("probe", help="Consultar herramientas MCP disponibles sin generar recursos")
    p = cmd.add_parser("generate", help="Previsualizar una solicitud. Solo --execute puede consumir créditos")
    p.add_argument("request", help="Identificador local único por solicitud")
    p.add_argument("--kind", choices=("gui", "image", "model"), default="gui")
    p.add_argument("--prompt", required=True)
    p.add_argument("--type", help="Tipo admitido por el esquema, por ejemplo gui_icon")
    p.add_argument("--quality", choices=("standard", "high"), help="Calidad 3D, standard por defecto")
    p.add_argument("--reference-id", action="append", help="Referencia existente en ForgeGUI")
    p.add_argument("--credits", type=int, required=True, help="Reserva local de créditos")
    p.add_argument("--cents", type=int, default=0, help="Reserva local en centavos de USD")
    p.add_argument("--execute", action="store_true", help="Enviar una vez y reservar presupuesto")
    p.add_argument("--no-extra-cost", action="store_true", help="Impedir el envío")
    p.add_argument("--private", action="store_true", help="Impedir el envío")
    auth = p.add_mutually_exclusive_group()
    auth.add_argument("--included", action="store_true", help="Confirmar créditos incluidos en free o una suscripción registrada")
    auth.add_argument("--allow-paid", action="store_true", help="Autorizar este consumo en paid")
    p = cmd.add_parser("poll", help="Consultar un trabajo guardado una sola vez, sin regenerarlo")
    p.add_argument("request")
    for name in ("probe", "poll"):
        p = cmd.choices[name]
        p.add_argument("--private", action="store_true", help="Impedir conexión al proveedor")
        p.add_argument("--no-extra-cost", action="store_true", help="Impedir conexión al proveedor")
    for name in ("generate", "poll"):
        p = cmd.choices[name]
        p.add_argument("--import-as", help="Importar y evaluar el archivo si ya está disponible")
        p.add_argument("--index", type=int, default=0, help="Índice del recurso en la respuesta, desde 0")
        p.add_argument("--reference", type=Path, help="Referencia PNG para comparación local")
    p = cmd.add_parser("reconcile", help="Confirmar el consumo real de una reserva pendiente")
    p.add_argument("request")
    p.add_argument("--credits", required=True, type=int)
    p.add_argument("--cents", required=True, type=int)
    p.add_argument("--confirmed", action="store_true", help="Ya comprobé ambos importes en la cuenta")
    for action in cmd.choices.values():
        action.allow_abbrev = False


def run(root, args):
    db = database(root)
    action = args.forge_action
    if action == "configure":
        if args.mode == "paid" and (args.cents <= 0 or args.per_cents == 0):
            raise ValueError("El modo paid necesita un límite positivo de centavos.")
        return forgebudget.configure(db, args.mode, args.credits, args.cents, args.per_credits, args.per_cents)
    if action == "status":
        report = forgebudget.status(db)
        if args.request:
            from . import forgejobs
            report["request"] = forgebudget.entry(db, args.request)
            report["job"] = forgejobs.read_job(db, args.request)
        return report
    if action in ("probe", "generate", "poll", "reconcile"):
        from . import forgejobs
        return forgejobs.run(root, db, args)
    return local_asset(root, action, args, "forgegui", db)


def local_asset(root, action, args, provider, db):
    if action == "evaluate":
        from . import forgevision
        return forgevision.evaluate(args.source, args.reference)
    if action == "bind":
        return bind(root, args.asset_id, args.name, args.roblox_id, args.file, args.reviewed, provider=provider)
    from . import forgeassets
    if action == "import":
        if args.request:
            forgebudget.entry(db, args.request)
        return forgeassets.import_asset(root, args.asset_id, args.source, reference=args.reference,
                                        request_id=args.request, provider=provider)
    result = forgeassets.verify(root, args.asset_id, args.reference, provider=provider)
    if result["reference_sha256"]:
        result["reference_check"] = "recomputed" if args.reference else "historical"
    return result


def cli(args):
    result = run(tc.ROOT, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    quality = result.get("asset", result).get("status")
    if args.forge_action in ("generate", "poll") and result.get("job"):
        if result["job"]["state"] in ("failed", "cancelled", "canceled", "outcome_unknown", "needs_reconciliation"):
            raise SystemExit(1)
    if quality == "reject" or (getattr(args, "strict", False) and quality != "pass"):
        raise SystemExit(1)
