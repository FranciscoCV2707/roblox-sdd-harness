"""Compara el pliego original con lo declarado en el juego. Nunca ejecuta el texto."""
import json
import re

from . import (audioplan as ap, design12, gameplan as gp, metrics, privacy19,
               scope27, skill_router, skill_state, toolchain as tc)

MODES = {
    "solo": (r"modo (?:solo|individual|de un jugador)|en solitario|single ?player|solo (?:para )?un jugador|un jugador y (?:otro )?multijugador",
             "Completar una partida sin ayuda de otro cliente."),
    "multiplayer": (r"multijugador|multiplayer", "Conectar dos clientes y comprobar el aislamiento de sus datos."),
    "cooperative": (r"cooperativ[oa]s?|coop|co op", "Alternar dos clientes y conceder una sola recompensa."),
    "versus": (r"pvp|versus|vs|1v1|todos contra todos|modo competitivo",
               "Enfrentar dos clientes, resolver un empate y validar el ganador en el servidor."),
    "battle_royale": (r"battle royale|batalla campal|ultimo (?:jugador|equipo) en pie",
                      "Eliminar participantes sin reingreso y declarar un único ganador."),
    "endless": (r"modo (?:infinito|sin fin)|endless|oleadas infinitas",
                "Superar el último umbral y verificar que siga aumentando la dificultad."),
    "time_attack": (r"contrarreloj|contra reloj|time attack",
                    "Completar antes del límite y rechazar una entrega fuera de tiempo."),
    "ranked": (r"clasificatorias|modo (?:ranked|clasificado)|ranked",
               "Verificar clasificación y que una reconexión no duplique puntos."),
}
SPECIAL = {
    "sprint": (r"habilidad (?:de|para) (?:sprint|correr)|boton de sprint|sprint con (?:energia|recarga)",
               "Sprint con duración y recarga validadas en el servidor"),
    "freeze": (r"(?:detener|congelar|ralentizar|pausar) el tiempo|freeze time",
               "Control temporal sin afectar partidas ajenas"),
    "matchmaking": (r"matchmaking|emparejamiento por (?:rango|nivel|habilidad)",
                    "Emparejamiento con jugadores de diferente nivel"),
}
FLAGS = {"save": r"guardado|guardar (?:la partida|el progreso)|persistencia|save game",
         "sales": r"monetizacion|ventas con robux|microtransacciones|compras con robux|pases de juego"}
NEGATE = re.compile(r"\b(?:sin|prohibir|excluir|excepto|no|without)(?: incluir| permitir| tener| usar)?"
                    r"(?: el| la| los| las| un| una)?(?: modo)? $")
