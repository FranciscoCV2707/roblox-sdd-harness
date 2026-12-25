--!strict
local S = require(script.Parent.Systems)
local Players = game:GetService("Players")
local V = Vector3.new
local Runtime = {}
function Runtime.start(root: Folder, origin: Vector3, config: any)
	local done = root:WaitForChild("Completed") :: BindableEvent
	local states: { [Player]: S.State } = {}
	local clocks: { [Player]: number } = {}
	local team = S.new()
	local props: { [Player]: Part } = {}
	local ink, accent = Color3.fromHex(config.palette.ink), Color3.fromHex(config.palette.accent)
	local function piece(name: string, offset: Vector3, size: Vector3, color: Color3): Part
		local p = Instance.new("Part")
		p.Name, p.Position, p.Size, p.Color = name, origin + offset, size, color
		p.Anchored, p.CanCollide, p.CanTouch = true, false, false
		p.Parent = root
		return p
	end
	local function publish(player: Player, s: S.State)
		if player:GetAttribute("Activity") ~= "systems" then
			return
		end
		local recipe = config.circuits[s.index]
		if not recipe then
			if player:GetAttribute("Done_systems") ~= true then
				done:Fire(player)
			end
			player:SetAttribute("ChallengeHint", "Completado · +" .. s.earned)
		elseif recipe.mode == "defense" then
			local nextAction = if s.enemies > 0
				then "Invasores " .. s.enemies
				elseif s.credits > 0 then "Mejora la torre"
				else "Inicia oleada"
			player:SetAttribute(
				"ChallengeHint",
				string.format(
					"%s · Ola %d/%d · Torre %d · Vidas %d",
					nextAction,
					s.wave,
					config.waves,
					s.tower,
					s.hp
				)
			)
		else
			local waitFor = math.max(0, math.ceil(s.ready - workspace:GetServerTimeNow()))
			player:SetAttribute(
				"ChallengeHint",
				recipe.name
					.. " · "
					.. recipe.steps[s.step].label
					.. (if waitFor > 0 then " · " .. waitFor .. "s" else "")
			)
		end
		player:SetAttribute("ChallengeCredits", s.earned)
	end
	local function update(s: S.State)
		for player, session in states do
			if session == s then
				publish(player, s)
			end
		end
	end
	local function control(index: number, mode: string, action: number, label: string, position: Vector3)
		local part = piece(mode .. "_" .. action, position, V(5, 3, 5), accent)
		piece("Band", position + V(0, 1.6, 0), V(5.2, 0.3, 5.2), ink)
		local prompt = Instance.new("ProximityPrompt")
		prompt.ObjectText = config.circuits[index].name
		prompt.ActionText = label
		prompt.MaxActivationDistance, prompt.RequiresLineOfSight, prompt.HoldDuration = 8, false, 0.2
		prompt.Parent = part
		local sign = Instance.new("BillboardGui")
		sign.Size, sign.StudsOffset, sign.MaxDistance = UDim2.fromOffset(144, 28), V(0, 3, 0), 42
		sign.Parent = part
		local title = Instance.new("TextLabel")
		title.Text, title.TextSize, title.Size = label, 13, UDim2.fromScale(1, 1)
		title.BackgroundColor3, title.TextColor3, title.Parent = ink, Color3.new(1, 1, 1), sign
		prompt.Triggered:Connect(function(player: Player)
			local model = player.Character
			local human = model and model:FindFirstChildOfClass("Humanoid")
			local body = human and human.RootPart
			local now = workspace:GetServerTimeNow()
			if
				not human
				or human.Health <= 0
				or not body
				or not ((body.Position - part.Position).Magnitude <= 10)
				or player.Parent ~= Players
				or player:GetAttribute("Activity") ~= "systems"
				or now < (clocks[player] or 0)
			then
				return
			end
			clocks[player] = now + 0.4
			local s = states[player] or (if config.cooperative then team else S.new())
			states[player] = s
			S.act(s, config.circuits, index, action, now)
			update(s)
		end)
	end
	local row = 0
	local defense = false
	for i, item in config.circuits do
		if item.mode == "defense" then
			defense = true
			piece("Track", V(0, 0.1, -42), V(84, 0.2, 6), ink)
			control(i, item.mode, 1, "Construir o mejorar", V(-9, 1.5, -33))
			control(i, item.mode, 2, "Iniciar oleada", V(9, 1.5, -33))
		else
			local x, z = if row % 2 == 0 then -24 else 24, 36 - math.floor(row / 2) * 13
			for k, op in item.steps do
				control(i, item.mode, k, op.label, V(x + (k - 2) * 13, 1.5, z))
			end
			row += 1
		end
	end
	local function clear(player: Player)
		if props[player] then
			props[player]:Destroy()
			props[player] = nil
		end
		states[player], clocks[player] = nil, nil
	end
	local leaving = Players.PlayerRemoving:Connect(clear)
	local t = 0
	local ticked = game:GetService("RunService").Heartbeat:Connect(function(dt)
		t += dt
		if t < 0.36 then
			return
		end
		t = 0
		local advanced: { [S.State]: boolean } = {}
		for _, player in Players:GetPlayers() do
			if player:GetAttribute("Activity") == "systems" then
				local s = states[player] or (if config.cooperative then team else S.new())
				states[player] = s
				if not advanced[s] then
					S.tick(s, config.waves or 1)
					advanced[s] = true
				end
				if defense and s.enemies > 0 then
					local unit = props[player]
						or piece("Invader", V(-40, 2, -42), V(3, 4, 3), Color3.fromHex("EA6C47"))
					unit.Position = origin + V(-40 + 10 * s.progress, 2, -42)
					props[player] = unit
				elseif props[player] then
					props[player]:Destroy()
					props[player] = nil
				end
				publish(player, s)
			elseif props[player] then
				props[player]:Destroy()
				props[player] = nil
			end
		end
	end)
	root.Destroying:Connect(function()
		leaving:Disconnect()
		ticked:Disconnect()
	end)
end
return Runtime
