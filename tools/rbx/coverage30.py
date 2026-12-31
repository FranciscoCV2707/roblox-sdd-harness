"""Alcance congelado, independiente de la cobertura documental y de las respuestas del modelo."""
from collections import defaultdict

from . import (catalog29, design27, gameplan as gp, points30, select30, skill_router,
               variants16 as v)

# Una propiedad de arranque no demuestra comprensión, legibilidad ni una sesión física.
HUMAN = frozenset(("02.24 09.23 17.01 17.02 18.09 18.10 18.11 18.14 18.22 "
                    "28.01 30.14 30.17 30.18 30.20 30.21 30.22 30.24").split())


def prepare(args, raw):
    if not (args.auto_coverage or args.auto_skills or args.points or args.exclude_points or args.points_file
            or b"[" in raw and any(select30.MARK.match(line) for line in raw.decode("utf-8-sig").splitlines())):
        return None
    index = points30.index()
    matrix = select30.selection(args, raw, index)
    # Seguir sin requisitos parecería una cobertura completa. Se avisa antes de gastar un turno.
    hints = ",".join(x["id"] for x in matrix["suggested"][:24])
    v.require(not args.auto_coverage or any(x["origen"] != "excluido" for x in matrix["entries"].values()),
              "Esta idea no activa ningún requisito automático. " + (f"Sugeridos · {hints}. " if hints else "") +
              "Ejecuta game points --groups y elige con --points los grupos que correspondan al diseño. "
              "Si ninguno aplica, quita --auto-coverage y describe la mecánica central en tu idea.")
    matrix.update(version=points30.DIGEST, extra=[])
    entries = matrix["entries"]
    total = len(design27.inventory(raw)[0])
    for k, x in entries.items():
        if x["origen"] == "excluido" or x["ref"]:
            continue
        x["ref"] = f"S{total + len(matrix['extra']) + 1:05d}"
        matrix["extra"].append(f'[{k}] {x["titulo"]}. {x["descripcion"]}')
    return matrix


def inventory(raw, s):
    matrix = s.get("matrix")
    if not matrix or not matrix["extra"]:
        return design27.inventory(raw)
    return design27.inventory(raw, extra=matrix["extra"])


def by_ref(matrix):
    return {x["ref"]: k for k, x in matrix["entries"].items() if x["ref"]}


def instructions(matrix, group):
    if not matrix:
        return ""
    related = {ref: k for ref, k in by_ref(matrix).items() if ref in group}
    if not related:
        return ""
    manual = [k for k in related.values() if k in HUMAN]
    rule = ("Cada punto [NN.NN] necesita un criterio y una prueba propios. No agrupes varios puntos "
            "en el mismo criterio ni repitas sondas o comprobaciones entre puntos. Mantén los refs S "
            "de su línea y de las restricciones originales relacionadas. No conviertas sugerencias de prueba "
            "en mecánicas obligatorias. Los criterios subjetivos se comprueban en Studio manualmente.")
    if manual:
        rule += " Incluye al menos un caso studio sin probe por cada ID de " + ", ".join(manual) + "."
    return rule + "\n"


def validate(matrix, plan):
    if not matrix:
        return
    refs = by_ref(matrix)
    checks, linked, manual = {}, set(), set()
    for _, _, cases in design27.tasks(plan):
        for c in cases.values():
            keys = {refs[ref] for ref in c["refs"] if ref in refs}
            v.require(len(keys) <= 1, "Separa los criterios de los puntos " + ", ".join(sorted(keys)))
            if not keys:
                continue
            k = keys.pop()
            linked.add(k)
            if c["mode"] == "luau":
                signature = gp.digest(["luau", c["check"]])
            elif c.get("probe"):
                signature = gp.digest(["studio", c["probe"], c.get("steps", [])])
            else:
                manual.add(k)
                signature = gp.digest(["manual", skill_router.normalize(c["test"])])
            previous = checks.setdefault(signature, k)
            v.require(previous == k, f"Prueba duplicada entre {previous} y {k}. Define observaciones distintas.")
    missing = set(refs.values()) - linked
    v.require(not missing, "Faltan criterios para " + ", ".join(sorted(missing)))
    needs = (linked & HUMAN) - manual
    v.require(not needs, "Añade prueba manual de Studio para " + ", ".join(sorted(needs)))


