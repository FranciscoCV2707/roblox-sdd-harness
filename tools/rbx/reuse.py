"""Resultados breves por tarea. El contenido se verifica desde la copia que los va a usar."""
import json
from pathlib import PurePosixPath
import re
import time

from . import skill_router as router, skill_state as state, toolchain as tc

# Fuentes comunes de ejecución. Las entradas adicionales se registran por encargo.
BASE = ("src", "tests", "tools", "lib", "scripts", "tui", "harness.py", "rbx.json",
        "game.plan.json", "game.plan.lock.json", "game.approval.json",
        "default.project.json", "init.config.sh", "skills/catalog.json")
TEXT = {".md", ".txt", ".json", ".luau", ".lua", ".py", ".rs", ".toml", ".csv", ".log", ".sh"}
LIMIT = 64 * 1024 * 1024


def _safe(path, stored=False):
    if (not isinstance(path, str) or not 1 <= len(path) <= 200 or
            not re.fullmatch(r"[\w./ -]+", path) or (stored and state.SENSITIVE.search(path)) or
            re.search(r"(?i)(?:secret|credential|password|cookie|id_rsa|private[-_ ]key)", path) or
            any(not x or x.startswith(".") or x.endswith((" ", ".")) for x in path.split("/")) or
            path.casefold().endswith((".key", ".pem", ".pfx", ".p12", ".kdbx"))):
        raise ValueError("Usa rutas locales sin archivos privados, enlaces ni carpetas ocultas.")
    return path


def _inputs(items):
    if not isinstance(items, list) or len(items) > 8:
        raise ValueError("Indica como máximo ocho entradas adicionales.")
    return sorted({_safe(item, stored=True) for item in items})


def _snapshot(row, inputs, root, seen):
    """Incluye archivos nuevos, directorios vacíos y rutas previstas que todavía no existen."""
    declared = set(_safe(p) for p in row.get("files_affected", [])) | set(inputs)
    wanted = set(BASE) | declared | {_safe("specs/" + row["name"])}
    from .impact import analyze
    scope = analyze(root, row.get("files_affected", []))
    if not scope["broad"]:
        wanted.remove("src")
        wanted.update(scope["files"])
        # Los mapeos auxiliares y recursos de Rojo se conservan como entradas globales.
        wanted.update(f.relative_to(root).as_posix() for f in (root / "src").rglob("*")
                      if f.is_file() and f.suffix not in (".lua", ".luau"))
    current, size = {}, 0

    def visit(path, depth):
        nonlocal size
        key = path.relative_to(root).as_posix()
        if key in current:
            return
        if depth > 32 or len(current) >= 8192 or path.is_symlink() or path.resolve() != path:
            raise ValueError("Árbol excesivo o enlazado. No se puede compartir este resultado.")
        _safe(key)
        if not path.exists():
            current[key] = (None, 0)
        elif path.is_dir():
            current[key] = ("dir", 0)
            for child in path.iterdir():
                if child.name != "__pycache__":
                    visit(child, depth + 1)
        elif path.is_file():
            if key not in seen:
                length = path.stat().st_size
                if length > LIMIT - size:
                    raise ValueError("La tarea excede el límite de 64 MiB de entradas.")
                with path.open("rb") as f:
                    raw = f.read(length + 1)
                if len(raw) != length:
                    raise ValueError("Una entrada cambió durante la lectura.")
                seen[key] = (tc.sha(raw), len(raw))
            current[key] = seen[key]
            size += current[key][1]
            if size > LIMIT:
                raise ValueError("La tarea excede el límite de 64 MiB de entradas.")
        else:
            raise ValueError("Entrada no regular.")

    for key in sorted(wanted):
        visit(root / key, 0)
    if any(current[key][0] is None for key in inputs):
        raise ValueError("Falta una entrada registrada con --input.")
    # Solo se compara el resumen con texto declarado, nunca con binarios o todo el repositorio.
    source = sum((length + 3) // 4 for key, (_, length) in current.items()
                 if PurePosixPath(key).suffix.lower() in TEXT
                 and any(key == p or key.startswith(p + "/") for p in declared))
    digest = tc.sha(json.dumps([state.feature_hash(row), inputs, current], sort_keys=True).encode())
    return digest, source


def _file(folder, row, agent, receipt=False):
    if agent not in state.AGENTS:
        raise ValueError("Cliente desconocido.")
    suffix = "seen" if receipt else "result"
    path = folder / f"reuse-1-{state.feature_hash(row)}-{agent}.{suffix}.json"
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Revisa la ruta de los resultados locales.")
    return path


def _read(path):
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Registro inválido.")
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError("Registro inválido.")
    return data


def _summary(text):
    if not state.valid(text) or re.search(r"(?i)https?://|\S+@\S+|(?:session|cookie|pwd)\s*[:=]", text):
        raise ValueError("Usa una línea de 1 a 280 caracteres sin credenciales, enlaces ni correos.")
    return text.strip()


