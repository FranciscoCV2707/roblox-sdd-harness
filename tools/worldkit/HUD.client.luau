--!strict
game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config")
local p = game:GetService("Players").LocalPlayer
local config = require(game:GetService("ReplicatedStorage").Shared.Config)
local throttle = game:GetService("ReplicatedStorage"):WaitForChild("CourseDrive") :: RemoteEvent
local course = workspace:WaitForChild("Course")
local skin: any = nil
local palette = if skin then skin.theme else config.palette
local accent = Color3.fromHex(palette.accent)
local ink = if skin
	then Color3.fromHex(palette.panel)
	else Color3.fromHex(config.palette.ink):Lerp(Color3.new(0, 0, 0), 0.4)
local textColor = if skin then Color3.fromHex(palette.text) else Color3.new(1, 1, 1)
local fonts: { [string]: Enum.Font } = {
	Antique = Enum.Font.Antique,
	Code = Enum.Font.Code,
	SciFi = Enum.Font.SciFi,
	Cartoon = Enum.Font.Cartoon,
	Gotham = Enum.Font.GothamBold,
	BuilderSans = Enum.Font.BuilderSansBold,
}
local strong = if skin then fonts[skin.style.font] else Enum.Font.GothamBold
local inset = if skin then skin.style.gap + 8 else 12
local lastRoom = ""
local wasDone = false
local previousGate = 0
local wasKey = false
local gui = Instance.new("ScreenGui")
gui.Name = "CourseHUD"
gui.ResetOnSpawn = false
gui.Parent = p:WaitForChild("PlayerGui")
local panel = Instance.new("Frame")
panel.AnchorPoint = Vector2.new(0.5, 0)
panel.Position = UDim2.new(0.5, 0, 0, 8)
panel.Size = UDim2.new(0.94, 0, 0, 101)
panel.BackgroundColor3 = ink
panel.BackgroundTransparency = 0.05
panel.Parent = gui
local limit = Instance.new("UISizeConstraint", panel)
limit.MaxSize = Vector2.new(520, 104)
local edge = Instance.new("UICorner", panel)
if skin then
	gui:SetAttribute("Design", skin.digest)
	gui:SetAttribute("Variant", skin.selected)
	gui:SetAttribute("Layout", skin.layout)
	edge.CornerRadius = UDim.new(0, skin.style.radius)
	local stroke = Instance.new("UIStroke", panel)
	stroke.Thickness = skin.style.stroke
	stroke.Color = accent
	stroke.Transparency = 0.72
	if skin.layout == "rail" then
		panel.AnchorPoint = Vector2.zero
		panel.Position = UDim2.new(0.03, 0, 0, 8)
		limit.MaxSize = Vector2.new(395, 104)
	elseif skin.layout == "hotbar" then
		limit.MaxSize = Vector2.new(655, 104)
	end
end
local function label(name: string, y: number, h: number, size: number, bold: boolean): TextLabel
	local t = Instance.new("TextLabel")
	t.Name = name
	t.Text = ""
	t.BackgroundTransparency = 1
	t.Font = if bold then strong else Enum.Font.GothamMedium
	t.TextColor3 = textColor
	t.TextWrapped = true
	t.TextScaled = true
	local reserve = if skin and y < 55 then 44 + skin.style.gap else 0
	t.Position = UDim2.fromOffset(inset + reserve, y)
	t.Size = UDim2.new(1, -2 * inset - reserve, 0, h)
	if skin and skin.layout == "rail" then
		t.TextXAlignment = Enum.TextXAlignment.Left
	end
	Instance.new("UITextSizeConstraint", t).MaxTextSize = size
	t.Parent = panel
	return t
end
local header = label("Totals", 5, 17, 13, true)
header.TextColor3 = accent:Lerp(textColor, 0.45)
local goalText = label("Goal", 23, 34, 18, true)
local notice = label("Hint", 57, 34, 14, false)
local bar = Instance.new("Frame")
bar.Position = UDim2.fromOffset(12, 92)
bar.BackgroundColor3 = accent
bar.BorderSizePixel = 0
bar.Size = UDim2.fromOffset(0, 4)
bar.Parent = panel
if skin and skin.layout == "hotbar" then
	bar.Position = UDim2.fromOffset(12, 2)
	bar.BackgroundColor3 = accent:Lerp(textColor, 0.2)
