"""Contrato de producción local. Convierte decisiones del juego en módulos y tareas acotadas."""
import json
import re
from . import systems, design12, audioplan as ap, crew, diagnostics, gameplan as gp, gameplay, intent, skill_router, toolchain as tc

KINDS = {
    "collect": "recog|recolect|reun|collect|minar|cosecha", "craft": "fabrica|craft|forja|repara",
    "build": "constru|build|edifica", "combat": "ata[cq]|combate?|defeat|lucha|enemy|derrota",
    "race": "carrer|corre|race|checkpoint|obby|plataforma", "survive": "sobreviv|surviv|resiste",
    "dialogue": "dialog|habla|talk|conversa", "quest": "quest|mision|entrega|deliver",
    "trade": "comerci|trade|interca|vende", "drive": "condu|drive|vehicul|maneja",
    "puzzle": "puzzle|acertijo|rompecabezas|resuelv", "stealth": "sigilo|stealth|infiltr|evita",
}
PALETTES = {
    "harbor": ("A8DCDB", "355C63", "FFBB64", "79E6C6", "112837"),
    "orbit": ("222450", "343653", "FD846E", "89D8FF", "15182C"),
    "grove": ("D2E8BF", "427363", "FFD977", "E3F8CE", "123834"),
    "dusk": ("B7A2CB", "49394F", "FCA97C", "B6D8ED", "211928"),
}
STAGES = ("game", "art", "audio", "services", "verification", "delivery")
FIELDS = {"id", "title", "genre", "brief", "seed", "players", "cooperative", "reset_seconds", "goals",
          "persistence", "monetization", "store", "theme", "music", "palette", "analytics", "mechanics", "story","links","circuits","laps","hunt","waves","layout","weather","cycle_seconds","hud","prop","temper","detail","custom"}


