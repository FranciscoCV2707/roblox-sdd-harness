"""Índice local de fichas de sonido, música, iconos y tipografías."""
import json
from urllib.parse import urlsplit

from . import catalog

KINDS = {
    "sound": "audio sonido sonidos efectos efecto sfx sounds",
    "music": "audio música canciones banda sonora soundtrack bgm loop bucle fondo",
    "icon": "icono iconos icons interfaz hud gui ui",
    "font": "fuente fuentes tipografía tipografías tipo letra fonts",
}
OFL = "OFL-1.1"

# Fichas públicas, revisadas por paquete. Se conservan enlaces, sin redistribuir sus archivos.
PACKS = (
    ("sound", "cash-typing", "Free Sound Effects Pack", "BlackRibbonStudios",
     "https://blackribbonstudios.itch.io/free-sound-effects",
     "wav typing teclado escribir click caja registradora monedas coin cobro compra glitch éxito alerta"),
    ("sound", "game-effects", "800 Free Game Sound Effects", "untamedpixels",
     "https://untamedpixels.itch.io/gamesoundeffects",
     "wav pasos footsteps ambiente botones ui menú alertas monedas puertas máquinas maquinaria sci-fi"),
    ("music", "saucer-lane", "Saucer Lane", "sheetwise",
     "https://sheetwise.itch.io/saucer-lane-cafe-bgm-loops",
     "wav ogg ambiente ciber café cafetería tycoon jazz piano tienda inventario tranquila relajada"),
    ("music", "byte-lanterns", "Byte Lanterns", "sheetwise",
     "https://sheetwise.itch.io/byte-lanterns-chiptune-loops",
     "wav ogg chiptune retro consola 8bit arcade"),
    ("music", "soft-rooms", "Soft Rooms", "sheetwise",
     "https://sheetwise.itch.io/soft-rooms-bgm-loops", "wav ogg ambiente chill calma tranquila relajada"),
    ("music", "rpg-16bit", "High Quality 16-bit RPG Music", "HydroGene",
     "https://hydrogene.itch.io/high-quality-16-bit-music", "wav ogg mp3 retro aventura snes 16bit"),
    ("icon", "pixel-ui", "Pixel UI Icons", "VerzatileDev",
     "https://verzatiledev.itch.io/pixel-ui-icons", "png pixel art sprite retro spritesheet menú"),
    ("icon", "rounded", "Game Icon Pack", "Nieobie",
     "https://nieobie.itch.io/free-icons", "png svg redondos redondeados blanco negro menú"),
    ("font", "public-pixel", "Public Pixel", "GGBotNet",
     "https://ggbot.itch.io/public-pixel-font",
     "ttf píxel retro monoespaciada consola terminal español acentos arcade 8x8 monospace"),
    ("font", "hearthmark", "Hearthmark 5x7", "Cole Foster",
     "https://colefoster.itch.io/hearthmark-5x7-font",
     "ttf bmfont bitmap pixel retro español acentos latin ui pequeña diálogos"),
)
FONTS = (
    ("jetbrains-mono", "JetBrains Mono", "The JetBrains Mono Project Authors",
     "https://github.com/JetBrains/JetBrainsMono", "OFL.txt", "monoespaciada código consola terminal monospace"),
    ("inter", "Inter", "The Inter Project Authors",
     "https://github.com/rsms/inter", "LICENSE.txt", "interfaz ui menú hud pantalla sans serif"),
)


def _row(kind, key, name, author, url, tags, license_id, evidence):
    return dict(id=f"{kind}-{key}", kind=kind, name=name, author=author, source=url, evidence=evidence,
                provider=urlsplit(url).hostname, license=license_id, low_poly=None, method="manual",
                tags=f"{kind} {KINDS[kind]} {tags} {author}", reviewed="2026-12-22")


def entries():
    """Solo candidatos CC0 para compartir con assets search."""
    for kind, key, name, author, url, tags in PACKS:
        yield _row(kind, key, name, author, url, tags, catalog.CC0, url)


def _fonts():
    for key, name, author, url, license_file, tags in FONTS:
        row = _row("font", key, name, author, url, tags, OFL, f"{url}/blob/master/{license_file}")
        row["notice"] = ("Revisión manual OFL 1.1. Conserva el aviso de copyright y la licencia al "
                         "redistribuir la fuente. Revisa los nombres reservados antes de modificarla.")
        yield row


def search(query, kind=None, limit=8, allow_ofl=False):
    if kind is not None and kind not in KINDS:
        raise ValueError("Categoría multimedia desconocida.")
    if not 1 <= limit <= 50:
        raise ValueError("El límite va de 1 a 50.")
    terms = catalog.words(query)
    candidates = [r for r in entries() if r["license"] == catalog.CC0]
    if allow_ofl and kind in (None, "font"):
        candidates.extend(_fonts())
    results = []
    for row in candidates:
        if kind and kind != row["kind"]:
            continue
        title = catalog.words(row["id"] + " " + row["name"])
        score = 3 * len(terms & title) + len(terms & catalog.words(row["tags"]))
        if score or not terms:
            results.append((-score, row["id"], row))
    return [row for _, _, row in sorted(results)[:limit]]


def run(args):
    matches = search(args.query, args.kind, args.limit, args.allow_ofl)
    report = dict(matches=matches, offline=True, review_required=True,
                  licenses=[catalog.CC0, OFL] if args.allow_ofl and args.kind in (None, "font") else [catalog.CC0])
    print(json.dumps(report, ensure_ascii=False, indent=2))


def register(sub):
    actions = sub.add_parser("media", help="Buscar audio, iconos y fuentes").add_subparsers(required=True)
    p = actions.add_parser("search", help="Consultar fichas locales de recursos multimedia")
    p.add_argument("query", nargs="?", default="", help="Términos en español o inglés")
    p.add_argument("--kind", choices=tuple(KINDS), help="Limitar la categoría")
    p.add_argument("--limit", type=int, default=8, help="Máximo de resultados, de 1 a 50")
    p.add_argument("--allow-ofl", action="store_true", help="Mostrar también fuentes OFL para revisión")
    p.set_defaults(handler=run)
