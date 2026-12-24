--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local config = require(ReplicatedStorage.LabConfig)
local player = Players.LocalPlayer
local host = player:WaitForChild("PlayerGui")
local previous = host:FindFirstChild("LabHUD")
if previous then
	previous:Destroy()
end

local hud = Instance.new("ScreenGui")
hud.Name = "LabHUD"
hud.ResetOnSpawn = false
hud.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
hud.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
local mode = config.mode
local steps = config.mechanics.steps
local radius = if config.family == "shadow" or config.family == "orbit" then 3 else 10
local heading = if config.family == "journal"
	then Enum.Font.Antique
	elseif config.family == "orbit" then Enum.Font.Code
	else Enum.Font.BuilderSansBold
local function box(parent: Instance, name: string, color: Color3, curve: number): Frame
	local frame = Instance.new("Frame")
	frame.Name = name
	frame.BackgroundColor3 = color
	frame.BorderSizePixel = 0
	frame.Parent = parent
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, curve)
	corner.Parent = frame
	return frame
end
local function label(parent: Instance, name: string, color: Color3, font: Enum.Font, size: number): TextLabel
	local field = Instance.new("TextLabel")
	field.Name = name
	field.BackgroundTransparency = 1
	field.TextColor3 = color
	field.Font = font
	field.TextSize = size
	field.TextXAlignment = Enum.TextXAlignment.Left
	field.TextWrapped = true
	field.Text = ""
	field.Parent = parent
	return field
end
local panel = box(hud, "Panel", config.panel, radius)
panel.Position = UDim2.fromOffset(10, 10)
panel.Size = UDim2.new(1, -20, 0, 0)
panel.AutomaticSize = Enum.AutomaticSize.Y
local limits = Instance.new("UISizeConstraint")
limits.MaxSize = Vector2.new(324, 4096)
limits.Parent = panel
local padding = Instance.new("UIPadding")
padding.PaddingTop = UDim.new(0, 10)
padding.PaddingBottom = UDim.new(0, 10)
padding.PaddingLeft = UDim.new(0, 14)
padding.PaddingRight = UDim.new(0, 14)
padding.Parent = panel
local layout = Instance.new("UIListLayout")
layout.SortOrder = Enum.SortOrder.LayoutOrder
layout.Padding = UDim.new(0, 5)
layout.Parent = panel

local banner = box(panel, "Heading", config.panel, 0)
banner.LayoutOrder = 1
banner.Size = UDim2.fromScale(1, 0)
banner.AutomaticSize = Enum.AutomaticSize.Y
local title = label(banner, "Title", config.text, heading, 18)
title.Size = UDim2.new(1, -82, 0, 23)
title.AutomaticSize = Enum.AutomaticSize.Y
title.Text = config.title
local score = label(banner, "Score", config.accent, Enum.Font.BuilderSansBold, 17)
score.Size = UDim2.fromOffset(80, 23)
score.Position = UDim2.new(1, -80, 0, 0)
score.TextXAlignment = Enum.TextXAlignment.Right
score.AutomaticSize = Enum.AutomaticSize.Y

local rail = box(panel, "Rail", config.panel:Lerp(config.text, 0.20), 3)
rail.LayoutOrder = 2
rail.Size = UDim2.new(1, 0, 0, 6)
local fill = box(rail, "Progress", config.accent, 3)
local totals = label(panel, "Totals", config.text, Enum.Font.BuilderSansBold, 15)
totals.Size = UDim2.fromScale(1, 0)
totals.AutomaticSize = Enum.AutomaticSize.Y
totals.LayoutOrder = 3
local focus = box(panel, "Focus", config.panel, radius)
focus.Size = UDim2.new(1, 0, 0, 44)
focus.AutomaticSize = Enum.AutomaticSize.Y
focus.LayoutOrder = 4
local goal = label(focus, "Goal", config.text, Enum.Font.BuilderSans, 15)
goal.Size = UDim2.new(1, -67, 0, 44)
goal.AutomaticSize = Enum.AutomaticSize.Y
local cycle = Instance.new("TextButton")
cycle.Name = "Next"
cycle.Font = Enum.Font.BuilderSansBold
cycle.TextSize = 15
cycle.Text = "Otra ›"
cycle.TextColor3 = config.panel
cycle.BackgroundColor3 = config.accent
cycle.BorderSizePixel = 0
cycle.Size = UDim2.fromOffset(58, 44)
cycle.Position = UDim2.new(1, -58, 0, 0)
cycle.Parent = focus
local corner = Instance.new("UICorner")
corner.CornerRadius = UDim.new(0, radius)
corner.Parent = cycle
local status = label(panel, "Status", config.accent, Enum.Font.BuilderSansBold, 15)
status.Size = UDim2.fromScale(1, 0)
status.AutomaticSize = Enum.AutomaticSize.Y
status.LayoutOrder = 5

type Marker = { gui: BillboardGui, disc: Frame, text: TextLabel }
local markers: { [number]: Marker } = {}
local function makeMarker(plate: BasePart, index: number)
	local gui = Instance.new("BillboardGui")
	gui.Name = "Point" .. index
	gui.ResetOnSpawn = false
	gui.Adornee = plate
	gui.Size = UDim2.fromOffset(50, 34)
	gui.StudsOffsetWorldSpace = Vector3.new(0, 3.5, 0)
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.Parent = host
	local disc = box(gui, "Tag", config.panel, radius)
	disc.Size = UDim2.fromScale(1, 1)
	local text = label(disc, "Index", config.text, Enum.Font.BuilderSansBold, 16)
	text.TextXAlignment = Enum.TextXAlignment.Center
	text.Size = UDim2.fromScale(1, 1)
	markers[index] = { gui = gui, disc = disc, text = text }
