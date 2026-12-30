"""Dirección visual local para GameUI. Solo se emiten colores y trazos numéricos propios."""
import re

from . import look26, uidirection, uiqa


# Material o motivo, señales, superficie, acento y rasgos tipográficos. La familia
# elegida sigue controlando la navegación, los detalles de cada fila y los layouts.
LOOKS = (
    ("paper", r"acuarelas?|watercolou?rs?|papel|pergamino|parchment|manuscrito|grabado|medieval",
     "#F4E7CE", "#913E2F", "Antique", 3, 11, 1, 160, "regular"),
    ("signal", r"neon|ciberpunk|cyberpunk|terminal|hologra\w*|synthwave|circuitos?|electronic[ao]",
     "#10112B", "#61FFE1", "Code", 2, 6, 2, 70, "compact"),
    ("pixel", r"pixel\w*|8 bits?|16 bits?|retro|voxel\w*",
     "#241840", "#FFA8CE", "Code", 0, 8, 3, 0, "compact"),
    ("forge", r"industrial|acero|metal\w*|steel|hierro|oxid\w*|rust\w*|maquin\w*|steampunk",
     "#202932", "#FFC56A", "Gotham", 2, 9, 2, 90, "compact"),
    ("canopy", r"bosques?|forest\w*|selva|jungle|hojas?|flor\w*|botanic\w*|naturaleza|jardin\w*",
     "#132F28", "#C4EF81", "Antique", 12, 10, 1, 170, "regular"),
    ("tide", r"marin\w*|maritim\w*|ocean\w*|mar|agua|olas?|coral\w*|sea|playa|costero|submarin\w*",
     "#092E48", "#70ECDD", "BuilderSans", 16, 9, 1, 160, "regular"),
    ("stars", r"cosmic\w*|estrellas?|stars?|espac\w*|space|orbit\w*|astral|galaxi\w*|sci fi|futur\w*",
     "#191F45", "#AFDAFF", "SciFi", 5, 8, 1, 130, "regular"),
    ("gothic", r"horror|terror|embrujad\w*|fantasmas?|gothic|gotic\w*|sombr[iy]\w*",
     "#251A29", "#FFA186", "Antique", 1, 12, 1, 180, "regular"),
    ("toy", r"pastel\w*|juguetes?|plastilina|dulces?|caramelos?|candy|cartoon|kawaii|comic|caricatur\w*",
     "#FFF0E8", "#9C3865", "Cartoon", 18, 12, 2, 180, "roomy"),
    ("plain", r"minimal\w*|sobri\w*|limpi[oa]|monocrom\w*|monochrome|flat",
     "#F2F5F6", "#214B66", "Gotham", 6, 9, 0, 100, "regular"),
)

# Trazos (x, y, ancho, alto, grados) a escala nativa de 64 × 18. Las dos
# representaciones usan exactamente las mismas piezas. Sin IDs ni descargas.
MARKS = {
    "paper": [(2, 4, 35, 1, 0), (2, 8, 27, 1, 0), (2, 12, 19, 1, 0),
              (37, 8, 21, 2, -36), (46, 4, 12, 5, -36)],
    "signal": [(1, 4, 20, 2, 0), (18, 8, 13, 2, 45), (28, 12, 11, 2, 0),
               (37, 8, 13, 2, -45), (47, 4, 15, 2, 0), (1, 2, 6, 6, 0), (56, 2, 6, 6, 0)],
    "pixel": [(5+4*i, 3+3*j, 4, 3, 0) for j, row in enumerate(("01010", "11111", "01110", "00100"))
              for i, bit in enumerate(row) if bit == "1"] + [(31, 8, 30, 3, 0)],
    "forge": [(4+8*i, 3, 5, 12, 22) for i in range(5)] + [(48, 5, 13, 2, 0), (48, 11, 13, 2, 0)],
    "canopy": [(x, 9, 2, 8, 0) for x in (13, 31, 49)] +
              [(x+d, y, 9, 3, -40 if d < 0 else 40) for x in (10, 28, 46)
               for y in (4, 9) for d in (-3, 3)],
    "tide": [(2+10*i, y, 11, 2, 25 if i % 2 else -25) for i in range(6) for y in (5, 11)],
    "stars": [(31, 1, 2, 16, 0), (24, 8, 16, 2, 0), (26, 8, 12, 2, 45), (26, 8, 12, 2, -45),
              (8, 6, 4, 4, 45), (51, 8, 3, 3, 45)],
    "gothic": [(4, 8, 15, 1, 0), (45, 8, 15, 1, 0), (27, 4, 10, 10, 45),
               (21, 6, 2, 6, 0), (41, 6, 2, 6, 0)],
    "toy": [(x, y, 6, 6, 45) for x, y in ((12, 7), (28, 3), (44, 7))],
    "plain": [(4, 8, 34, 2, 0), (42, 8, 16, 2, 0)],
}

