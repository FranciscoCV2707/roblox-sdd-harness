"""Iconos propios sobre una retícula de 24 unidades. PNG, máscaras Luau y atlas locales."""
from functools import lru_cache
import math
from pathlib import Path
import re
import tempfile

from tools.art import pixels
from . import art, gameplan as gp, toolchain as tc


def box(x, y, right, bottom):
    return (x, y, right, y, right, bottom, x, bottom)


def wheel(x, y, radius, n=36):
    return tuple(c for k in range(n) for c in (x+radius*math.cos(math.tau*k/n), y+radius*math.sin(math.tau*k/n)))


def radial(radii, teeth, start):
    return tuple(c for k in range(teeth*len(radii))
                 for angle in [start + math.tau*k/(teeth*len(radii))]
                 for r in [radii[k % len(radii)]]
                 for c in (12+r*math.cos(angle), 12+r*math.sin(angle)))


# Los contornos llenos se combinan primero y las perforaciones se restan al final.
CROSS = (3, 5, 5, 3, 12, 10, 19, 3, 21, 5, 14, 12, 21, 19, 19, 21, 12, 14, 5, 21, 3, 19, 10, 12)
SPEAKER = (2, 8, 6, 8, 12, 3, 12, 21, 6, 16, 2, 16)
TICK = (1, 12, 4, 9, 9, 14, 20, 3, 23, 6, 9, 20)
LEFT = (2, 12, 12, 2, 15, 5, 10, 10, 22, 10, 22, 14, 10, 14, 15, 19, 12, 22)
LOOP = wheel(12, 9, 7)
SHAPES = {
    "play": ([(5, 2, 7, 2, 22, 11, 22, 13, 7, 22, 5, 22)], []),
    "bag": ([(4, 7, 20, 7, 22, 20, 20, 22, 4, 22, 2, 20), wheel(12, 7, 6)],
            [(9, 7, 9, 5, 10, 4, 14, 4, 15, 5, 15, 7), box(8, 11, 16, 13)]),
    "gear": ([radial([11, 11, 8, 8], 8, -math.pi/16)], [wheel(12, 12, 4)]),
    "close": ([CROSS], []),
    "home": ([(1, 11, 12, 1, 23, 11, 21, 13, 20, 12, 20, 22, 14, 22, 14, 15, 10, 15,
               10, 22, 4, 22, 4, 12, 3, 13)], []),
    "star": ([radial([11.8, 6], 5, -math.pi/2)], []),
    "coin": ([wheel(12, 12, 10.8)], [(12, 5, 17, 12, 12, 19, 7, 12)]),
    "back": ([LEFT], []),
    "check": ([TICK], []),
    "shop": ([(4, 2, 20, 2, 23, 9, 21, 12, 20, 12, 20, 22, 4, 22, 4, 12, 3, 12, 1, 9)],
             [box(7, 13, 12, 18), box(15, 13, 18, 22), box(7, 5, 10, 9), box(14, 5, 17, 9)]),
    "gift": ([box(2, 7, 22, 12), box(4, 12, 20, 22), wheel(8, 5, 4.5), wheel(16, 5, 4.5)],
             [box(6, 4, 9, 7), box(15, 4, 18, 7), box(10.6, 7, 13.4, 22), box(4, 11, 20, 13)]),
    "trophy": ([(5, 2, 19, 2, 17, 12, 14, 15, 14, 19, 19, 19, 19, 22, 5, 22, 5, 19,
                 10, 19, 10, 15, 7, 12), (1, 4, 23, 4, 23, 9, 19, 13, 5, 13, 1, 9)],
               [(3, 6, 6, 6, 7, 11, 3, 8), (21, 6, 18, 6, 17, 11, 21, 8)]),
    "heart": ([wheel(7, 8, 5.8), wheel(17, 8, 5.8), (1.5, 10, 12, 6, 22.5, 10, 12, 22)], []),
    "map": ([(1, 6, 9, 2, 16, 6, 23, 2, 23, 18, 16, 22, 9, 18, 1, 22)],
            [box(7, 2, 9, 20), box(15, 4, 17, 22)]),
    "pause": ([box(4, 3, 10, 21), box(14, 3, 20, 21)], []),
    "next": ([tuple(24-n if i % 2 == 0 else n for i, n in enumerate(LEFT))], []),
    "plus": ([box(2, 10, 22, 14), box(10, 2, 14, 22)], []),
    "minus": ([box(2, 10, 22, 14)], []),
    "sound": ([SPEAKER, (14, 8, 16, 7, 18, 10, 18, 14, 16, 17, 14, 16, 16, 12),
               (17, 4, 19, 3, 23, 9, 23, 15, 19, 21, 17, 20, 20, 14, 20, 10)], []),
    "mute": ([SPEAKER, tuple(13+i*.45 if j % 2 == 0 else 6+i*.50 for j, i in enumerate(CROSS))], []),
    "lock": ([LOOP, box(3, 10, 21, 22)], [wheel(12, 9, 4), box(10, 15, 14, 19)]),
    "info": ([wheel(12, 12, 10.8)], [box(10, 5, 14, 8), box(10, 11, 14, 19)]),
    "quest": ([(4, 3, 17, 3, 21, 7, 21, 22, 4, 22), box(8, 1, 16, 5)],
              [box(7, 8, 17, 10), box(7, 13, 17, 15), box(7, 17, 13, 19)]),
    "calendar": ([box(2, 4, 22, 22), box(6, 1, 9, 6), box(15, 1, 18, 6)],
                 [box(2, 9, 22, 11), box(6, 14, 10, 18), box(14, 14, 18, 18)]),
    "chat": ([(2, 3, 22, 3, 22, 18, 11, 18, 5, 23, 5, 18, 2, 18)],
             [wheel(x, 10, 1.65) for x in (6, 12, 18)]),
    "bolt": ([(10, 1, 20, 1, 14, 9, 22, 9, 6, 23, 10, 14, 2, 14)], []),
    "search": ([wheel(10, 10, 8.8), (13, 16, 16, 13, 23, 20, 20, 23)], [wheel(10, 10, 5)]),
    "user": ([wheel(12, 7, 5.8), (2, 22, 3, 17, 8, 14, 16, 14, 21, 17, 22, 22)], []),
}
NAMES = tuple(SHAPES)


