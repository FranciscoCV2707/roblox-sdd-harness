"""Distribuciones de la interfaz activa. El análisis usa la misma geometría que Luau."""
from . import gameplan as gp, worldkit
from .hud26 import LAYOUTS, SCREENS, layout as _layout, report as _report, theme as _theme

FILES = {"venue": "src/client/Interface.client.luau", "campaign": "src/client/HUD.client.luau"}
STANDALONE = 'gui:SetAttribute("Standalone26", true)'


def _section(source, start, end, replacement):
    if source.count(start) != 1 or source.count(end) != 1 or source.index(end) <= source.index(start):
        raise ValueError("La plantilla del HUD ha cambiado. Revisa las anclas de la variante.")
    return source[:source.index(start)] + replacement + "\n" + source[source.index(end):]


def _once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Falta una instrucción única en la plantilla del HUD.")
    return source.replace(old, new)


def _progress(slot, expression):
    scale = f"1, {expression}" if slot in ("c", "f") else f"{expression}, 1"
    return f"fill.Size = UDim2.fromScale({scale})"


def _sheets(source, style):
    # El menú conserva el tamaño físico de sus objetivos táctiles. En paisaje permite
    # desplazar el contenido en vez de reducir todo el menú con un único UIScale.
    source = _section(source, "local card =", "local function sheet(", f'''local scroll26 = Instance.new("ScrollingFrame")
scroll26.Name = "MenuViewport"
scroll26.AnchorPoint, scroll26.Position = Vector2.new(.5,.5), UDim2.fromScale(.5,.5)
scroll26.BackgroundTransparency, scroll26.BorderSizePixel = 1, 0
scroll26.ScrollingDirection, scroll26.ScrollBarThickness = Enum.ScrollingDirection.Y, 4
scroll26.Parent = layer
scroll26.SelectionGroup = true
scroll26.SelectionBehaviorUp, scroll26.SelectionBehaviorDown = Enum.SelectionBehavior.Stop, Enum.SelectionBehavior.Stop
scroll26.SelectionBehaviorLeft, scroll26.SelectionBehaviorRight = Enum.SelectionBehavior.Stop, Enum.SelectionBehavior.Stop
local card = box(scroll26, "Sheet", UDim2.new(1,0,0,332), UDim2.new(), ink, {style["radius"]})
box(card, "Accent", UDim2.new(.16,0,0,3), UDim2.fromScale(.42,0), accent, 2)''')
    source = _once(source, 'local current: Frame? = nil', f'''local current: Frame? = nil
gameTitle.TextXAlignment = Enum.TextXAlignment.{style["align"]}
round.TextXAlignment, goal.TextXAlignment = gameTitle.TextXAlignment, gameTitle.TextXAlignment
local function fit()
    local s = layer.AbsoluteSize
    local short = current == home and s.Y < 348 and s.X >= 430
    local height = if short then 240 else 332
    scroll26.Size = UDim2.fromOffset(math.min(414,s.X-16), math.min(height,s.Y-16))
    scroll26.CanvasSize, card.Size = UDim2.fromOffset(0,height), UDim2.new(1,0,0,height)
    local function line(obj: GuiObject, y: number, h: number)
        obj.Position, obj.Size = UDim2.fromOffset(14,y), UDim2.new(1,-28,0,h)
    end
    if short then
        line(round,4,16)
        line(gameTitle,21,30)
        line(goal,52,18)
        line(ruleHint,71,19)
        line(start,92,44)
    else
        line(round,6,21)
        line(gameTitle,28,48)
        line(goal,78,28)
        line(ruleHint,108,34)
        line(start,147,54)
    end
    for n, action in {{showGuide, showSettings, showStats, showShop}} do
        local right = n % 2 == 0
        local y = if short then 142 else 209
        if n > 2 then
            y += if short then 50 else 56
        end
        local h = if short then 44 else 48
        action.Position = UDim2.new(if right then .5 else 0, if right then 4 else 14, 0, y)
        action.Size = if n == 3 and not showShop.Visible then UDim2.new(1,-28,0,h) else UDim2.new(.5,-18,0,h)
    end
end''')
    source = _once(source, 'b.Size, b.Position = UDim2.fromOffset(w, h), UDim2.fromOffset(x, y)',
                   '''b.Size = if w == 370 then UDim2.new(1,-40,0,math.min(h,56)) else UDim2.fromOffset(w,h)
    b.Position = UDim2.fromOffset(x,y)''')
    source = _once(source, 'showStats.Size = UDim2.fromOffset(370, 44)', '')
    source = _once(source, '322, 48, 16, paper', '-88, 48, 16, paper')
    source = _once(source, 'UDim2.fromOffset(330, 166)', 'UDim2.new(1,-36,0,166)')
    source = _once(source, 'local tally = text(stats, "Achievements", "", 20, 62, -40, 41, 17, accent)',
                   '''local full = text(stats, "FullObjective", "", 14, 60, -28, 62, 15, paper)
local tally = text(stats, "Achievements", "", 14, 124, -28, 28, 15, accent)''')
    source = _once(source, '24, 108, -48, 148, 17, paper', '14, 154, -28, 110, 15, paper')
    source = _once(source, 'local function inventory()', '''local function inventory()
    full.Text = title.Text .. "\\n" .. hint.Text''')
    source = _once(source, 'current = target', 'current = target\n    fit()\n    scroll26.CanvasPosition = Vector2.zero')
    source = _once(source, 'count .. "   ·   " .. balance .. "   ·   " .. limit',
                   'count .. " · " .. balance .. " · " .. limit')
    return source


