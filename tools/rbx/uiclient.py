"""Exportación autónoma de una interfaz validada al árbol de StarterPlayerScripts."""
import json

from . import uiicons, uispec


def render(spec):
    uispec.validate(spec)
    names = {item["icon"] for page in spec["screens"] for item in page["items"] if "icon" in item}
    icons = {key: uiicons.rects(key) for key in sorted(names)}
    raw = json.dumps(dict(spec=spec, icons=icons), ensure_ascii=False, allow_nan=False,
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
type Design = { id: string, title: string, start: string, screens: { Page }, theme: { [string]: string } }
type Bundle = { spec: Design, icons: { [string]: { { number } } } }

-- JSONDecode analiza datos locales. No se habilita HTTP ni se descargan recursos.
local bundle: Bundle = game:GetService("HttpService"):JSONDecode(
	[=[@BUNDLE@]=]
)
local spec = bundle.spec
local gui = game:GetService("GuiService")
local input = game:GetService("UserInputService")
local measure = game:GetService("TextService")
local host = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")
local name = "HarnessUI_" .. spec.id
if host:FindFirstChild(name) then
	return
end

local layer = Instance.new("ScreenGui")
layer.Name = name
layer.ResetOnSpawn = false
layer.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
layer.SafeAreaCompatibility = Enum.SafeAreaCompatibility.None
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

local colors: { [string]: Color3 } = {}
for key, value in spec.theme do
	colors[key] = Color3.fromHex(value)
end
local pages: { [string]: Page } = {}
for _, page in spec.screens do
	pages[page.id] = page
end
local page = pages[spec.start]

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
corner(panel, 18)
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
	field.Font = if bold then Enum.Font.BuilderSansBold else Enum.Font.BuilderSans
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

local function drawIcon(parent: Instance, key: string, color: Color3)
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
end

type Row = { box: GuiObject, text: TextLabel, data: Item, bar: Frame?, mark: Frame? }
local rows: { Row } = {}
local buttons: { TextButton } = {}
local commands: { [GuiObject]: () -> () } = {}
local lastEnter: InputObject? = nil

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
local function layout()
	local size = shade.AbsoluteSize
	local hud = page.layout == "hud"
	local width = math.max(1, math.min(if hud then 254 else 520, size.X - 24))
	local pad = if hud then 8 else 16
	local inner = math.max(1, width - pad * 2)
	local y = 16
	for i, field in { brand, title, subtitle } do
		local h = math.max(height(field, inner), if i == 2 then 30 else 0)
		field.Position = UDim2.fromOffset(16, y)
		field.Size = UDim2.fromOffset(inner, h)
		y += h + (if i == 1 then 6 elseif i == 2 then 4 else 16)
	end
	local start = math.max(y, 126)
	brand.Visible = not hud
	title.Visible = not hud
	subtitle.Visible = not hud or subtitle.Text ~= ""
	if hud then
		start = pad
		if subtitle.Visible then
			subtitle.Position = UDim2.fromOffset(pad, pad)
			start += subtitle.Size.Y.Offset + 6
		end
	end
	content.Position = UDim2.fromOffset(pad, start)
	y = 0
	for i, row in rows do
		local data = row.data
		local left = if data.icon then 46 else 14
		local right = if data.kind == "toggle" then 64 else 14
		local room = math.max(1, inner - left - right)
		local h = height(row.text, room)
		local gap = if data.kind == "meter" then 14 else 0
		local rowHeight = if hud then math.max(46, h + 12 + gap) else math.max(56, h + 24 + gap)
		if i > 1 then
			y += if hud then 6 else 10
		end
		row.box.Position = UDim2.fromOffset(0, y)
		row.box.Size = UDim2.fromOffset(inner, rowHeight)
		local textTop = math.floor((rowHeight - h - gap) / 2)
		row.text.Position = UDim2.fromOffset(left, textTop)
		row.text.Size = UDim2.fromOffset(room, h)
		local bar, mark = row.bar, row.mark
		if data.kind == "meter" and bar and mark and type(data.value) == "number" then
			bar.Position = UDim2.fromOffset(left, textTop + h + 8)
			bar.Size = UDim2.fromOffset(room, 6)
			mark.Size = UDim2.fromScale(data.value, 1)
		elseif data.kind == "toggle" and bar and mark then
			bar.BackgroundColor3 = if data.value then colors.accent else colors.muted
			mark.BackgroundColor3 = if data.value then colors.onAccent else colors.panel
			mark.Position = UDim2.fromOffset(if data.value then 21 else 3, 3)
		end
		y += rowHeight
	end
	content.Size = UDim2.fromOffset(inner, y)
	local total = start + y + pad
	panel.Size = UDim2.fromOffset(width, math.min(math.max(1, size.Y - 24), total))
	scroll.CanvasSize = UDim2.fromOffset(0, total)
	local current = selected()
	if current then
		reveal(current)
	end
end

local function focus()
	if layer.Enabled and not gui.SelectedObject and input.PreferredInput == Enum.PreferredInput.Gamepad then
		gui.SelectedObject = buttons[1]
	end
end
local function show(screenId: string)
	local nextPage = pages[screenId]
	if not nextPage then
		return
	end
	local keepFocus = selected() ~= nil
	if keepFocus then
		gui.SelectedObject = nil
	end
	page = nextPage
	local hud = page.layout == "hud"
	shade.BackgroundTransparency = if hud then 1 else 0.18
	shade.Active = not hud
	panel.AnchorPoint = if hud then Vector2.new(1, 0) else Vector2.new(0.5, 0.5)
	panel.Position = if hud then UDim2.new(1, -12, 0, 12) else UDim2.fromScale(0.5, 0.5)
	title.Text = page.title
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
		local bg = if primary then colors.accent else colors.panel:Lerp(colors.text, 0.08)
		local box: GuiObject
		if clickable then
			local button = Instance.new("TextButton")
			button.Text = ""
			button.BackgroundColor3 = bg
			button.BorderSizePixel = 0
			button.SelectionOrder = #buttons + 1
			button.Selectable = true
			button.Parent = content
			button.SelectionGained:Connect(function()
				reveal(button)
			end)
			local function press()
				if button.Parent ~= content or not layer.Enabled then
					return
				end
				if data.to then
					show(data.to)
					return
				end
				if data.kind == "toggle" then
					data.value = not data.value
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
		end
		box.Name = data.id
		corner(box, 12)
		local row: Row = {
			box = box,
			text = label(box, "Text", data.text, if hud then 14 else 16, ink, clickable),
			data = data,
		}
		if data.icon then
			drawIcon(box, data.icon, ink)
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
	for i, button in buttons do
		button.NextSelectionUp = buttons[i - 1] or buttons[#buttons]
		button.NextSelectionDown = buttons[i + 1] or buttons[1]
	end
	layout()
	layer:SetAttribute("Screen", screenId)
	if keepFocus and layer.Enabled then
		gui.SelectedObject = buttons[1]
	else
		focus()
	end
end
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
			rows[i].text.Text = data.text
			layout()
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
local gamepad = input:GetPropertyChangedSignal("PreferredInput"):Connect(focus)
local keyboard = input.InputBegan:Connect(function(key: InputObject, processed: boolean)
	if processed or not layer.Enabled or input:GetFocusedTextBox() or #buttons == 0 then
		return
	end
	local current = selected()
	local step = key.KeyCode == Enum.KeyCode.Tab or key.KeyCode == Enum.KeyCode.F6
	if step and (not gui.SelectedObject or current) then
		local reverse = input:IsKeyDown(Enum.KeyCode.LeftShift) or input:IsKeyDown(Enum.KeyCode.RightShift)
		if current then
			gui.SelectedObject = if reverse then current.NextSelectionUp else current.NextSelectionDown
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
	elseif current and key.KeyCode == Enum.KeyCode.F7 then
		gui.SelectedObject = nil
	end
end)
layer.Destroying:Connect(function()
	gamepad:Disconnect()
	keyboard:Disconnect()
end)
"""
