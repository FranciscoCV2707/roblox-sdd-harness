"""Dirección de audio reproducible a partir de una descripción o del plan SDD."""
import json
import re

from . import gameplan as gp, toolchain as tc

STEMS = ("base", "pulse", "lead")
STYLES = {
    "retro": (126, "major", "arcade", "pixel", "8 bit", "retro"),
    "ambient": (76, "minor", "espacio", "terror", "horror", "misterio", "space", "stealth"),
    "electronic": (138, "minor", "carrera", "sci-fi", "speed", "racing", "cyber"),
    "organic": (94, "major", "granja", "bosque", "farm", "garden", "cozy", "jardín"),
    "cinematic": (104, "minor", "épico", "fantasía", "acción", "rpg"),
}
KEYS = "C C# D D# E F F# G G# A A# B".split()
FX = ("click", "reward", "warning", "step", "door", "magic", "victory", "wind", "rain", "impact")
STATES = {"menu": (.55, 0, .32), "explore": (.64, .24, .48), "tension": (.52, .86, .10),
          "action": (.69, .84, .78), "dialogue": (.24, .04, 0), "pause": (.14, 0, 0)}
ROLES = {
    "director": "Define contraste, estados y momentos de silencio para el género.",
    "composer": "Crea motivos originales y variaciones en la partitura.",
    "arranger": "Equilibra timbres y densidad por estado y prueba cada capa aislada.",
    "designer": "Contrasta efectos de confirmación, aviso y entorno a volumen bajo.",
    "engineer": "Revisa picos, duración, ruido, mezcla, transiciones y costuras.",
    "critic": "Escucha tres ciclos en móvil y auriculares. Señala fatiga e interferencias.",
    "rights": "Comprueba titularidad, muestras, condiciones de generación y permisos de plataforma.",
    "developer": "Conecta los eventos del juego, verifica permisos, reinicio y silencio en Studio.",
}


def slug(value):
    if (not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", value)
            or gp.RESERVED.match(value)):
        raise ValueError("Usa un id de 1 a 40 caracteres, minúsculas, dígitos, - o _, empezando con una letra.")
    return value


def folder(name):
    return gp.local(tc.ROOT, "build/audio/" + slug(name))


def save(path, data):
    tc.write(gp.local(path.parent, path.name),
             (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode())


def local_file(name, ext=".json", limit=262144):
    if (not isinstance(name, str) or "\\" in name or ":" in name or name.startswith("/")
            or any(p in ("", ".", "..") or gp.RESERVED.match(p) for p in name.split("/"))
            or not name.lower().endswith(ext)):
        raise ValueError("Usa un archivo local relativo al proyecto con separador / y extensión " + ext)
    path = gp.local(tc.ROOT, name)
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Falta el archivo o supera el límite · " + name)
    return path


def validate(plan):
    expected = {"schema", "title", "brief", "style", "key", "mode", "seed", "bars", "bpm",
                "initial", "states", "effects"}
    if (not isinstance(plan, dict) or set(plan) - {"banks"} != expected or plan["schema"] != 1
            or not all(isinstance(plan[k], str) and plan[k].isprintable() and plan[k].strip()
                       and len(plan[k]) <= n for k, n in (("title", 100), ("brief", 2048)))
            or plan["style"] not in STYLES or plan["key"] not in KEYS or plan["mode"] not in ("major", "minor")
            or any(type(plan[k]) is not int for k in ("bars", "bpm", "seed"))
            or not 60 <= plan["bpm"] <= 180 or plan["bars"] not in (4, 8, 16, 32)
            or not 0 <= plan["seed"] < 2**32):
        raise ValueError("Revisa formato, estilo, tonalidad, semilla, compases y tempo del plan de audio.")
    states, effects = plan["states"], plan["effects"]
    if (not isinstance(states, dict) or not 1 <= len(states) <= 40 or plan["initial"] not in states
            or not isinstance(effects, dict) or len(effects) > 96):
        raise ValueError("Revisa estados, estado inicial y efectos.")
    for key, gains in states.items():
        slug(key)
        if (not isinstance(gains, dict) or set(gains) != set(STEMS)
                or not all(type(g) in (float, int) and 0 <= g <= 1 for g in gains.values())):
            raise ValueError("Cada estado necesita base, pulse y lead entre 0 y 1.")
    for key, kind in effects.items():
        if slug(key) in (*STEMS, "preview", "score", "mix") or kind not in FX:
            raise ValueError("Efecto desconocido o nombre reservado · " + key)
    from . import audiofx
    audiofx.validate_banks(plan)
    return plan


def design(args):
    if args.recipe:
        if any(getattr(args, k) is not None for k in ("style", "bpm", "key", "mode", "bars", "seed")):
            raise ValueError("Edita los parámetros directamente en la receta.")
        return validate(gp.read(local_file(args.recipe)))
    if args.from_plan:
        game = gp.validate(gp.read(gp.local(tc.ROOT, "game.plan.json")))
        title = game["name"]
        brief = " ".join(" ".join(game[k].split())[:480] for k in ("genre", "vision", "art", "loop"))
    else:
        title, brief = slug(args.id), args.prompt
    style = args.style or next((s for s, (_, _, *tags) in STYLES.items()
                                if any(t in brief.lower() for t in tags)), "cinematic")
    seed = int(gp.digest([title, brief])[:8], 16) if args.seed is None else args.seed
    effects = ["click", "reward", "warning", "step", "victory"]
    effects.extend({"ambient": ["wind", "door"], "retro": ["impact"], "organic": ["rain"],
                    "cinematic": ["magic", "door"], "electronic": ["impact", "wind"]}[style])
    return validate(dict(schema=1, title=title, brief=brief, style=style, seed=seed,
                         bpm=STYLES[style][0] if args.bpm is None else args.bpm,
                         bars=8 if args.bars is None else args.bars, key=args.key or KEYS[seed % 12],
                         mode=args.mode or STYLES[style][1], initial="explore",
                         states={k: dict(zip(STEMS, v)) for k, v in STATES.items()},
                         effects={name: name for name in effects}))


def options(cmd):
    cmd.add_argument("id")
    source = cmd.add_mutually_exclusive_group(required=True)
    source.add_argument("--prompt")
    source.add_argument("--from-plan", action="store_true")
    source.add_argument("--recipe")
    cmd.add_argument("--style", choices=STYLES)
    cmd.add_argument("--key", choices=KEYS)
    cmd.add_argument("--mode", choices=["minor", "major"])
    cmd.add_argument("--bpm", type=int)
    cmd.add_argument("--seed", type=int)
    cmd.add_argument("--bars", type=int, choices=[4, 8, 16, 32])


def prepare(args):
    path = folder(args.id) / "plan.json"
    plan = design(args)
    if path.exists() and gp.read(gp.local(path.parent, path.name)) != plan:
        raise ValueError("Ya hay un diseño distinto. Usa otro id o edita el plan existente.")
    save(path, plan)
    return dict(path=path.relative_to(tc.ROOT).as_posix(), plan=plan, seconds=240*plan["bars"]/plan["bpm"],
                roles=ROLES, sent=False, approved=False)
