"""Aplica la pulsación de una interpretación propia sin copiar timbres ni alturas."""
from . import audioedit, audioqa, audioscore, audiowave


def measure(path, bpm):
    """WAV mono de golpes aislados sobre metrónomo, sin claqueta. Un máximo por semicorchea."""
    samples = audioqa._read(path)
    beat = audiowave.RATE * 60 / bpm
    bars = round(len(samples) / (beat*4))
    if bars not in (1, 2, 4) or abs(len(samples) - round(bars*beat*4)) > 2:
        raise ValueError("Recorta el WAV a 1, 2 o 4 compases de 4/4 al tempo exacto de la receta.")
    peak = max(map(abs, samples))
    if not 500 <= peak < 32767:
        raise ValueError("Graba golpes audibles sin saturación.")
    # Envolvente de pico en ventanas de 2 ms. Se detectan subidas, no máximos sostenidos.
    window = 64
    levels = [max(map(abs, samples[i:i+window])) for i in range(0, len(samples), window)]
    grid = {}
    recent = -1000
    for i, level in enumerate(levels):
        before = max(levels[max(0, i-4):i], default=0)
        if i-recent < 18 or level < .1*peak or level < before*1.7:
            continue
        recent = i
        exact = i*window*4/beat
        step = round(exact)
        if step >= bars*16 or abs(exact-step) > .38:
            continue
        timing = round((exact-step)*audioscore.PPQ/4)
        force = max(levels[i:i+8]) / peak
        if step not in grid or force > grid[step][1]:
            grid[step] = (timing, force)
    if len(grid) < bars*3:
        raise ValueError("Marca al menos tres ataques claros por compás cerca de la cuadrícula.")
    return dict(steps=bars*16, beats=grid)


def interpret(plan, pattern):
    """Desplaza notas originales hacia la toma dentro del compás y conserva los silencios."""
    score = audioscore.compose(plan)
    for events in score["stems"].values():
        prior = {}
        for row in events:
            bar, local = divmod(row["tick"], 960)
            step = round(local/60)
            point = pattern["beats"].get((bar*16 + step) % pattern["steps"])
            if point:
                timing, force = point
                tick = round(step*60 + timing*.75 + (local-step*60)*.25)
                row["tick"] = bar*960 + max(0, min(959, tick))
                row["duration"] = min(row["duration"], (bar+1)*960 - row["tick"])
                row["velocity"] = max(1, min(127, round(row["velocity"]*(.78 + .38*force))))
        events.sort(key=lambda row: row["tick"])
        for row in events:
            key = row["voice"], None if row["voice"] == "bass" else row["note"]
            if key in prior:
                old = prior[key]
                old["duration"] = min(old["duration"], row["tick"]-old["tick"])
            prior[key] = row
    audioedit.validate(plan, score)
    return score
