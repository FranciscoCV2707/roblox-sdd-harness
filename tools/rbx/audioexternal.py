"""Exportaciones locales y editables. Los proyectos de terceros se abren fuera del harness."""
import json
import random
import re
from pathlib import Path

from . import gameplan as gp, toolchain as tc

PROVIDERS = {
    "music-skill": ("owoevan-dev/music-skill", "song.json", "music-production/v1"),
    "audio-as-code": ("joaoCarvalho1000/audio-as-code", "song.json", "Song v1"),
    "sfx-skill": ("owoevan-dev/sfx-skill", "project.json", "sound-effects/1"),
    "loopsmith": ("bb82dabn/loopsmith", "settings.json", "@loopsmith/core ComposerSettings"),
}
KEYS = "C C# D D# E F F# G G# A A# B".split()
STYLES = {
    "retro": ("retro-platformer", "platformer", "chip", "chip_square"),
    "electronic": ("science-fiction-menu", "electronic", "hybrid", "pluck"),
    "cinematic": ("victory", "cinematic", "orchestral", "pwm_strings"),
    "ambient": ("mystery", "rpg", "hybrid", "fm_bell"),
    "organic": ("forest-exploration", "adventure", "hybrid", "lofi_keys"),
}


def folder(slug, provider):
    if (not re.fullmatch("[a-z][a-z0-9_-]{0,39}", slug)
            or re.fullmatch("con|prn|aux|nul|(?:com|lpt)[1-9]", slug)):
        raise ValueError("ID local inválido. Usa una letra minúscula seguida de letras, números, _ o -.")
    path = tc.ROOT / "build" / "audio-bridges" / slug / provider
    if path.resolve() != path:
        raise ValueError("No se permiten enlaces en el destino.")
    return path


def document(path, data):
    raw = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    if path.is_symlink() or (path.exists() and path.read_bytes() != raw):
        raise ValueError(f"Conserva el proyecto anterior. Usa otro ID o mueve {path.name}.")
    if not path.exists():
        tc.write(path, raw)
    return tc.sha(raw)


def _plan(path, title, brief):
    data = {}
    if path:
        if path.suffix != ".json" or not path.is_file() or path.stat().st_size > 262144:
            raise ValueError("Usa un plan JSON de hasta 256 KiB.")
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except RecursionError:
            raise ValueError("Plan demasiado anidado.") from None
        if not isinstance(data, dict):
            raise ValueError("El plan debe ser un objeto.")
    p = dict(title=title, style="electronic", key="C", mode="major", bpm=110, bars=16,
             seed=1, brief="Instrumental original para un juego", effects={"confirm": "click"})
    p.update({k: data[k] for k in p if k in data})
    if brief:
        p["brief"] = brief
    if (not isinstance(p["style"], str) or p["style"] not in STYLES or p["key"] not in KEYS
            or p["mode"] not in ("major", "minor") or type(p["bars"]) is not int
            or p["bars"] not in (4, 8, 16, 32) or type(p["bpm"]) is not int or not 60 <= p["bpm"] <= 180
            or type(p["seed"]) is not int or not 0 <= p["seed"] < 2**32):
        raise ValueError("Estilo, tonalidad, modo, tempo, semilla o duración inválidos.")
    for key, limit in (("title", 100), ("brief", 2048)):
        v = p[key]
        if not isinstance(v, str) or not v.isprintable() or not 1 <= len(v.strip()) <= limit:
            raise ValueError(f"{key} debe ser texto visible de hasta {limit} caracteres.")
        p[key] = v.strip()[:80] if key == "title" else v.strip()
    return p


