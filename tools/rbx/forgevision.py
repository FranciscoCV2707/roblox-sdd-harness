"""Control local de PNG de ForgeGUI. Mide señales técnicas, nunca concede aprobación."""
from pathlib import Path
import struct

from tools.art import pixels

MAX_BYTES = 20 * 1024**2
MAX_PIXELS = 2048**2
GRID = 64
VISIBLE = 16
DELTA = 24
MAX_CHANGE = 10


def _load(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            raise ValueError("Usa un PNG local de hasta 20 MiB, sin enlaces.")
        with path.open("rb") as stream:
            w, h, _ = pixels.size(stream.read(33))
            if max(w, h) > 4096 or w * h > MAX_PIXELS:
                raise ValueError("Reduce el PNG a 4096 por eje y 4 194 304 píxeles en total.")
            # Evita millones de trozos vacíos y secuencias IDAT interrumpidas.
            seen = ended = False
            for _ in range(4096):
                header = stream.read(8)
                if len(header) != 8:
                    raise ValueError("PNG truncado.")
                length, kind = struct.unpack(">I4s", header)
                if not kind.isalpha() or not kind[2:3].isupper() or length > MAX_BYTES:
                    raise ValueError("Bloque PNG inválido.")
                if kind == b"IEND":
                    break
                if kind == b"IDAT":
                    if ended:
                        raise ValueError("Bloques IDAT separados.")
                    seen = True
                elif seen:
                    ended = True
                stream.seek(length + 4, 1)
            else:
                raise ValueError("Demasiados bloques PNG.")
        # El lector común valida estructura, CRC, filtros y longitud al descomprimir.
        return pixels.load(path)
    except OSError as exc:
        raise ValueError("No se pudo leer el PNG local.") from exc


def _thumbnail(w, h, rgba):
    """Muestra cuatro puntos por celda con alfa premultiplicado para ignorar RGB invisible."""
    xs = [((2*i+1)*w // (4*GRID))*4 for i in range(2*GRID)]
    ys = [((2*i+1)*h // (4*GRID))*4*w for i in range(2*GRID)]
    result = []
    for y in range(0, 2*GRID, 2):
        for x in range(0, 2*GRID, 2):
            r = g = b = a = 0
            for i in (ys[y]+xs[x], ys[y]+xs[x+1], ys[y+1]+xs[x], ys[y+1]+xs[x+1]):
                opacity = rgba[i+3]
                r += rgba[i] * opacity
                g += rgba[i+1] * opacity
                b += rgba[i+2] * opacity
                a += opacity
            result.append((r // 1020, g // 1020, b // 1020, a // 4))
    return result


def _span(values):
    values.sort()
    return values[len(values)*95//100] - values[len(values)*5//100]


def _inspect(path):
    w, h, rgba = _load(path)
    alpha = rgba[3::4]
    visible = len(alpha) - sum(alpha.count(i) for i in range(VISIBLE))
    border = alpha[:w] + alpha[-w:] + alpha[::w] + alpha[w-1::w]
    clipped = visible < len(alpha) and max(border) >= 128
    mini = _thumbnail(w, h, rgba)
    # Medir tanto sobre negro como sobre blanco conserva las siluetas monocromas.
    dark = [(54*r + 183*g + 19*b) >> 8 for r, g, b, _ in mini]
    light = [luma + 255 - p[3] for luma, p in zip(dark, mini)]
    span = max(_span(dark), _span(light))
    metrics = dict(width=w, height=h, visible_percent=round(100*visible/(w*h), 4),
                   touches_edge=clipped, luma_span=span)
    findings = []
    if not visible:
        findings.append("Sin contenido visible (alfa menor de 16).")
    elif rgba.count(rgba[:4]) == w*h:
        findings.append("Imagen uniforme de un solo color.")
    if findings:
        status = "reject"
    else:
        if min(w, h) < 32:
            findings.append("Resolución inferior a 32 px en un eje.")
        if clipped:
            findings.append("La silueta toca un borde. Comprueba el recorte.")
        if visible * 100 < w*h:
            findings.append("Menos de 1 % de superficie visible.")
        if span < 32:
            findings.append("Contraste bajo en miniatura. Comprueba la lectura sobre el fondo del juego.")
        status = "review" if findings else "pass"
    return dict(status=status, metrics=metrics, findings=findings, reference=None), mini


def _compare(report, mini, reference):
    other, sample = _inspect(reference)
    current, baseline = report["metrics"], other["metrics"]
    w, h = baseline["width"], baseline["height"]
    used = changed = 0
    for a, b in zip(mini, sample):
        if max(a[3], b[3]) >= VISIBLE:
            used += 1
            if max(abs(m-n) for m, n in zip(a, b)) > DELTA:
                changed += 1
    findings = []
    if other["status"] == "reject":
        findings.append("La referencia está vacía o es uniforme.")
    if abs(current["width"]*h - current["height"]*w)*100 > 5*current["height"]*w:
        findings.append("La relación de aspecto cambió más de 5 %.")
    if changed*100 > MAX_CHANGE*used:
        findings.append("Más de 10 % de celdas visibles difieren de la referencia.")
    return dict(status="review" if findings else "pass", width=w, height=h, findings=findings,
                grid=GRID, tolerance=DELTA, visible_cells=used, changed_cells=changed,
                changed_percent=round(100*changed/max(1, used), 4))


def evaluate(path: Path, reference: Path | None = None) -> dict:
    """Compara imágenes por turnos para conservar en memoria solo una vista completa."""
    report, mini = _inspect(path)
    if reference is not None:
        report["reference"] = _compare(report, mini, reference)
        if report["status"] == "pass":
            report["status"] = report["reference"]["status"]
    return report


def preview(path):
    """Miniatura para el HTML local sin EXIF, perfiles ni otros metadatos del original."""
    w, h, rgba = _load(path)
    width = max(1, round(96*w/max(w, h)))
    height = max(1, round(96*h/max(w, h)))
    small = bytearray()
    for y in range(height):
        for x in range(width):
            i = 4 * ((y*h//height)*w + x*w//width)
            small.extend(rgba[i:i+4])
    return pixels.png(width, height, small)
