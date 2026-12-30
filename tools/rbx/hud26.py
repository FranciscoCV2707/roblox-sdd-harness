"""HUD jugable. Las plantillas de rectángulos alimentan tanto la prueba como el cliente."""
from itertools import combinations
from statistics import median
import re

from . import worldart


# Áreas útiles de ScreenGui, después de los insets de Roblox.
SCREENS = ((304, 512), (320, 568), (344, 700), (390, 844), (430, 900),
           (568, 260), (640, 294), (740, 320), (800, 340), (844, 390),
           (768, 1024), (1024, 672), (1366, 720), (1440, 840), (1920, 1080))
REGIONS = ("menu", "objective", "counter", "detail", "track")
# Nombre, tinta, acento, radio, divisiones de la escala de progreso, tipografía del objetivo.
THEMES = {
    "restaurant": ("Comanda de mercado", "2A1A18", "FFD896", 9, 4, "BuilderSansBold"),
    "tycoon": ("Consola de producción", "081C29", "7EEED9", 4, 10, "GothamBold"),
    "horror": ("Radio de extracción", "191A1F", "FFBC87", 2, 3, "GothamBlack"),
    "race": ("Cronómetro de pista", "101B30", "DEFA71", 12, 8, "GothamBlack"),
    "combat": ("Visor táctico", "211827", "FFCFB5", 3, 5, "BuilderSansBold"),
    "story": ("Diario de viaje", "142622", "F5E3AB", 8, 1, "BuilderSansBold"),
    "explore": ("Cuaderno de campo", "102727", "9BF4CC", 7, 6, "GothamBold"),
}
# El sitio del mando, la dirección de lectura, el orden y el eje cambian entre propuestas.
VARIANTS = {
    "a": ("Bitácora lateral", 0, 382, "Left", "FFF1BE", 48),
    "b": ("Marcador central", .5, 528, "Center", "FFCF7B", 50),
    "c": ("Radar vertical", 1, 414, "Right", "A2F1FF", 52),
    "d": ("Titular de misión", .25, 454, "Left", "FFD7C4", 52),
    "e": ("Agenda de turno", .75, 474, "Right", "F6E38F", 48),
    "f": ("Pulsera de campo", .375, 398, "Center", "B3F5D3", 50),
}


def _mix(a, b, share):
    return "".join(f"{round(int(a[i:i+2], 16)*(1-share)+int(b[i:i+2], 16)*share):02X}"
                   for i in (0, 2, 4))


def _identity(spec):
    venue = spec.get("venue")
    if venue in ("restaurant", "tycoon", "horror"):
        return venue
    genre = str(spec.get("genre", "")).lower()
    kinds = {g.get("kind") for g in spec.get("goals", [])}
    for key, words, modes in (
        ("horror", ("terror", "horror", "survival"), {"stealth", "survive"}),
        ("race", ("race", "racing", "carrera", "vehículo"), {"race", "drive"}),
        ("combat", ("combat", "lucha", "acción", "shooter"), {"combat"}),
        ("story", ("narrativ", "historia", "story", "novela"), {"dialogue"}),
    ):
        if any(word in genre for word in words) or kinds and kinds <= modes:
            return key
    return "explore"


def _ratio(layout):
    # Las placas dejan pasar 4% del mundo. Probar también sobre una escena blanca.
    back = _mix(layout["ink"], "FFFFFF", .04)
    return min(worldart.contrast(back, color) for color in (layout["accent"], "FFF9F0"))


