"""Distribuciones de la interfaz activa. El análisis usa la misma geometría que Luau."""
from itertools import combinations
import re

from . import gameplan as gp, worldart, worldkit

FILES = {"venue": "src/client/Interface.client.luau", "campaign": "src/client/HUD.client.luau"}
# Las medidas se toman en el área de ScreenGui, después de los márgenes de Roblox.
SCREENS = ((304, 512), (344, 700), (568, 260), (800, 340), (1024, 672), (1440, 840))
# x negativa desde el borde derecho. Ancho negativo relativo al ancho del panel.
# Orden de los rectángulos: menú, objetivo, caja, pista, progreso.
LAYOUTS = {
    "a": dict(name="Bitácora lateral", anchor=0, width=374, height=111, align="Left",
              font="BuilderSansBold", ink="132B2C", accent="95F6BC", radius=10,
              rects=((10, 8, 58, 52), (78, 5, -90, 32), (78, 38, -90, 23),
                     (12, 74, -24, 30), (12, 65, -24, 4))),
    "b": dict(name="Marcador central", anchor=0.5, width=554, height=100, align="Center",
              font="GothamBold", ink="25203D", accent="FFCF7B", radius=19,
              rects=((-68, 20, 58, 56), (12, 6, -88, 32), (12, 45, -88, 19),
                     (12, 65, -88, 30), (12, 39, -88, 4))),
    "c": dict(name="Radar vertical", anchor=1, width=409, height=103, align="Right",
              font="Code", ink="112239", accent="6CE1FF", radius=4,
              rects=((-67, 9, 58, 52), (22, 29, -98, 32), (22, 5, -98, 23),
                     (22, 65, -34, 30), (9, 9, 5, 85))),
    "d": dict(name="Titular de misión", anchor=0.25, width=438, height=106, align="Left",
              font="GothamBlack", ink="311728", accent="FFDFBB", radius=8,
              rects=((12, 46, 58, 52), (12, 3, -24, 32), (78, 44, -90, 20),
                     (78, 66, -90, 32), (12, 37, -24, 4))),
    "e": dict(name="Agenda de turno", anchor=0.75, width=452, height=99, align="Right",
              font="BuilderSansBold", ink="101D2C", accent="F6E38F", radius=13,
              rects=((-66, 40, 56, 50), (10, 2, -20, 30), (10, 39, -84, 20),
                     (10, 62, -84, 30), (10, 33, -20, 4))),
    "f": dict(name="Pulsera de campo", anchor=0.375, width=398, height=103, align="Center",
              font="GothamBold", ink="21243A", accent="B3F5D3", radius=6,
              rects=((10, 10, 58, 52), (76, 27, -102, 34), (76, 4, -102, 21),
                     (10, 66, -36, 29), (-15, 8, 6, 86))),
}


def _theme(slot, spec):
    # Cada alternativa mezcla un color del mapa con su propio acento. La tinta
    # y las formas se conservan si el mapa cambia al fusionar las propuestas.
    base = LAYOUTS[slot]
    key = "secondary" if slot == "b" else "accent"
    color = spec.get("palette", {}).get(key)
    if color is None:
        return base
    if not isinstance(color, str) or not re.fullmatch("[A-Fa-f0-9]{6}", color):
        raise ValueError("Color de interfaz inválido.")
    def mix(i):
        fixed = int(base["accent"][i:i+2], 16)
        user = int(color[i:i+2], 16)
        return round((2*fixed + user) / 3)
    accent = "".join(f"{mix(i):02X}" for i in (0, 2, 4))
    return dict(base, accent=accent) if worldart.contrast(base["ink"], accent) >= 7 else base