def integer(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ValueError(f"Se requiere un entero entre {low} y {high}.")
    return v


def line(value, limit):
    if not isinstance(value, str) or not value.isprintable() or not 1 <= len(value.strip()) <= limit:
        raise ValueError(f"Usa texto visible de hasta {limit} caracteres.")
    return value.strip()


def normalize(raw):
    if not isinstance(raw, dict) or set(raw) - FIELDS:
        raise ValueError("Hay campos de producción desconocidos. Revisa el ejemplo de diseño.")
    theme = raw.get("theme", "harbor")
    if theme not in PALETTES or raw.get("music", "organic") not in ap.STYLES:
        raise ValueError("Tema visual o musical desconocido.")
    palette = dict(zip(("sky", "ground", "accent", "secondary", "ink"), PALETTES[theme]))
    if "palette" in raw:
        if set(raw["palette"]) != set(palette) or not all(
                isinstance(s, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", s) for s in raw["palette"].values()):
            raise ValueError("Usa cinco colores hexadecimales de seis posiciones.")
        palette = raw["palette"]
    title = line(raw["title"], 64)
    spec = dict(id=ap.slug(raw["id"]), title=title, genre=line(raw["genre"], 80),
                brief=line(raw.get("brief", title), 1200), theme=theme, palette=palette,
                music=raw.get("music", "organic"), players=integer(raw.get("players", 1), 1, 16),
                seed=integer(raw.get("seed", 42), 0, 2**31-1),
                reset_seconds=integer(raw.get("reset_seconds", 10), 1, 300),
                monetization=raw.get("monetization", "free"), goals=[])
    if spec["monetization"] not in ("free", "cosmetics", "support"):
        raise ValueError("Usa free, cosmetics o support.")
    for flag in ("cooperative", "persistence", "analytics"):
        spec[flag] = raw.get(flag, False)
        if type(spec[flag]) is not bool:
            raise ValueError("Se requiere un booleano · " + flag)
    if spec["cooperative"] and spec["players"] < 2:
        raise ValueError("Un juego cooperativo requiere dos plazas como mínimo.")
    if "mechanics" in raw:
        spec["mechanics"] = gameplay.validate(raw["mechanics"])
    if "story" in raw:
        from . import story11
        if spec.get("mechanics","auto") != "auto" and "story" not in spec["mechanics"]:
            raise ValueError("Activa story para usar el árbol de decisiones.")
        spec["story"] = story11.normalize(raw["story"])
    if "store" in raw:
        if spec["monetization"] == "free" or not isinstance(raw["store"], dict):
            raise ValueError("Catálogo incompatible con el modo elegido.")
        spec["store"] = raw["store"]
    if "custom" in raw:
        spec["custom"] = systems.custom(raw["custom"],integer,line)
    if "goals" not in raw and ("mechanics" in raw or "story" in raw):
        systems.apply(spec, raw, gameplay.recommended(spec)[0], integer)
        raw = dict(raw, goals=gameplay.objectives(spec))
    if not isinstance(raw["goals"], list) or not 1 <= len(raw["goals"]) <= 128:
        raise ValueError("Usa de 1 a 128 objetivos.")
    seen, items = set(), 0
    for i, step in enumerate(raw["goals"], 1):
        if not isinstance(step, dict) or set(step) - {"id", "kind", "label", "count", "reward", "cost", "grant", "line", "requires"}:
            raise ValueError(f"Objetivo {i} inválido.")
        name = ap.slug(step.get("id", f"goal-{i}"))
        if name in seen or step["kind"] not in KINDS:
            raise ValueError("Objetivo duplicado o mecánica desconocida · " + name)
        seen.add(name)
        row = dict(id=name, kind=step["kind"], label=line(step["label"], 65),
                   count=integer(step.get("count", 1), 1, 30), reward=integer(step.get("reward", 25), 0, 10000),
                   cost=integer(step.get("cost", 0), 0, 10000), grant=integer(step.get("grant", 0), 0, 10000))
        if "requires" in step:
            key = step["requires"]
            choice = spec.get("mechanics","auto")
            if (key not in gameplay.AVAILABLE or (choice != "auto" and key not in choice)
                    or row["kind"] != "quest" or row["count"] != 1):
                raise ValueError("requires necesita una mecánica disponible y una misión quest de una acción.")
            row["requires"] = key
        if "line" in step:
            row["line"] = line(step["line"], 120)
        if items < row["cost"]:
            raise ValueError("Inventario insuficiente antes de " + name)
        items += row["grant"] - row["cost"]
        spec["goals"].append(row)
    from . import scenery
    if "detail" in raw:
        if raw["detail"] not in ("full","light"):
            raise ValueError("Usa detail full o light.")
        spec["detail"]=raw["detail"]
    if "temper" in raw:
        if raw["temper"] not in ("calm","shy","alert"):
            raise ValueError("Elige temper calm, shy o alert.")
        spec["temper"]=raw["temper"]
    if "prop" in raw:
        spec["prop"]=line(raw["prop"],64)
    if "hud" in raw:
        if raw["hud"] not in ("auto","none","A","B","C"):
            raise ValueError("Usa hud auto, none, A, B o C.")
        spec["hud"]=raw["hud"]
    for name, allowed in (("layout",scenery.LAYOUTS), ("weather",("auto","clear","mist","overcast"))):
        if name in raw:
            if raw[name] not in allowed:
                raise ValueError("Selección no disponible · "+name)
            spec[name] = raw[name]
    if "cycle_seconds" in raw:
        value=integer(raw["cycle_seconds"],0,86400)
        if 0 < value < 60:
            raise ValueError("El ciclo solar requiere 60 segundos como mínimo.")
        spec["cycle_seconds"]=value
    systems.apply(spec, raw, gameplay.recommended(spec)[0], integer)
    return spec


class NoPlayableAction(ValueError):
    """La fuente es legible pero el catálogo local no cubre la acción solicitada."""


def interpret(text, title, genre, features):
    """Borrador determinista para ensayar. Se conservan las instrucciones sin representación."""
    entries, gaps = [], []
    for index, instruction in enumerate(features, 1):
        normalized = intent.scoped(skill_router.normalize(instruction))
        matches = []
        for kind, pattern in KINDS.items():
            match = re.search(r"\b(?:" + pattern + ")", normalized)
            if match:
                matches.append((match.start(), kind))
        if not matches:
            gaps.append(index)
        for _, kind in sorted(matches):
            entries.append(dict(kind=kind, label=" ".join(instruction.split())[:65]))
    if design12.requests(text) and len(text.strip()) <= 1200 and not text.lstrip().startswith("{"):
        draft, notes = sketch(text, allow_interpret=False)
        draft.update(title=title[:64])
        return draft, notes + [f"Sin acción identificada en instrucción {i}." for i in gaps]
    if not entries:
        raise NoPlayableAction("No se identificaron acciones. Define los objetivos en un bloque roblox "
                               "o usa game create ID --design documento.md.")
    digest = tc.sha(text.encode())
    spec = normalize(dict(id="idea-"+digest[:10], seed=int(digest[:7], 16), title=title, genre=genre,
                          goals=entries, brief=" ".join(text.split())[:1200]))
    return spec, ["Interpretación provisional. Confirma las reglas en una receta antes de lanzar.",
                  *[f"Sin acción identificada en instrucción {i}." for i in gaps]]


def read(filename):
    filename = filename.replace(chr(92), "/")
    ext = ".md" if filename.lower().endswith(".md") else ".json"
    path = ap.local_file(filename, ext)
    text = path.read_text(encoding="utf-8-sig")
    if ext == ".md":
        blocks = re.findall(r"^```roblox[ \t]*\n(.*?)^```[ \t]*$", text, re.M | re.S)
        if text.count("```roblox") and len(blocks) != 1:
            raise ValueError("Incluye un único bloque roblox completo.")
        if not blocks:
            title = next((s[2:].strip() for s in text.splitlines() if s.startswith("# ")), path.stem)
            rows = [s.lstrip("-* ").strip() for s in text.splitlines() if s.startswith(("- ", "* "))]
            return interpret(text, title, "Personalizado", rows or text.splitlines()[1:] or [text])
        text = blocks[0]
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Clave de diseño repetida.")
        return dict(pairs)
    raw = json.loads(text, object_pairs_hook=unique)
    if isinstance(raw, dict) and "features" in raw:
        game = gp.validate(raw)
        return interpret(text, game["name"], game["genre"], [row["goal"] for row in game["features"]])
    return normalize(raw), []


def sketch(query, allow_interpret=True):
    brief = line(" ".join(query.split()), 1200)
    normalized = skill_router.normalize(brief)
    seed = int(gp.digest(brief)[:7],16)
    theme = next((k for k, pattern in [
        ("orbit", r"espacial|orbita|nave|carreras?|space|racing"),
        ("grove", r"bosque|granja|selva|forest|farm"),
        ("dusk", r"terror|horror|mazmorra|dungeon|rpg")
    ] if re.search(r"\b(?:"+pattern+r")\b", normalized)), "harbor")
    coop = bool(re.search(r"\b(?:cooperativ[oa]|co op|coop)\b", normalized))
    base = dict(id="idea-"+gp.digest(brief)[:10], title=brief[:60], brief=brief, genre="Personalizado",
                theme=theme, music={"dusk":"cinematic","grove":"organic","harbor":"organic",
                                    "orbit":"electronic"}[theme],
                players=4 if coop else 1, cooperative=coop, seed=seed, mechanics="auto")
    base.update(design12.outline(brief))
    spec = normalize(dict(base,goals=[dict(kind="quest",label="Inicio")]))
    keys = gameplay.recommended(spec)[0]
    needs = design12.requests(brief)
    if "hunt" in needs and "actors" not in keys:
        keys.append("actors")
    if "race" in needs and "drive" not in keys:
        keys.append("drive")
    base.update(systems.from_text(brief,keys))
    if not keys and needs:
        return normalize(dict(base, goals=[dict(kind="quest",label="Revisar el objetivo pendiente")])), [
            "Falta desarrollar la mecánica solicitada. No es una versión jugable de ese diseño."]
    if not keys and not allow_interpret:
        raise ValueError("Falta una regla jugable.")
    if not keys:
        return interpret(brief, base["title"], base["genre"], [brief])
    return normalize(dict(base,mechanics=keys)), [
        "Borrador local por palabras clave. Revisa design.json y usa --design con tu versión confirmada."]


def source(cmd):
    group = cmd.add_mutually_exclusive_group(required=True)
    group.add_argument("--design", help="Receta JSON o Markdown local")
    group.add_argument("--query", help="Idea breve para un borrador local por palabras clave")


def plan(design, commercial=False, query=None):
    spec, warnings = sketch(query) if query is not None else read(design)
    if commercial and spec["monetization"] == "free":
        warnings.append("Se pidió monetización y el diseño no declara una oferta.")
    resources = diagnostics.resources()
    slots = crew.limit(resources)
    if resources["free_disk_mib"] < 256:
        raise ValueError("Libera al menos 256 MiB para trabajar con una copia temporal.")
    route = gameplay.route(spec)
    contract = design12.contract(spec, route, warnings)
    if contract["tasks"] and warnings:
        warnings.append("Requisitos pendientes · "+", ".join(t["requirement"] for t in contract["tasks"]))
    return dict(spec=spec, contract=contract, mechanics=route, warnings=warnings, version=tc.VERSION, commercial_requested=commercial,
                identity=gp.digest([spec, tc.VERSION, warnings, commercial]), resources=resources,
                slots=slots, stages=STAGES, agents_sent=False, published=False, approved=False,
                billing=False, studio="pending")


def register(sub):
    top = sub.add_parser("production", help="Dirigir la producción de una experiencia completa")
    cmds = top.add_subparsers(dest="production_cmd", required=True)
    p = cmds.add_parser("plan", help="Validar y preparar la ruta de producción")
    source(p)
    p.add_argument("--commercial", action="store_true")
    from . import production, worldqa, worldmetrics, gameproduction, productionaudit
    production.register(cmds)
    gameproduction.register(cmds)
    productionaudit.register(cmds)
    worldqa.register(cmds)
    worldmetrics.register(cmds)
    top.set_defaults(handler=run)


def run(args):
    from . import production, worldqa, worldmetrics, gameproduction, productionaudit
    if args.production_cmd == "plan":
        from . import venue13
        request = venue13.source(args.design, args.query)
        result = (venue13.plan(request, args.commercial) if request is not None
                  else plan(args.design, args.commercial, args.query))
    elif args.production_cmd == "full":
        result = gameproduction.run(args)
    elif args.production_cmd == "audit":
        result = productionaudit.run(args)
    elif args.production_cmd == "studio":
        result = worldqa.run(args)
    elif args.production_cmd == "metrics":
        result = worldmetrics.run(args)
    else:
        result = production.run(args)
    print(gp.encode(result))
    if result.get("studio") == "failed" or (args.production_cmd == "audit" and not result["passed"]):
        raise SystemExit(1)
