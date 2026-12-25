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
    # Un gesto y su respuesta por frase. La sección central desplaza los acentos.
    contour = [rng.choice([0, 2]), rng.choice([2, 4]), rng.choice([4, 6]), rng.choice([3, 5]), 2]
    swing = {"organic": 11, "retro": 5, "ambient": 3, "cinematic": 2, "electronic": 0}[style]
    swing += rng.randint(0, 3)
    phrasing = [0, 1, 2, 3]
    if rng.getrandbits(1):
        phrasing[1:3] = [2, 1]
    curves = (0.89, 1.0, 1.07, .94, 1., 1.08, 1.12, .91)
    sections = (1., .84, 1.07, .94)
    # Los acentos fuertes llegan juntos. El resto del conjunto toca ligeramente
    # antes o después del pulso en función del instrumento y la intención.
    feel = {"pad": 3, "bass": -2, "melody": 4, "drums": 0}
    pulse_delay = [rng.randint(-3, 3) for _ in range(16)]

    def pitch(degree):
        octaves, step = divmod(degree, 7)
        return root + scale[step] + 12 * octaves

    def add(layer, voice, start, length, note, accent, roll=0):
        offset = start * (PPQ // 4) + (start % 2) * swing
        if start and style not in ("electronic", "retro"):
            offset += pulse_delay[start] + feel[voice] + rng.randint(-2, 2)
        offset += roll
        duration = min(PPQ * 4 - offset, round(length * PPQ / 4))
        level = round(accent * curves[bar % 8] * sections[section]) + rng.randint(-4, 4)
        stems[layer].append(dict(tick=bar * PPQ * 4 + offset, duration=duration, note=note,
                                 voice=voice, velocity=max(1, min(level, 127))))

    prior = [root, root + scale[2], root + 7]
    bridge = [moves[1], 2, moves[2], 3]
    for bar in range(bars):
        section = bar // 8
        line = bar % 4
        feel_id = phrasing[line]
        if bar % 8 >= 4 and line < 3:
            feel_id = (feel_id + 1) % 3
        if section == 1:
            feel_id = (feel_id + 2) % 4
        soft_break = bar % 8 == 7 or bar == bars - 1
        phrase = bridge if section in (1, 2) else moves
        degree = (answer if bar % 8 >= 4 else phrase)[line]

        # Invierte para limitar saltos. Colorea el segundo gesto con una sexta o novena.
        chord = [pitch(degree + n) for n in (0, 2, 4)]
        options = [sorted(p - 12 if p >= pivot else p for p in chord) for pivot in chord + [128]]
        prior = min(options, key=lambda notes: sum(abs(a - b) for a, b in zip(notes, prior)))
        extension = pitch(degree + (5 if line == 2 else 8))
        while extension > prior[-1] + 9:
            extension -= 12
        color = prior + [extension]
        if style in ("organic", "retro"):
            grid = ((0, 3, 6, 8, 11, 14), (0, 2, 5, 10, 12), (1, 4, 6, 9, 12, 14),
                    (0, 3, 7, 10))[feel_id]
            pattern = ((0, 1, 2, 1, 0, 2), (0, 2, 1, 3, 2), (1, 0, 2, 3, 1, 2), (0, 2, 1, 0))[feel_id]
            for i, position in enumerate(grid):
                add("base", "pad", position, 4 if i % 2 else 5, color[pattern[i]], 61 if i % 3 else 82)
        elif quiet:
            grid = ((0, 1, 2), (0, 0, 3), (2, 3, 5), (0, 2, 6))[feel_id]
            for i, position in enumerate(grid):
                add("base", "pad", position, 12 if soft_break else 16, prior[i], 75 - i * 4, i * 4)
            if line == 2:
                add("base", "pad", 9, 6, extension, 46)
        else:
            for start in ((2, 6, 10, 14), (2, 5, 10), (0, 6, 9, 14), (2, 6, 12))[feel_id]:
                for i, note in enumerate(prior):
                    add("base", "pad", start, 1.8, note, 74 - i * 6)
        bass = pitch(degree) - 12
        if bass > 46:
            bass -= 12
        bass_grid = ((0,), (0, 11), (2,), (0, 8)) if quiet else (
            (0, 8, 14), (0, 6, 10), (0, 3, 9, 13), (0, 7))
        low = bass_grid[feel_id]
        for i, pos in enumerate(low):
            note = bass
            if i and i == len(low)-1:
                note += 12 if feel_id == 2 else 7
            end = low[i+1] if i+1 < len(low) else 16
            add("base", "bass", pos, (end-pos)*(.65 if soft_break else .88), note, 90 if i == 0 else 68)

        kicks = {
            "ambient": ((0,), (0, 11), (2,), (0, 8)),
            "cinematic": ((0, 10), (0, 6, 11), (0, 9), (0, 8, 12)),
            "electronic": ((0, 4, 8, 12), (0, 4, 8, 12), (0, 4, 8, 12), (0, 4, 8, 11)),
        }.get(style, ((0, 9), (0, 6, 8), (0, 3, 9), (0, 7, 10)))[feel_id]
        for pos in kicks:
            add("pulse", "drums", pos, 1.75, 36, 90 if not pos else 70)
        if style != "ambient":
            for pos in ((8,) if quiet else (4, 12)):
                add("pulse", "drums", pos, 1.75, 38, 70)
            if feel_id == 1:
                add("pulse", "drums", 7, .7, 38, 25)
        hats = ((2, 10), (6, 10), (2, 6, 14), (6,)) if quiet else (
            (2, 4, 6, 8, 10, 12, 14), (2, 6, 8, 10, 14), (2, 4, 6, 10, 12, 14, 15), (2, 6, 10))
        for pos in hats[feel_id]:
            add("pulse", "drums", pos, .8, 42, 42 if pos % 4 == 2 else 27)
        if line == 3 and not quiet:
            for pos in ((14,) if soft_break else (13, 14, 15)):
                add("pulse", "drums", pos, .68, 38, 29 + (pos - 13)*11)

        if section == 2 and line == 0:
            continue
        rhythm = ((0, 5, 8, 11), (2, 6, 10), (0, 4, 7, 10, 12), (1, 3, 8))[feel_id]
        if quiet:
            rhythm = rhythm[::2] if feel_id != 2 else rhythm[:3]
        if soft_break:
            rhythm = (0, 6)
        melody = contour if line < 2 else contour[::-1]
        if section == 1:
            melody = [4, 2, 1, 0, 2]
        for i, pos in enumerate(rhythm):
            last = i == len(rhythm)-1
            interval = 0 if last and line == 3 else melody[i]
            note = pitch(degree + interval) + 12
            while note > 81:
                note -= 12
            end = rhythm[i + 1] if not last else (12 if soft_break else 16)
            gate = .62 if i % 2 and not last else .9
            add("lead", "melody", pos, (end-pos)*gate, note, 86 if not i else 67)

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