def _report(layout, spec):
    sizes, capacity = [], []
    for w, h in SCREENS:
        width, height = min(w - 16, layout["width"]), layout["height"]
        rects = [(x if x >= 0 else width+x, y, dx if dx > 0 else width+dx, dy)
                 for x, y, dx, dy in layout["rects"]]
        for x, y, dx, dy in rects:
            if x < 0 or y < 0 or dx <= 0 or dy <= 0 or x+dx > width or y+dy > height:
                raise ValueError("Una región del HUD sale de su marco.")
        for (x, y, dx, dy), (a, b, da, db) in combinations(rects, 2):
            if x < a+da and a < x+dx and y < b+db and b < y+dy:
                raise ValueError("Controles del HUD superpuestos.")
        sizes.append(width * height / (w*h))
        # Capacidad aproximada a 13 px con dos líneas y ancho medio 0.56 em.
        capacity.append(int(rects[1][2] / (13*.56)) * 2)
    tap = min(layout["rects"][0][2:])
    ratio = min(worldart.contrast(layout["ink"], color) for color in (layout["accent"], "FFF9F0"))
    if tap < 44 or ratio < 4.5:
        raise ValueError("Contraste o área táctil insuficientes.")
    longest = max((len(g["label"]) + 16 for g in spec.get("goals", [])), default=48)
    fit = sum(min(1, n / longest) for n in capacity) / len(capacity)
    # 40 puntos para texto, 35 para área libre del juego, 25 para contraste.
    score = round(40*fit + 35*(1-sum(sizes)/len(sizes)) + 25*min(1, ratio/12), 2)
    return dict(name=layout["name"], score=score, metrics=dict(screens=len(SCREENS),
                min_contrast=round(ratio, 2), tap_px=tap, peak_coverage_pct=round(max(sizes)*100, 2),
                label_fit_pct=round(fit*100, 2), studio="pending"),
                reasons=[f"Objetivo a 13 px con ajuste estimado de {fit:.0%}.",
                         f"Ocupación media del HUD de {sum(sizes)/len(sizes):.1%} en seis áreas útiles.",
                         f"Contraste de texto y acento sobre fondo de al menos {ratio:.1f} a 1."])


def _section(source, start, end, replacement):
    if source.count(start) != 1 or source.count(end) != 1 or source.index(end) <= source.index(start):
        raise ValueError("La plantilla del HUD ha cambiado. Revisa las anclas de la variante.")
    return source[:source.index(start)] + replacement + "\n" + source[source.index(end):]


def _once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Falta una instrucción única en la plantilla del HUD.")
    return source.replace(old, new)


def _position(obj, rect):
    x, y, w, h = rect
    return (f"{obj}.Position = UDim2.new({int(x < 0)}, {x}, 0, {y})\n"
            f"{obj}.Size = UDim2.new({int(w < 0)}, {w}, 0, {h})\n")


def _layout(family, slot, style):
    venue = family == "venue"
    button, goal, total, detail = ("menu", "title", "counter", "hint") if venue else (
        "open", "goalText", "header", "notice")
    x, radius = style["anchor"], style["radius"]
    result = f'''gui:SetAttribute("Interface17", "{slot}")
panel.AnchorPoint = Vector2.new({x}, 0)
panel.Position = UDim2.new({x}, {int(8-16*x)}, 0, 8)
panel.Size = UDim2.new(1, -16, 0, {style["height"]})
panel.BackgroundTransparency = 0
panel.BorderSizePixel = 0
Instance.new("UISizeConstraint", panel).MaxSize = Vector2.new({style["width"]}, {style["height"]})
Instance.new("UICorner", panel).CornerRadius = UDim.new(0, {radius})
local rim = Instance.new("UIStroke", panel)
rim.Color, rim.Transparency, rim.Thickness = accent, 0.48, 1
{goal}.Font = Enum.Font.{style["font"]}
{total}.TextColor3 = accent
{button}.TextColor3, {button}.BackgroundColor3 = ink, accent
'''
    for obj, rect in zip((button, goal, total, detail, "track"), style["rects"]):
        result += _position(obj, rect)
        if obj in (goal, total, detail):
            result += f"{obj}.TextXAlignment = Enum.TextXAlignment.{style['align']}\n"
    if slot == "c":
        result += "fill.AnchorPoint = Vector2.new(0, 1)\nfill.Position = UDim2.fromScale(0, 1)\n"
    if slot == "e":
        result += "fill.AnchorPoint = Vector2.new(1, 0)\nfill.Position = UDim2.fromScale(1, 0)\n"
    return result