end
local highlight = Instance.new("Highlight")
highlight.FillColor = accent
highlight.OutlineColor = Color3.new(1, 1, 1)
highlight.FillTransparency = 0.42
highlight.Parent = gui
local signals = Instance.new("BillboardGui")
signals.Name = "Target"
signals.Size = UDim2.fromOffset(112, 25)
signals.StudsOffsetWorldSpace = Vector3.new(0, 8, 0)
signals.AlwaysOnTop = true
signals.Parent = gui
local tag = Instance.new("TextLabel")
tag.Size = UDim2.fromScale(1, 1)
tag.Font = Enum.Font.GothamBold
tag.TextColor3 = textColor
tag.BackgroundColor3 = panel.BackgroundColor3
tag.TextSize = 14
tag.Parent = signals
Instance.new("UICorner", tag)
local colors = {
	action = "action",
	combat = "action",
	drive = "action",
	race = "action",
	survive = "tension",
	stealth = "tension",
	dialogue = "dialogue",
}
local roomModes: { [string]: string } = {
	combat = "action",
	drive = "action",
	actors = "tension",
	dungeon = "tension",
	inventory = "explore",
	plot = "explore",
	story = "dialogue",
	systems = "explore",
}
local function sound(state: string, effect: string?)
	local audio = p:WaitForChild("PlayerScripts"):FindFirstChild("AdaptiveAudio")
	if not audio then
		return
	end
	if audio:GetAttribute("State") ~= state then
		audio:SetAttribute("State", state)
		audio:SetAttribute("Dialogue", state == "dialogue")
	end
	local event = audio:FindFirstChild("Effect")
	if effect and event and event:IsA("BindableEvent") then
		event:Fire(effect)
	end
end

local function getNumber(key: string): number
	return tonumber(p:GetAttribute(key)) or 0
end
local function journal()
	local open = Instance.new("TextButton")
	open.Name = "Journal"
	open.Text = "☰"
	open.TextSize = 19
	open.BackgroundColor3, open.TextColor3 = accent, Color3.fromHex(palette.onAccent)
	open.Position = UDim2.fromOffset(inset, 8)
	open.Size = UDim2.fromOffset(44, 44)
	open.Parent = panel
	Instance.new("UICorner", open).CornerRadius = UDim.new(0, skin.style.radius)
	local page = Instance.new("ScrollingFrame")
	page.Name = "Journey"
	page.Visible = false
	page.AnchorPoint = Vector2.new(0.5, 0)
	page.Size = UDim2.new(0.94, 0, 1, -130)
	page.Position = UDim2.new(0.5, 0, 0, 117)
	page.ScrollBarThickness = 5
	page.BackgroundColor3 = ink
	page.BackgroundTransparency = 0.02
	page.BorderSizePixel = 0
	page.ScrollingDirection = Enum.ScrollingDirection.Y
	page.CanvasSize = UDim2.new()
	page.AutomaticCanvasSize = Enum.AutomaticSize.Y
	page.Parent = gui
	Instance.new("UISizeConstraint", page).MaxSize = Vector2.new(520, 350)
	Instance.new("UICorner", page).CornerRadius = UDim.new(0, skin.style.radius)
	local list = Instance.new("UIListLayout")
	list.Padding = UDim.new(0, skin.style.gap)
	list.SortOrder = Enum.SortOrder.LayoutOrder
	list.HorizontalAlignment = Enum.HorizontalAlignment.Center
	list.Parent = page
	local function field(order: number, title: string)
		local row = Instance.new("TextLabel")
		row.LayoutOrder = order
		row.Size = UDim2.new(1, -2 * inset, 0, 36)
		row.AutomaticSize = Enum.AutomaticSize.Y
		row.TextWrapped = true
		row.BackgroundTransparency = 1
		row.TextXAlignment = Enum.TextXAlignment.Left
		row.TextColor3 = textColor
		row.Font = Enum.Font.BuilderSans
		row.TextSize = 16
		row.Text = title
		row.Parent = page
		return row
	end
	field(1, config.title).Font = strong
	local stock = field(2, "")
	local option = Instance.new("TextButton")
	option.Name = "Music"
	option.Font = Enum.Font.BuilderSansBold
	option.Size = UDim2.new(1, -2 * inset, 0, 44)
	option.LayoutOrder = 3
	option.BackgroundColor3 = accent
	option.TextColor3 = Color3.fromHex(palette.onAccent)
	option.TextSize = 16
	option.Parent = page
	Instance.new("UICorner", option).CornerRadius = UDim.new(0, skin.style.radius)
	local route = field(4, "")
	local function render()
		if not page.Visible then
			return
		end
		local sections = { string.format("Inventario · %d materiales", getNumber("Inventory")) }
		local tasks: any = config
		local rooms = tasks.activities or {}
		if rooms.inventory then
			table.insert(
				sections,
				if p:GetAttribute("HasTool") then "Taller · Con herramienta" else "Taller · Sin herramienta"
			)
		end
		if rooms.plot then
			table.insert(sections, string.format("Parcela · %d fichas", getNumber("PlotCredits")))
		end
		if rooms.systems then
			table.insert(sections, string.format("Desafíos · %d créditos", getNumber("ChallengeCredits")))
		end
		stock.Text = table.concat(sections, "\n")
		local lines = {}
		local index = getNumber("GoalIndex")
		for i, g in config.goals do
			local labelText = if i < index then "✓" elseif i == index then "→" else "·"
			table.insert(lines, labelText .. "  " .. g.label)
		end
		route.Text = table.concat(lines, "\n\n")
		local audio = p:WaitForChild("PlayerScripts"):FindFirstChild("AdaptiveAudio")
		option.Visible = audio ~= nil
		if audio then
			option.Text = if audio:GetAttribute("Music") == 0 then "Activar música" else "Silenciar música"
		end
	end
	option.Activated:Connect(function()
		local audio = p:WaitForChild("PlayerScripts"):FindFirstChild("AdaptiveAudio")
		if audio then
			audio:SetAttribute("Music", if audio:GetAttribute("Music") == 0 then 1 else 0)
			render()
		end
	end)
	open.Activated:Connect(function()
		page.Visible = not page.Visible
		open.Text = if page.Visible then "×" else "☰"
		if page.Visible then
			page.CanvasPosition = Vector2.zero
		end
		render()
	end)
	for _, attribute in { "GoalIndex", "Inventory", "HasTool", "PlotCredits", "ChallengeCredits" } do
		p:GetAttributeChangedSignal(attribute):Connect(render)
	end
