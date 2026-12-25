"""Controles objetivos de WAV y de patrones de la partitura. No sustituyen la escucha."""
from array import array
from collections import Counter
from math import cos, log10, pi, sqrt
from operator import mul
from pathlib import Path
import struct
import sys
import wave

from .audiowave import RATE

MAX_BYTES = 20_000_000
MAX_FRAMES = RATE * 420
BLOCK = RATE // 50  # ventanas de 20 ms
FULL = 32768


def _read(path: Path) -> array:
    """Un solo flujo PCM. Comprueba tamaños reales incluso si el lector WAV tolera un final truncado."""
    if not path.is_file() or path.stat().st_size >= MAX_BYTES:
        raise ValueError("Se requiere un WAV local de menos de 20 MB.")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES)
    if (not 44 <= len(data) < MAX_BYTES or data[:4] != b"RIFF" or data[8:12] != b"WAVE"
            or int.from_bytes(data[4:8], "little") != len(data)-8):
        raise ValueError("Cabecera RIFF/WAVE inválida o archivo incompleto.")
    offset, fmt, pcm = 12, False, None
    while offset < len(data):
        if offset+8 > len(data):
            raise ValueError("Bloque WAV incompleto.")
        kind, size = struct.unpack_from("<4sI", data, offset)
        start = offset+8
        offset = start+size+(size % 2)
        if offset > len(data):
            raise ValueError("Bloque WAV truncado.")
        if kind == b"fmt ":
            if (fmt or size < 16
                    or struct.unpack_from("<HHIIHH", data, start) != (1, 1, RATE, RATE*2, 2, 16)):
                raise ValueError("El formato interno requiere WAV PCM16 mono a 32 kHz.")
            fmt = True
        elif kind == b"data":
            if not fmt or pcm is not None or not size or size % 2 or size//2 >= MAX_FRAMES:
                raise ValueError("Se requiere una pista WAV completa de menos de siete minutos.")
            pcm = memoryview(data)[start:start+size]
    if pcm is None:
        raise ValueError("Faltan las muestras de audio.")
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def _db(value):
    return round(20*log10(value/FULL), 2) if value > 0 else None


