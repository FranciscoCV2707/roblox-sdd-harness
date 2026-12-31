"""Reutilización explícita desde un juego local verificado. Nunca trasplanta su veredicto."""
from . import (coverage30, design27, forge27, gameplan as gp, privacy19, recovery28,
               toolchain as tc, variants16 as v)


def source(folder, previous, raw):
    v.require(previous["id"] != folder.name and previous["status"] == "verified"
              and previous["integrated"] and previous["approval"] and previous["build"]
              and previous["studio"]["status"] == "passed" and previous["studio"]["executed"] is True,
              "Selecciona otro proyecto local que ya haya superado revisión y Studio.")
    v.require(not recovery28.private(raw), "No se puede reutilizar una fuente privada.")
    if previous.get("matrix"):
        v.require(not coverage30.report(previous)["summary"]["pendientes"], "El proyecto tiene puntos pendientes.")
    return dict(project=previous["id"], approval=previous["approval"], commit=previous["integrated"],
                place=previous["build"]["place_sha256"])


def signature(state, f, cases, refs):
    # La identidad del proyecto no forma parte del contrato Luau. La UI generada
    # sí incorpora ese ID; su código dependiente no es portable entre proyectos.
    plan = state["plan"]
    fields = ("genre", *gp.FIELDS, "interface", "models", "environment", "artstage", "soundstage", "kitstage", "models_wanted", "model_profile", "assumptions")
    details = {k: plan.get(k) for k in fields}
    bindings = [[refs[i] for i in c["refs"]] for c in cases.values()]
    behavior = dict(f, criteria=[{k: x for k, x in case.items() if k != "refs"} for case in cases.values()])
    return gp.digest([details, state["assets"], behavior, bindings])


def stage(job, work):
    s = job.state
    reusable = [item for item in work if item[0]["name"] not in s.get("reuse_checked", []) and
                item[0]["name"] not in s["repairs"] and not s["attempts"].get(item[0]["name"])]
    if not s.get("reuse") or not reusable:
        return False
    from . import game27
    old, raw = game27.read(game27.home(s["reuse"]["project"]))
    v.require(source(job.folder, old, raw) == s["reuse"], "Cambió la memoria del proyecto seleccionado.")
    old_refs, _ = coverage30.inventory(raw, old)
    before = {row["name"]: (f, cases) for row, f, cases in design27.tasks(old["plan"])}
    loaded = False
    for row, feature, cases in reusable:
        slug = row["name"]
        s.setdefault("reuse_checked", []).append(slug)
        earlier = old["accepted"].get(slug)
        if not earlier or slug not in before or not earlier.get("author"):
            continue
        parent = before[slug]
        if signature(s, feature, cases, job.refs) != signature(old, *parent, old_refs):
            continue
        if any(s["accepted"][d]["code"] != old["accepted"][d]["code"] for d in feature["depends_on"]):
            continue
        code = forge27.sources(gp.encode(earlier["code"]), feature)
        if (any("HarnessUI_" in text for text in code.values()) or
                any(old["build"]["hashes"].get(k) != tc.sha(text.encode()) for k, text in code.items())):
            continue
        privacy19.check(tc.ROOT, *code.values(), template=True)
        checks = forge27.tests(cases, code)
        if not all(checks.values()) or not job.remember(slug, code):
            continue
        parents = [s["accepted"][d]["commit"] for d in feature["depends_on"]]
        commit = forge27.branch(job.folder, f"reuse/{row['external_id']}-{s['epoch']}", code, parents)
        s["candidates"][slug] = dict(author=earlier["author"], code=code, commit=commit,
                                      tests=checks, source_project=old["id"])
        s.setdefault("reused", []).append(slug)
        loaded = True
    game27.persist(job.folder, s)
    return loaded
