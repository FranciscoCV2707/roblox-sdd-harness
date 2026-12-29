"""Interfaz MCP para agentes. Los permisos proceden del arranque local, nunca de tools/call."""
import json
import re
import sys
from types import SimpleNamespace

from . import govern15, mcprouter as router, mcpserver, privacy19, ropilot, toolchain as tc


def config(client, *, design_tools=False, variant_tools=False):
    # No heredar opciones de ejecución, rutas de datos ni credenciales.
    entry = dict(command=sys.executable, args=["-E", "-s", "-X", "utf8", str(tc.ROOT / "harness.py"),
                                               "--power", "eco", "mcp", "serve", "--client", client])
    if design_tools:
        entry["args"].append("--design-tools")
    if variant_tools:
        entry["args"].append("--variant-tools")
    if design_tools or variant_tools:
        entry["args"].append("--no-extra-cost")
    if client == "codex":
        return "[mcp_servers.roblox_sdd]\n" + "\n".join(
            f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in entry.items())
    return json.dumps({"mcpServers": {"roblox_sdd": entry}}, indent=2, ensure_ascii=False)


def tool(name, description, properties=None, required=()):
    return dict(name=name, description=description, inputSchema=dict(
        type="object", properties=properties or {}, required=list(required), additionalProperties=False))


FIELDS = dict(task=dict(type="string", enum=list(router.TASKS)),
              request=dict(type="string", maxLength=80), prompt=dict(type="string", maxLength=4000),
              credits=dict(type="integer", minimum=1, maximum=2147483647),
              actions=dict(type="string", maxLength=10), rp_credits=dict(type="string", maxLength=14),
              experiment=dict(type="string", maxLength=40), component=dict(type="string", maxLength=128))


def inputs(fields, data):
    if "task" not in data or data.keys() - fields.keys():
        raise ValueError("Parámetros inesperados.")
    for name, value in data.items():
        rule = fields[name]
        if rule["type"] == "integer":
            if type(value) is not int or not rule["minimum"] <= value <= rule["maximum"]:
                raise ValueError("Cantidad inválida.")
        elif (not isinstance(value, str) or not value.isprintable() or not value.strip()
              or len(value) > rule.get("maxLength", 128) or "enum" in rule and value not in rule["enum"]):
            raise ValueError("Parámetro inválido.")
    if "actions" in data and "rp_credits" in data:
        raise ValueError("Elige una sola unidad.")
    return {name: data.get(name) for name in FIELDS}


def session(args, key):
    if (bool(args.studio_id) != args.local_copy or bool(args.forge_once) != args.included
            or args.forge_once is not None and not re.fullmatch("[a-f0-9]{64}", args.forge_once)
            or args.private and args.studio_id or args.ropilot_job and args.client == "claude"):
        raise ValueError("Revisa permisos de Studio, autorización de ForgeGUI y cliente de RoPilot.")
    if args.ropilot_job or args.forge_once:
        privacy19.allow(tc.ROOT)
        if args.private or args.no_extra_cost:
            raise ValueError("El modo local bloquea proveedores externos.")
    if args.studio_id and args.ropilot_job:
        raise ValueError("Usa un solo controlador por sesión de Studio.")
    catalog = [tool("harness_status", "Consultar cuotas locales y disponibilidad sin conectar cuentas."),
               tool("harness_route", "Previsualizar una tarea sin enviar, reservar ni ejecutar.", FIELDS, ["task"])]
    if getattr(args, "design_tools", False):
        from . import gamekit20
        catalog.extend([
            tool("harness_guides", "Seleccionar hasta tres guías locales para una tarea breve.",
                 {"goal": dict(type="string", maxLength=500)}, ["goal"]),
            tool("gamekit_compare", "Comparar cuatro arenas con bots locales, sin exportar ni abrir Studio.", {
                "seed": dict(type="integer", minimum=0, maximum=2147483647),
                "size": dict(type="integer", enum=list(range(9, 32, 2))),
                "units": dict(type="integer", minimum=1, maximum=10),
                "style": dict(type="string", enum=list(gamekit20.STYLES))}),
        ])
    if getattr(args, "variant_tools", False):
        summary = tool("harness_variants", "Consultar la comparación y la selección final de un experimento local.",
                       {"experiment": dict(FIELDS["experiment"], pattern="^[a-z][a-z0-9-]{0,39}$")}, ["experiment"])
        summary["annotations"] = dict(readOnlyHint=True, openWorldHint=False)
        catalog.append(summary)
    forge_fields = dict(FIELDS, task=dict(type="string", enum=list(router.ART)))
    for name in ("actions", "rp_credits"):
        del forge_fields[name]
    if args.forge_once:
        catalog.append(tool("forgegui_generate", "Enviar solo el encargo incluido autorizado por su huella.",
                            forge_fields, ("task", "request", "prompt", "credits")))
    if args.ropilot_job:
        catalog.append(tool("ropilot_handoff", "Recibir una vez el encargo revisado para el MCP oficial de RoPilot. "
                            "Confirma con el responsable antes de enviarlo."))
    if args.studio_id:
        catalog.extend([tool("studio_check", "Comprobar la copia local en edición."),
                        tool("studio_capture", "Guardar una captura local. Devuelve solo el nombre y la huella.")])
    allowed = {item["name"] for item in catalog}

    def dispatch(name, data):
        if name not in allowed:
            raise ValueError("Herramienta o argumentos no habilitados.")
        if name == "harness_variants":
            if args.private or data.keys() != {"experiment"} or not isinstance(data["experiment"], str):
                raise ValueError("Consulta de variantes no permitida.")
            return router.variant_summary(data["experiment"])
        if name == "harness_guides":
            from . import skill_router
            goal = data.get("goal")
            if (data.keys() != {"goal"} or not isinstance(goal, str) or not goal.isprintable()
                    or not goal.strip() or len(goal) > 500):
                raise ValueError("Se requiere un objetivo breve.")
            selection = skill_router.select({"name": goal})
            return {k: selection[k] for k in ("selected", "estimated_tokens", "context")}
        if name == "gamekit_compare":
            from . import arena20
            defaults = dict(seed=42, size=15, units=4, style="forest")
            if data.keys() - defaults.keys():
                raise ValueError("Solo se aceptan parámetros de la arena.")
            return arena20.compare({**defaults, **data})
        if data and name not in ("harness_route", "forgegui_generate"):
            raise ValueError("Herramienta o argumentos no habilitados.")
        if name == "harness_status":
            report = router.status(args.client, key)
            if args.private or report["confidential"]:
                return dict(local_only=True, connected=False)
            return report
        if name == "ropilot_handoff":
            govern15.ready("package", attempts=1)
            with govern15.pool():
                return ropilot.handoff(*args.ropilot_job, args.client)
        send = name == "forgegui_generate"
        local = name in ("studio_capture", "studio_check")
        if local:
            # Una política nueva también se aplica a sesiones que siguen abiertas.
            privacy19.allow(tc.ROOT)
            if args.private:
                raise ValueError("Consulta la copia privada desde la CLI local.")
            data = {"task": "capture" if name == "studio_capture" else "state"}
        values = inputs(forge_fields if send else FIELDS, data)
        options = SimpleNamespace(**values, client=args.client, private=args.private,
                                  no_extra_cost=args.no_extra_cost, execute=send or local, included=send,
                                  local_copy=local, studio_id=args.studio_id if local else None)
        if not options.execute:
            if args.private or privacy19.policy(tc.ROOT)[0]:
                return router.fallback(options.task, "local_only")
            if options.experiment:
                with govern15.pool():
                    return router.route(options, key, agent=True)
            return router.route(options, key, agent=True)
        with govern15.pool():
            result = router.route(options, key, approval=args.forge_once if send else None)
        if local and not result["executed"]:
            raise ValueError("Studio no está disponible.")
        if send and (not result["sent"] or result["state"] in FAILED or result["visual"] == "reject"):
            raise ValueError("Revisa el encargo en ForgeGUI antes de continuar.")
        return result

    return catalog, dispatch


