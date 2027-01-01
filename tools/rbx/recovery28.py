"""Límites por proyecto, referencias de diagnóstico y recuperación sin rebobinar el gasto."""
import re

from . import dispatch27, forge27, gameplan as gp, privacy19, toolchain as tc, variants16 as v

DEFAULT_TURNS = 48
MAX_TURNS = 10000
MAX_ROUNDS = 10
ROOTS = {"server": "ServerScriptService.Server", "client": "PlayerScripts.Client",
         "shared": "ReplicatedStorage.Shared"}


def init(s):
    # El esquema antiguo conserva su contrato y sus claves de transporte hasta una revisión.
    if "seen" not in s:
        s["seen"] = {k: [fingerprint(r["previous"])] for k, r in s.get("repairs", {}).items()
                     if r.get("previous")}
        if s.get("planned") and not s.get("plan"):
            s["plan_errors"] = s.get("notices", [])
    s.setdefault("round_cap", s["rounds"])
    s.setdefault("max_turns", DEFAULT_TURNS)
    for key in ("receipts", "seen", "paused", "saved"):
        s.setdefault(key, {})
    for key in ("checkpoints", "limits"):
        s.setdefault(key, [])
    s.setdefault("epoch", 0)
    s.setdefault("blender", False)


def private(raw):
    """Evaluar la cadena original antes de insertar separadores de línea o JSON."""
    try:
        privacy19.check(tc.ROOT, raw.decode("utf-8-sig"), template=True)
        return False
    except ValueError:
        return True


def sync(folder, s):
    """Contar también aperturas inciertas y relevos. Los recibos del transporte sobreviven a un corte."""
    cache = gp.local(folder, "dispatch27")
    if not cache.exists():
        v.require(not s.get("transport"), "Faltan los recibos de Herdr. Recupera la carpeta dispatch27.")
        return {}
    rows = dispatch27._load(cache)
    v.require(set(s.get("transport", ())) <= rows.keys(), "Faltan recibos del historial de Herdr.")
    s["transport"] = sorted(rows)
    if s.get("schema", 0) >= 4:
        s["agent_usage"] = dispatch27.agent_usage(rows, s["cfg"])
    if s.get("schema", 0) >= 7:
        from . import session33
        s["timing"] = session33.stats(s, rows)
    for key, row in rows.items():
        n = len(row["declined"]) + int(row["status"] != "quota")
        v.require(n >= s["receipts"].get(key, 0), "El historial de turnos retrocedió.")
        s["receipts"][key] = n
    return rows


def idle(folder, s):
    rows = sync(folder, s)
    v.require(not any(row["status"] in ("pending", "opening") for row in rows.values()),
              "Hay un turno sin confirmar. Recoge su respuesta antes de modificar el proyecto.")


def used(s):
    return sum(s["receipts"].values())


def budget(s):
    return dict(reserved=used(s), limit=s["max_turns"], remaining=max(0, s["max_turns"]-used(s)),
                rounds=s["round_cap"], changes=s["limits"])


def extend(s, args):
    for attr, field, cap in (("rounds", "round_cap", MAX_ROUNDS), ("max_turns", "max_turns", MAX_TURNS)):
        limit = getattr(args, attr, None)
        if limit is not None and s[field] != limit:
            v.require(s[field] < limit <= cap, f"Solo puedes aumentar {attr} hasta {cap}.")
            s["limits"].append(dict(field=field, previous=s[field], new=limit, reserved=used(s)))
            s[field] = limit


def owners(s, locations=(), paths=()):
    """Resolver nombres completos, nunca coincidencias parciales o un basename ambiguo."""
    result = []
    for slug, item in s["accepted"].items():
        for path in item["code"]:
            _, kind, rest = path.split("/", 2)
            name = ROOTS[kind] + "." + rest.split(".", 1)[0].replace("/", ".")
            if path in paths or name in locations:
                result.append(slug)
                break
    return result


def compile_owners(s, issue):
    paths = re.findall(r"(?<![\w.-])src/(?:server|shared|client)/[\w./-]+\.luau\b", issue.replace("\\", "/"))
    return owners(s, paths=paths)


def studio_owners(s, tasks, qa):
    direct = set(owners(s, qa.get("locations", [])))
    for row, _, cases in tasks:
        if any(qa["cases"].get(k) is False for k in cases):
            direct.add(row["name"])
    return sorted(direct)


def fingerprint(code):
    # Conservar espacios interiores y literales. CRLF y saltos finales son equivalentes.
    return gp.digest({p: text.replace("\r\n", "\n").rstrip() for p, text in code.items()})