end

local function numeric(name: string, default: number): number
	local value = player:GetAttribute(name)
	return if type(value) == "number" then value else default
end
local function visited(mask: number, index: number): boolean
	return bit32.btest(mask, bit32.lshift(1, index - 1))
end

-- La vista solo orienta al jugador. El servidor evalúa cada contacto por separado.
local function lockReason(index: number, mask: number, balance: number): string?
	local step = steps[index]
	for _, required in step.requires :: { number } do
		if not visited(mask, required) then
			return string.format("Primero activa la meta %02d", required)
		end
	end
	if balance < step.cost then
		return string.format("Te falta saldo · %d", step.cost - balance)
	end
	return nil
end

local selected = 0
local lastMask = -1
local function refresh()
	local progress = numeric("LabProgress", 0)
	local round = numeric("LabRound", 1)
	local mask = numeric("LabMask", 0)
	local balance = numeric("LabBalance", 0)
	local points = numeric("LabScore", 0)
	local won = player:GetAttribute("LabWon") == true
	local remaining = math.max(0, math.ceil(numeric("LabRestartAt", 0) - workspace:GetServerTimeNow()))
	score.Text = string.format("%d / %d", progress, config.count)
	totals.Text = string.format("Saldo %d    ·    Puntos %d", balance, points)
	fill.Size = UDim2.fromScale(math.clamp(progress / config.count, 0, 1), 1)
	fill.Visible = progress > 0
	focus.Visible = not won and progress < config.count
	cycle.Visible = progress < config.count - 1
	local first, available = 0, 0
	for i = 1, config.count do
		if not visited(mask, i) and not lockReason(i, mask, balance) then
			if first == 0 then
				first = i
			end
			available += 1
		end
	end
	if lastMask ~= mask or selected == 0 or visited(mask, selected) then
		selected = first
	end
	lastMask = mask
	if won then
		status.Text = string.format(
			"%s · Reinicio en %d s",
			if mode == "team" then "¡Lo lograron!" else "¡Objetivo logrado!",
			remaining
		)
	elseif selected > 0 then
		local detail = steps[selected]
		goal.Text = string.format(
			"%02d · %s\nCoste %d   +%d saldo   +%d pts",
			selected,
			detail.label,
			detail.cost,
			detail.grant,
			detail.points
		)
		status.Text = lockReason(selected, mask, balance)
			or string.format(
				"%s %d · Disponibles %d",
				if mode == "team" then "Equipo · Ronda" else "Ronda",
				round,
				available
			)
	else
		goal.Text = "Actualizando metas…"
		status.Text = "Sin metas disponibles"
	end
	for i, marker in markers do
		local found = visited(mask, i)
		local active = not found and not lockReason(i, mask, balance)
		local watching = i == selected
		marker.gui.MaxDistance = if watching then 800 elseif active then 100 else 36
		marker.disc.BackgroundColor3 = if active then config.accent else config.panel
		marker.text.TextColor3 = if active then config.panel else config.text
		marker.text.Text = if found
			then "✓"
			else (if watching then "› " else "") .. string.format("%02d", i)
	end
	hud:SetAttribute("LabBalance", balance)
	hud:SetAttribute("LabScore", points)
	hud:SetAttribute("LabMask", mask)
	hud:SetAttribute("LabProgress", progress)
	hud:SetAttribute("LabRound", round)
	hud:SetAttribute("LabWon", won)
end
local connections: { RBXScriptConnection } = {}
local running = true
hud.Destroying:Connect(function()
	running = false
	for _, c in connections do
		c:Disconnect()
	end
	for _, marker in markers do
		marker.gui:Destroy()
	end
end)
table.insert(
	connections,
	cycle.Activated:Connect(function()
		local mask = numeric("LabMask", 0)
		for offset = 1, config.count do
			local index = (selected + offset - 1) % config.count + 1
			if not visited(mask, index) then
				selected = index
				refresh()
				break
			end
		end
	end)
)
-- Agrupar la actualización de varios atributos de una misma acción.
local scheduled = false
local function schedule()
	if scheduled then
		return
	end
	scheduled = true
	task.defer(function()
		scheduled = false
		if running then
			refresh()
		end
	end)
end
for _, name in { "LabProgress", "LabMask", "LabWon", "LabRestartAt", "LabRound", "LabBalance", "LabScore" } do
	table.insert(connections, player:GetAttributeChangedSignal(name):Connect(schedule))
end
hud.Parent = host
refresh()

local targets = workspace:WaitForChild("LabWorld"):WaitForChild("Targets")
local function added(child: Instance)
	local i = child:GetAttribute("Index")
	if child:IsA("BasePart") and type(i) == "number" and i >= 1 and i <= config.count and not markers[i] then
		makeMarker(child, i)
		refresh()
	end
end
table.insert(connections, targets.ChildAdded:Connect(added))
table.insert(
	connections,
	targets.ChildRemoved:Connect(function(child: Instance)
		for i, marker in markers do
			if marker.gui.Adornee == child then
				marker.gui:Destroy()
				markers[i] = nil
			end
		end
	end)
)
for _, node in targets:GetChildren() do
	added(node)
end
while running do
	if player:GetAttribute("LabWon") == true then
		refresh()
	end
	task.wait(0.3)
end
