"""Encargos opcionales sobre variantes. Los presupuestos pertenecen al proyecto, no a las copias."""
import argparse
import os
from pathlib import Path
import re

from . import (forgeassets, forgegui, forgeui, gameplan as gp, parts16, rebirth, rebirthwork, ropilotbudget,
               styling16, toolchain as tc, variants16 as variants)

ICON = "StarterGui/EntradaVariantes/Tarjeta/Marca/Icono"


def register(add):
    add("budget", "Ver consumos y reservas locales por proveedor, sin consultar cuentas")
    p = add("request", "Previsualizar un encargo por componente o por juego")
    p.add_argument("provider", choices=variants.PROVIDERS)
    p.add_argument("request", metavar="REQUEST")
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--component", help="Identificador de la pieza que se pretende mejorar")
    target.add_argument("--whole-game", action="store_true", help="RoPilot · todas las piezas editables")
    quota = p.add_mutually_exclusive_group()
    quota.add_argument("--actions", help="RoPilot · reserva de Actions enteras")
    quota.add_argument("--rp-credits", help="RoPilot · reserva de Credits con hasta tres decimales")
    p.add_argument("--prompt", required=True)
    p.add_argument("--credits", type=int, help="Reserva de ForgeGUI. Rebirth cuenta un encargo.")
    p.add_argument("--cents", type=int, default=0, help="Centavos adicionales de USD")
    p.add_argument("--type", choices=("gui_icon", "gui_asset"), help="Solo ForgeGUI. Por defecto gui_icon")
    p.add_argument("--import-as", help="Identificador del lote de ForgeGUI para entrega inmediata")
    p.add_argument("--execute", action="store_true", help="Preparar la copia local o enviar a ForgeGUI")
    p.add_argument("--private", action="store_true")
    p.add_argument("--no-extra-cost", action="store_true")
    auth = p.add_mutually_exclusive_group()
    auth.add_argument("--included", action="store_true")
    auth.add_argument("--allow-paid", action="store_true")
    p = add("adopt", "Revisar y adoptar una copia de Rebirth o RoPilot sin ejecutarla")
    p.add_argument("--provider", choices=("rebirth", "ropilot"), default="rebirth")
    p.add_argument("--as", dest="destination", help="Nuevo experimento para la copia de RoPilot")
    p.add_argument("--rival", choices=variants.ALL_SLOTS, help="Versión local para la segunda plaza")
    p.add_argument("request", metavar="REQUEST")
    p.add_argument("--place", type=Path, help="Resultado .rbxlx, por defecto trabajo.rbxlx")
    p = add("icon", "Usar un PNG de forgegui bind en la variante C, sin acceder a la cuenta")
    p.add_argument("module", metavar="MODULE")
    p.add_argument("--path", default=ICON, help="Modo clásico · ruta de ImageLabel o ImageButton de C")


def _call(provider, *argv):
    """Delegar validación, reserva y operación al cliente existente en el mismo proceso."""
    parser = argparse.ArgumentParser(allow_abbrev=False)
    client = {"forgegui": forgegui, "rebirth": rebirth}[provider]
    client.register(parser.add_subparsers())
    return client.run(tc.ROOT, parser.parse_args([provider, *argv]))


def _budget(state):
    reports = {name: ropilotbudget.status(tc.ROOT) if name == "ropilot" else _call(name, "status")
               for name in variants.PROVIDERS}
    from . import budget19
    return dict(id=state["id"], scope="project", providers=reports, global_budget=budget19.status(tc.ROOT), sent=False,
                spent_cents=sum(r["spent"]["cents"] for r in reports.values()),
                held_cents=sum(r["held"]["cents"] for r in reports.values()))


def _eligible(folder, state, args):
    if (args.no_extra_cost or args.private or state["private"] or state["mode"] == "eco"
            or args.provider not in state["providers"]):
        return False
    if state["mode"] == "hybrid":
        from . import compare16
        # La comparación y sus posibles procesos locales nunca necesitan esta clave.
        key = os.environ.pop("FORGEGUI_API_KEY", None)
        try:
            options = compare16.recommendations(folder, state)
            return args.provider in options.get(args.component, [])
        finally:
            if key is not None:
                os.environ["FORGEGUI_API_KEY"] = key
    return state["mode"] in ("competitive", "custom")


