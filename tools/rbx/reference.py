"""Referencia Markdown a partir del parser registrado y del índice estático de Luau."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

from . import context, quality, skill_state, toolchain as tc


PURPOSES = {
    "check": "Revisar reglas locales y pruebas de Python",
    "test": "Ejecutar controles locales y casos de Luau",
    "verify": "Validar el código, ejecutar pruebas y compilar el lugar",
    "build": "Generar el lugar de Roblox con Rojo",
    "lint": "Comprobar Luau con Selene",
    "typecheck": "Validar los tipos de Luau",
    "format-check": "Comprobar formato con StyLua",
    "audit": "Revisar herramientas y reglas de carga dinámica",
}


def commands(sub):
    parser = sub.add_parser("reference", help="Generar o comprobar build/reference.md")
    parser.add_argument("--check", action="store_true", help="Detectar una referencia ausente o desactualizada")
    # El objeto se consulta después del registro completo, incluso para comandos añadidos más tarde.
    parser.set_defaults(handler=lambda args: run(sub, args.check))


def label(value):
    """Solo metadatos con formato de identificador. No interpolar Markdown de un proyecto."""
    text = str(value)
    if (not re.fullmatch(r"[\w./: -]{1,128}", text) or text.startswith("/")
            or ":/" in text or skill_state.SENSITIVE.search(text)):
        return "omitido"
    return text


def syntax(action):
    if action.option_strings:
        flag = max(action.option_strings, key=len)
        value = flag if action.nargs == 0 else f"{flag} {action.dest.upper()}"
    else:
        value = action.dest.upper()
    if isinstance(action, argparse._AppendAction) or action.nargs in ("+", "*"):
        value += "…"
    return value if action.required else f"[{value}]"


def command_rows(sub, prefix=""):
    # argparse no expone un iterador público de opciones ni de subcomandos.
    meanings = {item.dest: item.help for item in sub._choices_actions}
    for name, parser in sorted(sub.choices.items()):
        if meanings.get(name) == argparse.SUPPRESS:
            continue
        command = (prefix + " " + name).strip()
        options, children = [], []
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                children.append(action)
            elif action.dest != "help" and action.help != argparse.SUPPRESS:
                options.append(syntax(action))
        if options or not children:
            purpose = meanings.get(name) or PURPOSES.get(command, "Consultar con --help")
            purpose = " ".join(purpose.split()).replace("|", "&#124;")
            yield f"| `{' '.join([command, *options])}` | {purpose} |"
        for child in children:
            yield from command_rows(child, command)


def local(root, path):
    if path.is_symlink() or path.resolve() != path or not path.is_relative_to(root):
        raise ValueError("La referencia no admite rutas externas ni enlaces.")
    return path


def read(root, path):
    path = local(root, path)
    if not path.is_file():
        raise ValueError("Falta un archivo de entrada de la referencia.")
    return path.read_bytes()


def python_tests(root, digest):
    cases = []
    for path in sorted((root / "tests").glob("test_*.py")):
        data = read(root, path)
        digest.update(path.name.encode() + b"\0" + hashlib.sha256(data).digest())
        try:
            tree = ast.parse(data)
        except (SyntaxError, ValueError):
            raise ValueError("No se puede analizar un módulo de pruebas.") from None
        count = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name.startswith("test_") for node in ast.walk(tree))
        cases.append((label(path.name), count))
    return cases


def render(sub, root=tc.ROOT):
    root = Path(root).resolve()
    plan = json.loads(read(root, root / "rbx.json"))
    rows = quality.verify_graph(json.loads(read(root, root / "feature_list.json")))
    for relative in ("src", "tests/luau"):
        local(root, root / relative)
    source, _, _ = context.index(root, fresh=True)
    digest = hashlib.sha256()
    for value in (rows, plan):
        digest.update(json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\0")
    for key, entry in sorted(source.items()):
        digest.update(key.encode() + b"\0" + entry["sha"].encode())
    suites = python_tests(root, digest)
    lines = [
        "# Referencia del proyecto Roblox", "",
        "Generada con `python harness.py reference`. Para detectar cambios ejecuta "
        "`python harness.py reference --check`.", "",
        "## Comandos", "",
        "Anteponer `python harness.py` a cada orden. Los corchetes indican argumentos opcionales "
        "y los puntos suspensivos permiten repetir. Usa `--help` para valores y exclusiones.", "",
        "| Orden y argumentos | Función |", "| --- | --- |", *command_rows(sub), "",
        "## Estructura Luau", "",
        "Índice léxico con números de línea. Las coincidencias requieren revisión. "
        "No se ejecuta el juego.", "",
    ]
    for key, entry in sorted(source.items()):
        lines.extend([f"### `{label(key)}`", ""])
        for kind, title in (("func", "Funciones"), ("require", "Dependencias"), ("event", "Eventos")):
            items = [f"`{label(name)}` (L{n})" for k, name, n in entry["symbols"] if kind == k]
            if items:
                lines.append(f"- **{title}** · " + ", ".join(items))
        if not entry["symbols"]:
            lines.append("Sin símbolos reconocidos.")
        lines.append("")
    lines.extend(["## Tablero", "",
                  f"{sum(r['status'] == 'done' for r in rows)} de {len(rows)} tareas completadas.", ""])
    if rows:
        lines.extend(["| ID | Tarea | Estado | Dependencias | Criterios |", "| --- | --- | --- | --- | ---: |"])
        for item in sorted(rows, key=lambda t: t["id"]):
            identifier = label(item.get("external_id", item["id"]))
            dependencies = ", ".join(label(x) for x in item.get("depends_on", [])) or "—"
            lines.append(f"| `{identifier}` | `{label(item['name'])}` | {item['status']} | "
                         f"{dependencies} | {len(item.get('acceptance_criteria', []))} |")
        lines.append("")
    lines.extend([
        "## Pruebas declaradas", "",
        "Este inventario describe el plan. Ejecuta `python harness.py verify` y registra la evidencia "
        "de Studio por separado.", "",
        "- **Luau** · " + ", ".join(f"`{label(key)}`" for key in plan["tests"]),
        "- **Studio** · " + ", ".join(f"`{label(key)}`" for key in sorted(plan["studio"])), "",
        "### Funciones de prueba de Python", "",
        "| Módulo | Definiciones test_* |", "| --- | ---: |",
        *(f"| `{name}` | {count} |" for name, count in suites), "",
        f"Huella SHA-256 del tablero, el plan y el código indexado · `{digest.hexdigest()}`", "",
    ])
    return "\n".join(lines).encode("utf-8")


def run(sub, check, root=tc.ROOT):
    root = Path(root).resolve()
    path = local(root, root / "build" / "reference.md")
    expected = render(sub, root)
    if check:
        if not path.is_file() or path.stat().st_size != len(expected) or path.read_bytes() != expected:
            raise ValueError("Referencia ausente o desactualizada. Ejecuta python harness.py reference.")
        print("Referencia vigente en build/reference.md")
    else:
        tc.write(path, expected)
        print("Referencia generada en build/reference.md")
