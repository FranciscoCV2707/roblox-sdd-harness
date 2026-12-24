"""Índice incremental de símbolos Luau y memoria curada. Solo utiliza archivos locales."""
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit

from . import skill_router as router, skill_state as state, toolchain as tc

# No se ejecuta código Luau. Los resultados son pistas léxicas, no un grafo de tipos.
SYMBOL = re.compile(r"\bfunction\s+([\w.:]+)\s*\(|\b([A-Za-z_]\w*)\s*=\s*function\s*\(")
REQUIRE = re.compile(r"""\brequire\s*\(\s*['"]?([\w./]+)['"]?\s*\)""")
SIGNAL = re.compile(r"\b([\w.]+)[:.](OnServerEvent|OnClientEvent|FireServer|FireClient|FireAllClients|Connect|InvokeServer)\b")
ALIAS = {"saldo": "balance", "pedido": "orders", "pedidos": "orders", "dinero": "balance",
         "ventas": "sales", "precio": "price", "interfaz": "hud", "comprar": "buy",
         "meta": "finish", "ronda": "round", "equipo": "team", "salto": "jump",
         "reaparecer": "respawn", "carrera": "race", "tablero": "board", "jardin": "garden",
         "inicio": "spawn", "recibo": "receipt", "jugador": "player", "taller": "workshop"}


def terms(text):
    normalized = router.normalize(re.sub(r"([a-z])([A-Z])", r"\1 \2", text))
    words = set(normalized.split())
    if re.search(r"\bpuntos? de control\b", normalized):
        words.add("checkpoint")
    return words | {ALIAS[w] for w in words if w in ALIAS}


