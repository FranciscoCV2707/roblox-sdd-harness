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


# Frecuencia de resonancia, caída, filtro de ruido y mezcla de rozamiento.
SURFACES = {
    "wood": (149, 17, .27, .54),
    "metal": (410, 13, .64, .25),
    "dirt": (81, 23, .16, 1.2),
    "water": (165, 16, .43, .96),
    "grass": (73, 22, .62, 1.7),
    "concrete": (120, 33, .48, .76),
}
PHYSICAL = ("step", "impact", "door")


def _step(rng, surface):
    hz, fall, cutoff, friction = SURFACES[surface]
    hz *= rng.uniform(.89, 1.10)
    delay = rng.uniform(.043, .097)
    fall *= rng.uniform(.81, 1.12)
    noise = 0
    data = array("f")
    for i in range(round(aw.RATE * (.42 if surface in ("metal", "water") else .29))):
        t = i/aw.RATE
        noise += cutoff * (rng.uniform(-1, 1) - noise)
        heel = sin(tau * (hz*t + .82*(1-exp(-56*t))))
        if surface == "metal":
            heel += .68*sin(tau*hz*2.73*t) + .19*sin(tau*hz*4.33*t)
        elif surface == "wood":
            heel += .67*sin(tau*hz*1.67*t) * exp(-16*t)
        elif surface == "water":
            heel = .38*sin(tau*(hz*t + 800*t*t))
        value = (.39*heel + friction*noise)*exp(-fall*t)
        if t > delay:
            toe = t-delay
            if surface == "water":
                value += sin(tau*(550*toe + 1270*toe*toe)) * exp(-37*toe) * .23
            value += (noise*friction + .19*sin(tau*hz*.83*toe))*exp(-fall*1.3*toe)
        data.append(value)
    return data


def _variant_name(name, suffix):
    from . import toolchain as tc
    if len(name + suffix) > 40:
        name = name[:15] + "_" + tc.sha(name.encode())[:8]
    return name + suffix


def validate_banks(plan):
    groups, effects = plan.get("banks", {}), plan["effects"]
    if not isinstance(groups, dict) or len(groups) > 32:
        raise ValueError("Bancos de efectos inválidos.")
    covered = set()
    for name, family in groups.items():
        kind = effects.get(name)
        if kind not in PHYSICAL or not isinstance(family, dict) or "default" not in family:
            raise ValueError("Cada banco necesita su evento principal.")
        for surface, events in family.items():
            if (surface != "default" and (surface not in SURFACES or kind != "step")
                    or not isinstance(events, list) or not 1 <= len(events) <= 12
                    or (surface == "default" and events[0] != name)):
                raise ValueError("Revisa la superficie y los tamaños del banco.")
            for event in events:
                if not isinstance(event, str) or event in covered or effects.get(event) != kind:
                    raise ValueError("El banco contiene variantes repetidas o incompatibles.")
                covered.add(event)
    if len(effects) - len(covered) + len(groups) > 32:
        raise ValueError("Usa como máximo 32 eventos principales.")


def expand(plan, count, surfaces):
    from . import audioplan as ap
    if (type(count) is not int or not 1 <= count <= 12 or len(surfaces) != len(set(surfaces))
            or any(s not in SURFACES for s in surfaces)):
        raise ValueError("Usa de una a doce variantes y superficies conocidas sin repetir.")
    if "banks" in plan:
        if surfaces or count != 4:
            raise ValueError("La receta ya contiene sus propios bancos.")
        return ap.validate(plan)
    if surfaces and "step" not in plan["effects"].values():
        raise ValueError("Añade al menos un evento step para elegir superficies.")
    effects, banks = plan["effects"].copy(), {}
    for name, kind in plan["effects"].items():
        if kind not in PHYSICAL or (count == 1 and (not surfaces or kind != "step")):
            continue
        family = banks[name] = {}
        for surface in ["default"] + (list(surfaces) if kind == "step" else []):
            group = family[surface] = []
            for n in range(1, count+1):
                suffix = "" if surface == "default" else "_" + surface
                extra = name if n == 1 and not suffix else _variant_name(name, suffix + "_v" + str(n))
                if extra in effects and extra != name:
                    raise ValueError("Conflicto de nombres de variante · " + extra)
                effects[extra] = kind
                group.append(extra)
    return ap.validate(dict(plan, effects=effects, banks=banks)) if banks else plan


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


def synthesize(kind, seed, key, style, surface="default"):
    rng = Random(seed)
    if kind in AMBIENT:
        data = _ambience(rng, kind == "rain")
    elif surface != "default" and kind == "step":
        data = _step(rng, surface)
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
    surface = {slot: key for family in plan.get("banks", {}).values()
               for key, slots in family.items() for slot in slots}
    for name, kind in plan["effects"].items():
        samples = synthesize(kind, f"{plan['seed']}/{name}", KEYS.index(plan["key"]), plan["style"],
                             surface.get(name, "default"))
        aw._write(out / (name + ".wav"), samples)