def _measure(samples, loop, expected_frames):
    count = len(samples)
    low, high = min(samples), max(samples)
    peak = max(-low, high)
    mean = sum(samples)/count
    rms = sqrt(sum(map(mul, samples, samples))/count)
    # Los extremos ya se calcularon. Cuenta únicamente los límites alcanzados.
    clipped = (samples.count(32767) if high == 32767 else 0)
    if low == -32768:
        clipped += samples.count(-32768)
    quiet = run = longest = 0
    for index in range(0, count, BLOCK):
        block = samples[index:index+BLOCK]
        if not any(abs(sample) > 32 for sample in block):
            run += len(block)
            quiet += len(block)
            longest = max(longest, run)
        else:
            run = 0
    blockers, warnings = [], []
    if expected_frames is not None and count != expected_frames:
        blockers.append("La duración no coincide con las demás capas.")
    silent = high-low <= 32 or rms <= 8
    if silent:
        blockers.append("Silencio o señal constante sin información musical.")
    if clipped:
        blockers.append("Hay muestras en el límite digital. Vuelve a renderizar con menor ganancia.")
    if not silent and peak < FULL*0.04:
        warnings.append("Nivel bajo. Comprueba la audibilidad en el juego.")
    if peak > FULL*0.9:
        warnings.append("Poco margen para mezclar con otras voces.")
    if abs(mean) > FULL*0.01:
        warnings.append("Revisa el desplazamiento de continua.")
    if longest >= RATE*3 or (count >= RATE and quiet/count > .7):
        warnings.append("Silencio prolongado. Verifica que las pausas sean intencionales.")
    jump = abs(samples[-1]-samples[0])
    # Sólo las discontinuidades grandes para el propio material y su pendiente local.
    edge = min(32, count//2)
    slope = sum(abs(samples[i]-samples[i-1]) + abs(samples[-i]-samples[-i-1])
                for i in range(1, edge+1))/(2*max(1, edge))
    bad_join = jump > max(128, min(FULL*.025, peak*.16), 5*slope)
    if loop and bad_join:
        blockers.append("Salto brusco en la unión del bucle.")
    return dict(passed=not blockers, blockers=blockers, warnings=warnings, frames=count,
                seconds=count/RATE, peak_dbfs=_db(peak), rms_dbfs=_db(rms),
                dc_offset=round(mean/FULL, 7), seam_jump=jump, clipped_samples=clipped,
                silent=silent, quiet_fraction=round(quiet/count, 4), longest_quiet=longest/RATE)


def inspect(path: Path, loop: bool, expected_frames: int | None = None) -> dict:
    """Los dBFS son pico y RMS de muestras, no LUFS ni medición de pico real."""
    try:
        samples = _read(Path(path))
    except (OSError, ValueError) as exc:
        return dict(passed=False, blockers=[str(exc)], warnings=[], frames=0, seconds=0.0,
                    peak_dbfs=None, rms_dbfs=None, dc_offset=None, seam_jump=None,
                    clipped_samples=None, silent=None, quiet_fraction=None, longest_quiet=None)
    return _measure(samples, loop, expected_frames)


def correct(source: Path, destination: Path, loop: bool) -> dict:
    """Conserva la duración y el original. Un cambio de bytes exige revisar de nuevo sus derechos."""
    samples = _read(Path(source))
    report = _measure(samples, loop, None)
    if report["clipped_samples"] or report["silent"]:
        raise ValueError("Silencio o saturación. Recupera el original o vuelve a sintetizar.")
    count = len(samples)
    mean = sum(samples)/count
    peak = max(max(samples)-mean, mean-min(samples))
    # Conserva la mezcla de capas ya equilibradas. Limita la ganancia a 12 dB y el pico a -3 dBFS.
    gain = min(10**.6, max(1, FULL*.08/peak), FULL*10**(-3/20)/peak)
    width = min(RATE//200, count//2) if loop and not report["passed"] else 0
    for i, value in enumerate(samples):
        edge = min(i, count-1-i)
        fade = .5-.5*cos(pi*edge/width) if edge < width else 1
        samples[i] = round((value-mean)*gain*fade)
    after = _measure(samples, loop, count)
    if not after["passed"]:
        raise ValueError("No se pudo corregir la toma sin perder información. Revisa el original.")
    if sys.byteorder == "big":
        samples.byteswap()
    try:
        with Path(destination).open("xb") as fp, wave.open(fp, "wb") as out:
            out.setparams((1, 2, RATE, count, "NONE", "PCM"))
            out.writeframes(samples)
    except FileExistsError:
        raise ValueError("Elige un destino nuevo. La corrección nunca sobrescribe archivos.") from None
    return after


def rhythms(score: dict) -> dict:
    """Cuenta ataques distintos por voz. Ignora alturas, volumen y microtiempos."""
    ticks = score["ppq"]*4
    bars = score["ticks"]//ticks
    grid = {}
    for events in score["stems"].values():
        for event in events:
            voice = event["voice"]
            if voice not in grid:
                grid[voice] = [[] for _ in range(bars)]
            bar, offset = divmod(event["tick"], ticks)
            grid[voice][bar].append(round(offset * 16/ticks))
    result = {}
    for voice, sequences in grid.items():
        counts = Counter(tuple(sorted(seq)) for seq in sequences if seq)
        if counts:
            result[voice] = dict(distinct=len(counts), dominant=max(counts.values())/bars)
    return result


def review_score(score: dict) -> list[str]:
    """Compara compases de la partitura validada, ignorando acentos y pequeñas variaciones de tiempo."""
    hints = []
    ticks = score["ppq"]*4
    bars = score["ticks"]//ticks
    for name in ("base", "lead"):
        patterns = [[] for _ in range(bars)]
        for event in score["stems"][name]:
            bar, position = divmod(event["tick"], ticks)
            patterns[bar].append((event["voice"], event["note"], round(position*16/ticks)))
        frequencies = Counter(tuple(sorted(pattern)) for pattern in patterns if pattern)
        if frequencies and max(frequencies.values()) >= .75*bars:
            hints.append(f"{name} · Se repite un patrón en al menos el 75 % de los compases. "
                         "Escucha varias vueltas y considera una respuesta o una pausa.")
    for voice, stats in rhythms(score).items():
        if stats["dominant"] >= .75:
            hints.append(f"{voice} · Mismo ritmo en al menos tres de cada cuatro compases. "
                         "Revisa las entradas, los silencios y los acentos.")
    return hints
