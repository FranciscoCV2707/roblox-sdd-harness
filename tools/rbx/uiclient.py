"""Exportación autónoma de una interfaz validada al árbol de StarterPlayerScripts."""
import json

from . import look26, uiicons, uispec


def render(spec, *, mark=None):
    uispec.validate(spec)
    if "forgeIcons" in spec:
        from . import forgeui
        forgeui.resolve(spec)
    names = {item["icon"] for page in spec["screens"] for item in page["items"] if "icon" in item}
    icons = {key: uiicons.rects(key) for key in sorted(names)}
    if mark is None:
        mark = look26.MARKS[spec["style"]["family"]] if "style" in spec else []
    raw = json.dumps(dict(spec=spec, icons=icons, mark=mark), ensure_ascii=False, allow_nan=False,
                     sort_keys=True, separators=(",", ":"))
    # El cierre de la cadena larga y las secuencias similares a llamadas solo son datos.
    data = raw.replace("=", r"\u003d").replace("(", r"\u0028")
    return CLIENT.replace("@BUNDLE@", data, 1)


CLIENT = r"""--!strict
-- Interfaz autónoma. Las acciones son solicitudes locales. Valida las reglas del juego en el servidor.
type Item = {
	id: string,
	kind: string,
	text: string,
	icon: string?,
	primary: boolean?,
	action: string?,
	to: string?,
	value: (number | boolean)?,
}
type Page = { id: string, title: string, subtitle: string, layout: string, items: { Item } }
type Style = {
	family: string,
	font: string,
	radius: number,
	gap: number,
	stroke: number,
	motion: number,
	density: string,
}
type Design = {
	forgeIcons: { [string]: { uri: string } }?,
	style: Style?,
	id: string,
	title: string,
	start: string,
	screens: { Page },
	theme: { [string]: string },
}
type Bundle = { spec: Design, icons: { [string]: { { number } } }, mark: { { number } } }

-- JSONDecode analiza datos locales. No se habilita HTTP ni se descargan recursos.
local bundle: Bundle = game:GetService("HttpService"):JSONDecode(
	[=[@BUNDLE@]=]
)
local spec = bundle.spec
local style = spec.style
local family = if style then style.family else ""
local rowRadius = if style then math.floor(style.radius * 0.65) else 12
local fonts: { [string]: Enum.Font } = {
	Antique = Enum.Font.Antique,
	Code = Enum.Font.Code,
	SciFi = Enum.Font.SciFi,
	Cartoon = Enum.Font.Cartoon,
	Gotham = Enum.Font.GothamBold,
	BuilderSans = Enum.Font.BuilderSansBold,
}
local limits: { [string]: number } = {
	hud = 254,
	grid = 790,
	split = 850,
	radial = 850,
	rail = 400,
	track = 720,
	map = 820,
	dialogue = 760,
	tree = 820,
	carousel = 780,
	hotbar = 980,
}
local gui = game:GetService("GuiService")
local input = game:GetService("UserInputService")
local measure = game:GetService("TextService")
local host = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")
local name = "HarnessUI_" .. spec.id
if host:FindFirstChild(name) then
	return
end

-- Una referencia explícita de la copia instalada puede montar la vista
-- sobre una pieza local. Una propuesta de un agente no decide su destino.
local function mount(): ScreenGui | SurfaceGui
	if style then
		local ref = script:FindFirstChild("SurfaceTarget")
		if ref and ref:IsA("ObjectValue") then
			local part = ref.Value
			if part and part:IsA("BasePart") and part:IsDescendantOf(workspace) then
				local surface = Instance.new("SurfaceGui")
				surface.Adornee = part
				surface.Active = true
				surface.Face = Enum.NormalId.Front
				surface.LightInfluence = 0
				surface.SizingMode = Enum.SurfaceGuiSizingMode.FixedSize
				surface.CanvasSize =
					Vector2.new(1024, math.clamp(math.round(1024 * part.Size.Y / part.Size.X), 400, 1600))
				return surface
			end
		end
	end
	local screen = Instance.new("ScreenGui")
	screen.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
	screen.SafeAreaCompatibility = Enum.SafeAreaCompatibility.None
	return screen
end
local layer = mount()
layer.Name = name
layer.ResetOnSpawn = false
layer.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
local function channel(key: string): BindableEvent
	local event = Instance.new("BindableEvent")
	event.Name = key
	event.Parent = layer
	return event
end
local action = channel("Action")
local update = channel("Update")
local navigate = channel("Navigate")
local allowReorder = style ~= nil and script:GetAttribute("AllowReorder") == true
local reorder = channel("Reorder")

local colors: { [string]: Color3 } = {}
for key, value in spec.theme do
	colors[key] = Color3.fromHex(value)
end
local pages: { [string]: Page } = {}
for _, page in spec.screens do
	pages[page.id] = page
end
local page = pages[spec.start]
local function overlay(): boolean
	return page.layout == "hud" or page.layout == "hotbar" or (page.layout == "rail" and page.id == "hud")
end
local count = 0
layer:SetAttribute("InputCount", count)
layer:SetAttribute("LastInput", "")
layer:SetAttribute("LastActionId", "")

local function corner(obj: GuiObject, radius: number)
	local round = Instance.new("UICorner")
	round.CornerRadius = UDim.new(0, radius)
	round.Parent = obj
end
local function frame(parent: Instance, key: string, color: Color3): Frame
	local box = Instance.new("Frame")
	box.Name = key
	box.BorderSizePixel = 0
	box.BackgroundColor3 = color
	box.Parent = parent
	return box
end
local shade = frame(layer, "Backdrop", colors.bg)
shade.Size = UDim2.fromScale(1, 1)
local panel = frame(shade, "Panel", colors.panel)
corner(panel, if style then style.radius else 18)
if style and style.stroke > 0 then
	local edge = Instance.new("UIStroke")
	edge.Thickness = style.stroke
	edge.Color = colors.accent
	edge.Parent = panel
end
local scroll = Instance.new("ScrollingFrame")
scroll.Name = "Content"
scroll.BackgroundTransparency = 1
scroll.BorderSizePixel = 0
scroll.ScrollBarThickness = 4
scroll.ScrollBarImageColor3 = colors.accent
scroll.ScrollingDirection = Enum.ScrollingDirection.Y
scroll.SelectionGroup = true
scroll.Selectable = false
scroll.Size = UDim2.fromScale(1, 1)
scroll.Parent = panel

local function label(parent: Instance, key: string, value: string, size: number, color: Color3, bold: boolean)
	local field = Instance.new("TextLabel")
	field.Name = key
	field.BackgroundTransparency = 1
	field.Font = if bold or family == "terminal"
		then (if style then fonts[style.font] else Enum.Font.BuilderSansBold)
		else Enum.Font.BuilderSans
	field.TextSize = size
	field.TextColor3 = color
	field.TextXAlignment = Enum.TextXAlignment.Left
	field.TextWrapped = true
	field.RichText = false
	field.AutoLocalize = false
	field.Text = value
	field.Parent = parent
	return field
end
local brand = label(scroll, "Brand", spec.title, 14, colors.accent, true)
local title = label(scroll, "Heading", page.title, 24, colors.text, true)
local subtitle = label(scroll, "Subtitle", page.subtitle, 15, colors.muted, false)
local content = frame(scroll, "Items", colors.panel)
content.BackgroundTransparency = 1

local lines = frame(scroll, "Links", colors.panel)
lines.BackgroundTransparency = 1
lines.ZIndex = 1
content.ZIndex = 2
local trace = frame(scroll, "Signature", colors.accent)
trace.BackgroundTransparency = 1
trace.Size = UDim2.fromOffset(64, 18)
trace.Position = UDim2.new(1, -80, 0, 16)
for _, rect in bundle.mark do
	local ink = frame(trace, "Mark", colors.accent)
	ink.Position = UDim2.fromOffset(rect[1], rect[2])
	ink.Size = UDim2.fromOffset(rect[3], rect[4])
	ink.Rotation = rect[5]
end
local rule = frame(scroll, "Rule", colors.accent)
if family == "kitchen" then
	rule.BackgroundTransparency = 1
	for i = 0, 19 do
		local dash = frame(rule, "Perforation", colors.accent)
		dash.Size = UDim2.fromScale(0.035, 1)
		dash.Position = UDim2.fromScale(i / 20, 0)
	end
elseif family == "journal" then
	local border = Instance.new("UIStroke")
	border.Color = colors.accent
	border.Thickness = 1
	border.Parent = rule
	rule.BackgroundTransparency = 1
end

local function trim(box: GuiObject, primary: boolean)
	local tint = if primary then colors.onAccent else colors.accent
	if family == "sport" and primary then
		for i = 1, 2 do
			local stripe = frame(box, "Stripe", tint)
			stripe.Size = UDim2.new(0, 2, 0.6, 0)
			stripe.Position = UDim2.new(1, -5 * i, 0.2, 0)
		end
	elseif family == "terminal" or family == "orbit" then
		local cursor = frame(box, "Cursor", tint)
		cursor.Size = UDim2.new(0, 3, if family == "terminal" then 1 else 0.42, 0)
		cursor.Position = UDim2.fromScale(0, if family == "terminal" then 0 else 0.29)
	elseif family == "tycoon" or family == "arcade" then
		local foot = frame(box, "Bevel", tint)
		foot.BackgroundTransparency = if primary then 0.25 else 0.72
		foot.Size = UDim2.new(1, -2 * rowRadius, 0, if family == "tycoon" then 2 else 4)
		foot.Position = UDim2.new(0, rowRadius, 1, -4)
	end
end

local function drawIcon(parent: Instance, key: string, color: Color3): Frame
	local icon = frame(parent, "Icon", color)
	icon.BackgroundTransparency = 1
	icon.AnchorPoint = Vector2.new(0, 0.5)
	icon.Position = UDim2.new(0, 14, 0.5, 0)
	icon.Size = UDim2.fromOffset(22, 22)
	for _, rect in bundle.icons[key] do
		local block = frame(icon, "Ink", color)
		block.Position = UDim2.fromScale(rect[1] / 16, rect[2] / 16)
		block.Size = UDim2.fromScale(rect[3] / 16, rect[4] / 16)
	end
	local images = spec.forgeIcons
	local asset = if images then images[key] else nil
	if asset then
		local image = Instance.new("ImageLabel")
		image.BackgroundTransparency = 1
		image.Size = UDim2.fromScale(1, 1)
		image.ScaleType = Enum.ScaleType.Fit
		image.Visible = false
		image.Parent = icon
		local function refresh()
			image.Visible = image.IsLoaded
			for _, child in icon:GetChildren() do
				if child:IsA("Frame") then
					child.Visible = not image.IsLoaded
				end
			end
		end
		image:GetPropertyChangedSignal("IsLoaded"):Connect(refresh)
		image.Image = asset.uri
		refresh()
	end
	return icon
end

local detail = frame(scroll, "Detail", colors.panel:Lerp(colors.accent, 0.09))
detail.Visible = false
corner(detail, if style then style.radius else 0)
local caption = label(detail, "Caption", "", 18, colors.text, true)
caption.TextXAlignment = Enum.TextXAlignment.Center
local art = frame(detail, "Artwork", colors.accent)
art.BackgroundTransparency = 1
art.AnchorPoint = Vector2.new(0.5, 0)
art.Position = UDim2.new(0.5, 0, 0, 16)
-- La ficha solo acepta una maqueta visual local, sin código ni referencias a servicios.
local function preview(id: string): boolean
	local folder = game:GetService("ReplicatedStorage"):FindFirstChild("HarnessPreview_" .. spec.id)
	local collection = folder and folder:FindFirstChild(page.id)
	local asset = collection and collection:FindFirstChild(id)
	if not asset or not asset:IsA("Model") or not asset.Archivable then
		return false
	end
	local parts = asset:GetDescendants()
	if #parts > 128 then
		return false
	end
	local solid = false
	for _, piece in parts do
		if piece:IsA("BasePart") then
			solid = true
		elseif
			not (
				piece:IsA("Folder")
				or piece:IsA("Model")
				or piece:IsA("SurfaceAppearance")
				or piece:IsA("SpecialMesh")
				or piece:IsA("Decal")
			)
		then
			return false
		end
		if not piece.Archivable then
			return false
		end
	end
	if not solid then
		return false
	end
	local clone = asset:Clone()
	local origin, bounds = clone:GetBoundingBox()
	local look = origin.Position
	local camera = Instance.new("Camera")
	camera.FieldOfView = 36
	local distance = math.max(0.2, bounds.Magnitude * 1.85)
	camera.CFrame = CFrame.lookAt(look + Vector3.new(1, 0.6, 1.7).Unit * distance, look)
	local view = Instance.new("ViewportFrame")
	view.Size = UDim2.fromScale(1, 1)
	view.BackgroundTransparency = 1
	view.Ambient = Color3.fromRGB(175, 175, 175)
	camera.Parent = view
	view.CurrentCamera = camera
	clone.Parent = view
	view.Parent = art
	return true
end
local chosen: Item? = nil
local function drawPreview(item: Item)
	art:ClearAllChildren()
	if detail.Visible and preview(item.id) then
		return
	end
	if item.icon then
		local glyph = drawIcon(art, item.icon, colors.accent)
		glyph.Size = UDim2.fromScale(1, 1)
		glyph.Position = UDim2.fromScale(0, 0.5)
	end
end

local function inspect(item: Item)
	if chosen == item then
		return
	end
	chosen = item
	caption.Text = item.text
	if detail.Visible then
		drawPreview(item)
	end
end

type Row = {
	handle: Frame?,
	icon: Frame?,
	box: GuiObject,
	text: TextLabel,
	data: Item,
	bar: Frame?,
	mark: Frame?,
}
local rows: { Row } = {}
local buttons: { TextButton } = {}
local commands: { [GuiObject]: () -> () } = {}
local lastEnter: InputObject? = nil
local remembered: { [string]: string } = {}
local function preferredButton(): TextButton?
	if style then
		for _, button in buttons do
			if button.Name == remembered[page.id] then
				return button
			end
		end
	end
	return buttons[1]
end

-- Las flechas siguen la posición. F6 y Tab siguen siempre el orden de lectura.
local function neighbor(button: TextButton, axis: Vector2): GuiObject
	local function center(item: TextButton): Vector2
		return Vector2.new(
			item.Position.X.Offset + item.Size.X.Offset / 2,
			item.Position.Y.Offset + item.Size.Y.Offset / 2
		)
	end
	local origin = center(button)
	local best = button
	local score = math.huge
	for _, other in buttons do
		local delta = center(other) - origin
		local along = delta:Dot(axis)
		if along <= 1 then
			continue
		end
		local cross = math.abs(delta.X * axis.Y - delta.Y * axis.X)
		local cost = along + cross * 3
		if cost < score then
			score = cost
			best = other
		end
	end
	return best
end
local function wireDirections()
	if not style then
		return
	end
	for _, button in buttons do
		button.NextSelectionUp = neighbor(button, Vector2.new(0, -1))
		button.NextSelectionDown = neighbor(button, Vector2.new(0, 1))
		button.NextSelectionLeft = neighbor(button, Vector2.new(-1, 0))
		button.NextSelectionRight = neighbor(button, Vector2.new(1, 0))
	end
end

local function height(field: TextLabel, width: number): number
	local bounds = measure:GetTextSize(field.Text, field.TextSize, field.Font, Vector2.new(width, 100000))
	return math.max(field.TextSize + 4, math.ceil(bounds.Y) + 4)
end
local function reveal(button: GuiObject)
	local top = button.AbsolutePosition.Y - scroll.AbsolutePosition.Y
	local bottom = top + button.AbsoluteSize.Y
	local delta = if top < 0 then top - 6 else math.max(0, bottom - scroll.AbsoluteSize.Y + 6)
	scroll.CanvasPosition = Vector2.new(0, math.max(0, scroll.CanvasPosition.Y + delta))
end
local function selected(): GuiObject?
	local current = gui.SelectedObject
	return if current and current:IsDescendantOf(content) then current else nil
end
-- Usa una geometría de filas medida. El anillo, el árbol y el mapa reservan
-- celdas disjuntas aun si la traducción más larga necesita varias líneas.
local function place(obj: GuiObject, x: number, y: number, w: number, h: number)
	obj.Position = UDim2.fromOffset(math.floor(x), math.floor(y))
	obj.Size = UDim2.fromOffset(math.max(1, math.floor(w)), math.max(1, math.floor(h)))
end
local function connect(x1: number, y1: number, x2: number, y2: number)
	local link = frame(lines, "Path", colors.accent)
	local dx, dy = x2 - x1, y2 - y1
	link.AnchorPoint = Vector2.new(0.5, 0.5)
	link.Position = UDim2.fromOffset((x1 + x2) / 2, (y1 + y2) / 2)
	link.Size = UDim2.fromOffset(math.sqrt(dx * dx + dy * dy), 2)
	link.Rotation = math.deg(math.atan2(dy, dx))
end
local function fit(row: Row, width: number, raised: boolean, paired: boolean): number
	local data = row.data
	local icon = row.icon
	local tile = raised and data.kind ~= "toggle" and icon ~= nil
	local left = if paired then 8 elseif icon and not tile then 46 elseif tile then 8 else 14
	local right = if data.kind == "toggle"
		then 64
		elseif row.handle then 54
		elseif tile or paired then 8
		else 14
	local room = math.max(1, width - left - right)
	local h = height(row.text, room)
	local extra = if data.kind == "meter" then 14 else 0
	local pad = if paired
		then 4
		elseif overlay() or (style and style.density == "compact") then 12
		elseif style and style.density == "roomy" then 32
		else 24
	local lift = if tile then 40 else 0
	local rowHeight = math.max(if overlay() then 46 else 56, h + pad + extra + lift)
	local textTop = math.floor((rowHeight - h - extra + lift) / 2)
	row.text.TextXAlignment = if tile then Enum.TextXAlignment.Center else Enum.TextXAlignment.Left
	place(row.text, left, textTop, room, h)
	if icon then
		icon.Visible = not paired
		icon.AnchorPoint = if tile then Vector2.new(0.5, 0.5) else Vector2.new(0, 0.5)
		icon.Position = if tile
			then UDim2.new(0.5, if row.handle then -22 else 0, 0, textTop - 23)
			else UDim2.new(0, 14, 0.5, 0)
		icon.Size = if tile then UDim2.fromOffset(32, 32) else UDim2.fromOffset(22, 22)
	end
	local bar, mark = row.bar, row.mark
	if data.kind == "meter" and bar and mark and type(data.value) == "number" then
		place(bar, left, textTop + h + 8, room, 6)
		mark.Size = UDim2.fromScale(data.value, 1)
	elseif data.kind == "toggle" and bar and mark then
		bar.BackgroundColor3 = if data.value then colors.accent else colors.muted
		mark.BackgroundColor3 = if data.value then colors.onAccent else colors.panel
		mark.Position = UDim2.fromOffset(if data.value then 21 else 3, 3)
	end
	return rowHeight
end

local function layout()
	local size = shade.AbsoluteSize
	local mode = page.layout
	local hud = overlay()
	local limit = if hud and mode == "rail" then 254 else limits[mode] or 520
	local width = math.max(1, math.min(limit, size.X - 24))
	local compact = style ~= nil and (size.X < 480 or size.Y < 400)
	if mode == "hotbar" then
		local touch = input.PreferredInput == Enum.PreferredInput.Touch and layer:IsA("ScreenGui")
		if touch and size.X >= 640 then
			width = math.max(1, math.min(width, size.X - 256))
		end
		if touch and (size.X < 640 or size.Y < 400) then
			panel.AnchorPoint = Vector2.new(0.5, 0)
			panel.Position = UDim2.new(0.5, 0, 0, 12)
		else
			panel.AnchorPoint = Vector2.new(0.5, 1)
			panel.Position = UDim2.new(0.5, 0, 1, -12)
		end
	elseif hud and mode == "rail" then
		panel.AnchorPoint = Vector2.zero
		panel.Position = UDim2.fromOffset(12, 12)
	end
	local cap = math.max(1, size.Y - 24)
	if style and hud then
		local area = size.X * size.Y * 0.20
		width = math.min(width, math.max(1, math.floor(area / 72)))
		cap = math.min(cap, math.max(72, math.floor(area / width)))
	end
	shade.BackgroundTransparency = if hud then 1 else 0.18 * (if style then gui.PreferredTransparency else 1)

	local pad = if hud then 8 else 16
	local inner = math.max(1, width - pad * 2)
	local gap = if style then style.gap elseif hud then 6 else 10
	local y = 16
	trace.Visible = style ~= nil and not hud and not compact
	brand.Visible = not hud and not compact
	title.Visible = not hud
	subtitle.Visible = (not hud and not compact) or subtitle.Text ~= ""
	for i, field in { brand, title, subtitle } do
		if not field.Visible then
			continue
		end
		local room = if i == 1 and style then math.max(1, inner - 72) else inner
		local h = math.max(height(field, room), if i == 2 then 30 else 0)
		place(field, pad, y, room, h)
		y += h + (if i == 1 then 6 elseif i == 2 then 4 elseif compact then 10 else 16)
	end
	local start = if compact then y + (if subtitle.Visible then 0 else 8) else math.max(y, 126)
	rule.Visible = style ~= nil and not hud
	place(rule, pad, start - 7, inner, if family == "journal" then 2 else 1)
	if hud then
		start = pad
		if subtitle.Visible then
			subtitle.Position = UDim2.fromOffset(pad, pad)
			start += subtitle.Size.Y.Offset + 6
		end
	end
	lines:ClearAllChildren()
	local large = style ~= nil and gui.PreferredTextSize ~= Enum.PreferredTextSize.Medium
	local cols = math.clamp(math.floor((inner + gap) / ((if large then 245 else 186) + gap)), 1, 3)
	local radial = mode == "radial" and cols == 3 and #rows <= 8
	local branch = mode == "tree" and cols > 1
	local split = mode == "split" and inner >= (if large then 580 else 480)
	local stack = mode == "carousel" or (mode == "split" and not split)
	local progress = mode == "track"
	local map = mode == "map" and cols > 1
	local tiles = mode == "grid" or mode == "hotbar" or mode == "carousel"
	local listWidth = if split
		then math.floor((inner - gap) / 2)
		elseif map then math.ceil(inner * 0.56)
		elseif progress then inner - 24
		else inner
	if mode == "hotbar" then
		cols = math.clamp(math.floor((inner + gap) / ((if large then 194 elseif compact and size.X >= 480 then 120 else 148) + gap)), 1, 6)
	elseif mode == "dialogue" then
		cols = math.min(cols, 2)
	elseif not tiles and not radial and not branch and mode ~= "radial" then
		cols = 1
	end
	cols = if radial then 3 else math.min(cols, #rows)
	local ordered = rows
	if style and hud then
		-- Mantener una acción al alcance aunque el resto del HUD necesite desplazamiento.
		ordered = table.clone(rows)
		for i, row in rows do
			if row.data.kind == "button" or row.data.kind == "toggle" then
				table.remove(ordered, i)
				table.insert(ordered, 1, row)
				break
			end
		end
	end
	local paired = compact
		and hud
		and cols == 1
		and #rows == 3
		and rows[1].data.kind == "meter"
		and rows[2].data.kind == "meter"
		and rows[3].data.kind == "button"
	if paired then
		gap = 4
	end
	local pairWidth = math.max(1, math.floor((inner - gap) / 2))
	local w = math.max(1, math.floor((listWidth - gap * (cols - 1)) / cols))
	local step = if branch or map then math.max(20, gap) else gap
	local tallest = 0
	local heights: { number } = {}
	for i, row in ordered do
		local small = (paired and i > 1) or (compact and mode == "hotbar" and row.data.kind == "meter")
		heights[i] =
			fit(row, if paired and i > 1 then pairWidth else w, tiles and not (compact and (cols == 1 or hud)), small)
		tallest = math.max(tallest, heights[i])
	end
	local sheetWidth = if split then inner - gap - listWidth elseif radial then w else inner
	local labelHeight = 0
	local wasVisible = detail.Visible
	detail.Visible = split or stack or radial
	if wasVisible ~= detail.Visible then
		if detail.Visible and chosen then
			drawPreview(chosen)
		else
			art:ClearAllChildren()
		end
	end
	local compactSheet = stack and compact
	local labelWidth = math.max(1, sheetWidth - (if compactSheet then 68 else 20))
	if detail.Visible then
		for _, row in rows do
			caption.Text = row.data.text
			labelHeight = math.max(labelHeight, height(caption, labelWidth))
		end
		caption.Text = if chosen then chosen.text else ""
	end
	local imageSize = if compactSheet then 36 elseif split then 126 elseif radial then 60 else 64
	local sheetHeight = if compactSheet then math.max(52, labelHeight + 16) else imageSize + labelHeight + 46
	if radial then
		tallest = math.max(tallest, math.ceil(sheetHeight / 2))
	end
	local origin = if stack then start + sheetHeight + gap else start
	content.Position = UDim2.fromOffset(pad, origin)
	lines.Position = content.Position
	local previous: { number } = {}
	local prevY = 0
	y = 0
	local first = 1
	local level = 1
	while first <= #rows do
		local n = math.min(if branch then math.min(level, cols) else cols, #rows - first + 1)
		local cell = w
		if paired and first == 2 then
			n, cell = 2, pairWidth
		end
		local centers: { number } = {}
		local band = 0
		for offset = 0, n - 1 do
			local i = first + offset
			local x = math.floor((listWidth - (cell + gap) * n + gap) / 2) + offset * (cell + gap)
			local top = y
			local h = heights[i]
			if progress then
				x = 24
				local cy = top + h / 2
				if i > 1 then
					connect(8, prevY, 8, cy)
				end
				local dot = frame(lines, "Point", colors.accent)
				place(dot, 2, cy - 6, 12, 12)
				corner(dot, 6)
				prevY = cy
			elseif map then
				x = if i % 2 == 0 then inner - w else 0
				if i > 1 then
					connect(previous[1], prevY, x + w / 2, y + h / 2)
				end
			elseif radial then
				-- Los huecos rodean la ficha, con filas superior e inferior centradas.
				if #rows > 6 then
					x = ({ 0, 1, 2, 2, 2, 1, 0, 0 })[i] * (w + gap)
					top = ({ 0, 0, 0, 1, 3, 3, 3, 2 })[i] * (tallest + gap)
				else
					local slot = if #rows == 2
						then (if i == 1 then 2 else 6)
						else 1 + math.floor((i - 1) * 6 / #rows)
					x = ({ 1, 2, 2, 1, 0, 0 })[slot] * (w + gap)
					top = ({ 0, 1, 2, 3, 2, 1 })[slot] * (tallest + gap)
				end
			elseif branch and #previous > 0 then
				local parent = math.ceil((offset + 1) * #previous / n)
				connect(previous[parent], prevY, x + w / 2, top + h / 2)
			end
			place(ordered[i].box, x, top, cell, h)
			local handle = ordered[i].handle
			if handle then
				place(handle, x + w - 46, top + (h - 44) / 2, 44, 44)
			end
			centers[offset + 1] = x + w / 2
			band = math.max(band, h)
		end
		if not progress then
			prevY = y + band / 2
		end
		previous = centers
		y += band + step
		first += n
		level += 1
	end
	y = math.max(0, y - step)
	if radial then
		y = 4 * tallest + 3 * gap
	end
	if detail.Visible then
		local dx = if split then listWidth + gap elseif radial then w + gap else 0
		local dy = if radial then (y - sheetHeight) / 2 else 0
		place(detail, pad + dx, start + dy, sheetWidth, sheetHeight)
		art.Size = UDim2.fromOffset(imageSize, imageSize)
		if compactSheet then
			art.Position = UDim2.fromOffset(28, (sheetHeight - imageSize) / 2)
			place(caption, 56, (sheetHeight - labelHeight) / 2, labelWidth, labelHeight)
		else
			art.Position = UDim2.new(0.5, 0, 0, 16)
			place(caption, 10, imageSize + 30, labelWidth, labelHeight)
		end
	end
	if split then
		y = math.max(y, sheetHeight)
	end
	content.Size = UDim2.fromOffset(inner, y)
	lines.Size = content.Size
	local total = origin + y + pad
	if style and hud and subtitle.Visible and total > cap then
		subtitle.Visible = false
		total -= start - pad
		content.Position = UDim2.fromOffset(pad, pad)
		lines.Position = content.Position
	end
	panel.Size = UDim2.fromOffset(width, math.min(cap, total))
	scroll.CanvasSize = UDim2.fromOffset(0, total)
	wireDirections()
	local current = selected()
	if current then
		reveal(current)
	end
end
local function focus()
	if layer.Enabled and not gui.SelectedObject and input.PreferredInput == Enum.PreferredInput.Gamepad then
		gui.SelectedObject = preferredButton()
	end
end
-- Reservar una empuñadura independiente evita activar el botón al soltar.
local function movable(item: Item): boolean
	return allowReorder
		and (page.layout == "grid" or page.layout == "hotbar")
		and item.kind == "button"
		and item.to == nil
end
local function handleFor(item: Item)
	local grip = frame(content, "ReorderHandle", colors.panel)
	grip.ZIndex = 3
	grip.Active = true
	corner(grip, 8)
	for k = 1, 3 do
		place(frame(grip, "Line", colors.text), 12, 11 + 5 * k, 20, 2)
	end
	local detector = Instance.new("UIDragDetector")
	detector.ResponseStyle = Enum.UIDragDetectorResponseStyle.CustomOffset
	detector.Parent = grip
	local start = Vector2.zero
	local origin = UDim2.fromOffset(0, 0)
	detector.DragStart:Connect(function(point)
		start = point
		origin = grip.Position
		grip.ZIndex = 4
	end)
	detector.DragContinue:Connect(function(point)
		grip.Position = origin + UDim2.fromOffset(point.X - start.X, point.Y - start.Y)
	end)
	detector.DragEnd:Connect(function(point)
		grip.ZIndex = 3
		grip.Position = origin
		if not layer.Enabled or grip.Parent ~= content then
			return
		end
		local center = content.AbsolutePosition
			+ Vector2.new(origin.X.Offset + 22, origin.Y.Offset + 22)
			+ point
			- start
		for _, row in rows do
			local localPos = center - row.box.AbsolutePosition
			local size = row.box.AbsoluteSize
			if localPos.X >= 0 and localPos.X < size.X and localPos.Y >= 0 and localPos.Y < size.Y then
				reorder:Fire(page.id, item.id, row.data.id)
				return
			end
		end
	end)
	return grip
end
local transition: Tween? = nil
local function animate()
	if transition then
		transition:Cancel()
	end
	panel.BackgroundTransparency = 0
	if
		not style
		or style.motion == 0
		or gui.ReducedMotionEnabled
		or layer:GetAttribute("ReduceMotion") == true
	then
		return
	end
	panel.BackgroundTransparency = 0.16 * gui.PreferredTransparency
	local effect = game:GetService("TweenService"):Create(
		panel,
		TweenInfo.new(style.motion / 1000, Enum.EasingStyle.Quad),
		{ BackgroundTransparency = 0 }
	)
	transition = effect
	effect:Play()
end
local function show(screenId: string)
	local nextPage = pages[screenId]
	if not nextPage then
		return
	end
	local current = selected()
	local keepFocus = current ~= nil
	if current then
		remembered[page.id] = current.Name
		gui.SelectedObject = nil
	end
	page = nextPage
	local hud = overlay()
	shade.BackgroundTransparency = if hud then 1 else 0.18
	shade.Active = not hud
	panel.AnchorPoint = if hud then Vector2.new(1, 0) else Vector2.new(0.5, 0.5)
	panel.Position = if hud then UDim2.new(1, -12, 0, 12) else UDim2.fromScale(0.5, 0.5)
	if page.layout == "dialogue" or page.layout == "hotbar" then
		panel.AnchorPoint = Vector2.new(0.5, 1)
		panel.Position = UDim2.new(0.5, 0, 1, -12)
	elseif page.layout == "rail" then
		panel.AnchorPoint = Vector2.new(0, 0.5)
		panel.Position = UDim2.new(0, 12, 0.5, 0)
	end
	chosen = nil
	detail.Visible = false
	art:ClearAllChildren()
	title.Text = if family == "sport" or family == "orbit" then string.upper(page.title) else page.title
	subtitle.Text = page.subtitle
	content:ClearAllChildren()
	table.clear(rows)
	table.clear(buttons)
	table.clear(commands)
	scroll.CanvasPosition = Vector2.new(0, 0)

	for _, data in page.items do
		local clickable = data.kind == "button" or data.kind == "toggle"
		local primary = data.kind == "button" and data.primary
		local ink = if primary then colors.onAccent else colors.text
		local bg = if primary
			then colors.accent
			elseif family == "terminal" or family == "shadow" then colors.panel:Lerp(colors.text, 0.04)
			else colors.panel:Lerp(colors.text, 0.08)
		local box: GuiObject
		if clickable then
			local button = Instance.new("TextButton")
			button.Text = ""
			button.BackgroundColor3 = bg
			button.BorderSizePixel = 0
			button.SelectionOrder = #buttons + 1
			button.Selectable = true
			button.Parent = content
			if style then
				local ring = Instance.new("UIStroke")
				ring.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
				ring.Color = colors.accent
				ring.Thickness = 2
				ring.Enabled = false
				ring.Parent = button
				button.MouseEnter:Connect(function()
					ring.Enabled = true
					inspect(data)
				end)
				button.MouseLeave:Connect(function()
					ring.Enabled = gui.SelectedObject == button
				end)
				button.SelectionGained:Connect(function()
					ring.Enabled = true
				end)
				button.SelectionLost:Connect(function()
					ring.Enabled = false
				end)
			end
			button.SelectionGained:Connect(function()
				if style then
					inspect(data)
				end
				reveal(button)
			end)
			local function press()
				if button.Parent ~= content or not layer.Enabled then
					return
				end
				count += 1
				layer:SetAttribute("LastInput", data.id)
				layer:SetAttribute("LastActionId", data.action or "")
				layer:SetAttribute("InputCount", count)
				if style then
					inspect(data)
				end
				if data.to then
					show(data.to)
					return
				end
				if data.kind == "toggle" then
					data.value = not data.value
					if style and data.action == "motion" then
						layer:SetAttribute("ReduceMotion", data.value)
					end
					layout()
				end
				action:Fire(page.id, data.id, data.action, data.value)
			end
			commands[button] = press
			button.Activated:Connect(function(source: InputObject)
				if not lastEnter or source ~= lastEnter then
					press()
				end
			end)
			table.insert(buttons, button)
			box = button
		else
			box = frame(content, data.id, bg)
			if style and hud then
				box.BackgroundTransparency = 1
			end
		end
		box.Name = data.id
		corner(box, rowRadius)
		if style and clickable then
			trim(box, primary == true)
		end
		local row: Row = {
			box = box,
			text = label(box, "Text", data.text, if hud then 14 else 16, ink, clickable),
			data = data,
		}
		if movable(data) then
			row.handle = handleFor(data)
		end
		if data.icon then
			row.icon = drawIcon(box, data.icon, ink)
		end
		if data.kind == "meter" or data.kind == "toggle" then
			local bar = frame(box, "Track", colors.panel:Lerp(colors.text, 0.25))
			local mark = frame(bar, "Value", colors.accent)
			if data.kind == "toggle" then
				bar.AnchorPoint = Vector2.new(1, 0.5)
				bar.Position = UDim2.new(1, -14, 0.5, 0)
				bar.Size = UDim2.fromOffset(40, 22)
				mark.Size = UDim2.fromOffset(16, 16)
			end
			corner(bar, 11)
			corner(mark, 8)
			row.bar, row.mark = bar, mark
		end
		table.insert(rows, row)
	end
	if style then
		local first = rows[1].data
		for _, row in rows do
			if row.data.kind == "button" then
				first = row.data
				break
			end
		end
		inspect(first)
	end
	for i, button in buttons do
		button.NextSelectionUp = buttons[i - 1] or buttons[#buttons]
		button.NextSelectionDown = buttons[i + 1] or buttons[1]
	end
	layout()
	layer:SetAttribute("Screen", screenId)
	animate()
	if keepFocus and layer.Enabled then
		gui.SelectedObject = preferredButton()
	else
		focus()
	end
end
reorder.Event:Connect(function(id: string, from: string, to: string)
	if not layer.Enabled or id ~= page.id or from == to then
		return
	end
	local a, b = 0, 0
	for index, item in page.items do
		if movable(item) then
			if item.id == from then
				a = index
			end
			if item.id == to then
				b = index
			end
		end
	end
	if a == 0 or b == 0 then
		return
	end
	local previous = scroll.CanvasPosition
	page.items[a], page.items[b] = page.items[b], page.items[a]
	show(page.id)
	scroll.CanvasPosition = previous
end)
-- Invocar después de un fotograma de presentación. Posiciones en el lienzo, no en la pantalla.
local snapshot = Instance.new("BindableFunction")
snapshot.Name = "Snapshot"
snapshot.OnInvoke = function()
	local items = {}
	for _, row in rows do
		local pos = row.box.AbsolutePosition - scroll.AbsolutePosition + scroll.CanvasPosition
		table.insert(items, {
			id = row.data.id,
			x = pos.X,
			y = pos.Y,
			width = row.box.AbsoluteSize.X,
			height = row.box.AbsoluteSize.Y,
			fits = row.text.TextFits,
		})
	end
	return {
		screen = page.id,
		width = scroll.AbsoluteSize.X,
		height = scroll.AbsoluteSize.Y,
		canvasHeight = scroll.AbsoluteCanvasSize.Y,
		items = items,
	}
end
snapshot.Parent = layer
navigate.Event:Connect(show)
update.Event:Connect(function(screenId: string, id: string, text: string?, value: any)
	local target = pages[screenId]
	if not target then
		return
	end
	for i, data in target.items do
		if data.id ~= id then
			continue
		end
		if type(text) == "string" and #text <= 512 and utf8.len(text) then
			data.text = text
		end
		if
			(data.kind == "toggle" and type(value) == "boolean")
			or (data.kind == "meter" and type(value) == "number" and value >= 0 and value <= 1)
		then
			data.value = value
		end
		if target == page then
			local row = rows[i]
			local mark = row.mark
			if
				data.kind == "meter"
				and mark
				and type(data.value) == "number"
				and row.text.Text == data.text
			then
				-- El progreso puede cambiar cada fotograma. No reconstruir la disposición.
				mark.Size = UDim2.fromScale(data.value, 1)
			else
				row.text.Text = data.text
				layout()
			end
		end
		return
	end
end)
layer:GetPropertyChangedSignal("Enabled"):Connect(function()
	if not layer.Enabled and selected() then
		gui.SelectedObject = nil
	else
		focus()
	end
end)
shade:GetPropertyChangedSignal("AbsoluteSize"):Connect(layout)
layer.Parent = host
show(spec.start)
local listeners: { RBXScriptConnection } = {}
local function listen(signal: RBXScriptSignal, handler: () -> ())
	table.insert(listeners, signal:Connect(handler))
end
listen(input:GetPropertyChangedSignal("PreferredInput"), function()
	layout()
	focus()
end)
if style then
	listen(gui:GetPropertyChangedSignal("PreferredTransparency"), layout)
	listen(gui:GetPropertyChangedSignal("PreferredTextSize"), layout)
	listen(gui:GetPropertyChangedSignal("ReducedMotionEnabled"), function()
		if gui.ReducedMotionEnabled then
			animate()
		end
	end)
end
local keyboard = input.InputBegan:Connect(function(key: InputObject, processed: boolean)
	if processed or not layer.Enabled or input:GetFocusedTextBox() or #buttons == 0 then
		return
	end
	local current = selected()
	local step = key.KeyCode == Enum.KeyCode.Tab or key.KeyCode == Enum.KeyCode.F6
	if step and (not gui.SelectedObject or current) then
		local reverse = input:IsKeyDown(Enum.KeyCode.LeftShift) or input:IsKeyDown(Enum.KeyCode.RightShift)
		if current then
			local index = current.SelectionOrder
			gui.SelectedObject = if reverse
				then buttons[index - 1] or buttons[#buttons]
				else buttons[index + 1] or buttons[1]
		else
			gui.SelectedObject = if reverse then buttons[#buttons] else buttons[1]
		end
	elseif current and key.KeyCode == Enum.KeyCode.Return then
		local press = commands[current]
		if press then
			lastEnter = key
			press()
		end
	elseif current and key.KeyCode == Enum.KeyCode.Up then
		gui.SelectedObject = current.NextSelectionUp
	elseif current and key.KeyCode == Enum.KeyCode.Down then
		gui.SelectedObject = current.NextSelectionDown
	elseif style and current and key.KeyCode == Enum.KeyCode.Left then
		gui.SelectedObject = current.NextSelectionLeft
	elseif style and current and key.KeyCode == Enum.KeyCode.Right then
		gui.SelectedObject = current.NextSelectionRight
	elseif current and key.KeyCode == Enum.KeyCode.F7 then
		gui.SelectedObject = nil
	end
end)
layer.Destroying:Connect(function()
	if transition then
		transition:Cancel()
	end
	for _, listener in listeners do
		listener:Disconnect()
	end
	keyboard:Disconnect()
end)
"""
