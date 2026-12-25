--!strict
local Players = game:GetService("Players")
local Story = require(script.Parent.Story)
local Runtime = {}
local journal: any = if script.Parent.Parent then require(script.Parent.Parent.Hooks) else nil
local persistent: boolean = journal ~= nil and journal.memory ~= nil
type Panels = { TextLabel }

local function caption(playerGui: PlayerGui, focus: Part, color: Color3, large: boolean): TextLabel
	local panel = Instance.new("BillboardGui")
	panel.Name = "StoryCard"
	panel.Adornee = focus
	panel.StudsOffsetWorldSpace = Vector3.new(0, if large then 4 else 3.7, 0)
	panel.Size = if large then UDim2.fromOffset(272, 80) else UDim2.fromOffset(142, 47)
	panel.MaxDistance = if large then 52 else 38
	panel.AlwaysOnTop = true
	panel.ResetOnSpawn = false
	panel.Parent = playerGui
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.Text = ""
	label.TextWrapped, label.TextScaled = true, true
	label.BackgroundColor3 = Color3.fromRGB(18, 31, 46)
	label.TextColor3 = color
	label.Font = Enum.Font.GothamBold
	label.Parent = panel
	Instance.new("UITextSizeConstraint", label).MaxTextSize = if large then 16 else 14
	Instance.new("UICorner", label)
	return label
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local graph: Story.Graph = config.story or Story.sample()
	local state: { [Player]: Story.State } = {}
	local panels: { [Player]: Panels } = {}
	local lamps: { Part } = {}
	local colors =
		{ Color3.fromRGB(122, 228, 237), Color3.fromRGB(255, 209, 116), Color3.fromRGB(237, 159, 252) }
	local function shape(name: string, offset: Vector3, size: Vector3, color: Color3, light: boolean): Part
		local part = Instance.new("Part")
		part.Name, part.Size, part.Anchored = name, size, true
		part.Position = origin + offset
		part.CanCollide = not light
		part.Color = color
		part.Material = if light then Enum.Material.Neon else Enum.Material.Metal
		part.Parent = root
		return part
	end
	local dark = Color3.fromHex(config.palette.ink)
	local dial = shape(
		"Story",
		Vector3.new(0, 4.7, -7),
		Vector3.new(4, 4, 4),
		Color3.fromHex(config.palette.secondary),
		true
	)
	dial.Shape = Enum.PartType.Ball
	shape("Base", Vector3.new(0, 1.5, -7), Vector3.new(5, 3, 5), dark, false)
	local function refresh(player: Player, s: Story.State)
		local view = panels[player]
		if not view then
			return
		end
		local node = graph[s.node]
		local pending = node.choices[s.pending]
		for key = 1, 6 do
			local text = ""
			if pending then
				if key == s.pending + 3 then
					text = "◆ " .. (pending.mission or "")
				end
			elseif key == 1 and #node.choices == 0 then
				text = "Volver a empezar"
			elseif node.choices[key] then
				text = tostring(key) .. " · " .. node.choices[key].label
			end
			view[key].Text, view[key].Visible = text, text ~= ""
		end
		view[7].Text = if pending
			then "Activa la baliza " .. s.pending .. " al fondo\n" .. (pending.mission or "")
			else node.line
	end
	for key = 1, 6 do
		local branch = (key - 1) % 3 + 1
		local position = Vector3.new((branch - 2) * 18, 0, if key <= 3 then 12 else -30)
		local height = if key <= 3 then 2 else 4
		shape("Stand", position + Vector3.new(0, height / 2, 0), Vector3.new(3.4, height, 3.4), dark, false)
		local lamp = shape(
			"Choice" .. key,
			position + Vector3.new(0, height + 0.45, 0),
			Vector3.new(3.8, 0.9, 3.8),
			colors[branch],
			true
		)
		lamps[key] = lamp
		local prompt = Instance.new("ProximityPrompt")
		prompt.ActionText = if key <= 3 then "Elegir " .. branch else "Activar baliza " .. branch
		prompt.ObjectText = "Historia"
		prompt.MaxActivationDistance = 8
		prompt.HoldDuration = 0.18
		prompt.Parent = lamp
		prompt.Triggered:Connect(function(player: Player)
			if journal and not journal.ready(player) then
				return
			end
			local s = state[player]
			local character = player.Character
			local human = character and character:FindFirstChildOfClass("Humanoid")
			local part = character and character:FindFirstChild("HumanoidRootPart")
			if not s or not human or human.Health <= 0 or not part or not part:IsA("BasePart") then
				return
			end
			if
				not Story.act(
					graph,
					s,
					key,
					(part.Position - lamp.Position).Magnitude,
					workspace:GetServerTimeNow()
				)
			then
				return
			end
			if persistent then
				local prev: any = journal.memory(player)
				local all = {}
				for i = 1, #graph do
					all[i] = if s.finals[i] then "1" else "0"
				end
				local decisions: string = prev.decisions or ""
				if key <= 3 then
					decisions = string.sub(decisions .. tostring(key), -64)
				end
				journal.update(
					player,
					{
						node = s.node,
						pending = s.pending,
						decisions = decisions,
						endings = table.concat(all),
						last = if #graph[s.node].choices == 0 then s.node else prev.last or 0,
					}
				)
			end
			refresh(player, s)
			if #graph[s.node].choices == 0 then
				player:SetAttribute("StoryEnding", s.node)
				completed:Fire(player)
			end
		end)
	end
	local function clear(player: Player)
		for _, label in panels[player] or {} do
			if label.Parent then
				label.Parent:Destroy()
			end
		end
		panels[player], state[player] = nil, nil
	end
	local function joined(player: Player)
		if state[player] then
			return
		end
		while journal and not journal.ready(player) and player.Parent == Players and root.Parent do
			task.wait(0.15)
		end
		local gui = player:FindFirstChildOfClass("PlayerGui") or player:WaitForChild("PlayerGui", 15)
		if
			not gui
			or not gui:IsA("PlayerGui")
			or player.Parent ~= Players
			or not root.Parent
			or state[player]
			or (journal and not journal.ready(player))
		then
			return
		end
		local labels: Panels = {}
		for key, part in lamps do
			labels[key] = caption(gui, part, colors[(key - 1) % 3 + 1], false)
		end
		labels[7] = caption(gui, dial, Color3.new(1, 1, 1), true)
		panels[player], state[player] = labels, Story.new()
		if persistent then
			local saved = journal.memory(player)
			local s = state[player]
			local node = graph[saved.node or 1]
			if node and (saved.pending == 0 or node.choices[saved.pending]) then
				s.node, s.pending = saved.node or 1, saved.pending or 0
				for i = 1, #graph do
					if string.sub(saved.endings or "", i, i) == "1" then
						s.finals[i] = true
					end
				end
			end
		end
		refresh(player, state[player])
	end
	local remove = Players.PlayerRemoving:Connect(clear)
	local add = Players.PlayerAdded:Connect(joined)
	for _, player in Players:GetPlayers() do
		task.spawn(joined, player)
	end
	root.Destroying:Connect(function()
		add:Disconnect()
		remove:Disconnect()
		for player in state do
			clear(player)
		end
	end)
end

return Runtime
