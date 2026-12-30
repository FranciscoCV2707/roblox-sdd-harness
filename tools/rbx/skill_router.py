"""Enruta con el índice. Solo abre el cuerpo elegido, salvo en auditoría explícita."""
from __future__ import annotations

from functools import lru_cache
import json
import re
import shutil
import unicodedata

from . import toolchain as tc
from .discovery import TOPICS
from . import guides20, guides21, guides26, intent

ROOT = tc.ROOT
DEFAULT_BUDGET = 800
MAX_SKILLS = 3
SLUG = r"[a-z][a-z0-9-]{1,49}"
SOURCE = r"https://github\.com/[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,98}"


def tokens(text):
    """Estimación reproducible del texto enviado, no consumo reportado por el cliente."""
    return (len(text.encode("utf-8")) + 3) // 4


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


def check_path(path, root):
    if path.is_symlink() or path.resolve() != path or not path.is_relative_to(root):
        raise ValueError(f"Ruta de skill no permitida: {path.name}")


def catalog(root=ROOT):
    folder = root / "skills"
    index = folder / "catalog.json"
    check_path(index, root)
    rows = json.loads(index.read_bytes())
    if set(rows) != set(TOPICS):
        raise ValueError("Catálogo incompleto o con especialidades desconocidas")
    for index in (guides20.index(root), guides21.index(root), guides26.index(root)):
        if rows.keys() & index.keys():
            raise ValueError("Nombre de guía duplicado.")
        rows.update(index)
    approved = folder / "approved"
    check_path(approved, root)
    for path in sorted(approved.glob("*/index.json")):
        check_path(path, root)
        name = path.parent.name
        item = json.loads(path.read_bytes())
        if (not re.fullmatch(SLUG, name) or name in rows or item.get("topic") not in TOPICS
                or "upstream" in item or "collection" in item or not re.fullmatch(SOURCE, item.get("source", ""))
                or not re.fullmatch("[a-f0-9]{40}", item.get("revision", ""))):
            raise ValueError(f"Origen sin fijar o nombre duplicado: {name}")
        rows[name] = item
    for name, entry in rows.items():
        for key in ("keywords", "strong"):
            words = entry[key]
            if not isinstance(words, list) or not all(
                isinstance(w, str) and normalize(w) and len(w) <= 90 for w in words
            ):
                raise ValueError(f"Términos inválidos en {name}")
        if (not entry["strong"] or not re.fullmatch("[a-f0-9]{64}", entry["sha256"])
                or type(entry["bytes"]) is not int or not 0 < entry["bytes"] <= 4096
                or type(entry["block_bytes"]) is not int or not 0 < entry["block_bytes"] <= 4200):
            raise ValueError(f"Metadatos de skill inválidos: {name}")
    return rows


def skill_file(root, name):
    folder = root / "skills"
    if name not in TOPICS:
        folder /= "approved"
    path = folder / name / "SKILL.md"
    check_path(path, root)
    return path


def body(data):
    value = data.decode("utf-8-sig").replace("\r\n", "\n")
    if value.startswith("---\n"):
        _, sep, value = value[4:].partition("\n---\n")
        if not sep:
            raise ValueError("Cabecera de SKILL.md incompleta")
    if not value.strip() or any(not c.isprintable() and c not in "\n\t" for c in value):
        raise ValueError("Contenido vacío o caracteres de control en SKILL.md")
    return value.strip()


def load_block(name, entry, root=ROOT):
    collection = {"guides21": guides21, "guides26": guides26}.get(entry.get("collection"), guides20)
    path = (collection.file(root, name + ".md") if "upstream" in entry
            else skill_file(root, name))
    with path.open("rb") as file:
        data = file.read(4097)
    if len(data) != entry["bytes"] or tc.sha(data) != entry["sha256"]:
        raise ValueError(f"Integridad de skill incorrecta: {name}. Revisa su contenido y su índice.")
    text = f"### {name}\n{body(data)}"
    if len(text.encode()) != entry["block_bytes"]:
        raise ValueError(f"Longitud incorrecta en el índice de {name}.")
    return text


def audit(root=ROOT):
    rows = catalog(root)
    specialized = {n for n, item in rows.items() if "upstream" in item}
    extended = {n for n in specialized if rows[n].get("collection") == "guides21"}
    mobile = {n for n in specialized if rows[n].get("collection") == "guides26"}
    guides26.audit(root, mobile)
    guides20.audit(root, specialized - extended - mobile)
    guides21.audit(root, extended)
    expected = {skill_file(root, name) for name in rows if name not in specialized}
    if set((root / "skills").rglob("SKILL.md")) != expected:
        raise ValueError("Hay skills sin registrar o ausentes en skills/")
    for name, entry in rows.items():
        load_block(name, entry, root)
    return len(expected)


def register(file, name, topic, source, revision, sha256, match, root=ROOT):
    """Registra una guía revisada de solo texto. No descarga ni ejecuta nada."""
    if (not re.fullmatch(SLUG, name) or name in catalog(root) or topic not in TOPICS
            or not re.fullmatch(SOURCE, source) or not re.fullmatch("[a-f0-9]{40}", revision)
            or not match or not all(normalize(w) and len(w) <= 90 for w in match)):
        raise ValueError("Usa nombre nuevo, términos, repositorio HTTPS de GitHub y commit completo.")
    if file.name != "SKILL.md" or file.is_symlink() or not file.is_file():
        raise ValueError("Elige el SKILL.md local que revisaste.")
    with file.open("rb") as handle:
        data = handle.read(4097)
    if len(data) > 4096 or tc.sha(data) != sha256:
        raise ValueError("Revisa el hash y el límite de 4096 bytes de SKILL.md")
    text = f"### {name}\n{body(data)}"
    item = dict(topic=topic, source=source, revision=revision, sha256=sha256, bytes=len(data),
                block_bytes=len(text.encode()),
                description="Guía externa revisada para " + topic, strong=match, keywords=[])
    path = skill_file(root, name)
    path.parent.mkdir(parents=True, exist_ok=False)
    try:
        tc.write(path, data)
        tc.write(path.with_name("index.json"), (json.dumps(item, ensure_ascii=False, indent=2) + "\n").encode())
    except Exception:
        shutil.rmtree(path.parent, ignore_errors=True)
        raise


