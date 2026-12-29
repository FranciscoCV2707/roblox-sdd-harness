"""Pérdida mínima entre alternativas con evidencia común. Cada grupo se mueve como una unidad."""
from heapq import heappop, heappush

# Acotar reconstrucciones completas, sin renunciar al último intento con la base.
MAX_ATTEMPTS = 12


def options(rows, members):
    """Ganancia total positiva respecto a A. Un componente idéntico cuenta como empate."""
    gains = {"a": 0}
    for slot in ("b", "c", "d", "e", "f"):
        gain = 0
        for key in members:
            item = rows[key]
            scores = item.get("scores", {})
            if slot not in scores or item["blocked"][slot]:
                break
            breakdown = item["breakdown"]
            if (breakdown["a"]["sha256"] is not None
                    and breakdown["a"]["sha256"] == breakdown[slot]["sha256"]):
                continue
            if scores[slot] is None or scores["a"] is None or set(item["weights"]) == {"metrics"}:
                break
            gain += scores[slot] - scores["a"]
        else:
            threshold = max(rows[k]["threshold"] for k in members)
            if round(gain, 4) > 0 and round(gain / len(members), 4) >= threshold:
                gains[slot] = round(gain, 4)
    return sorted(gains.items(), key=lambda pair: -pair[1])


def alternatives(report, groups, fixed):
    """Explorar las siguientes combinaciones por pérdida acumulada sin construir el producto cartesiano."""
    chosen = report["selection"]
    choices = []
    base = dict(chosen)
    for group in groups:
        if fixed.intersection(group) or chosen[group[0]] == "a":
            continue
        ranked = options(report["components"], group)
        first = chosen[group[0]]
        if ranked[0][0] != first:
            # Un ganador aportado sin puntuaciones solo se puede recuperar desde A.
            ranked = [(first, 1), ("a", 0)]
        choices.append((group, ranked))
        base.update(dict.fromkeys(group, "a"))
    if not choices:
        return
    origin = (0,) * len(choices)
    queue, seen = [(0, origin)], {origin}
    tried = 0
    while queue and tried < MAX_ATTEMPTS - 1:
        _, indices = heappop(queue)
        if indices != origin:
            proposal = dict(chosen)
            for i, (group, ranked) in zip(indices, choices):
                proposal.update(dict.fromkeys(group, ranked[i][0]))
            if proposal != base:
                yield proposal
                tried += 1
        for pos, (_, ranked) in enumerate(choices):
            if indices[pos] + 1 >= len(ranked):
                continue
            nxt = indices[:pos] + (indices[pos]+1,) + indices[pos+1:]
            if nxt not in seen:
                seen.add(nxt)
                loss = sum(group[0][1] - group[i][1] for (_,group),i in zip(choices,nxt))
                heappush(queue, (round(loss, 4), nxt))
    yield base