def _shapes(slot, tap, height, strip):
    # X negativa parte del borde derecho. Ancho negativo relativo al ancho útil.
    right, vertical, flip = slot in "bce", slot in "cf", slot in "cef"
    left, end = (0, tap+6) if right else (tap+6, 0)
    body = height if strip else height - (30 if height >= 95 else 26)
    menu = (-tap if right else 0, (body-tap)//2, tap, tap)
    plate = (left, 0, -left-end, body)
    edge = 10 if vertical else 7
    x, dx = left+edge, -left-end-2*edge
    if strip:
        aside = 186
        goal = (x, 2, dx-aside-6, body-8)
        counter = (-end-edge-aside, 31 if flip else 1, aside, 17)
        detail = (-end-edge-aside, 1 if flip else 19, aside, 29)
    else:
        label = body-22
        goal = (x, 19 if flip else 2, dx, label)
        counter = (x, 1 if flip else label+2, dx, 17)
        detail = (0, body+2, -1, height-body-2)
    if vertical:
        track = ((-end-6) if right else (left+3), 4, 3, body-8)
    else:
        track = (x, body-3, dx, 3)
    return plate, (menu, goal, counter, detail, track)


def _design(slot, spec):
    name, anchor, width, align, tint, tap = VARIANTS[slot]
    key = _identity(spec)
    identity, ink, color, radius, segments, font = THEMES[key]
    plate, rects = _shapes(slot, tap+4, 98, False)
    base = dict(slot=slot, name=name, anchor=anchor, width=width, height=98, align=align, tap=tap,
                font=font, ink=ink, accent=_mix(color, tint, .23), radius=radius, segments=segments,
                rects=rects, plate=plate, identity=identity, material=key)
    palette = spec.get("palette", {})
    custom = palette.get("secondary" if slot == "b" else "accent")
    if custom is not None:
        if not isinstance(custom, str) or not re.fullmatch("[A-Fa-f0-9]{6}", custom):
            raise ValueError("Color de interfaz inválido.")
        option = dict(base, accent=_mix(base["accent"], custom, .32))
        if _ratio(option) >= 7:
            base = option
    return base


LAYOUTS = {slot: _design(slot, {}) for slot in VARIANTS}


def theme(slot, spec):
    return _design(slot, spec)


def _modes(layout, family):
    slot, tap = layout["slot"], layout["tap"]
    for name, width, height in (
        ("landscape", 462 + layout["width"]//7, 52),
        ("portrait", 320 + layout["width"]//8, 80 if family == "venue" else 95),
        ("wide", layout["width"], layout["height"]),
    ):
        if name == "wide":
            plate, rects = layout["plate"], layout["rects"]
        else:
            plate, rects = _shapes(slot, tap, height, name == "landscape")
        yield name, width, height, plate, rects


def _intersects(first, second):
    x, y, dx, dy = first
    a, b, da, db = second
    return x < a+da and a < x+dx and y < b+db and b < y+dy


def _controls(family, spec, w, h):
    if family == "campaign":
        # La baliza se proyecta en el mundo. Se incluye su área, no se inventa su posición.
        return {}, 112*25
    restaurant = spec.get("venue", "restaurant") == "restaurant"
    buttons = dict(camera=(w//2 - (87 if restaurant else 41), h-60, 82, 44))
    if restaurant:
        buttons["tables"] = (w//2+1, h-60, 86, 44)
    return buttons, sum(dx*dy for _, _, dx, dy in buttons.values())


def _sample(layout, family, spec, w, h):
    mode = "landscape" if h <= 460 and w >= 500 else "portrait" if w <= 460 else "wide"
    _, limit, height, _, rects = next(m for m in _modes(layout, family) if m[0] == mode)
    controls, extra = _controls(family, spec, w, h)
    width = min(w-16, limit, max(272, int((w*h*.195-extra)/height)))
    anchor = layout["anchor"]
    x0 = int((w-width)*anchor + 8-16*anchor + .5)
    resolved = {k: (x if x >= 0 else width+x, y, dx if dx > 0 else width+dx, dy)
                for k, (x, y, dx, dy) in zip(REGIONS, rects)}
    if len(resolved) != len(REGIONS):
        raise ValueError("Faltan regiones del HUD.")
    clipped = sum(x < 0 or y < 0 or dx <= 0 or dy <= 0 or x+dx > width or y+dy > height
                  for x, y, dx, dy in resolved.values())
    screen = [(x+x0, y+8, dx, dy) for x, y, dx, dy in resolved.values()] + list(controls.values())
    clipped += sum(x < 0 or y < 0 or x+dx > w or y+dy > h for x, y, dx, dy in screen)
    overlaps = sum(_intersects(a, b) for a, b in combinations(screen, 2))
    # Reservar ambas esquinas inferiores a movimiento/salto.
    side, depth = min(128, w//5), min(148, h//3)
    reserved = ((0, h-depth, side, depth), (w-side, h-depth, side, depth))
    thumb_conflicts = sum(_intersects(r, zone) for r in screen for zone in reserved)
    if not all(44 <= size <= 56 for size in resolved["menu"][2:]):
        raise ValueError("Objetivo táctil fuera del intervalo de 44 a 56 px.")
    return dict(w=w, h=h, mode=mode, panel=(x0, 8, width, height), rects=resolved,
                overlaps=overlaps, clipped=clipped, thumb_conflicts=thumb_conflicts,
                controls=controls, reserved=reserved, coverage_pct=round(100*(width*height+extra)/(w*h), 2))


def report(layout, spec, family=None):
    family = family or ("venue" if spec.get("venue") else "campaign")
    rows = [_sample(layout, family, spec, w, h) for w, h in SCREENS]
    coverage = [r["coverage_pct"] for r in rows]
    mobile = [r["coverage_pct"] for r in rows if r["mode"] != "wide"]
    buttons = [r["rects"]["menu"][2] for r in rows]
    ratio = _ratio(layout)
    defects = {key:sum(r[key] for r in rows) for key in ("overlaps", "clipped", "thumb_conflicts")}
    if any(defects.values()):
        raise ValueError(f"HUD con regiones superpuestas, recortes o invasión de zonas táctiles · {defects}")
    if ratio < 4.5 or max(coverage) > 20 or median(mobile) > 15:
        raise ValueError("El HUD supera el presupuesto de ocupación o no alcanza el contraste mínimo.")
    longest = max((len(g["label"]) + 16 for g in spec.get("goals", [])), default=48)
    # Dos o tres líneas a 13 px. Es una estimación, TextFits se mide aparte en el cliente.
    for row in rows:
        _, _, width, height = row["rects"]["objective"]
        row["capacity"] = int(width/(13*.56)) * max(1, int(height/(13*1.1)))
    fit = sum(min(1, r["capacity"]/longest) for r in rows)/len(rows)
    localized = sum(min(1, r["capacity"]/(1.35*longest)) for r in rows)/len(rows)
    average = sum(coverage)/len(rows)
    score = round(25*fit + 15*localized + 35*(1-average/100) + 25*min(1, ratio/12), 2)
    return dict(name=layout["name"], score=score, viewports=rows,
                metrics=dict(screens=len(rows), min_contrast=round(ratio, 2), tap_px=min(buttons),
                             max_tap_px=max(buttons), peak_coverage_pct=max(coverage),
                             phone_median_pct=round(median(mobile), 2), phone_peak_pct=max(mobile),
                             identity=layout["identity"], model="static_rectangles", **defects,
                             label_fit_pct=round(fit*100, 2), localized_fit_pct=round(localized*100, 2),
                             studio="pending"),
                reasons=[layout["identity"] + f" · Ajuste estimado del objetivo a 13 px de {fit:.0%}.",
                         f"Ocupación media de {average:.1f}% en {len(rows)} áreas útiles.",
                         f"Contraste mínimo estimado de {ratio:.1f} a 1. Texto completo en el diario."])


def _position(obj, rect):
    x, y, w, h = rect
    return (f"{obj}.Position = UDim2.new({int(x < 0)}, {x}, 0, {y})\n"
            f"{obj}.Size = UDim2.new({int(w < 0)}, {w}, 0, {h})\n")


def layout(family, slot, style):
    """Una conexión por HUD. Reubicar las piezas al rotar, sin recrear controles ni eventos."""
    venue = family == "venue"
    button, goal, total, detail = ("menu", "title", "counter", "hint") if venue else (
        "open", "goalText", "header", "notice")
    extra = "(if restaurant then 7392 else 3608)" if venue else "2800"
    anchor, radius = style["anchor"], style["radius"]
    result = f'''gui:SetAttribute("Interface17", "{slot}")
gui:SetAttribute("HudIdentity", "{style['identity']}")
gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
gui.ClipToDeviceSafeArea = true
panel.AnchorPoint = Vector2.new({anchor}, 0)
panel.Position = UDim2.new({anchor}, {int(8-16*anchor)}, 0, 8)
panel.BackgroundTransparency = 1
panel.BorderSizePixel = 0
local plate = Instance.new("Frame")
plate.Name, plate.BackgroundColor3, plate.BorderSizePixel = "Readout", ink, 0
plate.BackgroundTransparency, plate.Parent = 0.04, panel
Instance.new("UICorner", plate).CornerRadius = UDim.new(0, {radius})
{goal}.Font = Enum.Font.{style['font']}
{total}.TextColor3 = accent
{detail}.BackgroundColor3 = ink
Instance.new("UICorner", {detail}).CornerRadius = UDim.new(0, {min(radius, 6)})
{button}.TextColor3, {button}.BackgroundColor3 = ink, accent
{button}.TextScaled, {button}.TextWrapped, {button}.Selectable = true, true, true
{button}.Font = Enum.Font.BuilderSansBold
local buttonText = Instance.new("UITextSizeConstraint", {button})
buttonText.MinTextSize, buttonText.MaxTextSize = 12, 14
local function checkText26()
    gui:SetAttribute("ObjectiveFits", {goal}.TextFits)
    gui:SetAttribute("DetailFits", {detail}.TextFits)
end
'''
    if style["material"] in ("tycoon", "horror", "race"):
        result += f"{total}.Font = Enum.Font.Code\n"
    for item in (goal, total, detail):
        result += f"{item}.TextXAlignment = Enum.TextXAlignment.{style['align']}\n{item}.ZIndex = 2\n"
    result += "track.ZIndex, fill.ZIndex = 3, 3\n"
    if slot == "c":
        result += "fill.AnchorPoint = Vector2.new(0, 1)\nfill.Position = UDim2.fromScale(0, 1)\n"
    if slot == "e":
        result += "fill.AnchorPoint = Vector2.new(1, 0)\nfill.Position = UDim2.fromScale(1, 0)\n"
    if style["segments"] > 1:
        vertical = slot in ("c", "f")
        segment = "UDim2.new(1,0,0,1)" if vertical else "UDim2.new(0,1,1,0)"
        direction = "0, n / divisions" if vertical else "n / divisions, 0"
        result += f'''local divisions = {style["segments"]}
for n = 1, divisions-1 do
    local mark = Instance.new("Frame")
    mark.Name, mark.BackgroundColor3, mark.BorderSizePixel = "Tick", ink, 0
    mark.Size = {segment}
    mark.Position = UDim2.fromScale({direction})
    mark.ZIndex, mark.Parent = 4, track
end
'''
    result += '''local function reflow26()
    local w, h = gui.AbsoluteSize.X, gui.AbsoluteSize.Y
    if w < 1 or h < 1 then return end
'''
    for mode, limit, height, plate, rects in _modes(style, family):
        result += {"landscape": "    if h <= 460 and w >= 500 then\n",
                   "portrait": "    elseif w <= 460 then\n", "wide": "    else\n"}[mode]
        # Límites de la superficie, incluyendo los botones nativos o la baliza.
        result += f'''        local cap = math.floor((w*h*0.195 - {extra})/{height})
        panel.Size = UDim2.fromOffset(math.min(w-16, {limit}, math.max(272, cap)), {height})
        {detail}.BackgroundTransparency = {1 if mode == "landscape" else .04}
'''
        positions = _position("plate", plate)
        for obj, rect in zip((button, goal, total, detail, "track"), rects):
            positions += _position(obj, rect)
        result += "".join("        "+line+"\n" for line in positions.splitlines())
    result += f'''    end
    checkText26()
end
reflow26()
local resized26 = gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(reflow26)
local titleFits26 = {goal}:GetPropertyChangedSignal("TextFits"):Connect(checkText26)
local hintFits26 = {detail}:GetPropertyChangedSignal("TextFits"):Connect(checkText26)
script.Destroying:Connect(function()
    resized26:Disconnect()
    titleFits26:Disconnect()
    hintFits26:Disconnect()
end)
'''
    return result
