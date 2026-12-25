"""Sustituir música o efectos en una toma derivada sin alterar los originales."""
from io import BytesIO
import shutil
import struct
import subprocess
import wave

from . import audioace, audioplan as ap, audiotake as at, audiowave, gameplan as gp, toolchain as tc


def convert(raw, allow_ffmpeg):
    try:
        with wave.open(BytesIO(raw), "rb") as inp:
            frames, rate = inp.getnframes(), inp.getframerate()
            width, channels = inp.getsampwidth(), inp.getnchannels()
            if (not 8000 <= rate <= 48000 or frames <= 0 or frames >= 300 * rate
                    or channels not in (1, 2) or width not in (2, 3, 4)
                    or len(inp.readframes(frames)) != frames * width * channels):
                raise ValueError("WAV incompleto o fuera de los límites de importación.")
    except (wave.Error, EOFError, struct.error) as exc:
        raise ValueError("Se necesita un WAV PCM válido.") from exc
    if (channels, width, rate) == (1, 2, audiowave.RATE):
        return raw
    binary = shutil.which("ffmpeg") if allow_ffmpeg else None
    if not binary:
        raise ValueError("Usa WAV PCM16 mono a 32 kHz o FFmpeg local con --convert.")
    # Entrada por tubería con formato fijo. No se pasan rutas ni URLs a FFmpeg.
    args = [binary, "-v", "error", "-nostdin", "-protocol_whitelist", "pipe", "-f", "wav", "-i", "pipe:0",
            "-t", "300", "-ac", "1", "-ar", str(audiowave.RATE), "-f", "s16le", "pipe:1"]
    pcm = subprocess.run(args, input=raw, capture_output=True, check=True, timeout=35).stdout
    if abs(len(pcm)//2 - round(frames*audiowave.RATE/rate)) > 2:
        raise ValueError("La conversión cambió la duración de la toma.")
    stream = BytesIO()
    with wave.open(stream, "wb") as out:
        out.setparams((1, 2, audiowave.RATE, 0, "NONE", "PCM"))
        out.writeframes(pcm)
    return stream.getvalue()


def register(cmds):
    cmd = cmds.add_parser("import", help="Integrar un WAV propio o externo en una toma nueva")
    cmd.add_argument("id")
    cmd.add_argument("--take", default="main")
    cmd.add_argument("--to", required=True)
    cmd.add_argument("--slot", required=True, help="mix para una pieza completa, una capa o un efecto")
    cmd.add_argument("--provider", choices=("recording", "ai", "licensed", "ace-step"), required=True)
    cmd.add_argument("--wav", required=True)
    cmd.add_argument("--convert", action="store_true", help="Permitir conversión local con FFmpeg")


def run(args):
    root, doc = at.load(args.id, args.take)
    slot = args.slot
    if slot != "mix" and slot not in doc["sources"]:
        raise ValueError("Elige mix, una capa o un efecto del inventario.")
    if "mix" in doc["sources"] or "mix" in doc["plan"]["effects"]:
        raise ValueError("Reserva mix para importar una composición completa.")
    path = ap.local_file(args.wav, ".wav", 60_000_000)
    raw = path.read_bytes()
    info = dict(origin=args.provider, sha256=tc.sha(raw), conversion=bool(args.convert))
    if args.provider == "ace-step":
        receipt = gp.read(gp.local(path.parent, "receipt.json"))
        if (receipt["model"] != audioace.MODEL or info["sha256"] != receipt["sha256"]
                or receipt["status"] != "received"):
            raise ValueError("La toma no coincide con su recibo de ACE-Step.")
        info.update(model=receipt["model"], receipt=gp.digest(receipt))
    data = convert(raw, args.convert)
    assets = doc["sources"].copy()
    if slot == "mix":
        for name in ap.STEMS:
            assets.pop(name, None)
        slot = "base"
    assets[slot] = info
    source = dict(parent=gp.digest(doc), replacement=args.slot, info=info, wav=tc.sha(data))

    def assemble(out):
        for name in assets:
            filename = name + ".wav"
            if name == slot:
                (out / filename).write_bytes(data)
            else:
                shutil.copyfile(root / filename, out / filename)
        return assets, ()

    return at.produce(args.id, args.to, doc["plan"], source, assemble)