def scan(contour, y):
    xs = []
    x0, y0 = contour[-2:]
    for x1, y1 in zip(contour[::2], contour[1::2]):
        if (y0 <= y < y1) or (y1 <= y < y0):
            xs.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
        x0, y0 = x1, y1
    xs.sort()
    return zip(xs[::2], xs[1::2])


@lru_cache(maxsize=48)
def mask(name, size, samples):
    if name not in NAMES or type(size) is not int or not 8 <= size <= 512:
        raise ValueError("Elige un icono existente y un tamaño de 8 a 512.")
    width = size*samples
    edges = [(contour, b"\x01" if i == 0 else b"\x00") for i, group in enumerate(SHAPES[name]) for contour in group]
    out = bytearray()
    for row in range(size):
        counts = [0]*size
        for sample in range(samples):
            line = bytearray(width)
            y = (row*samples + sample + .5)*24/width
            for contour, value in edges:
                for a, b in scan(contour, y):
                    start, end = (min(width, max(0, math.ceil(x*width/24-.5))) for x in (a, b))
                    line[start:end] = value*(end-start)
            if samples == 1:
                counts = line
            else:
                for i in range(size):
                    counts[i] += sum(line[i*samples:(i+1)*samples])
        out.extend(round(v*255/(samples*samples)) for v in counts)
    return bytes(out)


def rects(name, size=16):
    """Unir tramos idénticos de filas contiguas en Frames planos de color uniforme."""
    data = mask(name, size, 1)
    result, above = [], {}
    for y in range(size):
        current = {}
        for segment in re.finditer(b"\xff+", data[y*size:(y+1)*size]):
            span = segment.span()
            if span in above:
                item = above[span]
                item[3] += 1
            else:
                item = [span[0], y, span[1]-span[0], 1]
                result.append(item)
            current[span] = item
        above = current
    return result


def rgb(color):
    if not isinstance(color, str) or not re.fullmatch("#[a-fA-F0-9]{6}", color):
        raise ValueError("Usa colores #RRGGBB.")
    return bytes.fromhex(color[1:])


