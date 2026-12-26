"""Acceso asistido a Rebirth. La persona envía el encargo en el panel del proveedor."""
import json
from pathlib import Path

from . import forgegui, toolchain as tc

PLUGIN = "https://create.roblox.com/store/asset/124244262358116/Rebirth"
DASHBOARD = "https://userebirth.com/dashboard"


def register(sub):
    group = sub.add_parser("rebirth", help="Preparar una copia para Rebirth y revisar lo que cambió en Studio")
    group.set_defaults(handler=cli)
    cmd = group.add_subparsers(dest="rebirth_action", required=True)
    p = cmd.add_parser("status", help="Consultar límites y acceso oficial sin abrir la cuenta")
    p.add_argument("--request")
    p = cmd.add_parser("configure", help="Límites mensuales locales en encargos y centavos de USD")
    p.add_argument("mode", choices=("off", "free", "paid"))
    p.add_argument("--credits", "--prompts", type=int, default=0, help="Encargos al mes, también en Unlimited")
    p.add_argument("--cents", type=int, default=0)
    p.add_argument("--per-cents", type=int)
    p = cmd.add_parser("expense", help="Anotar una suscripción o recarga ya facturada")
    p.add_argument("request")
    p.add_argument("--cents", type=int, required=True)
    p.add_argument("--confirmed", action="store_true")
    p = cmd.add_parser("reconcile", help="Registrar el consumo confirmado de un encargo o liberar su reserva")
    p.add_argument("request")
    p.add_argument("--credits", "--prompts", type=int, required=True)
    p.add_argument("--cents", type=int, required=True)
    p.add_argument("--confirmed", action="store_true")
    p = cmd.add_parser("prepare", help="Ensayar o preparar un único encargo. Nunca se envía automáticamente")
    p.add_argument("request", help="Identificador único para la reserva y la copia")
    p.add_argument("--place", type=Path, help="Lugar de Studio .rbxlx, por defecto build/game.rbxlx")
    p.add_argument("--target", action="append", help="Ruta para la plantilla aislada, repetible. Por defecto StarterGui")
    task = p.add_mutually_exclusive_group(required=True)
    task.add_argument("--prompt", help="Objetivo concreto de la modificación")
    task.add_argument("--task", help="ID o nombre de una tarea SDD del proyecto")
    p.add_argument("--accept", action="append", default=[], help="Criterio adicional de revisión")
    p.add_argument("--cents", type=int, default=0)
    p.add_argument("--execute", action="store_true", help="Reservar y crear copias locales sin enviar nada")
    auth = p.add_mutually_exclusive_group()
    auth.add_argument("--included", action="store_true", help="Un encargo ya incluido en el plan")
    auth.add_argument("--allow-paid", action="store_true", help="Aceptar una reserva de dinero adicional")
    p.add_argument("--no-extra-cost", action="store_true", help="Impedir la preparación para el proveedor")
    p.add_argument("--private", action="store_true", help="Impedir la preparación para el proveedor")
    p.add_argument("--open", action="store_true", help="Abrir solo la copia de trabajo en Studio en Windows")
    p = cmd.add_parser("review", help="Recibir el XML de Studio y comparar cambios sin ejecutar scripts")
    p.add_argument("request")
    p.add_argument("source", type=Path, nargs="?", help="Resultado en .rbxlx, por defecto la copia de trabajo")
    capture = p.add_mutually_exclusive_group()
    capture.add_argument("--capture", type=Path, help="Captura PNG del resultado")
    capture.add_argument("--studio-id", help="Capturar una ventana de Studio mediante el MCP local de Roblox")
    p.add_argument("--reference", type=Path, help="PNG de referencia para comparar la captura")
    p.add_argument("--strict", action="store_true", help="Fallar si hay cambios pendientes o avisos visuales")
    p = cmd.add_parser("inspect", help="Examinar un modelo .rbxmx o un lugar .rbxlx sin ejecutarlo")
    p.add_argument("source", type=Path)
    forgegui.register_assets(cmd)
    for action in cmd.choices.values():
        action.allow_abbrev = False


def run(root, args):
    from . import rebirthbudget as budget
    action = args.rebirth_action
    if action == "status":
        state = budget.status(root)
        if args.request:
            state["request"] = budget.entry(root, args.request)
        return dict(state, provider="rebirth", transport="manual", sent=False, account_checked=False,
                    plugin=PLUGIN, dashboard=DASHBOARD, credit_unit="prompt")
    if action == "configure":
        return budget.configure(root, args.mode, args.credits, args.cents, args.per_cents)
    if action == "expense":
        return budget.expense(root, args.request, args.cents, args.confirmed)
    if action == "reconcile":
        return budget.reconcile(root, args.request, args.credits, args.cents, args.confirmed)
    if action in ("prepare", "review", "inspect"):
        from . import rebirthwork as work
        if action == "prepare":
            return dict(work.prepare(root, args), plugin=PLUGIN, dashboard=DASHBOARD)
        if action == "review":
            return work.review(root, args)
        return work.inspect(args.source, root)
    return forgegui.local_asset(root, action, args, "rebirth", budget.database(root))


def cli(args):
    result = run(tc.ROOT, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    status = result.get("status")
    if status == "reject" or (getattr(args, "strict", False) and status != "pass"):
        raise SystemExit(1)
