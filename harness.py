#!/usr/bin/env python3
"""Roblox SDD Harness. Los envíos a agentes requieren autorización de ejecución."""
import argparse
import json
import os
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

# Impedir que las pruebas, equipos, compiladores o procesos de Git hereden esta clave.
if __name__ == "__main__":
    _forge_key = os.environ.pop("FORGEGUI_API_KEY", None)

from tools.rbx import perf14, stress, toolchain as tc


def small(argv):
    # Solo activar para sintaxis inequívoca. La ayuda general conserva todos los comandos.
    while argv:
        name, sep, _ = argv[0].partition("=")
        if name in ("--power", "--engine"):
            argv = argv[1 if sep else 2:]
        elif name == "--measure":
            argv = argv[1:]
        else:
            return name in ("quick", "stress", "perf", "--version")
    return False


LIGHT = __name__ == "__main__" and small(sys.argv[1:])
if not LIGHT:
    from tools.rbx import (
        assets, context, economy, gameplan, panel, quality as q, reference, release, skill_cli,
        studio_mcp, studio_test, team, toolchain as tc,
    )
    from tools.rbx import diagnostics
    from tools.rbx import impact
    from tools.rbx import preflight
    from tools.rbx import jobqueue
    from tools.rbx import delivery
    from tools.rbx import metrics
    from tools.rbx import autopilot
    from tools.rbx import scene
    from tools.rbx import media
    from tools.rbx import bots
    from tools.rbx import performance
    from tools.rbx import blueprint
    from tools.rbx import crew
    from tools.rbx import rules
    from tools.rbx import playable
    from tools.rbx import rehearsal
    from tools.rbx import rights
    from tools.rbx import shop
    from tools.rbx import cycle
    from tools.rbx import routes
    from tools.rbx import factory
    from tools.rbx import art
    from tools.rbx import ui
    from tools.rbx import lab, audio
    from tools.rbx import director, opensource, playtest, remedy, liveops, create12
    from tools.rbx.scaffold import create
    from tools.rbx.tasks import draft



def identifier(row):
    return row.get("external_id", str(row["id"]))


