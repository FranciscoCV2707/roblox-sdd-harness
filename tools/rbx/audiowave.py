"""Sintetizador aditivo sin bancos, archivos de terceros ni dispositivos de audio."""
from array import array
from functools import lru_cache
from math import exp, sin, tau
from random import Random
import sys
import wave

RATE = 32000
# Armónicos de las cuerdas, teclas y osciladores. Frecuencias relativas y amplitud.
COLORS = {
    "organic": ((2, .45), (3.007, .23), (4.02, .12)),
    "cinematic": ((1.004, .44), (2, .20), (3, .12), (4, .05)),
    "ambient": ((1.002, .50), (2.001, .14)),
    "electronic": ((2, .35), (3, .22), (4, .11), (6, .05)),
    "retro": ((3, .32), (5, .18), (7, .11), (9, .06)),
}
# El peor caso de suma de picos deja margen para los sonidos del juego.
PEAK = {"base": 11400, "pulse": 9600, "lead": 7600}


def _drum(note, organic, stroke=0):
    rng = Random(218 + note + 13*stroke)
    pitch = (1.0, .971, 1.018, 1.043)[stroke]
    tail = (1., .95, 1.14, 1.08)[stroke]
    sound = array("f")
    duration = {36: .33, 38: .20, 42: .069}[note]
    last = 0
    for i in range(round(duration * RATE)):
        t = i / RATE
        if note == 36:
            # Barrido descendente hasta el cuerpo grave del bombo.
            body = sin(tau * (52 * pitch * t + 2.0 * (1 - exp(-65 * t))))
            value = body * exp(-16 * tail * t)
        else:
            noise = rng.uniform(-1, 1)
            if note == 38:
                body = sin(tau * (173 if organic else 211) * pitch * t)
                value = (.64 * body + (.52 if organic else .73) * noise) * exp(-27 * tail * t)
            else:
                value = (noise - last) * .44 * exp(-75 * tail * t)
            last = noise
        sound.append(value * min(1, i / 45, (duration - t) * 300))
    return sound


def _tone(style, voice, note, length, touch):
    if voice == "drums":
        return _drum(note, style == "organic", touch)
    hz = 440 * 2 ** ((note - 69) / 12)
    step = tau * hz / RATE
    soft = style in ("ambient", "cinematic")
    color = COLORS[style]
    attack, release, damping = (.065, .32, .21) if soft else (.007, .08, 1.1)
    if voice == "bass":
        color = ((2, .31), (3, .14))
        attack, release, damping = .013, .09, .54
    elif voice == "melody":
        attack, release = (.031, .27) if soft else (.005, .19)
        if style == "organic":
            color = ((2, .23), (4.013, .27), (5.94, .08))
    if style == "organic" and voice != "bass":
        damping = 4.3
        release = .28
    if style == "retro":
        release = .045
    # Los golpes suaves abren menos armónicos y tienen un ataque más lento.
    attack *= (1.35, 1.08, .8)[touch]
    brightness = (.63, .91, 1.2)[touch]
    plucked = style == "organic" or voice == "bass"
    if plucked:
        color = (*color, (3.002, .115), (7.019, .045))
        damping *= (1.17, 1, .9)[touch]
    size = length + round(release * RATE)
    rise = min(round(attack * RATE), length)
    fade = size - length
    rate = damping / RATE
    data = array("f", (sin(i * step) for i in range(size)))
    for harmonic, level in color:
        phase = step * harmonic
        if phase < .92 * tau / 2:
            # El cuerpo de una cuerda persiste después de su ataque brillante.
            decay = exp(-harmonic * (3.21 if plucked else .13) / RATE)
            strength = level * brightness
            for i in range(size):
                data[i] += strength * sin(i * phase)
                strength *= decay
    for i, value in enumerate(data):
        envelope = min(1., i / rise, (size - i) / fade)
        data[i] = value * envelope * exp(-rate * i)
    return data


def _stem(score, name, events, frames, per_tick):
    style = score["plan"]["style"]
    # Cuantiza la duración de la envolvente a 10 ms, nunca la posición del golpe.
    instrument = lru_cache(maxsize=96)(_tone)
    track = array("f", [0]) * frames
    hits = {}
    for row in events:
        start = round(row["tick"] * per_tick)
        length = max(1, round(row["duration"] * per_tick / 320)) * 320
        if row["voice"] == "drums":
            touch = hits.get(row["note"], 0)
            hits[row["note"]] = (touch + 1) % 4
        else:
            touch = int(row["velocity"] >= 60) + int(row["velocity"] >= 80)
        sound = instrument(style, row["voice"], row["note"], length, touch)
        gain = row["velocity"] / 100
        if row["voice"] == "bass":
            gain *= 1.33
        # Escribe las colas al principio del bucle, incluso en el retardo sincopado.
        taps = [(start, gain)]
        if name == "lead":
            taps.append((start + round(.75 * score["ppq"] * per_tick), gain * (.11 if style == "organic" else .18)))
        for offset, volume in taps:
            pos = offset % frames
            for value in sound:
                track[pos] += value * volume
                pos += 1
                if pos == frames:
                    pos = 0
    instrument.cache_clear()
    level = PEAK[name] / max(map(abs, track))
    return array("h", (round(value * level) for value in track))


def _write(path, samples):
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, RATE, len(samples), "NONE", "PCM"))
        output.writeframes(samples)


def render(score, out):
    per_tick = RATE * 60 / (score["ppq"] * score["plan"]["bpm"])
    frames = round(score["ticks"] * per_tick)
    mix = array("h", [0]) * frames
    paths = {}
    for name, events in score["stems"].items():
        data = _stem(score, name, events, frames, per_tick)
        for i, value in enumerate(data):
            mix[i] += value
        paths[name] = out / (name + ".wav")
        _write(paths[name], data)
    _write(out / "preview.wav", mix)
    return paths
