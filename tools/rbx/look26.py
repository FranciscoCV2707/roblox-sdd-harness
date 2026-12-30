"""Muestras locales de color y distribución. Sin OCR, inferencia de autoría ni recursos externos."""
from collections import Counter

from tools.art import pixels
from . import uiqa


def _hex(rgb):
    return "#" + bytes(rgb).hex().upper()


def _distance(a, b):
    return max(abs(c - d) for c, d in zip(a, b))


def _rgb(sums):
    return tuple(round(total / sums[3]) for total in sums[:3])


def analyze(path):
    # El límite por eje evita millones de filas diminutas en el decodificador.
    with path.open("rb") as fp:
        w, h, _ = pixels.size(fp.read(33))
    if max(w, h) > 8192:
        raise ValueError("Cada eje de la referencia debe medir como máximo 8192 px.")
    w, h, data = pixels.load(path)
    nx, ny = min(w, 96), min(h, 96)
    bins, grid = {}, []
    weight = edges = comparisons = 0
    for y in range(ny):
        row = []
        sy = (2*y + 1) * h // (2*ny)
        for x in range(nx):
            sx = (2*x + 1) * w // (2*nx)
            offset = 4 * (w*sy + sx)
            r, g, b, a = data[offset:offset+4]
            rgb = (r, g, b)
            # Ignorar el RGB invisible. Las transiciones de opacidad sí definen siluetas.
            for prior in (row[-1] if row else None, grid[-1][x] if grid else None):
                if prior:
                    c, alpha = prior
                    comparisons += 1
                    edges += abs(alpha-a) >= 64 or min(alpha, a) >= 32 and _distance(c, rgb) >= 50
            row.append((rgb, a))
            if a < 32:
                continue
            bucket = bins.setdefault((r//32, g//32, b//32), [0, 0, 0, 0])
            for i, channel in enumerate(rgb):
                bucket[i] += channel*a
            bucket[3] += a
            weight += a
        grid.append(row)
    if not weight:
        raise ValueError("La referencia no contiene suficientes píxeles visibles.")
    ranked = sorted(bins.values(), key=lambda b: -b[3])
    dominant = _rgb(ranked[0])
    def salience(bucket):
        c = _rgb(bucket)
        return (_distance(dominant, c) + max(c)-min(c)) * min(1, bucket[3] / (weight*.035))
    highlight = _rgb(max(ranked, key=salience))
    mass = [0, 0, 0, 0]
    sparse = weight / (255*nx*ny) < .75
    total = 0
    for y, row in enumerate(grid):
        for x, (rgb, a) in enumerate(row):
            # Diferencia respecto al fondo. Con transparencia cuenta también la silueta.
            ink = a * (max(0, _distance(rgb, dominant)-25) + (120 if sparse else 0)) if a >= 32 else 0
            total += ink
            for i, inside in enumerate((x+.5 < nx/3, x+.5 > nx*2/3, y+.5 < ny/3, y+.5 > ny*2/3)):
                if inside:
                    mass[i] += ink
    areas = dict(zip(("left", "right", "top", "bottom"), (round(m/max(1, total), 3) for m in mass)))
    edge_rate = round(edges / max(1, comparisons), 4)
    layout = None
    if total and min(nx, ny) >= 6:
        key = max(areas, key=areas.get)
        if areas[key] >= .58:
            layout = {"left": "rail", "right": "split", "bottom": "dialogue", "top": "grid"}[key]
        elif edge_rate >= .12:
            layout = "grid"
    return dict(samples=nx*ny, coverage=round(weight/(255*nx*ny), 4), edges=edge_rate,
                regions=areas, preferredLayout=layout, dominant=_hex(dominant), highlight=_hex(highlight),
                swatches=[dict(color=_hex(_rgb(b)), fraction=round(b[3]/weight, 4)) for b in ranked[:5]])


def _readable(ink, surface, target, minimum):
    for step in range(21):
        candidate = uiqa.mix(ink, target, step/20)
        if uiqa.contrast(candidate, surface) >= minimum:
            return candidate
    return target


def apply(direction):
    """Cada referencia aporta el mismo peso. Contraste en sRGB tras ajustar los colores."""
    images = [r["analysis"] for r in direction["references"]]
    if not images:
        return
    def average(key):
        return tuple(round(sum(values)/len(values)) for values in zip(*(uiqa.rgb(i[key]) for i in images)))
    base = average("dominant")
    dark = uiqa.luminance(base) < .3
    back, ink = ((7, 10, 16), (250, 252, 255)) if dark else ((255, 252, 244), (18, 20, 24))
    panel = _readable(base, ink, back, 9)
    accent = _readable(average("highlight"), panel, ink, 4.7)
    muted = _readable(uiqa.mix(panel, ink, .68), panel, ink, 5)
    label = max(((10, 12, 16), (255, 255, 255)), key=lambda c: uiqa.contrast(c, accent))
    if uiqa.contrast(label, accent) < 4.5:
        label = (0, 0, 0)
    direction["referenceTheme"] = dict(bg=_hex(uiqa.mix(base, (0, 0, 0), .72)),
                                       panel=_hex(panel), text=_hex(ink), muted=_hex(muted),
                                       accent=_hex(accent), onAccent=_hex(label))
    layouts = Counter(i["preferredLayout"] for i in images if i["preferredLayout"])
    direction["preferredLayout"] = layouts.most_common(1)[0][0] if layouts else None
    rate = sum(i["edges"] for i in images)/len(images)
    if rate >= .12:
        direction["style"].update(density="compact", gap=6)
    elif rate <= .025:
        direction["style"].update(density="roomy", gap=12)


# Cada trazo del emblema ocupa un rectángulo de una cuadrícula de 64 × 18.
# La vista HTML y el cliente Luau comparten geometría, incluso sin imágenes publicadas.
MARKS = {
    "terminal": [(26, 4, 10, 3, 40), (26, 11, 10, 3, -40), (41, 13, 18, 3, 0)],
    "tycoon": [(14+10*i, 13-3*i, 7, 4+3*i, 0) for i in range(5)],
    "kitchen": [(14+7*i, 2+7*j, 7, 7, 0) for i in range(7) for j in range(2) if (i+j)%2 == 0],
    "sport": [(13+13*i, 2, 9, 14, 22) for i in range(4)],
    "journal": [(0, 8, 19, 2, 0), (45, 8, 19, 2, 0), (27, 4, 10, 10, 45),
                (20, 7, 4, 4, 45), (40, 7, 4, 4, 45)],
    "orbit": [(5+i*6, 6 if i%3 else 2, 2, 6 if i%3 else 14, 0) for i in range(10)],
    "arcade": [(14+7*i, 2+7*j, 6, 6, 0) for i in range(7) for j in range(2)
               if i in (1, 2, 4, 5) or j],
    "shadow": [(29, 8, 34, 1, 0), (22, 4, 2, 9, 0)],
    "classic": [(24, 6, 6, 6, 0), (34, 6, 6, 6, 0), (44, 6, 19, 6, 0)],
}