def brief(args):
    result = skill_cli.brief(args.id, args.agent, role=args.role, budget=args.budget,
                             include=args.include, delta=args.delta, offline=args.offline,
                             refresh=args.refresh)
    sys.stdout.write(result["text"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version="Roblox SDD Harness " + tc.VERSION)
    sub = cli.add_subparsers(dest="cmd", required=True)

    perf14.register(cli, sub)
    if LIGHT:
        stress.parser(sub)
        args = cli.parse_args()
        with perf14.execution(args):
            return args.handler(args)
    setup = sub.add_parser("setup", help="Descargar herramientas verificadas")
    setup.add_argument("--types-only", action="store_true")
    setup.add_argument("--offline-skills", action="store_true", help="Registrar guías sin descargar documentación.")
    sub.add_parser("status", help="Ver la cola SDD").add_argument("--json", action="store_true")
    b = sub.add_parser("brief", help="Escribir el encargo en la terminal")
    b.add_argument("id")
    b.add_argument("--agent", choices=skill_cli.state.AGENTS, required=True)
    skill_cli.options(b)
    gameplan.commands(sub)
    from tools.rbx import game27
    game27.register(sub)
    skill_cli.commands(sub)
    from tools.rbx import skill_exchange21
    skill_exchange21.register(sub)
    from tools.rbx import model21, polish21, sound21, style21
    model21.register(sub)
    sound21.register(sub)
    polish21.register(sub)
    style21.register(sub)
    context.commands(sub)
    panel.commands(sub)
    economy.commands(sub)
    from tools.rbx import arena20, opengame20
    arena20.register(sub)
    og = sub.add_parser("opengame", help="Evaluar un HUD local o consultar el MCP opcional de OpenGame")
    opengame20.add_arguments(og)
    og.set_defaults(handler=lambda args: print(json.dumps(opengame20.run(args), indent=2, ensure_ascii=False)))
    studio_test.commands(sub)
    assets.commands(sub)
    studio_mcp.commands(sub)
    from tools.rbx import forgegui, rebirth, ropilotbudget
    from tools.rbx import guiforge22, mcpbridge, ropilotmcp
    mcpbridge.register(sub)
    guiforge22.register(sub)
    from tools.rbx import authors23, studio23, tournament24, connect24
    authors23.register(sub)
    studio23.register(sub)
    tournament24.register(sub)
    connect24.register(sub)
    ropilotmcp.register(sub)
    forgegui.register(sub)
    rebirth.register(sub)
    ropilotbudget.register(sub)
    from tools.rbx import variants16, packages18, multistudio18, budget19
    budget19.register(sub)
    packages18.register(sub)
    multistudio18.register(sub)
    variants16.register(sub)
    team.commands(sub)
    scene.register(sub)
    media.register(sub)
    bots.register(sub)
    performance.register(sub)
    reference.commands(sub)
    diagnostics.commands(sub)
    impact.commands(sub)
    preflight.commands(sub)
    jobqueue.commands(sub)
    delivery.commands(sub)
    metrics.commands(sub)
    autopilot.commands(sub)
    blueprint.parser(sub)
    crew.parser(sub)
    rules.parser(sub)
    playable.parser(sub)
    rehearsal.parser(sub)
    rights.parser(sub)
    shop.parser(sub)
    cycle.parser(sub)
    routes.parser(sub)
    stress.parser(sub)
    factory.parser(sub)
    art.parser(sub)
    ui.parser(sub)
    lab.parser(sub)
    audio.parser(sub)
    director.register(sub)
    playtest.register(sub)
    remedy.register(sub)
    liveops.register(sub)
    create12.register(sub)
    from tools.rbx import produce13
    produce13.register(sub)
    from tools.rbx import pilot13
    pilot13.register(sub)
    from tools.rbx import budget13
    budget13.register(sub)
    from tools.rbx import orchestration15
    orchestration15.register(sub)
    from tools.rbx import campaign15
    campaign15.register(sub)
    from tools.rbx import autoproduce15
    autoproduce15.register(sub)
    opensource.register(sub)
    from tools.rbx import kit33
    kit33.register(sub)
    release.commands(sub)
    task = sub.add_parser("task", help="Registrar una tarea pendiente con especificación")
    task.add_argument("slug")
    task.add_argument("--goal", required=True)
    task.add_argument("--accept", action="append", required=True)
    task.add_argument("--depends", action="append", default=[])
    new = sub.add_parser("new", help="Crear un juego base en una carpeta nueva")
    new.add_argument("directory", type=Path)
    source = new.add_mutually_exclusive_group(required=True)
    source.add_argument("--name", help="Proyecto en blanco con plan editable")
    source.add_argument("--plan", type=Path, help="Diseño completo para crear los borradores")
    source.add_argument("--example", choices=["sudo-tycoon"], help="Restaurar una demo opcional")
    sub.add_parser("serve", help="Servidor local Rojo. Sal con Ctrl+C.")
    sub.add_parser("studio", help="Crear una ficha de pruebas manuales nueva")
    sub.add_parser("evidence", help="Validar la ficha completada").add_argument("file", type=Path)
    actions = {
        "check": q.check, "test": q.test, "verify": q.verify, "build": q.build,
        "lint": q.lint, "typecheck": q.typecheck, "format-check": q.format_check,
        "audit": q.audit,
    }
    for cmd in actions:
        sub.add_parser(cmd)
    args = cli.parse_args()
    if args.cmd in ("produce","autoproduce") and args.open and os.name == "nt" and not (args.studio_test or args.execute_team):
        if os.getenv("RBX_DEFER_OPEN") == "1":
            args.open = False
        else:
            return perf14.build_then_open(sys.argv[1:])
    if __name__ == "__main__" and args.cmd == "mcp":
        args.forge_key = _forge_key
    with perf14.execution(args):
        forge_network = (args.cmd == "forgegui" and
                         (args.forge_action in ("probe", "poll") or getattr(args, "execute", False)))
        variant_network = (args.cmd == "variants" and args.variant_action == "request" and
                           args.provider == "forgegui" and args.execute)
        if __name__ == "__main__" and _forge_key and (forge_network or variant_network):
            os.environ["FORGEGUI_API_KEY"] = _forge_key
            try:
                dispatch(args, actions)
            finally:
                os.environ.pop("FORGEGUI_API_KEY", None)
        else:
            dispatch(args, actions)


def dispatch(args, actions):
    if hasattr(args, "handler"):
        args.handler(args)
    elif args.cmd in actions:
        actions[args.cmd]()
    elif args.cmd == "status":
        rows = q.backlog()
        if args.json:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            print(q.plan()["name"], "·", len(rows), "tareas")
            for row in rows:
                print(identifier(row), row["status"], row["name"], "·", row.get("description", ""))
    elif args.cmd == "brief":
        brief(args)
    elif args.cmd in ("skills", "skill-add", "memory", "handoff"):
        skill_cli.run(args)
    elif args.cmd == "setup":
        tc.setup(args.types_only)
        if not args.types_only:
            from tools.rbx import knowledge31
            knowledge31.brief(knowledge31.audit(sync=not args.offline_skills))
    elif args.cmd == "task":
        print("Propuesta creada", draft(args.slug, args.goal, args.accept, args.depends))
    elif args.cmd == "new":
        print("Proyecto creado en", create(args.directory, args.name, plan=args.plan, example=args.example))
    elif args.cmd == "serve":
        tc.run("rojo", "serve", "default.project.json", "--address", "127.0.0.1", timeout=None)
    elif args.cmd == "studio":
        sheet = q.studio_sheet()
        path = q.OUT / ("studio-" + sheet["place"][:12] + ".json")
        if path.exists():
            import secrets
            path = path.with_name(f"{path.stem}-{secrets.token_hex(5)}.json")
        with path.open("x", encoding="utf-8") as file:
            json.dump(sheet, file, ensure_ascii=False, indent=2)
        print("Completa la ficha tras jugar en Studio y guárdala.", path)
    elif args.cmd == "evidence":
        q.check_sheet(q.studio_sheet(), q.read(args.file))
        print("Ficha completa y vinculada al lugar actual. Los resultados son declaraciones manuales.")


if __name__ == "__main__":
    os.environ["PYTHONUTF8"] = "1"
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")
    if sys.version_info < (3, 10):
        sys.exit("Usa Python 3.10 o superior.")
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, ET.ParseError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        if getattr(exc, "stdout", None):
            print(exc.stdout, file=sys.stderr)
        sys.exit(f"ERROR · {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