SWATCHES = {
    "black negro negra": "#101116", "blanco blanca white nieve": "#F8F9FB",
    "oro gold dorado dorada": "#FFCF56", "cobre copper": "#D18A51", "ambar amber": "#FFB12C",
    "ocre ochre": "#B77A24", "rojo roja carmesi red crimson": "#D83144",
    "naranja orange": "#FF8226", "amarillo amarilla yellow": "#FFE765",
    "verde green esmeralda": "#34C878", "menta mint": "#88E7BC", "lima lime": "#B2FC54",
    "turquesa teal turquoise": "#26CABC", "cian cyan": "#48E7FF", "azul blue": "#317BF2",
    "marino navy": "#13284B", "indigo": "#5641AA", "magenta fucsia": "#F442BB",
    "lila lavender lavanda": "#BB9EF8", "morado morada violeta purple": "#8B4DDC",
    "rosa pink": "#FF87B8", "crema cream marfil ivory": "#FFF5D7", "gris gray grey": "#818993",
}
COLORS = {word: value for words, value in SWATCHES.items() for word in words.split()}
COLOR = re.compile(r"#[a-f0-9]{6}(?!\w)|\b(" + "|".join(COLORS) + r")s?\b")


def _colors(text):
    explicit, loose = {}, []
    text = text.replace("azul marino", "navy").replace("navy blue", "navy")
    for match in COLOR.finditer(text):
        value = COLORS.get(match[1], match[0].upper())
        before = text[max(0, match.start()-35):match.start()]
        if re.search(r"\b(?:panel|fondo|base|background|surface|sobre)\W*(?:de |color )?$", before):
            explicit["panel"] = value
        elif re.search(r"\b(?:acentos?|accent|detalles?|botones?)\W*(?:de |color )?$", before):
            explicit["accent"] = value
        else:
            loose.append(value)
    if len(loose) > 1 or "accent" in explicit:
        if "panel" not in explicit and loose:
            explicit["panel"] = loose.pop(0)
    if loose:
        neutral = loose[0] in (COLORS["black"], COLORS["white"])
        key = "panel" if neutral and "panel" not in explicit else "accent"
        explicit.setdefault(key, loose[0])
    return explicit


def _palette(panel, accent, mode):
    base, color = uiqa.rgb(panel), uiqa.rgb(accent)
    dark = mode == "dark" if mode else uiqa.luminance(base) < .18
    paper, ink = ((6, 9, 16), (252, 253, 255)) if dark else ((255, 253, 248), (16, 18, 24))
    surface = look26._readable(base, ink, paper, 9)
    accent = look26._readable(color, surface, ink, 5)
    muted = look26._readable(uiqa.mix(surface, ink, .68), surface, ink, 5)
    label = max(((0, 0, 0), (255, 255, 255)), key=lambda c: uiqa.contrast(c, accent))
    return {key: look26._hex(value) for key, value in dict(
        bg=uiqa.mix(surface, (0, 0, 0), .65), panel=surface, text=ink,
        muted=muted, accent=accent, onAccent=label).items()}


def apply(spec, art):
    """Solo modificar el estilo de una especificación local, sin insertar prosa del plan."""
    if not isinstance(art, str) or len(art) > 3000:
        raise ValueError("Usa una dirección de arte de hasta 3000 caracteres.")
    text = uidirection.normalize(art).replace("sin remates", "sans serif")
    style, base = spec["style"], spec["theme"]
    panel, accent = base["panel"], base["accent"]
    reduced = re.search(r"\b(?:sin animacion\w*|sin movimiento|movimiento reducido|reduced motion|no motion)\b", text)
    text = re.sub(r"\b(?:sin|evita|excepto|without|no usar)\s+(?:el |la )?\w+(?: (?:ni|or) \w+)*", "", text)
    # Combinar medio y motivo. Un bosque en acuarela conserva el papel y recibe
    # el emblema y el acento del bosque. La costa usa la misma tinta con olas.
    text = text.replace("azul marino", "navy")
    matches = [row for row in LOOKS if re.search(r"\b(?:" + row[1] + r")\b", text)]
    motif = None
    if matches:
        material = matches[0]
        subject = next((row for row in matches if row[0] in ("canopy", "tide", "stars", "gothic")), material)
        motif, panel, accent = subject[0], material[2], subject[3]
        style.update(zip(uidirection.FIELDS, material[4:]))
    for pattern, font in ((r"monoespaciad\w*|monospace|typewriter", "Code"),
                          (r"sans serif", "BuilderSans"),
                          (r"serif|con remates", "Antique")):
        if re.search(r"\b(?:" + pattern + r")\b", text):
            style["font"] = font
            break
    if reduced:
        style["motion"] = 0
    if re.search(r"\b(?:angular\w*|rect[oa]s?|cuadrad[oa]s?|square|sharp)\b", text):
        style["radius"] = 0
    elif re.search(r"\b(?:redondead\w*|rounded|round|curv\w*)\b", text):
        style["radius"] = 16
    if re.search(r"\b(?:compact[oa]?|dens[oa])\b", text):
        style.update(density="compact", gap=6)
    tone = re.search(r"\b(oscur[oa]|dark|nocturn[oa]|night|clar[oa]|light|diurn[oa])\b", text)
    mode = ("dark" if tone[0].startswith(("oscur", "dark", "nocturn", "night")) else "light") if tone else None
    colors = _colors(text)
    if motif or colors or mode:
        spec["theme"] = _palette(colors.get("panel", panel), colors.get("accent", accent), mode)
    return motif