def _progress(slot, expression):
    scale = f"1, {expression}" if slot in ("c", "f") else f"{expression}, 1"
    return f"fill.Size = UDim2.fromScale({scale})"


def _venue(source, slot, style):
    source = _section(source, "local ink = ", "local titleFace = ", f'''
local ink = Color3.fromHex("{style['ink']}")
local paper = Color3.fromHex("FFF9F0")
local muted = Color3.fromHex("D4D7D9")
local surface = ink:Lerp(paper, 0.105)
local accent = Color3.fromHex("{style['accent']}")''')
    source = _once(source, "local titleFace = ", "local secondary = accent\nlocal titleFace = ")
    source = _section(source, "local panel = box(gui,", "local layer = box(gui,", '''local panel = box(gui, "Live", size, UDim2.new(), ink, 0)
local title = text(panel, "Objective", "", 0, 0, 0, 32, 18, paper)
local counter = text(panel, "Counter", "", 0, 0, 0, 20, 15, accent)
local hint = text(panel, "Detail", "", 0, 0, 0, 30, 15, paper)
local menu = button(panel, "Menu", tr("Menú", "Menu"), 0, 0, 58, 52, true)
local track = box(panel, "Track", size, UDim2.new(), surface, 3)
local fill = box(track, "Progress", size, UDim2.new(), accent, 3)
''' + _layout("venue", slot, style))
    fraction = 'math.clamp(metric("Progress") / math.max(1, metric("Target")), 0, 1)'
    source = _once(source, _progress("a", fraction), _progress(slot, fraction))
    # Mantener sin cambios los eventos Activated, nombres, foco y páginas de compra.
    source = _once(source, 'local current: Frame? = nil', '''
local ruleHint = text(home, "RuleHint", "", 14, 4, -28, 18, 13, paper)
local function showRule()
    local mode = store:GetAttribute("VariantRule")
    ruleHint.Text = if mode == "a" then tr("Racha · Encadena acciones en 5 s", "Streak · Chain actions in 5 s")
        elseif mode == "b" then tr("Rescate · Recibe ayuda tras una demora", "Rescue · Get help after a delay")
        elseif mode == "c" then tr("Relevos · Alterna estaciones", "Relay · Switch stations")
        elseif mode == "d" then tr("Pulso · Cada 3 acciones ganas 5 s, hasta 15 s", "Pulse · Gain 5 s every 3 actions, up to 15 s")
        elseif mode == "e" then tr("Compás · Actúa cada 2 a 6 s para ganar ayuda", "Rhythm · Act every 2 to 6 s for a boost")
        elseif mode == "f" then tr("Reserva · Una ayuda a mitad de la ronda", "Reserve · One boost halfway through") else ""
end
showRule()
local current: Frame? = nil''')
    source = _once(source, "local links = {", 'local links = {\n\tstore:GetAttributeChangedSignal("VariantRule"):Connect(showRule),')
    decoration = {"a": (8, 27, 4, 108), "b": (178, 149, 54, 4), "c": (398, 27, 4, 108),
                  "d": (20, 149, 370, 3), "e": (202, 159, 4, 148), "f": (150, 322, 110, 4)}
    x, y, w, h = decoration[slot]
    source = _once(source, 'box(card, "Accent", UDim2.fromOffset(54, 4), UDim2.fromOffset(178, 11), accent, 3)',
                   f'box(card, "Accent", UDim2.fromOffset({w}, {h}), UDim2.fromOffset({x}, {y}), accent, 3)')
    home = f'''gameTitle.TextXAlignment = Enum.TextXAlignment.{style['align']}
round.TextXAlignment, goal.TextXAlignment = gameTitle.TextXAlignment, gameTitle.TextXAlignment
'''
    if slot == "b":
        home += _position("start", (20, 263, 370, 53)) + _position("showGuide", (20, 158, 181, 44))
        home += _position("showSettings", (209, 158, 181, 44)) + _position("showStats", (20, 210, 181, 44))
        home += _position("showShop", (209, 210, 181, 44))
    if slot == "c":
        home += _position("start", (20, 157, 162, 159))
        for i, item in enumerate(("showGuide", "showSettings", "showStats", "showShop")):
            home += _position(item, (192, 149+i*45, 198, 44))
        source = _once(source, 'showStats.Size = UDim2.fromOffset(370, 44)', 'showStats.Size = UDim2.fromOffset(198, 77)')
    if slot == "d":
        home += _position("start", (20, 210, 370, 53)) + _position("showGuide", (20, 158, 181, 44))
        home += _position("showSettings", (209, 158, 181, 44))
    if slot == "e":
        home += _position("start", (213, 157, 177, 159))
        for i, item in enumerate(("showGuide", "showSettings", "showStats", "showShop")):
            home += _position(item, (20, 149+i*45, 175, 44))
        source = _once(source, 'showStats.Size = UDim2.fromOffset(370, 44)', 'showStats.Size = UDim2.fromOffset(175, 77)')
    if slot == "f":
        home += _position("start", (20, 157, 238, 54)) + _position("showGuide", (266, 157, 124, 54))
        home += _position("showSettings", (20, 220, 370, 44))
    return _once(source, "local function heading(", home + "local function heading(")


