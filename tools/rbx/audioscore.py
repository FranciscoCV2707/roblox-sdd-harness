"""Partitura original reproducible. Tiempos absolutos en pulsos MIDI, cuatro negras por compás."""
import json
from pathlib import Path
from random import Random
import struct

from . import audiowave

PPQ = 240
KEYS = "C C# D D# E F F# G G# A A# B".split()
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}
# Programas General MIDI para la previsualización en un secuenciador externo.
PROGRAMS = {
    "organic": (24, 32, 11),
    "retro": (81, 38, 80),
    "ambient": (89, 33, 14),
    "cinematic": (48, 42, 73),
    "electronic": (90, 39, 82),
}
CHANNELS = {"pad": 0, "bass": 1, "melody": 2, "drums": 9}


def compose(plan: dict) -> dict:
    for field, choices in (("style", PROGRAMS), ("mode", SCALES), ("key", KEYS)):
        if not isinstance(plan.get(field), str) or plan[field] not in choices:
            raise ValueError(f"Campo musical inválido · {field}")
    if (any(type(plan.get(k)) is not int for k in ("seed", "bpm", "bars"))
            or not 60 <= plan["bpm"] <= 180 or plan["bars"] not in (4, 8, 16, 32)):
        raise ValueError("Usa semilla entera, 60 a 180 bpm y 4, 8, 16 o 32 compases.")
    style, bars = plan["style"], plan["bars"]
    root = 48 + KEYS.index(plan["key"])
    scale = SCALES[plan["mode"]]
    rng = Random(plan["seed"])
    stems = {"base": [], "pulse": [], "lead": []}
    quiet = style in ("ambient", "cinematic")
    # El segundo grupo de cuatro compases responde al primero.
    moves = [0, rng.choice([2, 3, 5]), rng.choice([1, 4]), rng.choice([3, 4, 5])]
    answer = [moves[0], moves[2], moves[1], 4]
    contour = [0, rng.choice([2, 4]), rng.choice([4, 7]), 2, rng.choice([0, 4])]
    grid = rng.choice([(0, 5, 8, 11, 14), (2, 6, 8, 10, 13), (0, 4, 7, 10, 12)])
    swing = rng.randint(4, 12) if style in ("organic", "retro") else 0

    def pitch(degree):
        octaves, step = divmod(degree, 7)
        return root + scale[step] + 12 * octaves

    def add(layer, voice, start, length, note, accent):
        offset = start * (PPQ // 4) + (start % 2) * swing
        if start and style in ("cinematic", "ambient", "organic"):
            offset += rng.randint(-3, 4)
        duration = min(PPQ * 4 - offset, round(length * PPQ / 4))
        stems[layer].append(dict(tick=bar * PPQ * 4 + offset, duration=duration, note=note,
                                 voice=voice, velocity=accent + rng.randint(-5, 4)))

    prior = [root, root + 4, root + 7]
    bridge = [moves[1], 2, moves[2], 3]
    for bar in range(bars):
        # En piezas largas alterna exposición, desarrollo y reaparición del motivo.
        section = bar // 8
        phrase = bridge if section in (1, 2) else moves
        degree = (answer if bar % 8 >= 4 else phrase)[bar % 4]
        # Invierte los acordes para mover las voces por intervalos pequeños.
        chord = [pitch(degree + n) for n in (0, 2, 4)]
        options = [sorted(p - 12 if p >= pivot else p for p in chord) for pivot in chord + [128]]
        prior = min(options, key=lambda notes: sum(abs(a - b) for a, b in zip(notes, prior)))
        if style in ("organic", "retro"):
            for i, position in enumerate((0, 3, 6, 8, 11, 14)):
                add("base", "pad", position, 5, prior[(0, 1, 2, 1, 0, 2)[i]], 65 if i % 3 else 80)
        else:
            for i, note in enumerate(prior):
                add("base", "pad", i if quiet else 0, 16, note, 72 - i * 5)
        bass = pitch(degree) - 12
        if bass > 46:
            bass -= 12
        add("base", "bass", 0, 15 if quiet else 7, bass, 85)
        if not quiet:
            add("base", "bass", 8, 5, bass, 76)
            add("base", "bass", 14, 1.8, bass + rng.choice([7, 12]), 65)

        kicks = {"electronic": [0, 4, 8, 12], "ambient": [0], "cinematic": [0, 10]}
        for pos in kicks.get(style, [0, 6, 8] if bar % 2 else [0, 9]):
            add("pulse", "drums", pos, 2, 36, 90 if not pos else 74)
        if style != "ambient":
            for pos in ([8] if quiet else [4, 12]):
                add("pulse", "drums", pos, 2, 38, 69)
        for pos in range(2, 16, 8 if quiet else 2):
            add("pulse", "drums", pos, 1, 42, 46 if pos % 4 else 27)
        if bar % 4 == 3 and not quiet:
            add("pulse", "drums", 14 if bar == bars - 1 else 15, 1, 38, 44)

        line = contour if bar % 4 < 2 else contour[::-1]
        if section == 2 and bar % 4 == 0:
            continue  # Deja un compás libre para la percusión y la armonía.
        count = 3 if quiet or bar % 4 == 3 else 5
        if section == 1 and bar % 2 == 0:
            count = 2
        if section == 3 and bar % 4 == 1:
            line = [2, 4, 7, 4, 0]
        for i in range(count):
            interval = line[i]
            if i == count - 1 and bar % 4 == 3:
                interval = 0
            elif bar % 2 and i == 1:
                interval = rng.choice([2, 4])
            note = pitch(degree + interval) + 12
            while note > 84:
                note -= 12
            end = grid[i + 1] if i + 1 < count else (14 if count <= 3 else 16)
            add("lead", "melody", grid[i], (end - grid[i]) * .88, note, 88 if not i else 69)

    for events in stems.values():
        events.sort(key=lambda e: e["tick"])
        # El swing puede prolongar una nota justo después del nuevo ataque MIDI.
        latest = {}
        for row in events:
            key = row["voice"], row["note"]
            if key in latest:
                last = latest[key]
                last["duration"] = min(last["duration"], row["tick"] - last["tick"])
            latest[key] = row
    spec = {key: plan[key] for key in ("seed", "style", "key", "mode", "bpm", "bars")}
    return dict(schema=1, plan=spec, ppq=PPQ, ticks=bars * PPQ * 4, stems=stems)


def _delta(number):
    data = [number & 127]
    while number > 127:
        number >>= 7
        data.append((number & 127) | 128)
    return bytes(reversed(data))


def midi(score):
    """SMF tipo 1. Un canal por voz y una pista por capa con el mismo final."""
    plan = score["plan"]

    def chunk(events):
        cursor = 0
        output = bytearray()
        for tick, payload in sorted(events, key=lambda pair: pair[0]):
            output.extend(_delta(tick - cursor))
            output.extend(payload)
            cursor = tick
        output.extend(_delta(score["ticks"] - cursor) + b"\xff\x2f\x00")
        return b"MTrk" + struct.pack(">I", len(output)) + output

    tempo = round(60_000_000 / plan["bpm"]).to_bytes(3, "big")
    output = b"MThd" + struct.pack(">IHHH", 6, 1, 4, PPQ)
    output += chunk([(0, b"\xff\x51\x03" + tempo)])
    for name, rows in score["stems"].items():
        events = [(0, bytes((255, 3, len(name))) + name.encode("ascii"))]
        for channel in sorted({CHANNELS[r["voice"]] for r in rows} - {9}):
            events.append((0, bytes((192 + channel, PROGRAMS[plan["style"]][channel]))))
        for r in rows:
            ch = CHANNELS[r["voice"]]
            events.append((r["tick"], bytes((144 + ch, r["note"], r["velocity"]))))
            events.append((r["tick"] + r["duration"], bytes((128 + ch, r["note"], 0))))
        output += chunk(events)
    return output


def render_music(plan: dict, out: Path) -> dict[str, Path]:
    score = compose(plan)
    out.mkdir(parents=True, exist_ok=True)
    (out / "score.json").write_text(json.dumps(score, indent=2) + "\n", encoding="utf-8")
    (out / "score.mid").write_bytes(midi(score))
    return audiowave.render(score, out)