BULLET = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+(?:\[[ xX]\]\s*)?(.+)$")
BLOCK = re.compile(r"^```roblox[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
NORM = skill_router.normalize


def _safe(value, limit=200):
    text = " ".join(str(value).split())
    if (skill_state.SENSITIVE.search(text) or privacy19._find(text) or privacy19._SOURCE.search(text)
            or privacy19._MARK.search(text) or re.search(r"(?i)<[!/?a-z]|https?://|/home/|/Users/|[A-Z]:\\", text)):
        return "Requisito privado del diseño original"
    return text[:limit]


def _source(design, query):
    if design is not None and query is not None:
        raise ValueError("Elige solo una fuente de diseño.")
    if design is None:
        if not isinstance(query, str) or not query.strip() or len(query) > 262144:
            raise ValueError("Falta una idea o un diseño local.")
        return {}, query
    name = str(design).replace(chr(92), "/")
    markdown = name.lower().endswith(".md")
    text = ap.local_file(name, ".md" if markdown else ".json").read_text(encoding="utf-8-sig")
    notes = ""
    if markdown:
        if "```roblox" not in text:
            return {}, text
        blocks = BLOCK.findall(text)
        if len(blocks) != 1:
            raise ValueError("Se requiere un único bloque roblox completo.")
        notes, text = BLOCK.sub("", text), blocks[0]
    raw = json.loads(text, object_pairs_hook=metrics.unique)
    if not isinstance(raw, dict):
        raise ValueError("El diseño debe ser un objeto.")
    return raw, notes


def _requested(notes, raw):
    """Los párrafos narrativos se conservan como contexto. Solo los requisitos explícitos abren tareas."""
    entries = [(s, []) for s in raw.get("requirements", []) if isinstance(s, str)]
    for feature in raw.get("features", []):
        tests = [value for c in feature.get("criteria", []) for value in (c["accept"], c["test"])]
        entries.append((feature["goal"], tests))
    section = False
    inside = False
    for line in notes.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            inside = not inside
            continue
        if inside:
            continue
        if line.startswith("#"):
            section = NORM(line) in ("requisitos", "objetivos", "reglas", "criterios de aceptacion",
                                     "modos", "requirements", "objectives")
            continue
        line = line.strip()
        match = BULLET.match(line)
        if match:
            entries.append((match[1], []))
        elif line and (section or re.match(r"(?:debe|se requiere|requisito|must)\b", NORM(line))):
            entries.append((line, []))
    return entries


def _signals(text):
    yes, no = set(), set()
    patterns = [(k, v[0]) for k, v in {**MODES, **SPECIAL}.items()] + list(FLAGS.items())
    for raw in re.split(r"[\n,.;!?]", text):
        clause = NORM(raw)
        if re.search(r"\b(?:sin|no incluir|no permitir) (?:compras|ventas|robux)\b", clause):
            no.add("sales")
        for name, pattern in patterns:
            for m in re.finditer(r"\b(?:" + pattern + r")\b", clause):
                (no if NEGATE.search(clause[:m.start()]) else yes).add(name)
    return yes, no


def review(design, query, commercial=False):
    from . import director, venue13
    raw = venue13.source(design, query)
    try:
        plan = venue13.plan(raw, commercial) if raw is not None else director.plan(design, commercial, query)
    except director.NoPlayableAction:
        plan = dict(contract={}, unsupported=True)
    return analyze(design, query, plan)


def analyze(design, query, result):
    """tasks son acciones pendientes. coverage mide trazabilidad, nunca pases en Studio."""
    raw, notes = _source(design, query)
    contract = result["contract"]
    if result.get("base"):
        if not result["base"].startswith("build/"):
            raise ValueError("Se esperaba una entrega local dentro de build.")
        spec = gp.read(ap.local_file(result["base"] + "/design.json", limit=3 * 1024 * 1024))
    else:
        spec = result.get("spec", {})
    notes = re.sub(r"(?ms)^ *(`{3}|~~~).*?^ *\1 *$", "", notes)
    title = next((line[2:].strip() for line in notes.splitlines() if line.startswith("# ")), "")
    title = raw.get("title") or raw.get("name") or title or (spec.get("title", "Juego") if raw else "Borrador local")
    provisional = bool(not raw or raw.get("features") or spec.get("provisional")
                       or raw.get("mechanics") == "auto" and not raw.get("goals"))
    unsupported = result.get("unsupported") is True
    private, paths, protected = privacy19.policy(tc.ROOT)
    private = private or bool(design and privacy19.restricted(str(design), paths))

    def safe(value, limit=200):
        if private or any(term in privacy19._norm(str(value)) for term in protected | paths):
            return "Requisito privado del diseño original"
        return _safe(value, limit)
    required = _requested(notes, raw)
    # Una fuente estructurada puede tener requisitos adicionales fuera del bloque.
    context = "\n".join([notes, raw.get("brief", ""), raw.get("genre", ""),
                         *(raw[k] for k in ("multiplayer", "rules") if isinstance(raw.get(k), str)),
                         *[str(x) for x in raw.get("requirements", [])],
                         *[item["goal"] for item in raw.get("features", [])]])
    yes, no = _signals(context)
    players = spec.get("players", contract.get("players", 1))
    coop = spec.get("cooperative", contract.get("cooperative", False))
    active = {"solo" if players == 1 else "multiplayer"}
    if coop and players > 1:
        active.add("cooperative")
    if spec.get("persistence", contract.get("save")):
        active.add("save")
    economy = spec.get("monetization", contract.get("economy", contract.get("offers", "free")))
    if economy != "free":
        active.add("sales")
    modes = [m for m in MODES if m in yes or m in active]
    cases, labels, pending = {}, set(), set()
    common = ["Probar el resultado con controles en Studio.", "Rechazar la acción inválida sin modificar el estado."]

    def add(kind, key, label, status="mapped", tests=None, action=None):
        ref = "I-" + gp.digest([kind, key])[:16]
        if ref in cases:
            return
        if provisional and status == "mapped" and (kind == "objective" or key not in yes):
            status = "inferred"
        case = dict(id=ref, kind=kind, label=safe(label), status=status, studio="pending",
                    tests=[safe(t) for t in (tests or common)])
        if status in ("pending", "contradiction"):
            case["task"] = safe(action or ("Implementar y probar " + str(label)))
            pending.add(NORM(str(label)))
        cases[ref] = case

    def conflict(key, text):
        add("constraint", key, text, "contradiction", action="Resolver la contradicción del diseño. " + text)

    accepted = {}
    normalized_notes = NORM(notes) if provisional else ""
    for item in contract.get("acceptance", []):
        key = item.get("id") or item.get("goal")
        if not key:
            continue
        label = item.get("action") or item.get("test") or key
        accepted[key] = item
        labels.update((NORM(key), NORM(label)))
        count = item.get("count")
        test = item.get("test") or label
        if provisional and NORM(label) in normalized_notes:
            label = "Objetivo sugerido por la plantilla"
            test = "Comprobar el resultado en el servidor."
        checks = [test, *common]
        if count:
            checks.append(f"Exigir {count} interacciones y evitar que repetir la última duplique el premio.")
        add("objective", key, label, tests=checks)
    if not accepted:
        add("objective", "missing", "Objetivo de victoria", "pending",
            action="Definir una condición de victoria o cierre y comprobarla en el servidor.")
    for item in contract.get("tasks", []):
        text = item["requirement"]
        review = item.get("status") == "pending_review"
        action = ("Revisar la misión propuesta en Studio. " if review else "Implementar y probar. ") + text
        add("requirement", NORM(text), text, "pending", item.get("tests"), action)
    built = {g["id"]:g for g in spec.get("goals", [])}
    for i, goal in enumerate(raw.get("goals", []), 1):
        key = goal.get("id", f"goal-{i}")
        if key not in accepted:
            add("requirement", key, goal["label"], "pending")
        elif (accepted[key].get("action") != goal["label"]
              or any(accepted[key].get(k) != goal[k] for k in ("count", "reward", "requires") if k in goal)
              or any(built.get(key, {}).get(k) != goal[k] for k in ("kind", "cost", "grant", "line") if k in goal)):
            conflict(key, "El objetivo no conserva las condiciones solicitadas. " + goal["label"])
    for text, tests in required:
        norm = NORM(text)
        if norm in pending:
            continue
        if norm in labels and not provisional:
            if tests:
                add("criterion", norm, text, "pending", tests, "Validar los criterios de " + text)
            continue
        if any(design12.match(norm, pattern) for pattern, _ in MODES.values()) and len(norm.split()) <= 3:
            continue
        add("requirement", norm, text, "pending", tests)

    for name in modes:
        if name in no and (name in yes or name in active):
            conflict(name, "Se solicita y se excluye el modo " + name)
        elif name not in active:
            add("mode", name, name, "pending", [MODES[name][1]], "Implementar el modo " + name + " y su prueba.")
        else:
            add("mode", name, name, tests=[MODES[name][1]])
    for key, (_, label) in SPECIAL.items():
        if key in yes:
            add("mechanic", key, label, "pending")
    for key, label in (("save", "Persistencia"), ("sales", "Monetización")):
        if key in no and (key in active or key in yes):
            conflict(key, "Se solicita y se excluye " + label.lower())
        elif key in yes or key in active:
            test = ("Reconectar sin perder progreso ni duplicar recompensas." if key == "save"
                    else "Simular dos veces un recibo y comprobar una sola concesión sin cobrar.")
            add("service", key, label, "mapped" if key in active else "pending", [test])
    if (coop and players < 2) or ("cooperative" in yes and players == 1):
        conflict("coop", "Se pide cooperación y el lugar admite una sola persona.")
    for key in ("players", "cooperative", "persistence", "monetization", "target", "waves", "laps"):
        if key in raw and key in spec and raw[key] != spec[key]:
            conflict("field-" + key, f"El valor de {key} difiere del solicitado.")
    quantities = re.findall(r"\b([0-9]{1,3}|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez) (?:jugadores|players)\b", NORM(context))
    for number in quantities:
        if not number.isdigit():
            number = str(design12.NUMBERS.index(number))
        if int(number) != players:
            add("capacity", number, f"Capacidad de {number} jugadores", "pending",
                [f"Conectar {number} jugadores y verificar el cierre de la sesión."],
                f"Revisar el cupo de {players} plazas frente a la petición de {number}.")
    requested = "\n".join([context, raw.get("title", ""), *(g["label"] for g in raw.get("goals", []))])
    missing = scope27.missing(requested, spec)
    for key in missing:
        add("mechanic", key, scope27.GAPS[key], "pending", action=scope27.GAPS[key])
    if not missing and pending and not unsupported:
        missing.append("requirements")
    if (provisional and not pending and spec.get("id", "").startswith("idea-")
            and not spec.get("venue") and not contract.get("systems")):
        missing.append("interpretation")
    if provisional and not pending and (query or raw or spec.get("provisional") or spec.get("id", "").startswith("idea-")):
        add("intent", "draft", "Reglas de la idea sin confirmar", "pending",
            action="Contrastar la mecánica principal y la condición de victoria con el diseño original.")
    rows = list(cases.values())
    gaps = [row for row in rows if row["status"] in ("pending", "contradiction")]
    inferred = sum(row["status"] == "inferred" for row in rows)
    counts = scope27.coverage(len(rows)-len(gaps)-inferred, len(gaps), inferred)
    readiness = scope27.readiness(dict(coverage=counts, provisional=provisional, unsupported=unsupported,
                                       unmapped=missing))
    return dict(title=safe(title, 100), tasks=[row["task"] for row in gaps], modes=modes, cases=rows,
                coverage=readiness["coverage"], provisional=provisional, readiness=readiness,
                gaps=gaps, contradictions=[r["label"] for r in gaps if r["status"] == "contradiction"],
                overrides={}, studio="pending", approved=False)