def _campaign(source, slot, style):
    skin = dict(digest=gp.digest(style), selected=slot.upper(), layout=style["name"],
                theme=dict(panel=style["ink"], accent=style["accent"], text="FFF9F0", onAccent=style["ink"]),
                style=dict(radius=style["radius"], gap=8))
    source = _section(source, "local skin: any = ", "local lastRoom = ", f'''local skin: any = {worldkit._literal(skin)}
local palette = skin.theme
local accent = Color3.fromHex(palette.accent)
local ink = Color3.fromHex(palette.panel)
local textColor = Color3.fromHex(palette.text)
local strong = Enum.Font.{style["font"]}
local inset = 12''')
    source = _section(source, "panel.AnchorPoint = Vector2.new(0.5, 0)", "local function label(", '''panel.BackgroundColor3 = ink
panel.Parent = gui
gui:SetAttribute("Design", skin.digest)
gui:SetAttribute("Variant", skin.selected)
gui:SetAttribute("Layout", skin.layout)''')
    source = _section(source, 'local bar = Instance.new("Frame")', 'local highlight = ', '''local track = Instance.new("Frame")
track.Name = "Track"
track.BackgroundColor3 = ink:Lerp(textColor, 0.12)
track.BorderSizePixel = 0
track.Parent = panel
local fill = Instance.new("Frame")
fill.Name = "Progress"
fill.BackgroundColor3 = accent
fill.BorderSizePixel = 0
fill.Size = UDim2.new()
fill.Parent = track''')
    source = _once(source, 'Instance.new("UITextSizeConstraint", t).MaxTextSize = size',
                   '''local clamp = Instance.new("UITextSizeConstraint", t)
    clamp.MinTextSize, clamp.MaxTextSize = 10, size''')
    source = _once(source, 'bar.Size = UDim2.new(fraction, -24 * fraction, 0, 4)', _progress(slot, "fraction"))
    source = _once(source, 'local page = Instance.new("ScrollingFrame")',
                   _layout("campaign", slot, style) + 'local page = Instance.new("ScrollingFrame")')
    anchor = style["anchor"]
    source = _section(source, "page.AnchorPoint = ", "page.ScrollBarThickness = ", f'''page.AnchorPoint = Vector2.new({anchor}, 0)
    page.Size = UDim2.new(1, -16, 1, -{style["height"]+24})
    page.Position = UDim2.new({anchor}, {int(8-16*anchor)}, 0, {style["height"]+16})''')
    source = _once(source, 'local function journal()', 'local details = ""\nlocal function journal()')
    # Dar prioridad al inventario, ruta o ajustes según la distribución elegida.
    orders = {"a": (3, 5, 4), "b": (4, 5, 3), "c": (4, 3, 5), "d": (5, 4, 3),
              "e": (3, 4, 5), "f": (5, 3, 4)}
    stock, option, route = orders[slot]
    source = _once(source, 'local stock = field(2, "")', f'''local mode = field(2, "")
    mode.Name = "RuleHint"
    mode.TextColor3 = accent
    local function rule()
        local key = game:GetService("ReplicatedStorage"):GetAttribute("VariantRule")
        mode.Text = if key == "a" then "Racha · Encadena acciones en 5 s para acelerar."
            elseif key == "b" then "Rescate · Tras una demora de 8 s recuperas salud."
            elseif key == "c" then "Relevos · Cambia de estación para activar el escudo."
            elseif key == "d" then "Pulso · Cada 3 acciones saltas más alto durante 4 s."
            elseif key == "e" then "Compás · Actúa cada 2 a 6 s para recuperar salud gradualmente."
            elseif key == "f" then "Reserva · Completa un objetivo para ganar 15 de salud extra durante 5 s." else ""
        mode.Visible = mode.Text ~= ""
    end
    rule()
    local link = game:GetService("ReplicatedStorage"):GetAttributeChangedSignal("VariantRule"):Connect(rule)
    script.Destroying:Connect(function()
        link:Disconnect()
    end)
    local stock = field({stock}, "")''')
    source = _once(source, 'option.LayoutOrder = 3', f'option.LayoutOrder = {option}')
    source = _once(source, 'local route = field(4, "")', f'local route = field({route}, "")')
    source = _once(source, 'stock.Text = table.concat(sections, "\\n")', 'stock.Text = details .. "\\n" .. table.concat(sections, "\\n")')
    source = _once(source, 'header.Text = summary', '''details = summary
    header.Text = string.format("R %d  ·  %d pts  ·  %d mat.", round, total, getNumber("Inventory"))''')
    # Mantener la precedencia de una transición de sala frente a un evento de progreso.
    source = _section(source, "if room ~= lastRoom then", "lastRoom, wasDone, previousGate, wasKey = ", """local switched = room ~= lastRoom
    local reward = not switched and inside and done and not wasDone
    local gateChanged = (room == "drive" and gate > previousGate) or (room == "dungeon" and hasKey and not wasKey)
    if reward then
        event = event or "reward"
    elseif switched or gateChanged then
        event = event or "click"
    end""")
    return source