end
if skin then
	journal()
end
local last, previous, round, shownAt = 0, 0, 0, 0
local active: BasePart? = nil
local supports: { Part } = {}
local function tower(part: BasePart)
	for n = 1, 4 do
		local panelPart = Instance.new("Part")
		panelPart.Anchored = true
		panelPart.CanCollide = false
		panelPart.CanTouch = false
		panelPart.CanQuery = false
		panelPart.Size = Vector3.new(3.6 - n * 0.62, 1.3, 3.6 - n * 0.62)
		panelPart.Position = part.Position + Vector3.new(0, 0.1 + n * 1.35, 0)
		panelPart.Color = if n == 4 then accent else ink
		panelPart.Material = if n == 4 then Enum.Material.Neon else Enum.Material.Metal
		panelPart.Parent = part
		table.insert(supports, panelPart)
	end
end

local function update()
	local index, count = getNumber("GoalIndex"), getNumber("GoalCount")
	if index < 1 then
		goalText.Text = "Preparando perfil…"
		return
	end
	local now = workspace:GetServerTimeNow()
	local step = config.goals[index]
	local changed = index ~= last
	local newRound = round ~= getNumber("Round")
	local previousStep = config.goals[last]
	local event: string? = nil
	if newRound then
		for _, obj in supports do
			obj:Destroy()
		end
		table.clear(supports)
	elseif changed and previousStep then
		if previousStep.kind == "build" and active then
			tower(active)
		end
		event = if step then "reward" else "victory"
		shownAt = now
	elseif previous ~= count then
		event = "click"
	end
	if changed and active then
		local use = active:FindFirstChild("Use")
		if use and use:IsA("ProximityPrompt") then
			use.Enabled = false
		end
	end
	last, previous, round = index, count, getNumber("Round")
	local total = getNumber("Score")
	local summary =
		string.format("Ronda %d    ·    %d pts    ·    %d materiales", round, total, getNumber("Inventory"))
	if p:GetAttribute("TotalWins") ~= nil then
		summary ..= string.format(
			"    ·    %d victorias    ·    %d XP    ·    %d monedas",
			getNumber("TotalWins"),
			getNumber("TotalXP"),
			getNumber("TotalCoins")
		)
	end
	header.Text = summary
	local fraction = if step then (index - 1 + count / step.count) / #config.goals else 1
	bar.Size = UDim2.new(fraction, -24 * fraction, 0, 4)
	local message = tostring(p:GetAttribute("Status") or "")
	if not step then
		goalText.Text = "¡Misión completa!"
		notice.Text = string.format(
			"%s · Nueva ronda en %d s",
			message ~= "" and message or config.title,
			math.max(0, math.ceil(getNumber("Restart") - now))
		)
		signals.Enabled = false
		highlight.Enabled = false
		sound("menu", event)
		return
	end
	goalText.Text = string.format("%d/%d   %s   %d/%d", index, #config.goals, step.label, count, step.count)
	local kind = step.kind
	local hint = if step.cost > 0
		then "Materiales necesarios · " .. step.cost
		else "Sigue la señal y usa la acción de la estación"
	if kind == "race" then
		hint = "Cruza la zona marcada"
	elseif kind == "survive" then
		hint = "Permanece cerca de la zona · un punto por segundo"
	elseif kind == "drive" then
		hint = "Sube y acelera para completar las vueltas"
		local human = p.Character and p.Character:FindFirstChildOfClass("Humanoid")
		local seat = if human then human.SeatPart else nil
		if seat and seat:IsA("VehicleSeat") and seat.Name == "Runner" then
			throttle:FireServer(seat.ThrottleFloat > 0.1)
		end
	elseif kind == "combat" then
		hint = "Ataca al guardián antes de su siguiente golpe"
	elseif kind == "puzzle" or kind == "stealth" then
		hint = if (now + index) % 4 < 2.25 then "Luz verde · ¡ahora!" else "Espera la luz verde"
	end
	notice.Text = if message and message ~= "" and now - shownAt < 4 then message else hint
	active = course:FindFirstChild("Goal_" .. index) :: BasePart?
	local target: BasePart? = active
	if active then
		local use = active:FindFirstChild("Use")
		if use and use:IsA("ProximityPrompt") then
			use.Enabled = kind ~= "race" and kind ~= "survive"
		end
		if kind == "race" and count % 2 == 1 then
			target = active:FindFirstChild("Return") :: BasePart?
		end
	end
	local room = tostring(p:GetAttribute("Activity") or "")
	local inside = room ~= ""
	local music = roomModes[room]
	local done = p:GetAttribute("Done_" .. room) == true
	local gate = getNumber("DriveGate")
	local hasKey = p:GetAttribute("DungeonKey") == true
	if room ~= lastRoom then
		event = event or "click"
	elseif inside and done and not wasDone then
		event = event or "reward"
	elseif (room == "drive" and gate > previousGate) or (room == "dungeon" and hasKey and not wasKey) then
		event = event or "click"
	end
	lastRoom, wasDone, previousGate, wasKey = room, done, gate, hasKey
	local required = step.requires
	local waiting = required ~= "" and p:GetAttribute("Done_" .. required) ~= true
	local plaza = workspace:FindFirstChild("Activities")
	if inside and plaza then
		local zone = plaza:FindFirstChild(tostring(room))

		target = if zone then zone:FindFirstChild("Return") :: BasePart? else nil
		local tasks: any = config
		notice.Text = if done
			then "Hito cumplido · vuelve a la ruta"
			else tasks.activities[room] or "Explora la sala"
		if not done and room == "systems" then
			local text = p:GetAttribute("ChallengeHint")
			if type(text) == "string" and text ~= "" then
				notice.Text = text
				if string.find(text, "Ola ", 1, true) then
					music = "action"
				end
			end
		elseif not done and room == "drive" and (tasks.laps or 1) > 1 then
			notice.Text = string.format(
				"Vueltas %d/%d · %s",
				getNumber("DriveLaps"),
				tasks.laps,
				if gate > 0 then "Siguiente arco " .. gate else "Sube al vehículo"
			)
		end
		if done and target then
			highlight.Adornee = target
		else
			target = nil
		end
	elseif waiting then
		local tasks: any = config
		notice.Text = tasks.activities[required] .. " · portales junto al inicio"
		target = if plaza then plaza:FindFirstChild("Gate_" .. required) :: BasePart? else nil
	end
	signals.Enabled = target ~= nil
	highlight.Enabled = target ~= nil
	if target then
		signals.Adornee = target
		highlight.Adornee = target
		local root = p.Character and p.Character:FindFirstChild("HumanoidRootPart")
		tag.Text = if root and root:IsA("BasePart")
			then string.format("META · %d u", math.round((root.Position - target.Position).Magnitude))
			else "META"
	end
	local modes: { [string]: string } = colors
	sound(music or modes[kind] or "explore", event)
end
local function hide(child: Instance)
	if child:IsA("ProximityPrompt") and child.Name == "Use" then
		child.Enabled = false
	end
end
course.DescendantAdded:Connect(hide)
for _, child in course:GetDescendants() do
	hide(child)
end
while gui.Parent do
	update()
	task.wait(0.12)
end
