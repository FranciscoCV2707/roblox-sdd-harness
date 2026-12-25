"""Importa eventos editados, sin ejecutar código ni leer rutas desde la partitura."""
import json
from pathlib import Path

from . import audioscore, audiowave

MAX_BYTES = 384 * 1024
VOICES = {"base": {"bass": 1, "pad": 4}, "pulse": {"drums": 3}, "lead": {"melody": 2}}
FIELDS = {"tick", "duration", "note", "velocity", "voice"}


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Claves duplicadas en la partitura.")
    return result


def load(path: Path) -> dict:
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("La partitura supera 384 KiB.")
    try:
        score = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("Partitura demasiado anidada.") from exc
    if type(score) is not dict:
        raise ValueError("Se esperaba un objeto de partitura.")
    return score


def _validate_track(name, events, ticks, bars):
    if type(events) is not list or not 1 <= len(events) <= bars * 16:
        raise ValueError(f"{name} debe incluir entre 1 y {bars * 16} eventos.")
    caps = VOICES[name]
    active = {voice: [] for voice in caps}
    previous = -1
    workload = 0
    for i, row in enumerate(events):
        if (type(row) is not dict or row.keys() != FIELDS
                or any(type(row[k]) is not int for k in ("tick", "duration", "note", "velocity"))
                or type(row["voice"]) is not str or row["voice"] not in caps):
            raise ValueError(f"{name}[{i}] contiene campos o voz inválidos.")
        start, duration, pitch, voice = row["tick"], row["duration"], row["note"], row["voice"]
        if not (0 <= start < ticks and previous <= start and 1 <= duration <= 960
                and start + duration <= ticks and 1 <= row["velocity"] <= 127):
            raise ValueError(f"{name}[{i}] revisa orden, posición, duración o intensidad.")
        if not (pitch in (36, 38, 42) if voice == "drums" else 24 <= pitch <= 96):
            raise ValueError(f"{name}[{i}] nota fuera del registro admitido.")
        previous = start
        sounding = [(stop, p) for stop, p in active[voice] if stop > start]
        if len(sounding) >= caps[voice] or any(p == pitch for _, p in sounding):
            raise ValueError(f"{name}[{i}] exceso de polifonía o misma nota solapada.")
        active[voice] = sounding + [(start + duration, pitch)]
        workload += duration
    return workload


def validate(plan: dict, score: dict) -> None:
    expected = audioscore.compose(plan)
    if (type(score) is not dict or score.keys() != expected.keys()
            or any(type(score[k]) is not int or score[k] != expected[k] for k in ("schema", "ticks", "ppq"))
            or type(score["plan"]) is not dict or score["plan"] != expected["plan"]
            or any(type(score["plan"][k]) is not type(v) for k, v in expected["plan"].items())
            or type(score["stems"]) is not dict or score["stems"].keys() != VOICES.keys()):
        raise ValueError("Plan, formato o capas distintos. Edita únicamente los eventos de stems.")
    total = 0
    for name in VOICES:
        work = _validate_track(name, score["stems"][name], score["ticks"], plan["bars"])
        if name != "pulse":
            total += work
    if total > 6 * score["ticks"]:
        raise ValueError("Exceso de tiempo de síntesis acumulado.")


def render(plan: dict, score: dict, out: Path) -> dict[str, Path]:
    validate(plan, score)
    out.mkdir(parents=True, exist_ok=True)
    (out / "score.json").write_text(json.dumps(score, indent=2) + "\n", encoding="utf-8")
    (out / "score.mid").write_bytes(audioscore.midi(score))
    return audiowave.render(score, out)