FAILED = {"failed", "cancelled", "canceled", "outcome_unknown", "needs_reconciliation"}


def cli(args):
    key = getattr(args, "forge_key", None)
    if args.mcp_action == "config":
        print(config(args.client, design_tools=args.design_tools, variant_tools=args.variant_tools))
        return
    if args.mcp_action == "serve":
        mcpserver.serve(*session(args, key))
        return
    if args.mcp_action == "status":
        result = router.status(args.client, key)
    else:
        result = router.route(args, key)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.mcp_action == "route" and args.execute and (
            not result["executed"] or result.get("state") in FAILED or result.get("visual") == "reject"):
        raise SystemExit(1)


def register(sub):
    group = sub.add_parser("mcp", help="Conectar agentes, elegir proveedor y ejecutar encargos acotados")
    group.set_defaults(handler=cli)
    actions = group.add_subparsers(dest="mcp_action", required=True)
    for name, help_text in (("status", "Comprobar el entorno y las cuotas sin conectarse"),
                            ("config", "Imprimir configuración de cliente sin modificar archivos"),
                            ("serve", "Servir herramientas MCP por stdio"),
                            ("route", "Seleccionar proveedor y previsualizar una operación")):
        p = actions.add_parser(name, help=help_text, allow_abbrev=False)
        p.add_argument("--client", choices=router.CLIENTS, default="codex")
        if name in ("config", "serve"):
            p.add_argument("--design-tools", action="store_true",
                           help="Exponer selección de guías y comparación de arenas locales")
            p.add_argument("--variant-tools", action="store_true",
                           help="Consultar por ID un resumen de las variantes, sin código ni rutas")
        if name in ("status", "config"):
            continue
        p.add_argument("--private", action="store_true")
        p.add_argument("--no-extra-cost", action="store_true")
        p.add_argument("--studio-id", help="Ventana local elegida con studio-mcp list")
        p.add_argument("--local-copy", action="store_true", help="Confirmo que es una copia de pruebas")
        p.add_argument("--included", action="store_true", help="Confirmo la cuota incluida de este encargo")
        if name == "serve":
            p.add_argument("--forge-once", metavar="SHA256", help="Permitir solo la solicitud previsualizada")
            p.add_argument("--ropilot-job", nargs=2, metavar=("EXPERIMENTO", "ENCARGO"),
                           help="Entregar una vez el texto revisado de una reserva incluida")
            continue
        p.add_argument("task", choices=router.TASKS)
        p.add_argument("--request", help="ID de solicitud único")
        p.add_argument("--prompt", help="Objetivo sin datos privados")
        p.add_argument("--experiment", help="Experimento de variantes")
        p.add_argument("--component", help="Pieza del contrato")
        quota = p.add_mutually_exclusive_group()
        quota.add_argument("--actions", help="Actions enteras de RoPilot")
        quota.add_argument("--rp-credits", help="Credits de RoPilot")
        quota.add_argument("--credits", type=int, help="Créditos de ForgeGUI")
        p.add_argument("--execute", action="store_true", help="Usar solo la ruta autorizada")