@lru_cache(maxsize=2048)
def term(word):
    # Solo patrones del catálogo. Los objetivos privados nunca entran en la caché.
    suffix = r"[a-z0-9]*" if word.endswith("*") else ""
    return re.compile(r"\b" + re.escape(normalize(word)) + suffix + r"\b")


def matches(words, line):
    return [w for w in words if term(w).search(line)]


def rank(rows, row, role, include):
    main = normalize(row["name"] + " " + row.get("description", ""))
    detail = normalize(" ".join(row.get("acceptance_criteria", [])))
    if matches(["luau", "lua", "roblox"], main):
        main = re.sub(r"\b(?:programacion|programming)\b", "programar", main)
    main = re.sub(r"\bsin (?:tocar|cambiar|modificar) (?:la |el )?\w+", "", main)
    paths = normalize(" ".join(p for p in row.get("files_affected", []) if not p.endswith(".md")))
    main, detail = intent.scoped(main), intent.scoped(detail)
    scores = {}
    explicit = set()
    reasons = {}

    def promote(name, score, reason):
        scores[name] = scores.get(name, 0) + score
        reasons.setdefault(name, []).append(reason)

    inferred = intent.concepts(main + " " + detail)
    for name, reason in inferred.items():
        promote(name, 18, reason)
        explicit.add(name)
    for name, entry in rows.items():
        if "upstream" in entry and main == normalize(name):
            explicit.add(name)
            promote(name, 50, "nombre de la ficha")
        for text, weight in ((main, 12), (detail, 5), (paths, 4)):
            strong = matches(entry["strong"], text)
            weak = matches(entry["keywords"], text)
            if strong:
                explicit.add(name)
                promote(name, weight * min(len(strong), 3), strong[0])
            if name == "ui" and "rendimiento" in inferred and not strong:
                weak = [w for w in weak if w not in ("movil*", "mobile")]
            if weak:
                promote(name, min(len(weak), 3) * (3 if weight == 12 else 1), weak[0])
    if not explicit:
        nearby = intent.nearest(main)
        if nearby:
            promote(nearby, 15, "similitud con ejemplos locales")
            explicit.add(nearby)
    # Los límites de confianza importan aunque el objetivo se exprese como una mejora de UI.
    risk = matches(["remoteevent*", "remotefunction*", "anticheat*", "anti cheat",
                    "unreliableremoteevent*", "proximityprompt*", "evento remoto",
                    "eventos remotos", "onserverevent", "fireserver", "pago con robux",
                    "remotos", "compras con robux", "processreceipt", "exploit*"], main + " " + detail + " " + paths)
    mandatory = list(dict.fromkeys(include))
    if risk or "seguridad" in explicit:
        promote("seguridad", 40, risk[0] if risk else "seguridad explícita")
        if "seguridad" not in mandatory:
            mandatory.append("seguridad")
    for name in mandatory:
        if name not in rows:
            raise ValueError("Especialidad desconocida: " + name)
        promote(name, 1000, "obligatoria")
    if role in ("fix", "review"):
        promote("pruebas", 9, "revisión o corrección")
    if len(mandatory) > MAX_SKILLS:
        raise ValueError("Divide el trabajo. Como máximo tres especialidades obligatorias.")
    ordered = sorted(scores, key=lambda n: (-scores[n], n))
    relevant = [n for n in ordered if n in explicit or n in mandatory or scores[n] >= 6]
    if not relevant:
        relevant = ordered[:1] or ["luau"]
        reasons.setdefault(relevant[0], ["base del proyecto Roblox"])
    return relevant, reasons, mandatory


def select(row, role="implement", budget=DEFAULT_BUDGET, include=(), root=ROOT, *, reserved_bytes=0):
    if not 1 <= budget <= 8192:
        raise ValueError("El presupuesto de skills debe estar entre 1 y 8192 tokens estimados.")
    if type(reserved_bytes) is not int or reserved_bytes < 0:
        raise ValueError("Reserva de contexto inválida.")
    rows = catalog(root)
    relevant, reasons, mandatory = rank(rows, row, role, include)
    blocks, selected = [], []
    for name in relevant:
        if len(selected) >= MAX_SKILLS:
            break
        used = reserved_bytes + sum(len(b.encode()) + 2 for b in blocks)
        if used + rows[name]["block_bytes"] > budget * 4:
            if name in mandatory or not selected:
                minimum = (used + rows[name]["block_bytes"] + 3) // 4
                raise ValueError(f"Presupuesto insuficiente para {name} y el contenido obligatorio "
                                 f"({minimum} tokens estimados como mínimo). Aumenta --budget o divide la tarea.")
            break
        blocks.append(load_block(name, rows[name], root))
        selected.append(name)
    text = "\n\n".join(blocks)
    return dict(selected=selected, deferred=[n for n in relevant if n not in selected],
                reasons={n: list(dict.fromkeys(reasons[n])) for n in selected},
                topics=list(dict.fromkeys(rows[n].get("topic", n) for n in selected)),
                sources={n: rows[n]["reference"] for n in selected if "upstream" in rows[n]},
                estimated_tokens=tokens(text), budget=budget, context=text)
