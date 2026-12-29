"""Escucha local, comparación de estados y bancos de grabaciones sobre tomas verificadas."""
from array import array
from io import BytesIO
import json
import math
import shutil
import statistics
import subprocess
import sys
import wave

from . import (audioedit, audiofx, audioimport, audioplan as ap, audioqa, audiorights,
               audiotake as at, gameplan as gp, rights, toolchain as tc)
from .audiowave import RATE


def _range(value, low, high, field):
    if type(value) not in (float, int) or not low <= value <= high:
        raise ValueError(f"{field} debe estar entre {low} y {high}.")
    return value


def _wav(pcm):
    data = BytesIO()
    if sys.byteorder == "big":
        pcm = pcm[:]
        pcm.byteswap()
    with wave.open(data, "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "PCM"))
        out.writeframes(pcm)
    return data.getvalue()


def _meter(binary, samples):
    """Solo PCM en memoria. El filtro informa del nivel de entrada antes de normalizar."""
    args = [binary, "-hide_banner", "-nostdin", "-nostats", "-filter_threads", "1",
            "-threads", "1", "-protocol_whitelist", "pipe", "-f",
            "f32le" if sys.byteorder == "little" else "f32be", "-ar", str(RATE),
            "-ac", "1", "-i", "pipe:0", "-af", "loudnorm=print_format=json", "-f", "null", "-"]
    measured = subprocess.run(args, input=memoryview(samples).cast("B"), capture_output=True,
                              timeout=90, check=True).stderr
    try:
        data = json.loads(measured[measured.rindex(b"{"):measured.rindex(b"}")+1])

        def number(key):
            value = float(data[key])
            if value == -math.inf:
                return None
            if not math.isfinite(value):
                raise ValueError
            return value

        return dict(lufs=number("input_i"), true_peak_dbtp=number("input_tp"),
                    range_lu=number("input_lra"), frames=len(samples))
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("FFmpeg no devolvió métricas válidas de loudnorm.") from exc


def _mix(tracks, gains):
    """Conserva margen de coma flotante para detectar incluso picos superiores a 0 dBTP."""
    output = array("f", [0]) * len(tracks["base"])
    for key, samples in tracks.items():
        factor = gains[key] / 32768
        if factor:
            for i, value in enumerate(samples):
                output[i] += value * factor
    return output


def _cue(first, second, bpm, seconds, sync, beats):
    beat = 60 * RATE / bpm
    unit = beat * (4 if sync == "bar" else 1)
    # Cuantizar con respecto al inicio. No acumular redondeos de pulsos anteriores.
    boundary = round(math.ceil(seconds * RATE / unit - 1e-10) * unit)
    side = round(beat * 4)
    width = round(beat * beats)
    samples = array("f")
    for i in range(-side, width + side):
        index = (boundary + i) % len(first)
        t = min(1, max(0, i / width))
        blend = t * t * (3 - 2 * t)
        samples.append(first[index] + (second[index] - first[index]) * blend)
    return samples, dict(sync=sync, requested_seconds=seconds, start_frame=boundary,
                         loop_frame=boundary % len(first), preview_frame=side, fade_frames=width)


def compare(args):
    root, doc = at.load(args.id, args.take)
    plan = doc["plan"]
    a, b = args.from_state, args.to_state
    if a == b or any(s not in plan["states"] for s in (a, b)):
        raise ValueError("Elige dos estados distintos del plan · " + ", ".join(plan["states"]))
    _range(args.max_gap, 0, 30, "--max-gap")
    _range(args.max_peak, -20, 0, "--max-peak")
    _range(args.fade_beats, .25, 4, "--fade-beats")
    binary = shutil.which("ffmpeg")
    if not binary:
        raise ValueError("sound compare requiere FFmpeg local con loudnorm. Usa audio check para RMS y picos digitales.")
    tracks = {key: audioqa._read(root / (key + ".wav")) for key in ap.STEMS if key in doc["sources"]}
    count = len(tracks["base"])
    if any(len(t) != count for t in tracks.values()) or count < RATE:
        raise ValueError("Se requieren capas alineadas de al menos un segundo.")
    _range(args.at, 0, count / RATE, "--at")
    first, second = (_mix(tracks, plan["states"][key]) for key in (a, b))
    del tracks
    clip, timing = _cue(first, second, plan["bpm"], args.at, args.sync, args.fade_beats)
    levels = {a: _meter(binary, first), b: _meter(binary, second)}
    transition = _meter(binary, clip)
    loud_a, loud_b = levels[a]["lufs"], levels[b]["lufs"]
    gap = None if None in (loud_a, loud_b) else round(loud_b - loud_a, 2)
    blockers, warnings = [], []
    if count != round(plan["bars"] * 240 * RATE / plan["bpm"]):
        warnings.append("El bucle no coincide con el tempo y los compases. Revisa la unión al reiniciar.")
    if gap is None:
        warnings.append("Sin diferencia LUFS medible. Comprueba si el silencio es intencional.")
    elif abs(gap) > args.max_gap:
        louder = b if gap > 0 else a
        warnings.append(f"{louder} · Prueba a bajar {abs(gap)-args.max_gap:.2f} dB y vuelve a escuchar el cambio.")
    for name, result in [*levels.items(), ("fundido", transition)]:
        peak = result["true_peak_dbtp"]
        if peak is not None and peak > args.max_peak:
            blockers.append(f"{name} · Reduce al menos {peak-args.max_peak:.2f} dB para respetar el pico elegido.")
    # Atenúa solo la copia de escucha. Los datos anteriores reflejan los originales.
    peak = max(map(abs, clip))
    gain = min(1, .98/peak) if peak else 1
    raw = _wav(array("h", (round(x * gain * 32768) for x in clip)))
    path = gp.local(root, "transition-" + tc.sha(raw)[:16] + ".wav")
    tc.write(path, raw)
    report = dict(passed=not blockers, blockers=blockers, warnings=warnings, take_sha256=gp.digest(doc),
                  from_state=a, to_state=b, states=levels, delta_lu=gap, transition=transition, timing=timing,
                  peak_limit_dbtp=args.max_peak, gap_warning_lu=args.max_gap,
                  preview=path.relative_to(tc.ROOT).as_posix(), preview_gain=gain, preview_sha256=tc.sha(raw),
                  listening="pending", studio="pending")
    ap.save(root / "loudness.json", report)
    return report


def _perform(samples, row):
    """Ajustes explícitos para un efecto aislado. El retardo nunca recorta su ataque."""
    gain = 10 ** (_range(row.get("gain_db", 0), -6, 3, "gain_db") / 20)
    speed = 2 ** (_range(row.get("cents", 0), -25, 25, "cents") / 1200)
    delay = _range(row.get("delay_ms", 0), 0, 15, "delay_ms")
    result = array("h", [0]) * round(delay * RATE / 1000)
    for i in range(math.ceil(len(samples) / speed)):
        index = i * speed
        if index >= len(samples):
            break
        j = int(index)
        k = min(j + 1, len(samples) - 1)
        value = round((samples[j] + (samples[k] - samples[j]) * (index - j)) * gain)
        if not -32768 < value < 32767:
            raise ValueError("La variación satura. Baja gain_db o recupera la grabación original.")
        result.append(value)
    return result


def _recording(row, convert):
    if not isinstance(row, dict) or set(row) - {
            "wav", "author", "license", "source", "proof", "credit", "modifications",
            "gain_db", "cents", "delay_ms", "sha256"}:
        raise ValueError("Campos de grabación desconocidos.")
    origin = "recording" if row.get("license") == "own" else "licensed"
    placeholder = any(isinstance(v, str) and v.strip().startswith("<") and v.strip().endswith(">")
                      for v in row.values())
    if placeholder or row.get("license") == "AI" or audiorights._license(row, origin):
        raise ValueError("Revisa autor, licencia de grabación, evidencia, cambios y crédito de cada WAV.")
    data = ap.local_file(row["wav"], ".wav", 2_000_000).read_bytes()
    sha = tc.sha(data)
    if row.get("sha256", sha) != sha:
        raise ValueError("El WAV cambió desde la declaración de licencia.")
    pcm = audioimport.convert(data, convert)
    info = dict(origin=origin, license=row["license"], sha256=sha, declaration_sha256=gp.digest(row),
                edits={k: row.get(k, 0) for k in ("gain_db", "cents", "delay_ms")}, conversion=data != pcm)
    return pcm, info


def bank(args):
    root, doc = at.load(args.id, args.take)
    slots = doc["plan"].get("banks", {}).get(args.event, {}).get(args.surface)
    if not slots:
        raise ValueError("Falta el banco. Revisa plan.banks o usa audio render con --variants y --surface.")
    packet = gp.read(ap.local_file(args.recordings))
    rows = packet.get("files")
    if (set(packet) != {"schema", "files"} or packet["schema"] != 1 or
            not isinstance(rows, list) or not 1 <= len(rows) <= len(slots)):
        raise ValueError(f"Usa schema 1 y de 1 a {len(slots)} grabaciones en files.")
    source = dict(parent=gp.digest(doc), method="recordings-1", event=args.event, surface=args.surface,
                  manifest_sha256=gp.digest(packet), replacements={})
    assets, inputs = doc["sources"].copy(), {}
    for key, row in zip(slots, rows):
        inputs[key], assets[key] = _recording(row, args.convert)
        source["replacements"][key] = dict(source=assets[key]["sha256"], wav=tc.sha(inputs[key]))

    def assemble(out):
        extras = [k for k in doc["files"] if k in ("score.json", "score.mid", "preview.wav")]
        replaced = {key + ".wav" for key in inputs}
        for filename, expected in doc["files"].items():
            if filename not in replaced:
                shutil.copyfile(root / filename, out / filename)
                if at.digest(out / filename) != expected:
                    raise ValueError("La toma de origen cambió durante la copia.")
        raw_seen, final_seen = set(), set()
        for key in slots:
            path = out / (key + ".wav")
            if key in inputs:
                path.write_bytes(inputs[key])
            pcm = audioqa._read(path)
            digest = tc.sha(pcm.tobytes())
            if digest in raw_seen:
                raise ValueError("Hay grabaciones idénticas antes de los ajustes.")
            raw_seen.add(digest)
            if key in inputs:
                check = audioqa._measure(pcm, False, None)
                if len(pcm) > 5*RATE or not check["passed"]:
                    raise ValueError("Usa efectos de hasta cinco segundos, audibles y sin saturación.")
                pcm = _perform(pcm, assets[key]["edits"])
                if not audioqa._measure(pcm, False, None)["passed"]:
                    raise ValueError("Revisa la ganancia de la variación.")
                path.write_bytes(_wav(pcm))
            final_seen.add(tc.sha(pcm.tobytes()))
        if len(final_seen) != len(slots):
            raise ValueError("Hay variantes idénticas después de los ajustes.")
        return assets, extras

    result = at.produce(args.id, args.to, doc["plan"], source, assemble)
    return dict(result, slots=list(inputs), preserved=slots[len(inputs):], listening="pending")


def _expression(score):
    voices = {}
    grid = score["ppq"] / 4
    ms_tick = 60000 / (score["ppq"] * score["plan"]["bpm"])
    for events in score["stems"].values():
        for event in events:
            offset = event["tick"] - grid * round(event["tick"] / grid)
            voices.setdefault(event["voice"], []).append((offset * ms_tick, event["velocity"]))
    result = {}
    for key, hits in voices.items():
        times, velocities = zip(*hits)
        result[key] = dict(attacks=len(hits), mean_offset_ms=round(statistics.mean(times), 2),
                           timing_sd_ms=round(statistics.pstdev(times), 2),
                           velocity_span=max(velocities)-min(velocities))
    return result


def _attack(pcm):
    """Patrón de signos de 80 ms, insensible al retardo inicial y a cambios de ganancia."""
    threshold = max(map(abs, pcm)) / 8
    onset = next((i for i, value in enumerate(pcm) if abs(value) >= threshold), 0)
    return tc.sha(bytes(value > 0 for value in pcm[onset:onset + RATE * 80 // 1000]))


def _feedback(root, doc):
    warnings, expression, banks = [], {}, {}
    if "score.json" in doc["files"]:
        score = audioedit.load(root / "score.json")
        audioedit.validate(doc["plan"], score)
        expression = _expression(score)
        warnings.extend(audioqa.review_score(score))
        for key, m in expression.items():
            if m["attacks"] >= 8 and m["timing_sd_ms"] < 1 and m["velocity_span"] < 4:
                warnings.append(key + " · Pulso y acentos uniformes. Compara con una interpretación propia.")
    groups = doc["plan"].get("banks", {}).copy()
    covered = {k for family in groups.values() for keys in family.values() for k in keys}
    for key, kind in doc["plan"]["effects"].items():
        if kind in audiofx.PHYSICAL and key in doc["sources"] and key not in covered:
            groups[key] = {"default": [key]}
    for event, family in groups.items():
        for surface, keys in family.items():
            name = event + "/" + surface
            hashes, attacks = set(), set()
            for key in keys:
                pcm = audioqa._read(root / (key + ".wav"))
                hashes.add(tc.sha(pcm.tobytes()))
                attacks.add(_attack(pcm))
            banks[name] = dict(slots=len(keys), distinct_pcm=len(hashes), distinct_attacks=len(attacks),
                               recorded=sum(doc["sources"][key]["origin"] in ("recording", "licensed") for key in keys))
            if len(hashes) < len(keys) or len(hashes) < 3:
                warnings.append(name + " · Alternancia corta o duplicada. Prueba otra grabación o superficie.")
            if len(attacks) < len(hashes):
                warnings.append(name + " · Hay ataques parecidos. Compara los contactos al oído a igual volumen.")
    return dict(expression=expression, banks=banks, warnings=warnings)


def listen(args):
    root, doc = at.load(args.id, args.take)
    path = gp.local(root, "listening.json")
    sha = gp.digest(doc)
    report = dict(_feedback(root, doc), receipt=path.relative_to(tc.ROOT).as_posix(), take_sha256=sha,
                  review="pending", studio="pending")
    if args.init:
        data = dict(schema=1, take_sha256=sha, sessions=[
            dict(device=device, loops=None, fatigue=None, masked=None, repetitive=None, notes="")
            for device in ("mobile", "headphones")])
        with path.open("x", encoding="utf-8") as fp:
            fp.write(gp.encode(data))
    if args.init or not path.exists():
        return report
    if path.stat().st_size > 65536:
        raise ValueError("La ficha de escucha supera 64 KiB.")
    data = gp.read(path)
    sessions = data.get("sessions")
    if (data.get("schema") != 1 or data.get("take_sha256") != sha
            or not isinstance(sessions, list) or not 1 <= len(sessions) <= 24):
        raise ValueError("La escucha debe corresponder a esta toma y tener de 1 a 24 sesiones.")
    blockers = []
    for i, row in enumerate(sessions, 1):
        if (not rights.text(row.get("device")) or not rights.text(row.get("notes"))
                or type(row.get("loops")) is not int or row["loops"] < 3
                or type(row.get("fatigue")) is not int or not 0 <= row["fatigue"] <= 4
                or any(type(row.get(k)) is not bool for k in ("masked", "repetitive"))):
            raise ValueError(f"Completa la escucha {i} con al menos tres vueltas reales y fatiga de 0 a 4.")
        for problem, action in ((row["fatigue"] >= 3, "Alterna densidad y descansos."),
                                (row["masked"], "Atenúa capas durante avisos y diálogos."),
                                (row["repetitive"], "Amplía el banco o varía la respuesta por estado.")):
            if problem:
                blockers.append(f"Escucha {i} · {action}")
    report.update(passed=not blockers, blockers=blockers, review="reported", sessions=len(sessions))
    return report


def run(args):
    result = args.sound_action(args)
    print(json.dumps(dict(result, sent=False, published=False, charges=0), ensure_ascii=False, indent=2,
                     allow_nan=False))
    if result.get("passed") is False:
        raise SystemExit(1)


def register(sub):
    cli = sub.add_parser("sound", help="Comparar estados, grabaciones y fatiga con herramientas locales")
    cli.set_defaults(handler=run)
    actions = cli.add_subparsers(required=True)
    for name, fn, help_text in (("compare", compare, "Medir LUFS y pico real, ensayar un cambio cuantizado"),
                                ("bank", bank, "Integrar grabaciones declaradas en una copia"),
                                ("listen", listen, "Detectar repeticiones y revisar sesiones de escucha")):
        cmd = actions.add_parser(name, help=help_text)
        cmd.set_defaults(sound_action=fn)
        cmd.add_argument("id")
        cmd.add_argument("--take", default="main")
        if name == "compare":
            cmd.add_argument("--from-state", default="explore")
            cmd.add_argument("--to-state", default="action")
            cmd.add_argument("--at", type=float, default=1.25, help="Segundo de la petición en la vuelta")
            cmd.add_argument("--sync", choices=("beat", "bar"), default="beat")
            cmd.add_argument("--fade-beats", type=float, default=1)
            cmd.add_argument("--max-peak", type=float, default=-1, help="Límite en dBTP")
            cmd.add_argument("--max-gap", type=float, default=4, help="Aviso de salto de sonoridad en LU")
        elif name == "bank":
            cmd.add_argument("--event", required=True)
            cmd.add_argument("--surface", default="default")
            cmd.add_argument("--recordings", required=True)
            cmd.add_argument("--to", required=True)
            cmd.add_argument("--convert", action="store_true")
        else:
            cmd.add_argument("--init", action="store_true", help="Crear una ficha vacía sin sobrescribir")