def analyze(text):
    symbols = []
    clean = re.sub(r"--\[(=*)\[.*?\]\1\]", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    for number, line in enumerate(clean.splitlines(), 1):
        code = line.split("--", 1)[0]
        for pattern, kind in ((SYMBOL, "func"), (REQUIRE, "require"), (SIGNAL, "event")):
            for match in pattern.finditer(code):
                name = next(x for x in match.groups() if x)
                if kind == "event":
                    name += "." + match[2]
                symbols.append([kind, name[:100], number])
    return symbols


def local_cache(root):
    path = root / ".harness-cache" / "context"
    if path.resolve() != path:
        raise ValueError("Revisa la ruta de caché")
    return path


def read(path):
    try:
        if not path.is_symlink() and path.stat().st_size < 16_000_000:
            data = json.loads(path.read_bytes())
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def index(root=tc.ROOT, fresh=False):
    path = local_cache(root) / "luau-v1.json"
    old = {} if fresh else read(path)
    result, changed = {}, []
    for sub in ("src", "tests/luau"):
        for f in sorted((root / sub).rglob("*.luau")):
            if f.resolve() != f or not f.is_file():
                raise ValueError(f"Fuente externa o enlace {f}")
            key = f.relative_to(root).as_posix()
            st = f.stat()
            stamp = [st.st_size, st.st_mtime_ns, st.st_ctime_ns]
            item = old.get(key)
            if (not isinstance(item, dict) or item.get("stamp") != stamp or
                    not isinstance(item.get("symbols"), list) or not item.get("sha")):
                raw = f.read_bytes()
                item = dict(stamp=stamp, sha=tc.sha(raw), symbols=analyze(raw.decode("utf-8")))
                changed.append(key)
            result[key] = item
    if old != result:
        tc.write(path, json.dumps(result).encode())
    return result, changed, sorted(set(old) - set(result))


def lookup(data, query, paths=()):
    wanted = terms(query) - {"src", "luau", "tests", "test", "de", "del", "la", "en", "un", "el", "para"}
    hits = []
    for key, entry in data.items():
        if not re.fullmatch(r"[\w./ -]+", key):
            continue
        declared = any(key == p or key.startswith(p.rstrip("/") + "/") for p in paths)
        score = 20 * declared + 5 * len(terms(key) & wanted)
        matches = []
        for kind, name, n in entry["symbols"]:
            if not re.fullmatch(r"[\w.:/]+", name) or type(n) is not int:
                continue
            weight = len(terms(name) & wanted)
            score += weight
            if (weight or declared) and kind in ("func", "event", "require"):
                matches.append((weight, kind, name, n))
        if score or not wanted and not paths:
            hits.append(dict(file=key, score=score, symbols=[
                f"{kind} {name}@{n}" for _, kind, name, n in sorted(matches, reverse=True)[:4]]))
    return sorted(hits, key=lambda x: (-x["score"], x["file"]))


def remember(folder, key, topic, note, source=None, days=30, replace=False):
    if not re.fullmatch(router.SLUG, key) or topic not in router.TOPICS or not state.valid(note):
        raise ValueError("Usa un nombre corto y una nota de hasta 280 caracteres sin secretos.")
    if source:
        u = urlsplit(source)
        if (u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment
                or not source.isprintable() or not 1 <= days <= 365 or len(source) > 500):
            raise ValueError("Usa una fuente pública HTTPS sin credenciales y vigencia de 1 a 365 días.")
    path = folder / ("knowledge-" + key + ".json")
    if path.exists() and not replace:
        raise ValueError("Ya existe. Revisa la entrada antes de sustituir con --replace.")
    expires = int(time.time()) + days * 86400 if source else 0
    tc.write(path, json.dumps(dict(key=key, topic=topic, note=note, source=source, expires=expires)).encode())


def knowledge(folder):
    for path in sorted(folder.glob("knowledge-*.json")):
        item = read(path)
        if (item.get("topic") in router.TOPICS and state.valid(item.get("note")) and
                re.fullmatch(router.SLUG, str(item.get("key", ""))) and type(item.get("expires")) is int):
            yield dict(item, expired=bool(item["expires"] and item["expires"] <= time.time()))


def hints(folder, row, topics, agent, root=tc.ROOT, delta=False):
    for item in knowledge(folder):
        if item["topic"] in topics and not item["expired"]:
            yield "Referencia local, comprueba su vigencia · " + json.dumps(
                [item["key"], item["note"]], ensure_ascii=False)
    declared = row.get("files_affected", [])
    data, _, _ = index(root)
    query = " ".join([row["name"], row.get("description", ""), *row.get("acceptance_criteria", [])])
    key = state.feature_hash(row) + "-" + agent + ".map.json"
    path = local_cache(root) / key
    before = read(path)
    now = {k: v["sha"] for k, v in data.items()}
    hits = lookup(data, query, declared)
    if delta:
        removed = sorted(set(before) - set(now))
        hits = [h for h in hits if before.get(h["file"]) != now[h["file"]]]
        if removed:
            yield "Bajas del índice · " + json.dumps(removed[:3])
    for hit in hits[:3]:
        yield "Luau · " + hit["file"] + " · " + ", ".join(hit["symbols"][:2])
    tc.write(path, json.dumps(now).encode())


def digest(lines, limit=8):
    seen, errors = set(), []
    for raw in lines:
        line = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
        if (not line or not re.search(r"(?i)error|fail|fall[oó]|warning|aviso|not ok|traceback|exception", line)
                or re.search(r"(?i)^0 (?:parse )?(?:errors?|warnings?)\b", line)):
            continue
        if state.SENSITIVE.search(line):
            line = "[detalle reservado]"
        line = "".join(c for c in line[:200] if c.isprintable())
        if line not in seen:
            errors.append(line)
            seen.add(line)
            if len(errors) >= limit:
                break
    return errors


def run(args):
    if args.cmd == "index":
        data, changed, removed = index(fresh=args.fresh)
        output = dict(reindexed=changed, removed=removed, hits=lookup(data, args.query) if args.query else data)
    elif args.cmd == "digest":
        if args.log:
            with args.log.open(encoding="utf8", errors="replace") as stream:
                output = digest(stream)
        else:
            output = digest(sys.stdin)
    else:
        folder = state.directory()
        if args.key:
            remember(folder, args.key, args.topic, args.note, args.source, args.days, args.replace)
        output = list(knowledge(folder))
    print(json.dumps(output, ensure_ascii=False, indent=2))


def commands(sub):
    p = sub.add_parser("index", help="Índice Luau local de funciones, require y eventos")
    p.add_argument("query", nargs="?")
    p.add_argument("--fresh", action="store_true")
    p.set_defaults(handler=run)
    p = sub.add_parser("digest", help="Extraer los primeros errores únicos de un log o stdin")
    p.add_argument("log", nargs="?", type=Path)
    p.set_defaults(handler=run)
    p = sub.add_parser("knowledge", help="Guardar o consultar decisiones y fuentes locales")
    p.add_argument("key", nargs="?")
    p.add_argument("--topic", choices=router.TOPICS)
    p.add_argument("--note")
    p.add_argument("--source")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--replace", action="store_true")
    p.set_defaults(handler=run)
