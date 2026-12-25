"""Diseño sonoro por síntesis. Cada evento tiene su propia semilla y envolvente."""
from array import array
from math import exp, sin, tau
from random import Random

from . import audiowave as aw

# Frecuencias relativas y segundos de entrada. Los avisos se distinguen incluso en mono.
BELLS = {
    "click": ((0, 1.5, .028), (0, 3.4, .012)),
    "warning": ((0, .82, .09), (.145, .77, .11)),
    "reward": ((0, 1.5, .16), (.07, 2, .21), (.115, 3, .11)),
    "victory": ((0, 1, .31), (.104, 1.5, .35), (.207, 2, .48), (.215, 2.5, .47)),
    "magic": ((0, 1, .28), (.031, 1.25, .34), (.066, 2, .48), (.123, 4, .45), (.199, 3, .48)),
}
AMBIENT = ("rain", "wind")


def _ambience(rng, rain):
    total = 6 * aw.RATE
    overlap = aw.RATE // 3
    buf = array("f")
    low, mid, tap, hz = 0., 0., 0., 0.
    for i in range(total + overlap):
        t = i / aw.RATE
        noise = rng.uniform(-1, 1)
        low += .021 * (noise - low)
        mid += .15 * (noise - mid)
        if rain:
            if rng.random() < .0019:
                tap = rng.uniform(.4, 1)
                hz = rng.uniform(850, 3700)
            tap *= .985
            value = .29 * (noise - mid) + .35 * mid + (tap * sin(tau * hz * t) if tap else 0)
        else:
            swell = .66 + .18 * sin(3.1*t) + .15 * sin(1.43*t)
            value = (low + .06 * mid + .025 * sin(tau * 182*t + 3*sin(4*t))) * swell
        buf.append(value)
    for i in range(overlap):
        w = i / overlap
        buf[i] = buf[i] * w + buf[total + i] * (1 - w)
    return buf[:total]


def _physical(rng, kind):
    data = array("f")
    noise = 0
    length, pitch, decay = {"step": (.24, 98, 25), "door": (.77, 165, 12), "impact": (.48, 65, 14)}[kind]
    pitch *= rng.uniform(.93, 1.07)
    for i in range(round(aw.RATE*length)):
        t = i / aw.RATE
        noise += (.36 if kind == "step" else .17) * (rng.uniform(-1, 1) - noise)
        body = sin(tau * (pitch*t + 1.15*(1-exp(-45*t))))
        value = (body*.38 + noise*2.2) * exp(-decay*t)
        if kind == "door":
            value += .12 * sin(tau * (352*t + 82*t*t) + 2*sin(t*63)) * sin(t*4.15)**2
            if t > .55:
                value += (noise*1.8 + .32*sin(tau*127*t))*exp(-23*(t-.55))
        if kind == "step" and t > .058:
            value += noise * 1.7 * exp(-22*(t-.058))
        data.append(value)
    return data


def synthesize(kind, seed, key, style):
    rng = Random(seed)
    if kind in AMBIENT:
        data = _ambience(rng, kind == "rain")
    elif kind in BELLS:
        root = 261.625565 * 2**(key / 12)
        notes = BELLS[kind]
        data = array("f", [0]) * round(aw.RATE * max(start + 3.5*tail for start, _, tail in notes))
        bright = .19 if style in ("electronic", "retro") else .06
        for start, ratio, tail in notes:
            f = root * ratio * rng.uniform(.998, 1.002)
            offset = round(aw.RATE * start)
            for i in range(len(data) - offset):
                t = i / aw.RATE
                phase = tau*f*t
                data[i+offset] += (sin(phase) + bright*sin(3*phase))*min(1, t*480)*exp(-t/tail)
    else:
        data = _physical(rng, kind)
    peak = 5700 if kind in AMBIENT else 12600
    scale = peak / max(map(abs, data))
    if kind not in AMBIENT:
        for i in range(70):
            data[i] *= i/70
            data[-1-i] *= i/70
    return array("h", (round(sample*scale) for sample in data))


def render(plan, out):
    from .audioplan import KEYS
    for name, kind in plan["effects"].items():
        samples = synthesize(kind, f"{plan['seed']}/{name}", KEYS.index(plan["key"]), plan["style"])
        aw._write(out / (name + ".wav"), samples)