def auto_guides(matrix, budget, explicit):
    """Solo referencias ya registradas por el propietario. Un mal registro no se sustituye en silencio."""
    if not matrix or not matrix["auto_skills"]:
        return {}
    local, catalog = skill_router.catalog(), catalog29.index()
    candidates = set()
    for x in matrix["entries"].values():
        if x["ref"] and x["skill"]:
            candidates.add(x["skill"])
    if not matrix["auto_coverage"] and not by_ref(matrix):
        index = points30.index()
        candidates.update(index[x["id"]]["skill"] for x in matrix["suggested"] if index[x["id"]]["skill"])
    eligible = []
    for k in sorted(candidates):
        key = "c29-" + k
        item = local.get(key)
        ref = catalog.get(k)
        if (key not in explicit and catalog29.allowed(ref, automatic=True) and catalog29.matches(item, ref)
                and item["block_bytes"] <= budget * 4):
            eligible.append(k)
    return catalog29.freeze(eligible, budget, automatic=True) if eligible else {}


def context(matrix, plan):
    """El autor recibe consejos locales. El revisor contrasta una prueba distinta de la guía externa."""
    if not matrix or not matrix["auto_skills"]:
        return None
    refs = by_ref(matrix)
    result = {}
    index = None
    for row, _, cases in design27.tasks(plan):
        ids = sorted({refs[r] for c in cases.values() for r in c["refs"] if r in refs})
        if not ids and not refs:
            if index is None:
                index = points30.index()
            text = " ".join([row["name"], row["description"], *row["acceptance_criteria"]])
            strengths = {}
            found, _ = select30.signals(text.encode(), index, strengths=strengths)
            # Una frase específica de la tarea precede a una coincidencia genérica del género.
            ids = sorted(found - matrix["entries"].keys(), key=lambda k: (-strengths.get(k, 1), k))[:3]
        if ids:
            result[row["name"]] = {k: matrix["entries"].get(k) or index[k] for k in ids}
    return result


def evidence(s, slug, cid, case):
    accepted = s["accepted"].get(slug)
    if not s.get("approval") or not accepted or accepted.get("author") == accepted.get("reviewer"):
        return ""
    verdict = accepted.get("verdict", {})
    if (verdict.get("cases", {}).get(cid) is not True
            or not all(verdict.get("coverage", {}).get(i) is True for i in case["refs"])):
        return ""
    if case["mode"] == "luau":
        if s["checks"].get(cid) is True and accepted["tests"].get(cid) is True:
            return "Lune · " + accepted["commit"][:12]
        return ""
    qa = s.get("studio") or {}
    sha = (s.get("build") or {}).get("place_sha256")
    if not sha or qa.get("status") != "passed" or not qa.get("executed") or qa.get("place_sha256") != sha:
        return ""
    if case.get("probe"):
        if qa["cases"].get(cid) is True and s["checks"].get(cid) is True:
            return "Studio · " + sha[:12]
    elif s["manual"].get(cid, {}).get("place_sha256") == sha:
        return "Observación humana · " + sha[:12]
    return ""


def report(s):
    matrix = s["matrix"]
    refs = by_ref(matrix)
    links, guided = defaultdict(dict), set()
    if s["plan"]:
        for row, _, cases in design27.tasks(s["plan"]):
            slug = row["name"]
            guidance = s.get("guides", {}).get(slug, "")
            text = guidance if isinstance(guidance, str) else "\n".join(guidance.values())
            for cid, case in cases.items():
                for ref in case["refs"]:
                    if ref in refs:
                        k = refs[ref]
                        links[k][cid] = evidence(s, slug, cid, case)
                        if "### punto-" + k in text:
                            guided.add(k)
    items = []
    for k, x in matrix["entries"].items():
        ids = links[k]
        state = "excluido" if not x["ref"] else "pendiente"
        if ids:
            state = "verificado" if all(ids.values()) else "planificado"
        note = x["consejo"]
        if x["cobertura_revisada"] != x["cobertura"]:
            note += " Clasificación original en revisión · " + x["cobertura"] + "."
        items.append(dict(id=k, titulo=x["titulo"], area=x["area"], tipo=x["tipo"], origen=x["origen"],
                          cobertura=x["cobertura_revisada"], skill=x["skill"], prueba=x["prueba"], estado=state,
                          criterios=list(ids), evidencia=[f"{cid} · {memo}" for cid, memo in ids.items() if memo],
                          nota=note, guia=k in guided, ref=x["ref"], descripcion=x["descripcion"]))
    total = len(refs)
    verified = sum(x["estado"] == "verificado" for x in items)
    return dict(items=items, sugeridos=matrix["suggested"],
                summary=dict(total=total, verificados=verified, pendientes=total-verified,
                             excluidos=len(items)-total))
