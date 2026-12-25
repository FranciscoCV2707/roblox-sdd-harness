"""Mesa local de escucha. Nunca incorpora instrucciones, rutas ni recibos de terceros."""
from array import array
import base64
import hashlib
import json
from pathlib import Path
import sys
import wave

from . import audioplan, gameplan as gp, stream15

LIMIT = 24 * 1024 * 1024


def _waveform(path):
    with wave.open(str(path), "rb") as source:
        count = source.getnframes()
        if (source.getsampwidth() != 2 or source.getnchannels() not in (1, 2)
                or not 0 < count <= path.stat().st_size // 2 or not 8000 <= source.getframerate() <= 48000):
            raise ValueError("La escucha requiere WAV PCM de 16 bits.")
        peaks = []
        for index in range(240):
            n = (index + 1) * count // 240 - index * count // 240
            block = array("h", source.readframes(n))
            if len(block) != n * source.getnchannels():
                raise ValueError("WAV incompleto.")
            if sys.byteorder == "big":
                block.byteswap()
            peaks.append(max(map(abs, block), default=0))
        return dict(seconds=count / source.getframerate(), peaks=peaks)


def _json(value):
    raw = json.dumps(value, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return raw.encode("ascii")


def _track(output, key, path, digest, embed):
    size = path.stat().st_size
    if not 0 < size < 20_000_000:
        raise ValueError("Tamaño de audio fuera de límites.")
    item = dict(sha=digest, size=size)
    if key in audioplan.STEMS:
        try:
            item.update(_waveform(path))
        except (EOFError, wave.Error) as err:
            raise ValueError("No se pudo leer la pista " + key) from err
    output.write(_json(key) + b":" + _json(item)[:-1] + b',"audio":')
    with path.open("rb") as source:
        if embed:
            output.write(b'"')
            stream15.transfer(source, output, digest, base64.b64encode)
            output.write(b'"')
        else:
            stream15.transfer(source, expected=digest)
            output.write(b"null")
    output.write(b"}")


def write(root: Path, doc: dict, external=False) -> Path:
    """Genera el reproductor por bloques, sin duplicar la mezcla en RAM."""
    plan = audioplan.validate(doc["plan"])
    data = {k: plan[k] for k in ("title", "style", "key", "mode", "bpm", "bars", "initial", "states")}
    if plan.get("banks"):
        data["banks"] = plan["banks"]
    files = {key: gp.local(root, audioplan.slug(key) + ".wav") for key in doc["sources"]}
    embed = not external and sum(p.stat().st_size for p in files.values()) <= LIMIT
    page = Path(__file__).with_name("audio-player.html").read_text(encoding="utf-8")
    for tag in ("script", "style"):
        body = page.split("<" + tag + ">")[1].split("</" + tag + ">")[0]
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        page = page.replace("HASH_" + tag.upper(), digest)
    start, end = page.split("PLAYER_DATA")
    path = gp.local(root, "player.html")
    with stream15.atomic(path) as output:
        output.write(start.encode() + _json(data)[:-1] + b',"tracks":{')
        for index, (key, source) in enumerate(files.items()):
            if index:
                output.write(b",")
            _track(output, key, source, doc["files"][source.name], embed)
        output.write(b"}}" + end.encode())
    return path