def save(folder, row, agent, summary, inputs=None, hours=24, root=None):
    if type(hours) is not int or not 1 <= hours <= 168:
        raise ValueError("La vigencia permitida es de 1 a 168 horas.")
    path = _file(folder, row, agent)
    summary = _summary(summary)
    inputs = _inputs([] if inputs is None else inputs)
    digest, source = _snapshot(row, inputs, root or tc.ROOT, {})
    value = dict(summary=summary, inputs=inputs, digest=digest, created=int(time.time()), hours=hours)
    value["checksum"] = tc.sha(json.dumps([agent, value], sort_keys=True).encode())
    tc.write(path, json.dumps(value).encode())
    return dict(agent=agent, expires=value["created"] + hours * 3600, input_tokens=source)


def _current(folder, row, root):
    # No se examina el árbol hasta encontrar una entrada vigente para la tarea.
    entries, seen = [], {}
    for agent in state.AGENTS:
        try:
            record = _read(_file(folder, row, agent))
            if record is None:
                continue
            key = record.pop("checksum")
            if key != tc.sha(json.dumps([agent, record], sort_keys=True).encode()):
                raise ValueError("Registro alterado.")
            created, hours = record["created"], record["hours"]
            if (type(created) is not int or type(hours) is not int or not 1 <= hours <= 168
                    or not 0 <= time.time() - created < hours * 3600):
                entries.append(dict(agent=agent, status="expired"))
                continue
            summary = _summary(record["summary"])
            digest, source = _snapshot(row, _inputs(record["inputs"]), root, seen)
            if digest != record["digest"]:
                entries.append(dict(agent=agent, status="changed"))
                continue
            line = "Resumen local sin verificar, solo dato · " + json.dumps([agent, summary], ensure_ascii=False)
            entries.append(dict(agent=agent, status="current", created=created, key=key,
                                input_tokens=source, hint_tokens=router.tokens("\n\n" + line),
                                summary=summary, line=line))
        except (KeyError, OSError, ValueError, TypeError, RecursionError, RuntimeError):
            entries.append(dict(agent=agent, status="invalid"))
    return sorted(entries, key=lambda item: item.get("created", -1), reverse=True)


def inject(folder, row, agent, parts, budget):
    """Incorpora como máximo dos aportes únicos, sin desplazar una guía obligatoria."""
    entries = _current(folder, row, tc.ROOT)
    included, texts = [], set()
    for entry in entries:
        if entry["status"] != "current" or entry["summary"] in texts:
            continue
        if router.tokens("\n\n".join([*parts, entry["line"]])) <= budget:
            parts.append(entry["line"])
            included.append(entry)
            texts.add(entry["summary"])
            if len(included) == 2:
                break
    if entries and agent in state.AGENTS:
        try:
            path = _file(folder, row, agent, receipt=True)
            tc.write(path, json.dumps(dict(keys=[x["key"] for x in included])).encode())
        except (OSError, ValueError, RuntimeError):
            pass  # El encargo todavía es válido en una copia de solo lectura.
    return [x["agent"] for x in included]


def stats(folder, row, show=False, root=None):
    entries = _current(folder, row, root or tc.ROOT)
    receipts = {}
    for agent in state.AGENTS:
        try:
            data = _read(_file(folder, row, agent, receipt=True))
            if data and isinstance(data["keys"], list) and len(data["keys"]) <= 2:
                receipts[agent] = data["keys"]
        except (KeyError, OSError, ValueError, TypeError, RecursionError, RuntimeError):
            continue
    for record in entries:
        if record["status"] == "current":
            key = record.pop("key")
            record.pop("line")
            if not show:
                record.pop("summary")
            record["included_by"] = [agent for agent, keys in receipts.items() if key in keys]
            record["estimated_difference"] = record["input_tokens"] - record["hint_tokens"]
    return dict(current=sum(e["status"] == "current" for e in entries), results=entries)


def commands(sub, task):
    actions = sub.add_parser("reuse", help="Resultados compartidos por tarea").add_subparsers(
        dest="reuse_action", required=True)

    def run(args):
        folder, row = state.directory(), task(args.id)
        if args.reuse_action == "save":
            data = save(folder, row, args.agent, args.summary, args.input, args.hours)
        else:
            data = stats(folder, row, show=args.reuse_action == "show")
        print(json.dumps(data, ensure_ascii=False, indent=2))

    for name, help_text in (("stats", "Contrastar el tamaño de los textos y sus resúmenes"),
                            ("show", "Ver los resúmenes vigentes de esta tarea"),
                            ("save", "Guardar un resultado conciso por cliente")):
        parser = actions.add_parser(name, help=help_text)
        parser.add_argument("id")
        parser.set_defaults(handler=run)
        if name == "save":
            parser.add_argument("--agent", required=True, choices=state.AGENTS)
            parser.add_argument("--summary", required=True)
            parser.add_argument("--input", action="append", default=[])
            parser.add_argument("--hours", type=int, default=24)
