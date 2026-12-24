"""Comparación local de píxeles PNG RGB/RGBA de 8 bits sin dependencias externas."""
from pathlib import Path
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_PIXELS = 3840 * 2160


def check(ok):
    if not ok:
        raise ValueError("Se requiere PNG RGB/RGBA de 8 bits sin entrelazar y hasta 3840 × 2160 píxeles.")


def size(header):
    check(len(header) >= 33 and header[:8] == SIGNATURE and header[8:16] == b"\0\0\0\rIHDR")
    w, h, bits, kind, compression, filters, interlace = struct.unpack_from(">IIBBBBB", header, 16)
    check(0 < w * h <= MAX_PIXELS and bits == 8 and kind in (2, 6))
    check((compression, filters, interlace) == (0, 0, 0))
    return w, h, 3 if kind == 2 else 4


def paeth(a, b, c):
    da, db, dc = abs(b-c), abs(a-c), abs(a+b-2*c)
    return a if da <= db and da <= dc else (b if db <= dc else c)


def load(path):
    check(path.stat().st_size <= 48 * 1024 * 1024)
    data = path.read_bytes()
    w, h, channels = size(data)
    start = 8
    packed = bytearray()
    end_seen = False
    while start + 12 <= len(data):
        n, name = struct.unpack_from(">I4s", data, start)
        end = start + 8 + n
        check(end + 4 <= len(data))
        check(zlib.crc32(data[start+4:end]) == int.from_bytes(data[end:end+4], "big"))
        if name == b"IDAT":
            packed.extend(data[start+8:end])
        elif name == b"IEND":
            end_seen = True
            check(n == 0 and end+4 == len(data))
            break
        else:
            check((name == b"IHDR" and start == 8) or (name[0] & 32 and name not in (b"tRNS", b"acTL")))
        start = end + 4
    check(end_seen)
    stride = w * channels
    length = (stride + 1) * h
    inflater = zlib.decompressobj()
    try:
        source = inflater.decompress(packed, length + 1)
    except zlib.error as exc:
        raise ValueError("Flujo PNG inválido.") from exc
    check(inflater.eof and not inflater.unused_data and len(source) == length)
    pixels = bytearray()
    above = bytes(stride)
    for start in range(0, length, stride + 1):
        mode = source[start]
        check(mode <= 4)
        row = bytearray(source[start+1:start+1+stride])
        if mode:
            for i, x in enumerate(row):
                left = row[i-channels] if i >= channels else 0
                up = above[i]
                if mode == 1:
                    delta = left
                elif mode == 2:
                    delta = up
                elif mode == 3:
                    delta = (left + up) // 2
                else:
                    delta = paeth(left, up, above[i-channels] if i >= channels else 0)
                row[i] = (x + delta) & 255
        above = row
        if channels == 3:
            rgba = bytearray(b"\xff" * (4*w))
            for c in range(3):
                rgba[c::4] = row[c::3]
            pixels.extend(rgba)
        else:
            pixels.extend(row)
    return w, h, pixels


def png(width, height, rgba):
    def chunk(name, payload):
        return struct.pack(">I", len(payload)) + name + payload + struct.pack(">I", zlib.crc32(name+payload))
    stride = width * 4
    check(0 < width*height <= MAX_PIXELS and len(rgba) == height*stride)
    rows = b"".join(b"\0" + rgba[s:s+stride] for s in range(0, len(rgba), stride))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def compare(reference: Path, actual: Path, tolerance=0, max_percent=0, out=None):
    if not (0 <= tolerance <= 255 and 0 <= max_percent <= 100):
        raise ValueError("Elige tolerancia de 0 a 255 y porcentaje de 0 a 100.")
    w, h, a = load(reference)
    x, y, b = load(actual)
    if (w, h) != (x, y):
        raise ValueError(f"Dimensiones distintas. Referencia {w}×{h} y captura {x}×{y}.")
    marks = bytearray(w*h*4) if out else None
    changed = peak = 0
    if a != b:
        for i in range(0, len(a), 4):
            delta = max(abs(a[j]-b[j]) for j in range(i, i+4))
            peak = max(peak, delta)
            if delta > tolerance:
                changed += 1
                if marks is not None:
                    marks[i:i+4] = b"\xff\x40\x15\xff"
    if out:
        out.parent.mkdir(exist_ok=True, parents=True)
        with out.open("xb") as file:
            file.write(png(w, h, marks))
    percent = 100 * changed / (w*h)
    return dict(width=w, height=h, changed=changed, percent=percent, peak=peak,
                tolerance=tolerance, max_percent=max_percent, passed=percent <= max_percent)