def render(family, slot, sources, spec):
    """Solo geometría y estilos fijos. El diseño aporta longitudes para el cálculo, nunca código."""
    if family not in FILES or slot not in LAYOUTS:
        raise ValueError("Familia o alternativa de HUD desconocida.")
    path, style = FILES[family], _theme(slot, spec)
    source = sources.get(path)
    if not isinstance(source, str) or 'gui:SetAttribute("Interface17"' in source:
        raise ValueError("Se requiere el cliente original del productor.")
    update = _venue if family == "venue" else _campaign
    return {path: update(source, slot, style)}, _report(style, spec)


def badge(source, family, uri):
    """El icono acompaña el nombre accesible. La ausencia de permiso de imagen no oculta el menú."""
    import re
    if not re.fullmatch("rbxassetid://[1-9][0-9]{0,18}", uri) or int(uri[13:]) >= 2**63:
        raise ValueError("El enlace debe ser un identificador de imagen de Roblox.")
    button = "menu" if family == "venue" else "open"
    anchor = 'gui:SetAttribute("Interface17", "c")'
    return _once(source, anchor, anchor + f'''
local badge17 = Instance.new("ImageLabel")
badge17.Name = "MenuIcon"
badge17.BackgroundTransparency = 1
badge17.ScaleType = Enum.ScaleType.Fit
badge17.Image = "{uri}"
badge17.Size = UDim2.fromOffset(20, 20)
badge17.Position = UDim2.new(0.5, -10, 0, 3)
badge17.Parent = {button}
{button}.TextYAlignment = Enum.TextYAlignment.Bottom
local padding17 = Instance.new("UIPadding")
padding17.PaddingBottom = UDim.new(0, 5)
padding17.Parent = {button}''')