def _venue(source, slot, style):
    source = _section(source, "local ink = ", "local titleFace = ", f'''
local ink = Color3.fromHex("{style['ink']}")
local paper = Color3.fromHex("FFF9F0")
local muted = Color3.fromHex("D4D7D9")
local surface = ink:Lerp(paper, 0.105)
local accent = Color3.fromHex("{style['accent']}")''')
    source = _once(source, "clamp.MaxTextSize, clamp.MinTextSize = fontSize, 10",
                   "clamp.MaxTextSize, clamp.MinTextSize = fontSize, 12")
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
    return _sheets(source, style)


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
    source = _section(source, "panel.AnchorPoint = Vector2.new(0.5, 0)", "local function label(", '''panel.Name = "Trail"
panel.BackgroundColor3 = ink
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
    clamp.MinTextSize, clamp.MaxTextSize = 12, size''')
    source = _once(source, 'bar.Size = UDim2.new(fraction, -24 * fraction, 0, 4)', _progress(slot, "fraction"))
    source = _once(source, 'open.Text = "☰"', 'open.Text = "Diario"')
    source = _once(source, 'open.Text = if page.Visible then "×" else "☰"',
                   'open.Text = if page.Visible then "Cerrar" else "Diario"')
    source = _once(source, 'local page = Instance.new("ScrollingFrame")',
                   _layout("campaign", slot, style) + 'local page = Instance.new("ScrollingFrame")')
    anchor = style["anchor"]
    source = _section(source, "page.AnchorPoint = ", "page.ScrollBarThickness = ", f'''page.AnchorPoint = Vector2.new({anchor}, 0)
    local function placeJournal()
        local top = panel.Size.Y.Offset + 16
        page.Size = UDim2.new(1,-16,1,-top-8)
        page.Position = UDim2.new({anchor},{int(8-16*anchor)},0,top)
    end
    placeJournal()
    local resize = panel:GetPropertyChangedSignal("Size"):Connect(placeJournal)
    script.Destroying:Connect(function()
        resize:Disconnect()
    end)''')
    source = _once(source, 'local function journal()', 'local details = ""\nlocal function journal()')
    # Dar prioridad al inventario, ruta o ajustes según la distribución elegida.
    orders = {"a": (3, 5, 4), "b": (4, 5, 3), "c": (4, 3, 5), "d": (5, 4, 3),
              "e": (3, 4, 5), "f": (5, 3, 4)}
    stock, option, route = orders[slot]
    source = _once(source, "field(1, config.title)", "field(0, config.title)")
    source = _once(source, 'local sections = {', 'full.Text = goalText.Text .. "\\n" .. notice.Text\n        local sections = {')
    source = _once(source, 'local stock = field(2, "")', f'''local full = field(1, "")
    full.Name = "FullObjective"
    local mode = field(2, "")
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


def standalone(family, source, spec):
    """Producir directamente con la misma geometría, sin requerir un torneo."""
    path = FILES[family]
    slot = {"restaurant":"a", "horror":"c"}.get(spec.get("venue"), "b")
    updates, _ = render(family, slot, {path:source}, spec)
    client = _once(updates[path], f'gui:SetAttribute("Interface17", "{slot}")', STANDALONE)
    if family == "campaign":
        # worldart.install_skin inyecta únicamente el manifiesto validado. La plantilla
        # original aporta la tabla cerrada de fuentes y el resto son propiedades Luau.
        fonts = source[source.index("local fonts:"):source.index("local strong = ")]
        client = _once(client, "local skin: any = ", "local skin: any = nil\nskin = skin or ")
        client = _once(client, "local strong = Enum.Font.", fonts + "local strong = fonts[skin.style.font or ''] or Enum.Font.")
        client = _once(client, "local inset = 12", "local inset = skin.style.gap + 8")
        client = _once(client, 'local page = Instance.new("ScrollingFrame")', '''goalText.Font = strong
    open.TextColor3 = Color3.fromHex(palette.onAccent)
    local trim = Instance.new("UIStroke", plate)
    trim.Thickness, trim.Color, trim.Transparency = skin.style.stroke or 0, accent, 0.72
    if skin.layout == "rail" then
        panel.AnchorPoint, panel.Position = Vector2.zero, UDim2.fromOffset(8,8)
        goalText.TextXAlignment, header.TextXAlignment = Enum.TextXAlignment.Left, Enum.TextXAlignment.Left
    end
    local page = Instance.new("ScrollingFrame")''')
        client = _once(client, "math.min(w-16, 528,", 'math.min(w-16, if skin.layout == "rail" then 395 elseif skin.layout == "hotbar" then 655 else 528,')
        client = _section(client, 'Instance.new("UICorner", plate)', 'goalText.Font = Enum.Font.',
                          'Instance.new("UICorner", plate).CornerRadius = UDim.new(0, skin.style.radius)')
    return client


def render(family, slot, sources, spec):
    """Solo geometría y estilos fijos. El diseño aporta longitudes para el cálculo, nunca código."""
    if family not in FILES or slot not in LAYOUTS:
        raise ValueError("Familia o alternativa de HUD desconocida.")
    path, style = FILES[family], _theme(slot, spec)
    source = sources.get(path)
    if not isinstance(source, str) or 'gui:SetAttribute("Interface17"' in source:
        raise ValueError("Se requiere el cliente original del productor.")
    if STANDALONE in source:
        # El productor ya aplicó la geometría. Rehacer esta variante desde el original
        # de confianza, sin transformar dos veces la misma interfaz ni tocar la captura.
        templates = worldkit.TEMPLATES if family == "campaign" else worldkit.TEMPLATES.parent/"venue"
        source = gp.local(templates, path.split("/")[-1]).read_text(encoding="utf8")
    update = _venue if family == "venue" else _campaign
    return {path: update(source, slot, style)}, _report(style, spec, family)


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
