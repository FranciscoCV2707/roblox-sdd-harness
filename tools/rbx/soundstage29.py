"""Efectos locales y reproducción en Studio de alias declarados por el titular."""
import json
from pathlib import Path
import re
import tempfile

from . import (audioexternal, audiofx, audioplan, audioqa, audiowave,
               gameplan as gp, toolchain as tc)
from .variants16 import require

SCRIPT = "src/client/Soundstage.client.luau"
GUIDE = """soundstage opcional. previews genera WAV locales sin subirlos ni reproducirlos en Roblox.
Ejemplo {"previews":{"paso":"step","aire":"wind"}}. Tipos click, reward, warning, step, door,
magic, victory, wind, rain, impact. Para sonar en juego añade events y/o layers SOLO con alias
de audio autorizados, por ejemplo {"events":{"paso":["PasoA","PasoB"]},"layers":{"base":"Tema"}}.
Hasta 16 eventos (nombres en minúsculas, sin espacios, 1 a 6 variantes), capas base, pulse, lead.
No inventes alias. Si falta audio imprescindible pide aclaración. Reserva Soundstage.client.luau.
El cliente usa el BindableEvent SoundService:WaitForChild("GameAudio") con Fire("play","paso",parteOpcional),
Fire("loop","aire"), Fire("stop","aire") o Fire("state",estado). Estados menu, explore, tension,
action, dialogue, pause. Usa un caso manual de Studio para acreditar la escucha."""
TOOLS = Path(__file__).resolve().parents[1]