def _request(folder, state, args):
    from . import privacy19
    privacy19.check(tc.ROOT, args.prompt, args.request)
    if args.execute:
        privacy19.allow(tc.ROOT)
    if args.provider == "ropilot":
        from . import ropilot
        return ropilot.prepare(folder, state, args, _eligible(folder, state, args))
    variants.require(not args.whole_game and args.actions is None and args.rp_credits is None,
                     "Solo RoPilot admite --actions, --rp-credits o --whole-game.")
    components = state["contract"]["components"]
    variants.require(args.component in components, "El componente no figura en el contrato.")
    variants.require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", args.request),
                     "Identificador de solicitud inválido.")
    variants.require(args.cents >= 0, "La reserva debe ser no negativa.")
    slot = "b" if args.provider == "rebirth" else "c"
    digest = state["slots"][slot]["sha256"]
    assessment = privacy19.report(tc.ROOT, variants.content(folder, digest), components)
    eligible = (assessment["components"][args.component]["export"] != "blocked"
                and _eligible(folder, state, args))
    if args.execute:
        variants.require(eligible, "El modo o las recomendaciones no permiten este encargo.")
        variants.require((args.included and args.cents == 0) or (args.allow_paid and args.cents > 0),
                         "Confirma --included sin gasto o --allow-paid con --cents positivo.")
    else:
        variants.require(not (args.included or args.allow_paid), "Confirma la autorización solo con --execute.")
    # Un valor como '--execute' en el texto o el nombre del lote no se reinterpreta como opción.
    flags = ["--prompt=" + args.prompt, "--cents=" + str(args.cents)]
    if args.execute:
        flags.extend(["--execute", "--included" if args.included else "--allow-paid"])
    if args.provider == "rebirth":
        variants.require(args.credits in (None, 1) and args.type is None and args.import_as is None,
                         "Rebirth reserva una instrucción. --type y --import-as son de ForgeGUI.")
        path = components[args.component]["path"]
        result = _call("rebirth", "prepare", args.request, *flags, "--place=" + str(variants.file(folder, digest)),
                       "--target=" + path)
        variants.require(result["original_sha256"] == digest, "Cambió la base de B. Revisa la reserva.")
    else:
        variants.require(args.credits is not None and args.credits > 0, "Indica la reserva con --credits.")
        flags.extend(["--credits=" + str(args.credits), "--type=" + (args.type or "gui_icon")])
        if args.import_as is not None:
            variants.require(bool(args.import_as), "Se necesita un nombre de lote.")
            flags.append("--import-as=" + args.import_as)
        result = _call("forgegui", "generate", args.request, *flags)
        result["sent"] = args.execute
    return dict(result, id=state["id"], slot=slot, source_sha256=digest, component=args.component,
                provider=args.provider, allowed_by_mode=eligible,
                eligible=eligible and result.get("fits_budget", True) and not result.get("already_submitted"),
                published=False)


def _adopt(folder, state, args):
    if args.provider == "ropilot":
        from . import ropilot
        return ropilot.adopt(folder, state, args)
    variants.require(args.destination is None and args.rival is None, "Solo RoPilot admite --as o --rival.")
    digest = state["slots"]["b"]["sha256"]
    variants.content(folder, digest)
    job = rebirthwork._job(tc.ROOT, args.request)
    receipt = variants.read_json(gp.local(job, "receipt.json"), 16384)
    variants.require(receipt["original_sha256"] == digest, "La solicitud no se preparó desde la B actual.")
    allowed = [row["path"] for row in state["contract"]["components"].values() if not row.get("keep")]
    variants.require(isinstance(receipt.get("targets"), list) and len(receipt["targets"]) == 1
                     and receipt["targets"][0] in allowed, "El encargo no corresponde a una pieza editable.")
    source = [str(args.place.absolute())] if args.place else []
    report = _call("rebirth", "review", args.request, *source)
    comparison = report["comparison"]
    variants.require(comparison["before"]["sha256"] == digest and report["changed"],
                     "Base distinta o sin cambios efectivos en la copia de Rebirth.")
    path = gp.local(tc.ROOT, report["directory"] + "/resultado.rbxlx")
    raw = rebirthwork._place(path)
    variants.require(tc.sha(raw) == comparison["after"]["sha256"], "El XML cambió después de la revisión.")
    parts16.index(raw)
    return variants.replace(folder, state, "b", raw, "rebirth", request=args.request,
                            review=report["directory"], source_sha256=digest, paths=receipt["targets"], approved=False,
                            script_changes=comparison["script_changes"])


def verified_icon(module):
    item = forgeui._module(module)
    batch = forgeassets.verify(tc.ROOT, item["batch"])
    matches = [r for r in batch["files"] if r["sha256"] == item["sha256"] and r["kind"] == "png"]
    variants.require(len(matches) == 1 and matches[0]["visual"]["status"] != "reject"
                     and int(item["uri"].split("//")[-1]) < 2**63,
                     "Se requiere un enlace de forgegui bind a un solo PNG utilizable.")
    return item, batch


def _icon(folder, state, args):
    item, batch = verified_icon(args.module)
    if "complete" in state:
        from . import triple17
        variants.require(args.path == ICON, "El HUD de C usa el botón del menú. --path es para el modo clásico.")
        return triple17.attach_icon(folder, state, item, batch)
    digest = state["slots"]["c"]["sha256"]
    raw = variants.content(folder, digest)
    variants.require(args.path in parts16.index(raw), "Ruta de icono ausente o ambigua.")
    result = styling16.image(raw, args.path, item["uri"])
    parts16.index(result)
    return variants.replace(folder, state, "c", result, "forgegui", module=args.module, path=args.path,
                            source_sha256=digest, batch=item["batch"], asset_sha256=item["sha256"],
                            receipt=batch["receipt"], request=batch["request_id"], rights="pending")


def run(folder, state, args):
    if args.variant_action == "budget":
        return _budget(state)
    if args.variant_action == "request":
        return _request(folder, state, args)
    if args.variant_action == "adopt":
        return _adopt(folder, state, args)
    if args.variant_action == "icon":
        return _icon(folder, state, args)
    raise ValueError("Operación de proveedor desconocida.")