def _score(p):
    """Boceto por grados de la escala, común a los dos formatos de partitura."""
    rng = random.Random(p["seed"])
    scale = (0, 2, 3, 5, 7, 8, 10) if p["mode"] == "minor" else (0, 2, 4, 5, 7, 9, 11)
    tonic = 48 + KEYS.index(p["key"])
    tracks = [dict(name=n, instrument=i, gain=g, notes=[]) for n, i, g in
              [("base", "pad", .24), ("pulse", "bass", .3), ("lead", "pluck", .4)]]

    def add(part, beat, length, degree, velocity):
        octave, step = divmod(degree, 7)
        tracks[part]["notes"].append(dict(start=beat, duration=length,
                                           pitch=tonic + octave * 12 + scale[step], velocity=velocity))

    degrees = [0, rng.choice([2, 5]), rng.choice([1, 3]), 4]
    motif = [rng.choice([0, 2]), rng.choice([2, 4]), rng.choice([3, 4]), rng.choice([2, 6])]
    for bar in range(p["bars"]):
        start, root = bar * 4, degrees[bar % 4]
        for voice in (0, 2, 4):
            add(0, start, 3.6, (root + voice) % 7, .57)
        for offset in (0, 1.5, 3):
            add(1, start + offset, .6, root - 7, .8 if not offset else .64)
        for ix, offset in enumerate((0, .75, 1.5, 2.5)):
            if ix == 1 and bar % 2:
                continue
            d = (root + motif[(ix + bar // 4) % 4]) % 7
            add(2, start + offset, .55, 7 + d, round(rng.uniform(.63, .91), 2))
    return dict(schema_version="1", title=p["title"], bpm=p["bpm"], seed=p["seed"],
                beats=p["bars"] * 4, tracks=tracks)


def _studio(p):
    tracks = []
    voices = [("harmony", "warm_pad", 89), ("bass", "sub_bass", 38),
              ("melody", STYLES[p["style"]][3], 80)]
    for src, (role, preset, program) in zip(_score(p)["tracks"], voices):
        name = src["name"]
        notes, touch = [], {}
        for index, n in enumerate(src["notes"]):
            key = f"{name}_{index}"
            notes.append(dict(id=key, on=n["start"], duration=n["duration"], pitch=n["pitch"]))
            touch[key] = dict(velocity=round(127 * n["velocity"]), timing_ms=0, gate=1)
        tracks.append(dict(id=name, name=name.title(), role=role, engine="synth",
                           synth={"preset": preset}, program=program, bank=0, drums=False,
                           range=[24, 96], notes=notes, performance=dict(notes=touch, cc=[]),
                           mix=dict(level_dbfs=-24, pan=0, highpass=30, lowpass=15500,
                                    eq=[], reverb_db=None, delay_db=None, automation=[[0, 0]])))
    return dict(schema="music-production/v1", version="1.0.r1", title=p["title"], brief=p["brief"],
                clock=dict(bars=p["bars"], meter=[4, 4], tempo=[[0, p["bpm"]]], tail_seconds=4),
                sections=[dict(id="loop", start_bar=0, bars=p["bars"], intent=p["style"])],
                tracks=tracks, loop=dict(start_bar=0, layers={t["id"]: [t["id"]] for t in tracks}),
                mix=dict(chain="bus", rules=2, target_lufs=-16))


def _effects(p):
    recipes = {"reward": "magic.pickup_chime", "pickup": "magic.pickup_chime",
               "coin": "retro.coin", "error": "scifi.power_down", "jump": "retro.jump",
               "impact": "impact.thud", "hit": "impact.punch", "step": "impact.wood_knock",
               "door": "impact.wood_knock", "magic": "magic.cast", "victory": "magic.sparkle",
               "wind": "ambience.breeze", "rain": "ambience.rain_light", "ambient": "ambience.breeze",
               "swoosh": "impact.swing", "whoosh": "impact.swing", "alert": "scifi.console_beep",
               "warning": "scifi.power_down"}
    sounds = []
    if not isinstance(p["effects"], dict) or not 1 <= len(p["effects"]) <= 64:
        raise ValueError("Se necesitan de 1 a 64 efectos.")
    for event, kind in p["effects"].items():
        token = event.replace("-", "_")
        if (not re.fullmatch("[a-z][a-z0-9_]{0,31}", token) or not isinstance(kind, str)
                or not re.fullmatch("[a-z][a-z0-9_-]{0,31}", kind)
                or any(s["id"] == token for s in sounds)):
            raise ValueError("Corrige los nombres de efectos o sus identificadores repetidos.")
        recipe = recipes.get(kind, "ui.confirm")
        sound = dict(id=token, category=recipe.split(".")[0], recipe=recipe, notes=event)
        if sound["category"] == "ambience":
            sound.update(loop=dict(seconds=12), channels=2)
        sounds.append(sound)
    return dict(schema="sound-effects/1", seed=p["seed"], title=p["title"], sounds=sounds, variants=2)


def _loopsmith(p):
    preset, style, instrumentation, _ = STYLES[p["style"]]
    minor = p["mode"] == "minor"
    return dict(presetId=preset, style=style, mood="mysterious" if minor else "bright",
                tempo=p["bpm"], key=p["key"], scale="natural-minor" if minor else "major",
                intensity=3, instrumentation=instrumentation, complexity=3, seed=str(p["seed"]),
                variation=0, targetSeconds=max(30, min(120, round(p["bars"] * 240 / p["bpm"]))))


def register(sub):
    cmd = sub.add_parser("bridge", help="Exportar un proyecto editable para herramientas locales")
    cmd.add_argument("provider", choices=PROVIDERS)
    cmd.add_argument("id")
    cmd.add_argument("--plan", type=Path)
    cmd.add_argument("--brief")


def run(args):
    out = folder(args.id, args.provider)
    default = tc.ROOT / "build" / "audio" / args.id / "plan.json"
    if args.plan and (args.plan.is_absolute() or ".." in args.plan.parts or ":" in str(args.plan)):
        raise ValueError("Indica una ruta relativa al proyecto.")
    path = gp.local(tc.ROOT, args.plan.as_posix() if args.plan else default.relative_to(tc.ROOT).as_posix())
    p = _plan(path if args.plan or path.exists() else None, args.id, args.brief)
    repo, filename, schema = PROVIDERS[args.provider]
    model = {"music-skill": _studio, "sfx-skill": _effects,
             "audio-as-code": _score, "loopsmith": _loopsmith}[args.provider](p)
    path = out / filename
    return dict(provider=args.provider, schema=schema, project=path.relative_to(tc.ROOT).as_posix(),
                sha256=document(path, model), source="https://github.com/" + repo,
                executed=False, rights="pending", guide="docs/audio-external.md")
