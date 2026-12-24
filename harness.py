#!/usr/bin/env python3
"""Roblox SDD Harness. Los comandos locales no envían solicitudes a agentes."""
import argparse
import json
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from tools.rbx import (
    assets, context, economy, gameplan, panel, quality as q, reference, release, skill_cli,
    studio_mcp, studio_test, team, toolchain as tc,
)
from tools.rbx import scene
from tools.rbx import media
from tools.rbx import bots
from tools.rbx import performance
from tools.rbx.scaffold import create
from tools.rbx.tasks import draft

FOCUS = {
    "claude": "Diseño de reglas y límites entre servidor, cliente y dominio.",
    "codex": "Implementación Luau, pruebas negativas y revisión de los cambios.",
    "opencode": "Pruebas reproducibles, arte procedural y documentación.",
    "antigravity": "Interacción, cámara, controles táctiles y legibilidad.",
}


def doctor():
    print(f"Python {sys.version.split()[0]} · {q.plan()['name']}")
    for name in tc.BINARIES:
        try:
            tc.need(name)
            print("OK", name, tc.LOCK[name]["version"])
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print("FALTA O REQUIERE AJUSTE", exc)
    print("Tipos de Roblox", "OK" if tc.types_ready() else "faltan")
    for name in ("git", "bash", "gh", "herdr", "claude", "codex", "opencode", "agy", "blender", "bob", "rustc"):
        print(name, "en PATH" if shutil.which(name) else "no detectado")
    print("Para preparar herramientas locales usa python harness.py setup. No se consultaron cuentas.")


def identifier(row):
    return row.get("external_id", str(row["id"]))


def brief(args):
    agent = args.agent
    rows = q.backlog()
    row = skill_cli.task(args.id, rows)
    args.role = args.role or skill_cli.role_for(row)
    if args.role in ("implement", "fix"):
        gameplan.require(tc.ROOT, row)
    result = skill_cli.prepare(args, row, agent)
    pending = [d for d in row.get("depends_on", []) if not any(
        t["name"] == d and t["status"] == "done" for t in rows)]
    print(f"# {identifier(row)} · {row['name']} · {agent}")
    print(FOCUS[agent], "\nLee AGENTS.md y la especificación de esta tarea.")
    print("Estado", row["status"], "· Dependencias pendientes", ", ".join(pending) or "ninguna")
    if row["status"] == "pending" or pending:
        print("Prepara o revisa la especificación y los casos de prueba. Deja la aprobación al responsable.")
    elif row["status"] == "done":
        print("Revisa la evidencia de la tarea cerrada sin modificar archivos.")
    else:
        print("Comprueba la aprobación y la asignación de tu rol antes de editar.")
    print(row.get("description", ""))
    for criterion in row.get("acceptance_criteria", []):
        print("-", criterion)
    print("Alcance propuesto", ", ".join(row.get("files_affected", [])))
    print("\n## Contexto seleccionado")
    print(result["context"])
    print("\n## Verificación")
    print("Usa python harness.py verify y distingue Studio pendiente de una prueba observada.")
    print("No publiques, compres, actives APIs externas o modifiques aprobaciones.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version="Roblox SDD Harness " + tc.VERSION)
    sub = cli.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="Diagnóstico local")
    sub.add_parser("setup", help="Descargar herramientas verificadas").add_argument(
        "--types-only", action="store_true")
    sub.add_parser("status", help="Ver la cola SDD").add_argument("--json", action="store_true")
    b = sub.add_parser("brief", help="Escribir el encargo en la terminal")
    b.add_argument("id")
    b.add_argument("--agent", choices=FOCUS, required=True)
    skill_cli.options(b)
    gameplan.commands(sub)
    skill_cli.commands(sub)
    context.commands(sub)
    panel.commands(sub)
    economy.commands(sub)
    studio_test.commands(sub)
    assets.commands(sub)
    studio_mcp.commands(sub)
    team.commands(sub)
    scene.register(sub)
    media.register(sub)
    bots.register(sub)
    performance.register(sub)
    reference.commands(sub)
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
        "audit": q.audit, "doctor": doctor,
    }
    for cmd in actions:
        if cmd != "doctor":
            sub.add_parser(cmd)
    args = cli.parse_args()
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
