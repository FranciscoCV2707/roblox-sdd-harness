"""Mesa local de escucha. Nunca incorpora instrucciones, rutas ni recibos de terceros."""
from array import array
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import wave

from . import audioplan, gameplan as gp, toolchain as tc

LIMIT = 24 * 1024 * 1024


def _waveform(raw):
    with wave.open(io.BytesIO(raw), "rb") as source:
        count = source.getnframes()
        if (source.getsampwidth() != 2 or source.getnchannels() not in (1, 2)
                or not 0 < count <= len(raw) // 2 or not 8000 <= source.getframerate() <= 48000):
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


def write(root: Path, doc: dict) -> Path:
    """Recibe una toma de audiotake.load. Genera player.html sin modificar el manifiesto."""
    plan = audioplan.validate(doc["plan"])
    data = {k: plan[k] for k in ("title", "style", "key", "mode", "bpm", "bars", "initial", "states")}
    if plan.get("banks"):
        data["banks"] = plan["banks"]
    tracks = data["tracks"] = {}
    files = {key: gp.local(root, audioplan.slug(key) + ".wav") for key in doc["sources"]}
    embed = sum(p.stat().st_size for p in files.values()) <= LIMIT
    for key, path in files.items():
        if not 0 < path.stat().st_size < 20_000_000:
            raise ValueError("Tamaño de audio fuera de límites.")
        raw = path.read_bytes()
        sha = tc.sha(raw)
        if sha != doc["files"][path.name]:
            raise ValueError("Cambió la grabación · " + path.name)
        item = tracks[key] = dict(sha=sha, size=len(raw), audio=base64.b64encode(raw).decode() if embed else None)
        if key in audioplan.STEMS:
            try:
                item.update(_waveform(raw))
            except (EOFError, wave.Error) as err:
                raise ValueError("No se pudo leer la pista " + key) from err
    page = Path(__file__).with_name("audio-player.html").read_text(encoding="utf-8")
    for tag in ("script", "style"):
        body = page.split("<" + tag + ">")[1].split("</" + tag + ">")[0]
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        page = page.replace("HASH_" + tag.upper(), digest)
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    path = gp.local(root, "player.html")
    tc.write(path, page.replace("PLAYER_DATA", payload).encode())
    return path