def _alias(assets, alias):
    require(isinstance(alias, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", alias)
            and not gp.RESERVED.match(alias), "Alias de audio inválido.")
    row = assets.get(alias)
    require(isinstance(row, dict) and row.get("kind") == "audio" and type(row.get("id")) is int
            and 0 < row["id"] < 2**53 and gp.meaningful(row.get("permission"), 8, 512),
            "Falta un alias de audio con permiso declarado · " + alias)
    return row["id"]


def _sample(row):
    """El contrato fija nombre y bytes. No aceptar rutas ni leer archivos del sistema."""
    path = gp.local(tc.ROOT, "assets/soundstage/" + row["alias"] + ".wav")
    require(path.is_file() and path.stat().st_size <= 400000 and tc.file_sha(path) == row["sha256"],
            "Falta la muestra autorizada o cambió su huella · " + row["alias"])
    return path


def validate(plan, assets=None):
    data = plan.get("soundstage")
    if data is None:
        return {}
    assets = {} if assets is None else assets
    require(isinstance(data, dict) and isinstance(assets, dict) and
            set(data) <= {"previews", "events", "layers", "samples", "initial", "bpm", "soundfont"},
            "Revisa los campos de soundstage.")
    previews, events, layers, samples = (data.get(k, {}) for k in ("previews", "events", "layers", "samples"))
    require(all(isinstance(x, dict) and len(x) <= 16 for x in (previews, events, layers, samples)) and
            set(layers) <= set(audioplan.STEMS) and set(samples) <= set(previews)
            and type(data.get("soundfont", False)) is bool and
            (previews or events or layers or data.get("soundfont")), "Faltan eventos o capas de audio válidas.")
    require(type(data.get("bpm", 110)) is int and 60 <= data.get("bpm", 110) <= 180 and
            isinstance(data.get("initial", "explore"), str) and data.get("initial", "explore") in audioplan.STATES,
            "Revisa el tempo o el estado de escucha inicial.")
    for name in previews.keys() | events.keys():
        require(re.fullmatch(r"[a-z][a-z0-9_]{0,31}", audioplan.slug(name)), "Nombre de evento inválido.")
    require(all(kind in audioplan.FX for kind in previews.values()), "Efecto local desconocido.")
    require(sum(kind in audiofx.AMBIENT for kind in previews.values()) <= 4, "Usa hasta cuatro fondos locales.")
    for aliases in events.values():
        require(isinstance(aliases, list) and 1 <= len(aliases) <= 6 and
                len({_alias(assets, name) for name in aliases}) == len(aliases), "Variantes inválidas o repetidas.")
    require(len({_alias(assets, name) for name in layers.values()}) == len(layers), "Capas repetidas.")
    for row in samples.values():
        require(isinstance(row, dict) and set(row) == {"alias", "sha256"} and isinstance(row["sha256"], str)
                and re.fullmatch("[a-f0-9]{64}", row["sha256"]), "Identifica la muestra por alias y SHA-256.")
        _alias(assets, row["alias"])
        _sample(row)
    return data


def _luau(value):
    if isinstance(value, dict):
        return "{ " + ", ".join(f'["{k}"] = ' + _luau(x) for k, x in sorted(value.items())) + " }"
    if isinstance(value, list):
        return "{ " + ", ".join(_luau(x) for x in value) + " }"
    return json.dumps(value, allow_nan=False)


def sources(plan, assets=None):
    data = validate(plan, assets)
    if not (data.get("events") or data.get("layers")):
        return {}
    # Reusar el mezclador local probado, sin cargar motores ni módulos externos.
    mixer = gp.local(TOOLS, "audio/Mixer.luau").read_text(encoding="utf-8").rstrip()
    require(mixer.endswith("\nreturn Mixer"), "Revisa la interfaz local de Mixer.")
    mixer = mixer.removesuffix("\nreturn Mixer").replace("export type Config", "type Config")
    states = {k: dict(zip(audioplan.STEMS, values)) for k, values in audioplan.STATES.items()}
    config = dict(music={}, effects={}, ambient={}, banks={}, states=states,
                  initial=data.get("initial", "explore"), bpm=data.get("bpm", 110))
    setup = ["local assets = require(game:GetService(\"ReplicatedStorage\").Shared.Assets)"]
    for stem, alias in sorted(data.get("layers", {}).items()):
        setup.append(f'config.music["{stem}"] = assets["{alias}"]')
    for event, aliases in sorted(data.get("events", {}).items()):
        keys = [f"{event}.{i}" for i in range(1, len(aliases)+1)]
        config["banks"][event] = {"default": keys}
        config["ambient"][event] = True
        for key, alias in zip(keys, aliases):
            setup.append(f'config.effects["{key}"] = assets["{alias}"]')
    setup.insert(0, "local config: Config = " + _luau(config))
    runtime = gp.local(TOOLS, "soundstage29/Controls.luau").read_text(encoding="utf-8")
    return {SCRIPT: mixer + "\n" + "\n".join(setup) + "\n" + runtime}


def _soundfont(bpm):
    """Plantilla de intercambio editable sin partitura, muestras ni banco incluido."""
    tracks = []
    for name, role, program in (("base", "harmony", 0), ("pulse", "bass", 32), ("lead", "melody", 73)):
        tracks.append(dict(id=name, name=name.title(), role=role, engine="soundfont", program=program, bank=0,
                           drums=False, range=[24, 96], notes=[], performance=dict(notes={}, cc=[]),
                           mix=dict(level_dbfs=-24, pan=0, highpass=30, lowpass=15500, eq=[],
                                    reverb_db=-18, delay_db=None, automation=[[0, 0]])))
    return dict(schema="music-production/v1", version="1.0.r1", title="GameAudio",
                brief="Plantilla vacía para instrumentos locales autorizados.",
                clock=dict(bars=8, meter=[4, 4], tempo=[[0, bpm]], tail_seconds=4),
                sections=[dict(id="loop", start_bar=0, bars=8, intent="explore")],
                tracks=tracks, loop=dict(start_bar=0, layers={key: [key] for key in audioplan.STEMS}),
                mix=dict(chain="bus", rules=2, target_lufs=-16))


def _mix(samples, row):
    path = _sample(row)
    layer = audioqa._read(path)
    require(tc.file_sha(path) == row["sha256"] and len(layer) <= 6*audiowave.RATE and
            audioqa._measure(layer, False, None)["passed"], "Muestra alterada, saturada o de más de 6 segundos.")
    # Mezcla con margen. La copia no hereda metadatos del archivo de entrada.
    samples.extend([0] * max(0, len(layer)-len(samples)))
    for i, value in enumerate(layer):
        samples[i] = round(samples[i]*.65 + value*.50)
    return samples


def produce(root, plan, assets=None):
    data = validate(plan, assets)
    events, layers = sorted(data.get("events", {})), sorted(data.get("layers", {}))
    report = dict(events=events, layers=layers, runtime=bool(events or layers), previews={}, bridges=[],
                  published=False, listened=False, rights="pending", studio="pending")
    if not data:
        return report
    folder = gp.local(Path(root).absolute(), "audio")
    require(not folder.exists(), "Ya existe la carpeta de audio del candidato.")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)/"audio"
        stage.mkdir()
        previews = data.get("previews", {})
        seed = int(gp.digest(data)[:8], 16)
        if previews:
            wavs = stage/"previews"
            wavs.mkdir()
            bridge = audioexternal._effects(dict(effects=dict(sorted(previews.items())), seed=seed, title="GameAudio"))
            recipe = "sfx-skill/project.json"
            audioexternal.document(stage/recipe, bridge)
            report["bridges"].append(recipe)
            for key, kind in sorted(previews.items()):
                source = data.get("samples", {}).get(key)
                files = []
                for i in (1, 2):
                    samples = audiofx.synthesize(kind, f"{seed}/{key}/{i}", 0, "organic")
                    if source:
                        _mix(samples, source)
                    path = wavs/f"{key}-{i}.wav"
                    audiowave._write(path, samples)
                    qa = audioqa.inspect(path, kind in audiofx.AMBIENT and not source)
                    require(qa["passed"], "Falló la verificación local de audio · " + key)
                    files.append(dict(path=path.relative_to(stage).as_posix(), sha256=tc.file_sha(path),
                                      peak_dbfs=qa["peak_dbfs"], warnings=qa["warnings"]))
                report["previews"][key] = dict(kind=kind, sample=source, files=files)
        if data.get("soundfont"):
            recipe = "music-skill/song.json"
            audioexternal.document(stage/recipe, _soundfont(data.get("bpm", 110)))
            report["bridges"].append(recipe)
        audioexternal.document(stage/"report.json", report)
        stage.rename(folder)
    return report
