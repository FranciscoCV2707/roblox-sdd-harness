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
local goal = label(panel, "Goal", config.text, Enum.Font.BuilderSans, 15)
goal.Size = UDim2.fromScale(1, 0)
goal.AutomaticSize = Enum.AutomaticSize.Y
goal.LayoutOrder = 3
goal.Text = config.goal
local status = label(panel, "Status", config.accent, Enum.Font.BuilderSansBold, 15)
status.Size = UDim2.fromScale(1, 0)
status.AutomaticSize = Enum.AutomaticSize.Y
status.LayoutOrder = 4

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
local function refresh()
	local progress = numeric("LabProgress", 0)
	local round = numeric("LabRound", 1)
	local mask = numeric("LabMask", 0)
	local won = player:GetAttribute("LabWon") == true
	local remaining = math.max(0, math.ceil(numeric("LabRestartAt", 0) - workspace:GetServerTimeNow()))
	score.Text = string.format("%d / %d", progress, config.count)
	fill.Size = UDim2.fromScale(math.clamp(progress / config.count, 0, 1), 1)
	fill.Visible = progress > 0
	goal.Visible = not won
	if won then
		status.Text = string.format(
			"%s · Reinicio en %d s",
			if mode == "team" then "¡Lo lograron!" else "¡Objetivo logrado!",
			remaining
		)
	else
		local action = if mode == "route"
			then string.format("Siguiente · %02d", progress + 1)
			elseif mode == "team" then "Progreso en equipo"
			else "Exploración libre"
		status.Text = string.format("Ronda %d   /   %s", round, action)
	end
	for i, marker in markers do
		local found = bit32.btest(mask, bit32.lshift(1, i - 1))
		local nextPoint = mode == "route" and i == progress + 1
		local active = not found and (nextPoint or mode ~= "route")
		marker.gui.MaxDistance = if nextPoint then 800 elseif active then 100 else 36
		marker.disc.BackgroundColor3 = if active then config.accent else config.panel
		marker.text.TextColor3 = if active then config.panel else config.text
		marker.text.Text = if found
			then "✓"
			else (if nextPoint then "› " else "") .. string.format("%02d", i)
	end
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
for _, name in { "LabProgress", "LabMask", "LabWon", "LabRestartAt", "LabRound" } do
	table.insert(connections, player:GetAttributeChangedSignal(name):Connect(refresh))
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
