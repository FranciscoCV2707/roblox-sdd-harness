"""Mapa local y conservador de dependencias de módulos Luau en proyectos Rojo."""
from collections import defaultdict
import json
from pathlib import PurePosixPath
import posixpath
import re

from . import toolchain as tc


def mounts(tree):
    result = []
    def walk(node, at):
        if isinstance(node, dict):
            if "$path" in node:
                result.append((posixpath.normpath(node["$path"]), at))
            for name, child in node.items():
                if not name.startswith("$"):
                    walk(child, at + (name,))
    walk(tree, ())
    return result


def aliases(key, mapping):
    base = re.sub(r"(?:\.(?:server|client))?\.(?:luau|lua)$", "", key)
    paths = []
    for source, dest in mapping:
        if key == source:
            paths.append(dest)
        if base.startswith(source + "/"):
            pieces = tuple(base[len(source)+1:].split("/"))
            paths.append(dest + (pieces[:-1] if pieces[-1] == "init" else pieces))
    return paths


CALL = re.compile(r"""\brequire\s*\(\s*(?:(['"])(\.\.?/[\w./ -]+)\1|((?:script|game)(?:\.[\w]+|:GetService\(["'][\w]+["']\))+))\s*\)""")
SERVICE = re.compile(r""":GetService\(["'](\w+)["']\)""")


def analyze(root, files):
    sources, edges, reasons = {}, defaultdict(set), set()
    if root != root.resolve():
        raise ValueError("Usa una raíz local resuelta")
    for folder in ("src", "tests/luau"):
        for f in sorted((root / folder).rglob("*")):
            if f.is_symlink() or f.resolve() != f:
                raise ValueError("Fuente enlazada en " + folder)
            if f.suffix not in (".luau", ".lua") or not f.is_file():
                continue
            if f.stat().st_size > 2**21 or len(sources) >= 8192:
                raise ValueError("Índice excesivo. Divide el proyecto.")
            sources[f.relative_to(root).as_posix()] = f
    project = root / "default.project.json"
    if project.is_symlink():
        raise ValueError("Mapa de Rojo enlazado")
    mapping = mounts(json.loads(project.read_bytes())["tree"]) if project.is_file() else []
    if not mapping:
        reasons.add("Falta el mapa de Rojo")
    names = defaultdict(set)
    for key in sources:
        for alias in aliases(key, mapping):
            names[alias].add(key)
    for key, path in sources.items():
        text = path.read_text(encoding="utf-8")
        # Incluso una llamada no resuelta en un consumidor desconocido amplía la revisión.
        if re.search(r"\brequire\b", CALL.sub("", text)):
            reasons.add("Importación dinámica o ambigua en " + key)
        for match in CALL.finditer(text):
            targets = set()
            if match[2]:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(key), match[2]))
                targets.update(t for t in (target, target+".lua", target+".luau",
                                           target+"/init.lua", target+"/init.luau") if t in sources)
            else:
                args = SERVICE.sub(r".\1", match[3]).split(".")
                for anchor in ([()] if args[0] == "game" else aliases(key, mapping)):
                    parts = list(anchor)
                    for word in args[1:]:
                        if word == "Parent":
                            if not parts:
                                break
                            parts.pop()
                        else:
                            parts.append(word)
                    else:
                        targets.update(names[tuple(parts)])
            if len(targets) != 1:
                reasons.add("Módulo sin resolución única en " + key)
            else:
                edges[key].update(targets)
    declared = set(files)
    if not declared or any(k not in sources for k in declared):
        reasons.add("Alcance nuevo, no Luau o sin declarar")
    for k in declared:
        if not isinstance(k, str) or PurePosixPath(k).is_absolute() or ".." in k.split("/") or "\\" in k or ":" in k:
            raise ValueError("Indica rutas relativas del proyecto")
    affected = set(sources) if reasons else set(declared)
    if not reasons:
        inverse = defaultdict(set)
        for caller, deps in edges.items():
            for dep in deps:
                inverse[dep].add(caller)
        todo = list(affected)
        while todo:
            current = todo.pop()
            for neighbor in edges[current] | inverse[current]:
                if neighbor not in affected:
                    affected.add(neighbor)
                    todo.append(neighbor)
    return dict(files=sorted(affected), tests=sorted(k for k in affected if k.startswith("tests/luau/")),
                broad=bool(reasons), reasons=sorted(reasons),
                dependencies={k: sorted(edges[k]) for k in sorted(affected)})


def commands(sub):
    p = sub.add_parser("impact", help="Ver los módulos y pruebas relacionados sin ejecutar Luau")
    p.add_argument("paths", nargs="+")
    p.set_defaults(handler=lambda args: print(json.dumps(analyze(tc.ROOT, args.paths), ensure_ascii=False, indent=2)))