def _save(folder, kind, data):
    key = gp.digest(data)
    path = gp.local(folder, f"checkpoints/{kind}/{key}.json")
    if path.exists():
        v.require(gp.digest(gp.read(path)) == key, "Hay un punto de recuperación modificado.")
    else:
        tc.write(path, gp.encode(data).encode())
    return key


def _load(folder, kind, key):
    v.require(isinstance(key, str) and re.fullmatch("[a-f0-9]{64}", key), "Identificador de copia inválido.")
    data = gp.read(gp.local(folder, f"checkpoints/{kind}/{key}.json"))
    v.require(gp.digest(data) == key, "Punto de recuperación alterado.")
    return data


def checkpoint(folder, s, stage):
    """Una copia por fuente aprobada. Los índices de cada hito solo guardan referencias."""
    for slug, item in s["accepted"].items():
        if slug not in s["saved"]:
            s["saved"][slug] = _save(folder, "tasks", item)
    parts = {slug: s["saved"][slug] for slug in s["accepted"]}
    snap = dict(scope=s["approval"], tasks=parts, build=s["build"])
    key = _save(folder, "versions", snap)
    if not any(r["id"] == key for r in s["checkpoints"]):
        s["checkpoints"].append(dict(id=key, scope=s["approval"], stage=stage, tasks=len(parts),
                                     build=(s["build"] or {}).get("root")))
    return key


def restore(folder, s, key):
    idle(folder, s)
    v.require(s["approval"] and not s["integrated"] and any(x["id"] == key for x in s["checkpoints"]),
              "Elige una copia de este proyecto aprobado y aún en desarrollo.")
    snap = _load(folder, "versions", key)
    v.require(snap["scope"] == s["approval"], "La copia corresponde a otro contrato.")
    if snap["build"]:
        forge27.audit(snap["build"])
    rows = {slug: _load(folder, "tasks", digest) for slug, digest in snap["tasks"].items()}
    checks = {cid: result for row in rows.values() for cid, result in row["tests"].items()}
    # No restaurar cuotas, autorizaciones, evidencias de Studio, ni aprobaciones humanas desde una copia.
    s.update(accepted=rows, saved=snap["tasks"], candidates={}, checks=checks, manual={}, waiting={},
             build=snap["build"], studio=None, repairs={}, paused={}, suggested=[], epoch=s["epoch"]+1,
             phase="restored", status="studio_pending" if snap["build"] else "approved",
             notices=["Copia recuperada. Las pruebas de Studio deben repetirse."])
    s["events"].append(dict(phase="restore", checkpoint=key, affected=[]))


def retain(s, plan, ui, *, previous_assets=None):
    """Reutilizar solo tareas con mismos IDs, entradas y contratos de dependencias."""
    old = s["plan"]
    if not old:
        return {}
    names = ("name", "genre", *gp.FIELDS, "assumptions", "interface", "environment", "artstage", "soundstage")
    if any(old.get(k) != plan.get(k) for k in names) or s.get("ui") != ui:
        return {}
    eligible = {a["slug"] for a, b in zip(old["features"], plan["features"]) if a == b}
    eligible &= s["accepted"].keys()
    if ((previous_assets is not None and previous_assets != s["assets"]) or
            any(old.get(k) != plan.get(k) for k in ("models", "models_wanted", "kitstage", "model_profile"))):
        # Solo los módulos puros sin referencias visuales pueden conservar su revisión.
        # La ejecución, las capturas y las pruebas manuales siempre se vuelven a exigir.
        aliases = {row["id"].lower() for data in (old, plan)
                   for row in (data.get("models") or []) + data.get("models_wanted", [])}
        aliases.update(k.lower() for media in (previous_assets or {}, s.get("assets", {}))
                       for k, item in media.items() if item["kind"] == "model")
        visual = re.compile(r"3d|model|mesh|malla|kitstage|gamekit|harnesskit|escenario|cr[eé]dito|credit|asset|workspace")
        for feature in plan["features"]:
            slug = feature["slug"]
            if slug not in eligible:
                continue
            code = s["accepted"][slug].get("code", {})
            text = gp.encode([feature, code]).lower()
            if (not code or any(c["mode"] != "luau" for c in feature["criteria"])
                    or visual.search(text) or any(name in text for name in aliases)):
                eligible.discard(slug)
    while True:
        invalid = {f["slug"] for f in plan["features"] if f["slug"] in eligible
                   and not set(f["depends_on"]) <= eligible}
        if not invalid:
            break
        eligible -= invalid
    return {k: row for k, row in s["accepted"].items() if k in eligible}
