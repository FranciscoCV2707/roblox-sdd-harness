--!strict
game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config")
local p = game:GetService("Players").LocalPlayer
local config = require(game:GetService("ReplicatedStorage").Shared.Config)
local throttle = game:GetService("ReplicatedStorage"):WaitForChild("CourseDrive") :: RemoteEvent
local course = workspace:WaitForChild("Course")
local accent = Color3.fromHex(config.palette.accent)
local ink = Color3.fromHex(config.palette.ink)
local gui = Instance.new("ScreenGui")
gui.Name = "CourseHUD"
gui.ResetOnSpawn = false
gui.Parent = p:WaitForChild("PlayerGui")
local panel = Instance.new("Frame")
panel.AnchorPoint = Vector2.new(0.5, 0)
panel.Position = UDim2.new(0.5, 0, 0, 8)
panel.Size = UDim2.new(0.94, 0, 0, 101)
panel.BackgroundColor3 = ink:Lerp(Color3.new(0, 0, 0), 0.4)
panel.BackgroundTransparency = 0.05
panel.Parent = gui
Instance.new("UISizeConstraint", panel).MaxSize = Vector2.new(520, 104)
Instance.new("UICorner", panel)
local function label(name: string, y: number, h: number, size: number, bold: boolean): TextLabel
	local t = Instance.new("TextLabel")
	t.Name = name
	t.Text = ""
	t.BackgroundTransparency = 1
	t.Font = if bold then Enum.Font.GothamBold else Enum.Font.GothamMedium
	t.TextColor3 = Color3.new(1, 1, 1)
	t.TextWrapped = true
	t.TextScaled = true
	t.Position = UDim2.fromOffset(12, y)
	t.Size = UDim2.new(1, -24, 0, h)
	Instance.new("UITextSizeConstraint", t).MaxTextSize = size
	t.Parent = panel
	return t
end
local header = label("Totals", 5, 17, 13, true)
header.TextColor3 = accent:Lerp(Color3.new(1, 1, 1), 0.45)
local goalText = label("Goal", 23, 34, 18, true)
local notice = label("Hint", 57, 34, 14, false)
local bar = Instance.new("Frame")
bar.Position = UDim2.fromOffset(12, 92)
bar.BackgroundColor3 = accent
bar.BorderSizePixel = 0
bar.Size = UDim2.fromOffset(0, 4)
bar.Parent = panel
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
tag.TextColor3 = Color3.new(1, 1, 1)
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
local function sound(state: string, effect: string?)
	local audio = p:WaitForChild("PlayerScripts"):FindFirstChild("AdaptiveAudio")
	if not audio then
		return
	end
	if audio:GetAttribute("State") ~= state then
		audio:SetAttribute("State", state)
	end
	local event = audio:FindFirstChild("Effect")
	if effect and event and event:IsA("BindableEvent") then
		event:Fire(effect)
	end
end

local function getNumber(key: string): number
	return tonumber(p:GetAttribute(key)) or 0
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
	local room = p:GetAttribute("Activity")
	local inside = type(room) == "string" and room ~= ""
	local required = step.requires
	local waiting = required ~= "" and p:GetAttribute("Done_" .. required) ~= true
	local plaza = workspace:FindFirstChild("Activities")
	if inside and plaza then
		local zone = plaza:FindFirstChild(tostring(room))
		local done = p:GetAttribute("Done_" .. tostring(room)) == true
		target = if zone then zone:FindFirstChild("Return") :: BasePart? else nil
		local tasks: any = config
		notice.Text = if done then "Hito cumplido · vuelve a la ruta" else tasks.activities[room]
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
	sound(modes[kind] or "explore", event)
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