def render(name, hex_color, size, pixel=False):
    color = rgb(hex_color)
    if pixel and (size < 16 or size % 16):
        raise ValueError("El modo pixel requiere un múltiplo de 16.")
    if type(size) is not int or not 8 <= size <= 512:
        raise ValueError("Elige un tamaño de 8 a 512.")
    if pixel:
        small = mask(name, 16, 1)
        alpha = bytes(small[(y*16//size)*16 + x*16//size] for y in range(size) for x in range(size))
    else:
        alpha = mask(name, size, 4)
    data = bytearray(color + b"\x00") * (size*size)
    data[3::4] = alpha
    return data


def png(name, hex_color, size):
    return pixels.png(size, size, render(name, hex_color, size))


STATES = {"normal": "#F0B54A", "hover": "#FFE9AC", "pressed": "#D17D23", "disabled": "#8495A5"}
GUTTER = 2


def sprite(label, rel, size):
    if (not re.fullmatch("[a-z][a-z0-9-]{0,39}", label) or label in NAMES or label == "atlas"
            or gp.RESERVED.match(label)):
        raise ValueError("Usa un nombre nuevo en minúsculas, con guiones y hasta 40 caracteres.")
    path = art.local(rel)
    if path.suffix.lower() != ".png" or not path.is_file() or path.stat().st_size > 4*1024*1024:
        raise ValueError("Selecciona un PNG local de hasta 4 MiB.")
    with path.open("rb") as file:
        w, h, _ = pixels.size(file.read(33))
    if max(w, h) > size:
        raise ValueError("El PNG supera el tamaño de celda. Aumenta --size o exporta a menor escala.")
    fingerprint = art.fingerprint(path)
    w, h, rgba = pixels.load(path)
    if max(w, h) > size or not any(rgba[3::4]) or art.fingerprint(path) != fingerprint:
        raise ValueError("El sprite está vacío o cambió durante la lectura.")
    return w, h, rgba, dict(path=rel, sha256=fingerprint, rights="pending")


def compile_atlas(names, size, pixel, palette, sprites, pixel_studio=None):
    if type(size) is not int or not 16 <= size <= 512 or type(pixel) is not bool or pixel and size % 16:
        raise ValueError("Elige 16..512 px y un múltiplo de 16 en modo pixel.")
    if not isinstance(names, list) or any(n not in NAMES for n in names) or len(set(names)) != len(names):
        raise ValueError("Elige nombres únicos de ui icons --list.")
    if not isinstance(palette, dict) or set(palette) not in ({"normal"}, set(STATES)):
        raise ValueError("Elige un color normal o cuatro estados.")
    if len({rgb(c) for c in palette.values()}) != len(palette):
        raise ValueError("Distingue los colores de los estados.")
    if not isinstance(sprites, dict):
        raise ValueError("Cada sprite requiere un nombre y un PNG.")
    portable, profile = {}, None
    if pixel_studio is not None:
        from . import uiexternal
        manifest = art.local(pixel_studio)
        packet = uiexternal.pixel(manifest)
        portable = {f"sprite-{i:03}": entry for i, entry in enumerate(packet["png"], 1)}
        if set(portable) & set(sprites):
            raise ValueError("Elige nombres diferentes a los sprites numerados de Pixel Studio.")
        profile = dict(path=pixel_studio, sha256=art.fingerprint(manifest))
    total = len(names)*len(palette)+len(sprites)+len(portable)
    pitch = size + 2*GUTTER
    cols = math.ceil(math.sqrt(total))
    if not 1 <= total <= 128 or cols*pitch > 2048:
        raise ValueError("Máximo 128 recortes y 2048 px por lado. Reduce --size o divide el lote.")
    width, height = cols*pitch, math.ceil(total/cols)*pitch
    canvas = bytearray(width*height*4)
    entries, files = {}, {}
    module = ["-- Coordenadas en píxeles. Asigna tu imagen en Studio después de verificar los permisos.", "return {"]

    def pack(key, w, h, data, source):
        i = len(entries)
        x = i % cols * pitch + GUTTER + (size-w)//2
        y = i // cols * pitch + GUTTER + (size-h)//2
        for row in range(h):
            start = ((row+y)*width + x)*4
            canvas[start:start+w*4] = data[row*w*4:(row+1)*w*4]
        file = key + ".png"
        files[file] = pixels.png(w, h, data)
        entries[key] = dict(file=file, sha256=tc.sha(files[file]), source=source,
                            ImageRectOffset=[x, y], ImageRectSize=[w, h])
        module.append(f'\t["{key}"] = {{ offset = Vector2.new({x}, {y}), size = Vector2.new({w}, {h}) }},')

    for name in names:
        for state in STATES:
            if state in palette:
                data = render(name, palette[state], size, pixel)
                pack(name+"."+state, size, size, data, dict(icon=name, state=state, color=palette[state]))
    for name, rel in sorted(sprites.items()):
        pack(name, *sprite(name, rel, size))
    for name, entry in portable.items():
        w, h, data, source = sprite(name, entry["path"], size)
        if source["sha256"] != entry["sha256"]:
            raise ValueError("Cambió el PNG de Pixel Studio.")
        pack(name, w, h, data, source)
    files["atlas.png"] = pixels.png(width, height, canvas)
    files["atlas.luau"] = ("\n".join(module) + "\n}\n").encode()
    inputs = dict(names=names, size=size, pixel=pixel, palette=palette, sprites=sprites, pixel_studio=pixel_studio)
    report = dict(schema=1, inputs=inputs, portable=profile,
                  width=width, height=height, gutter=GUTTER, entries=entries, rights="pending", published=False,
                  sha256=tc.sha(files["atlas.png"]), module_sha256=tc.sha(files["atlas.luau"]))
    return report, files


def verify(directory):
    if not re.fullmatch(r"build/ui/icons/kit-[a-z0-9_-]+", directory):
        raise ValueError("Indica la ruta de salida build/ui/icons/kit-… con /.")
    base = art.local(directory)
    manifest = gp.local(base, "atlas.json")
    if manifest.stat().st_size > 256*1024:
        raise ValueError("Manifiesto excesivo.")
    record = gp.read(manifest)
    expected, files = compile_atlas(**record["inputs"])
    if gp.digest(record) != gp.digest(expected):
        raise ValueError("Cambió una fuente, la paleta o el registro de recortes.")
    for key, content in files.items():
        file = gp.local(base, key)
        if file.stat().st_size != len(content) or file.read_bytes() != content:
            raise ValueError("La exportación cambió · " + key)
    return dict(output=directory, verified=len(expected["entries"]), rights="pending", published=False)


def export(args):
    if args.list:
        return dict(icons=NAMES, states=list(STATES))
    sprites = {}
    for item in args.sprite:
        key, sep, rel = item.partition("=")
        if not sep or key in sprites:
            raise ValueError("Indica cada --sprite nombre=ruta.png una sola vez.")
        sprites[key] = rel
    names = args.names or ([] if sprites or args.pixel_studio else list(NAMES))
    defaults = STATES
    if args.theme:
        from .uispec import THEMES
        if args.theme not in THEMES:
            raise ValueError("Temas disponibles · " + ", ".join(THEMES))
        theme = THEMES[args.theme]
        middle = bytes((x+y)//2 for x, y in zip(rgb(theme["accent"]), rgb(theme["panel"])))
        defaults = dict(normal=theme["accent"], hover=theme["text"], pressed="#"+middle.hex(), disabled=theme["muted"])
    palette = {k: getattr(args, k) or default for k, default in defaults.items() if k == "normal" or args.states}
    if not args.states and any((args.hover, args.pressed, args.disabled)):
        raise ValueError("Activa --states para incluir más colores.")
    report, files = compile_atlas(names, args.size, args.pixel, palette, sprites, args.pixel_studio)
    base = art.local("build/ui/icons")
    base.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base, prefix="kit-"))
    for name, content in files.items():
        tc.write(dest/name, content)
    art.save(dest/"atlas.json", report)
    output = dest.relative_to(tc.ROOT).as_posix()
    return dict(output=output, entries=len(report["entries"]), atlas=output+"/atlas.png",
                manifest=output+"/atlas.json", module=output+"/atlas.luau", sha256=report["sha256"],
                rights="pending", published=False)


def options(cmds):
    p = cmds.add_parser("icons", help="Exportar iconos, sprites locales y atlas para Roblox")
    p.add_argument("names", nargs="*", metavar="ICONO")
    p.add_argument("--list", action="store_true")
    p.add_argument("--size", type=int, default=64)
    p.add_argument("--pixel", action="store_true")
    p.add_argument("--states", action="store_true")
    p.add_argument("--theme", help="Usar la paleta de un tema de interfaz")
    p.add_argument("--pixel-studio", metavar="MANIFEST.json", help="Empaquetar los PNG de portable-v1")
    p.add_argument("--color", dest="normal", metavar="#RRGGBB")
    for flag in ("hover", "pressed", "disabled"):
        p.add_argument("--"+flag, metavar="#RRGGBB")
    p.add_argument("--sprite", action="append", default=[], metavar="NOMBRE=PNG")
    p.set_defaults(handler=lambda args: print(gp.encode(export(args))))
    check = cmds.add_parser("atlas-check", help="Reconstruir y comprobar un atlas y sus recortes")
    check.add_argument("directory", metavar="CARPETA")
    check.set_defaults(handler=lambda args: print(gp.encode(verify(args.directory))))
