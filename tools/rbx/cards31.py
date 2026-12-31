"""Fichas propias por especialidad. Ningún cuerpo se extrae del repositorio citado."""
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re

from . import catalog29, intent, points30, skill_router as router, toolchain as tc

DIGEST = "6baa2362d210c7bc516e82e3c1fe00fa7df618d896818a56ee31f0ede0ebd822"


def index():
    """Los identificadores vinculan temas. Los consejos y pruebas son texto local independiente."""
    raw = Path(__file__).with_name("cards31.json").read_bytes().replace(b"\r\n", b"\n")
    if tc.sha(raw) != DIGEST:
        raise ValueError("Cambió el registro de fichas locales.")
    cards = json.loads(raw)
    if cards.keys() != catalog29.index().keys():
        raise ValueError("Especialidades incompletas en las fichas locales.")
    return cards


@lru_cache(maxsize=1)
def _rules():
    # Solo se cachean datos públicos. El objetivo, sus negaciones y los IDs quedan en la llamada.
    refs = catalog29.index()
    links = defaultdict(set)
    breadth = Counter()
    for pid, point in points30.index().items():
        if point["skill"]:
            links[pid].add(point["skill"])
            breadth[point["skill"]] += 1
    terms = defaultdict(set)
    for name, card in index().items():
        for pid in card["points"]:
            links[pid].add(name)
        for term in card["terms"]:
            terms[term].add(name)
        terms[router.normalize(name)].add(name)
    starts = {phrase.split()[0] for phrase in terms}
    return refs, links, breadth, terms, starts


_EXCLUDE = re.compile(
    r"\b(?:sin|excepto|evitar|excluir|excluye|nada de|without|excluding|exclude|no|do not) "
    r"(?P<modifier>(?:usar|uses|incluir|agregar|quiero|habra|debe|tener|use|include|la|las|el|los|the) )*"
    r"(?P<subject>\w+).*?(?=\b(?:con|pero|para|salvo|with|but|for|instead)\b|$)"
)


def _scope(text, starts):
    # Reconocer el tema excluido evita descartar «personaje no jugador» y «sin perder inventario».
    def omit(match):
        if (not match["modifier"] and match["subject"] not in starts
                and not re.search(r"\b(?:ni|or|nor)\b", match[0])):
            return match[0]
        return " "

    clauses = re.split(r"[,.;:!?\n]", text)
    return " ".join(intent.scoped(_EXCLUDE.sub(omit, router.normalize(s))) for s in clauses)


def rank(text, ids=(), *, role="author"):
    """Da prioridad a criterios del plan y coincidencias completas, sin rellenar cupos."""
    if role not in ("author", "review"):
        raise ValueError("Rol desconocido para las fichas locales.")
    refs, links, breadth, terms, starts = _rules()
    query = " " + _scope(text, starts) + " "
    requested = text.strip().lower()
    hits = Counter()
    for pid in ({ids} if isinstance(ids, str) else set(ids)):
        hits.update(links.get(pid, ()))
    strength = Counter()
    first = {}
    for term, names in terms.items():
        offset = query.find(" " + term + " ")
        if offset >= 0:
            for name in names:
                strength[name] = max(strength[name], 1 + term.count(" "))
                first[name] = min(first.get(name, offset), offset)

    def order(name):
        area = refs[name]["area"]
        topic = int(" " + area + " " in query)
        audit = int(role == "review" and area == "revision" and strength[name] > 0)
        # Una fuente general puede cubrir cientos de puntos. Acota ese bono para que una
        # frase específica de la tarea pese más que varias referencias sin señal textual.
        coverage = 3 * bool(hits[name]) + int(hits[name] > 1 and strength[name] > 0)
        score = coverage + 2 * strength[name]
        # El nombre y el objetivo preceden a los criterios secundarios en las tareas.
        return (name != requested, -score, -strength[name], -topic, -audit,
                first.get(name, len(query)), breadth[name], name)

    return sorted(hits.keys() | strength.keys(), key=order)
