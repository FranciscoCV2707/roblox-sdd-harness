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

	local ink, accent = Color3.fromHex(config.palette.ink), Color3.fromHex(config.palette.accent)
	local function piece(name: string, offset: Vector3, size: Vector3, color: Color3): Part
		local p = Instance.new("Part")
		p.Name, p.Position, p.Size, p.Color = name, origin + offset, size, color
		p.Anchored, p.CanCollide, p.CanTouch = true, false, false
		p.Parent = root
		return p
	end
	local tint = Color3.fromHex(config.palette.secondary)
	local light = Color3.fromHex("FFE7AE")
	local red = Color3.fromHex("EA6C47")
	local function valid(player: Player, part: BasePart, reach: number): boolean
		local model = player.Character
		local human = model and model:FindFirstChildOfClass("Humanoid")
		local body = human and human.RootPart
		local now = workspace:GetServerTimeNow()
		if
			not human
			or human.Health <= 0
			or not body
			or not ((body.Position - part.Position).Magnitude <= reach + 1.5)
			or player.Parent ~= Players
			or player:GetAttribute("Activity") ~= "systems"
			or now < (clocks[player] or 0)
		then
			return false
		end
		clocks[player] = now + 0.4
		return true
	end
	local function marker(part: BasePart, text: string, height: number, range: number)
		local sign = Instance.new("BillboardGui")
		sign.Size, sign.StudsOffset, sign.MaxDistance = UDim2.fromOffset(144, 32), V(0, height, 0), range
		sign.Parent = part
		local title = Instance.new("TextLabel")
		title.Size, title.BackgroundColor3, title.TextColor3 = UDim2.fromScale(1, 1), ink, Color3.new(1, 1, 1)
		title.Text, title.TextSize, title.TextWrapped, title.Parent = text, 13, true, sign
		Instance.new("UICorner", title)
	end
	-- Un espacio por estado, incluido uno solo para el equipo en cooperativo.
	type Display = {
		slot: number,
		model: Folder,
		label: string,
		unit: Part?,
		tower: Part?,
		cap: Part?,
		laser: Part?,
		workshop: boolean,
	}
	local views: { [S.State]: Display } = {}
	local taken: { [number]: boolean } = {}
	local function workshop(s: S.State, view: Display)
		view.workshop = true
		local row = (view.slot - 1) % 8
		local x = if view.slot > 8 then 51 else -51
		local center = V(x, 0.1, 39 - row * 9.5)
		local plinth = piece("Workshop", center, V(9, 0.2, 9), ink)
		plinth.Parent = view.model
		marker(plinth, view.label .. " · Obra", 7, 45)
		for i = 1, 9 do
			local base = center + V(((i - 1) % 3 - 1) * 3, 0.1, (math.floor((i - 1) / 3) - 1) * 3)
			local cell = piece("Tile_" .. i, base, V(2.8, 0.2, 2.8), tint)
			cell.Parent = view.model
			local function draw()
				local h = 0.2 + s.tiles[i] * 1.4
				cell.Size = V(2.8, h, 2.8)
				cell.Position = origin + base + V(0, h / 2, 0)
				cell.Material = if s.tiles[i] == 3 then Enum.Material.WoodPlanks else Enum.Material.Slate
				cell.Color = if s.tiles[i] == 0
					then ink:Lerp(tint, 0.3)
					elseif s.tiles[i] == 3 then accent
					else tint
			end
			draw()
			local prompt = Instance.new("ProximityPrompt")
			prompt.MaxActivationDistance, prompt.RequiresLineOfSight = 5, false
			prompt.ObjectText, prompt.ActionText = view.label .. " · " .. i, "Apilar o vaciar"
			prompt.Parent = cell
			prompt.Triggered:Connect(function(player: Player)
				if
					states[player] == s
					and valid(player, cell, prompt.MaxActivationDistance)
					and S.place(s, i)
				then
					draw()
				end
			end)
		end
	end
	local function animate(view: Display, s: S.State, center: Vector3)
		local slot = view.slot
		if view.tower and view.cap and view.laser then
			local h = 2 + s.tower * 0.68
			view.tower.Size = V(3, h, 3)
			view.tower.Position = origin + center + V(0, h / 2, 0)
			view.cap.Position = origin + center + V(0, h + 0.5, 0)
			view.laser.Transparency = 1
		end
		if s.enemies > 0 then
			local unit = view.unit or piece("Invader", V(-40, 2, -42), V(3, 4, 3), red)
			unit.Parent = view.model
			unit.Position = origin + V(-40 + 10 * s.progress, 2, -42 + (slot - 8.5) * 0.52)
			unit.Size = V(2 + math.min(1, s.armor / 8), 4, 2.5)
			if view.laser and view.cap and s.progress >= 3 and s.progress <= 6 then
				local a, b = view.cap.Position, unit.Position
				view.laser.Size = V(0.22, 0.22, (b - a).Magnitude)
				view.laser.CFrame = CFrame.lookAt((a + b) * 0.5, b)
				view.laser.Transparency = 0.1
			end
			view.unit = unit
		elseif view.unit then
			view.unit:Destroy()
			view.unit = nil
		end
	end
	local function visuals(s: S.State, player: Player)
		local view: Display = views[s]
		if not view then
			local slot = 1
			while taken[slot] do
				slot += 1
			end
			if slot > 16 then
				return
			end
			taken[slot] = true
			local model = Instance.new("Folder")
			model.Name, model.Parent = "Display_" .. slot, root
			view = {
				slot = slot,
				model = model,
				label = if config.cooperative then "Equipo" else player.Name,
				workshop = false,
			} :: Display
			views[s] = view
		end
		if s.builder and not view.workshop then
			workshop(s, view)
		end
		if s.tower == 0 and view.tower then
			view.tower:Destroy()
			view.tower, view.cap, view.laser = nil, nil, nil
		end
		local slot = view.slot
		local center = V(math.floor(slot / 2) * (if slot % 2 == 1 then -5 else 5), 0, -51)
		if s.tower > 0 and not view.tower then
			local turret = piece("Tower", center, V(3, 2, 3), tint)
			turret.Parent = view.model
			turret.Material = Enum.Material.Metal
			local cap = piece("Turret", center, V(4, 1, 4), accent)
			cap.Parent = turret
			cap.Material = Enum.Material.Neon
			marker(cap, view.label, 2, 36)
			local laser = piece("Pulse", center, V(0.2, 0.2, 1), light)
			laser.Material = Enum.Material.Neon
			laser.Parent = turret
			view.tower, view.cap, view.laser = turret, cap, laser
		end
		animate(view, s, center)
	end
	local function publish(player: Player, s: S.State)
		if player:GetAttribute("Activity") ~= "systems" then
			return
		end
		local recipe = config.circuits[s.index]
		player:SetAttribute("ChallengeRemaining", s.enemies)
		player:SetAttribute("ChallengeTier", s.tower)
		player:SetAttribute("ChallengeFaction", s.faction)
		player:SetAttribute("ChallengeTalent", s.talent)
		player:SetAttribute("Harvest", s.harvest)
		player:SetAttribute("CatchQuality", s.fish)
		player:SetAttribute("ChallengeStep", s.step)
		player:SetAttribute("ChallengeIndex", s.index)
		player:SetAttribute("ChallengeBuilder", s.builder)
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
					config.waves or 1,
					s.tower,
					s.hp
				)
			)
		else
			local now = workspace:GetServerTimeNow()
			local waitFor = math.max(0, math.ceil(s.ready - now))
			local label = recipe.steps[s.step].label
			if recipe.mode == "talent" and s.step == 2 then
				label = "Elige Cultivo o Puntería"
			end
			if recipe.mode == "faction" and s.step == 2 then
				label = "Elige Mercado o Guardia"
			end
			if s.step == 3 and recipe.mode == "fish" and waitFor == 0 then
				label = "¡Pica! Recoge ahora"
			end
			local suffix = if waitFor > 0
				then " · " .. waitFor .. "s"
				elseif s.deadline > 0 then " · quedan " .. math.max(0, math.ceil(s.deadline - now)) .. "s"
				else ""
			player:SetAttribute("ChallengeHint", recipe.name .. " · " .. label .. suffix)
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
	local function artwork(mode: string, k: number, pos: Vector3)
		local p = pos + V(0, 2, 0)
		local function object(name: string, offset: Vector3, size: Vector3, color: Color3): Part
			return piece(name, p + offset, size, color)
		end
		if mode == "farm" then
			object("Soil", V(0, 0, 0), V(4, 0.6, 3), Color3.fromHex("754A32")).Material = Enum.Material.Ground
			for j = -1, 1 do
				object("Shoot", V(j, 0.25 + 0.23 * k, 0), V(0.22, 0.48 * k, 0.22), tint)
				object("Bloom", V(j, 0.3 + 0.49 * k, 0), V(0.8, 0.7, 0.8), if k == 3 then accent else tint).Shape =
					Enum.PartType.Ball
			end
		elseif mode == "fish" then
			object("Water", V(0, 0, 0), V(4, 0.3, 4), Color3.fromHex("407C9A")).Material = Enum.Material.Glass
			object("Float", V(0, 0.55, 0), V(0.6, 1.3, 0.6), red)
			object("Stripe", V(0, 0.7, 0), V(0.66, 0.25, 0.66), light)
		elseif mode == "mine" then
			for j = -1, 1 do
				local crystal = object("Quartz", V(j, 0.6, 0), V(0.65, 2 - math.abs(j) * 0.5, 0.65), tint)
				crystal.CFrame *= CFrame.Angles(0, 0.4, -j * 0.6)
				crystal.Material = Enum.Material.Glass
			end
		elseif mode == "duel" then
			for i = 1, 3 do
				local target = object(
					"Ring",
					V(0, 1, 0.14 * i),
					V(0.18, 3.5 - i, 3.5 - i),
					if i == 2 then light else red
				)
				target.Shape = Enum.PartType.Cylinder
				target.CFrame *= CFrame.Angles(0, math.pi / 2, 0)
			end
		elseif mode == "pet" then
			object("Pet", V(0, 0.8, 0), V(2, 1.7, 1.3), light).Shape = Enum.PartType.Ball
			for _, side in { -1, 1 } do
				object("Ear", V(0.7 * side, 1.6, 0), V(0.5, 1.3, 0.5), tint).Shape = Enum.PartType.Ball
				object("Eye", V(0.35 * side, 0.9, 0.6), V(0.2, 0.3, 0.2), ink)
			end
		elseif mode == "faction" or mode == "talent" then
			object("Flagstaff", V(-1, 1, 0), V(0.18, 3, 0.18), light)
			object("Flag", V(0, 1.6, 0), V(2, 1.3, 0.2), if k == 4 then red else tint).Material =
				Enum.Material.Fabric
		elseif mode == "survive" then
			for _, side in { -1, 1 } do
				local roof = object("Tent", V(0.68 * side, 0.6, 0), V(0.2, 2.4, 2.4), tint)
				roof.CFrame *= CFrame.Angles(0, 0, 0.68 * side)
			end
		elseif mode == "factory" or mode == "sandbox" then
			for layer = 1, k do
				object(
					"Tier",
					V(0, 0.5 * layer - 0.25, 0),
					V(3 - layer * 0.3, 0.49, 2),
					if layer == 3 then red else tint
				)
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
		artwork(mode, action, position)
		marker(part, label, 5, 34)
		if mode == "sandbox" and action == 3 then
			marker(part, "Obra libre en los laterales", 7.4, 25)
		end
		if action == 4 then
			prompt.MaxActivationDistance = 5
		end
		prompt.Triggered:Connect(function(player: Player)
			if not valid(player, part, prompt.MaxActivationDistance) then
				return
			end
			local s = states[player] or (if config.cooperative then team else S.new())
			states[player] = s
			if S.act(s, config.circuits, index, action, workspace:GetServerTimeNow()) then
				visuals(s, player)
			end
			update(s)
		end)
	end
	local row = 0

	for i, item in config.circuits do
		if item.mode == "defense" then
			piece("Track", V(0, 0.1, -42), V(84, 0.2, 11), ink)
			control(i, item.mode, 1, "Construir o mejorar", V(-9, 1.5, -33))
			control(i, item.mode, 2, "Iniciar oleada", V(9, 1.5, -33))
		else
			local x, z = if row % 2 == 0 then -24 else 24, 36 - math.floor(row / 2) * 13
			local fork = item.mode == "talent" or item.mode == "faction"
			if fork then
				control(
					i,
					item.mode,
					4,
					if item.mode == "talent" then "Puntería" else "Guardia",
					V(x + 6.5, 1.5, z - 6.5)
				)
			end
			for k, op in item.steps do
				local label = if fork and k == 2
					then (if item.mode == "talent" then "Cultivo" else "Mercado")
					else op.label
				control(i, item.mode, k, label, V(x + (k - 2) * 13, 1.5, z))
			end
			row += 1
		end
	end
	local function clear(player: Player)
		local s = states[player]
		states[player], clocks[player] = nil, nil
		if not s or config.cooperative and next(states) ~= nil then
			return
		end
		local view: Display = views[s]
		if view then
			view.model:Destroy()
			taken[view.slot], views[s] = nil, nil
		end
		if config.cooperative then
			team = S.new()
		end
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
					S.expire(s, workspace:GetServerTimeNow())
					S.tick(s, config.waves or 1)
					visuals(s, player)
					advanced[s] = true
				end
				publish(player, s)
			end
		end
	end)
	root.Destroying:Connect(function()
		leaving:Disconnect()
		ticked:Disconnect()
	end)
end
return Runtime
