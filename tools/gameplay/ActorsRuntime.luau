--!strict
local Actors = require(script.Parent.Actors)
local Players = game:GetService("Players")
local Runtime = {}
local V = Vector3.new
type Bot = {
	model: Model,
	node: number,
	nextNode: number,
	goal: number,
	path: { [number]: number },
	title: TextLabel,
}
local function block(
	root: Instance,
	name: string,
	p: Vector3,
	size: Vector3,
	color: Color3,
	solid: boolean
): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.CanCollide, part.CanTouch, part.CanQuery = solid, false, solid
	part.Position, part.Size, part.Color = p, size, color
	part.Material = Enum.Material.SmoothPlastic
	part.Parent = root
	return part
end
local function sign(host: Part, text: string): TextLabel
	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromOffset(208, 42)
	gui.StudsOffsetWorldSpace = V(0, 3, 0)
	gui.AlwaysOnTop = true
	gui.MaxDistance = 42
	gui.Parent = host
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundColor3 = Color3.fromHex("112331")
	label.BackgroundTransparency = 0.15
	label.TextColor3 = Color3.new(1, 1, 1)
	label.TextSize = 14
	label.TextWrapped = true
	label.Text = text
	label.Font = Enum.Font.GothamBold
	label.Parent = gui
	Instance.new("UICorner", label)
	return label
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local accent = Color3.fromHex(config.palette.accent)
	local secondary = Color3.fromHex(config.palette.secondary)
	local ink = Color3.fromHex(config.palette.ink)
	local hot = Color3.fromHex("F46445")
	local function position(node: number): Vector3
		local x, z = Actors.coords(node)
		return origin + V(x * 7, 2.5, z * 7)
	end
	local function bot(name: string, node: number, color: Color3, scale: number): Bot
		local model = Instance.new("Model")
		model.Name = name
		local p = position(node)
		local body = block(model, "Body", p, V(3, 2, 2.5) * scale, color, false)
		model.PrimaryPart = body
		block(model, "Visor", p + V(0, 0.1, -1.25) * scale, V(2.4, 0.8, 0.3) * scale, ink, false)
		for _, s in { -1, 1 } do
			block(
				model,
				"Optic",
				p + V(0.65 * s, 0.1, -1.45) * scale,
				V(0.32, 0.32, 0.16) * scale,
				Color3.new(1, 1, 1),
				false
			).Material =
				Enum.Material.Neon
			block(model, "Wing", p + V(1.9 * s, -0.45, 0) * scale, V(0.62, 1, 2) * scale, ink, false)
			block(model, "Lift", p + V(1.9 * s, -1.04, 0) * scale, V(0.49, 0.24, 1.3) * scale, color, false).Material =
				Enum.Material.Neon
		end
		model.Parent = root
		return { model = model, node = node, nextNode = node, goal = 0, path = {}, title = sign(body, name) }
	end
	local function move(agent: Bot, goal: number, stride: number): boolean
		if agent.node == agent.nextNode then
			if agent.node == goal then
				return true
			end
			if goal ~= agent.goal then
				agent.path, agent.goal = Actors.routes(goal), goal
			end
			agent.nextNode = agent.path[agent.node]
		end
		local start = agent.model:GetPivot().Position
		local delta = position(agent.nextNode) - start
		if delta.Magnitude <= stride then
			agent.node = agent.nextNode
		end
		if delta.Magnitude > 0 then
			local nextPos = start + delta.Unit * math.min(stride, delta.Magnitude)
			agent.model:PivotTo(CFrame.lookAt(nextPos, nextPos + delta.Unit))
		end
		return agent.node == goal and agent.nextNode == goal
	end
	local function character(player: Player): (BasePart?, Humanoid?)
		local char = player.Character
		local part = char and char:FindFirstChild("HumanoidRootPart")
		local human = char and char:FindFirstChildOfClass("Humanoid")
		if player.Parent == Players and part and part:IsA("BasePart") and human and human.Health > 0 then
			local p = part.Position - origin
			if math.abs(p.X) <= 58 and math.abs(p.Z) <= 58 and p.Y >= 0 and p.Y <= 12 then
				return part, human
			end
		end
		return nil, nil
	end
	local walls = Instance.new("Folder")
	walls.Name = "Baffles"
	walls.Parent = root
	for x = -6, 6 do
		for z = -6, 6 do
			if not Actors.cell(x, z) then
				block(walls, "Cover", origin + V(x * 7, 3, z * 7), V(7, 6, 7), ink, true)
				block(walls, "Edge", origin + V(x * 7, 6.1, z * 7), V(7, 0.2, 7), secondary, false)
			end
		end
	end
	local ray = RaycastParams.new()
	ray.FilterType = Enum.RaycastFilterType.Include
	ray.FilterDescendantsInstances = { walls }
	local home, relay = Actors.closest(-21, 28), Actors.closest(35, -42)
	local worker = Actors.worker()
	local helper = bot("Técnico", home, secondary, 1)
	local guard = Actors.guard()
	local patrol =
		{ Actors.closest(-35, -35), Actors.closest(35, -35), Actors.closest(35, 14), Actors.closest(-35, 14) }
	local scout = bot("Vigía", patrol[1], hot, 1)
	local waypoint = 2
	local mind = Actors.mind()
	local escort = if config.hunt then bot("Rastreador", patrol[3], hot, 0.8) else nil
	local recovered: { [Player]: boolean } = {}
	if config.hunt then
		local radio = block(root, "Radio", origin + V(35, 1.5, -38), V(3, 3, 2), accent, true)
		sign(radio, "Radio de emergencia")
		local button = Instance.new("ProximityPrompt")
		button.MaxActivationDistance, button.ActionText, button.RequiresLineOfSight =
			8, "Recuperar radio", false
		button.Parent = radio
		button.Triggered:Connect(function(player: Player)
			local body = character(player)
			if body and (body.Position - radio.Position).Magnitude <= 9 and not recovered[player] then
				recovered[player] = true
				player:SetAttribute("RadioFound", true)
				Actors.track(guard, workspace:GetServerTimeNow(), relay)
				mind.timeout = workspace:GetServerTimeNow() + 6
			end
		end)
	end
	local pets: { [Player]: Bot } = {}
	local used: { [Player]: number } = {}
	local completedJobs: { [Player]: number } = {}
	local function station(
		x: number,
		name: string,
		action: string,
		cb: (Player, number, number) -> ()
	): TextLabel
		local host = block(root, name, origin + V(x, 1.5, 47), V(5, 3, 3), ink, true)
		block(root, "Top", host.Position + V(0, 1.6, 0), V(5.3, 0.3, 3.3), accent, false)
		local prompt = Instance.new("ProximityPrompt")
		prompt.ActionText, prompt.ObjectText = action, name
		prompt.MaxActivationDistance = 9
		prompt.RequiresLineOfSight = false
		prompt.Parent = host
		prompt.Triggered:Connect(function(player: Player)
			local hrp = character(player)
			local t = workspace:GetServerTimeNow()
			if hrp and (hrp.Position - host.Position).Magnitude <= 9 and t >= (used[player] or 0) then
				used[player] = t + 0.7
				cb(player, t, (hrp.Position - host.Position).Magnitude)
			end
		end)
		return sign(host, name)
	end
	local board = station(-11, "Faro sin señal", "Enviar al técnico", function(player, now, distance)
		if not config.hunt or recovered[player] then
			Actors.hire(worker, player.UserId, now, distance)
		end
	end)
	station(11, "Dron mascota · Escudo cercano", "Activar o retirar", function(player)
		local current = pets[player]
		if current then
			current.model:Destroy()
			pets[player] = nil
		else
			pets[player] = bot("Escudo · " .. player.DisplayName, Actors.closest(14, 28), accent, 0.58)
			pets[player].title.MaxVisibleGraphemes = 24
		end
	end)
	local beacon = block(root, "Beacon", position(relay) + V(0, 1, -4), V(4, 7, 2), ink, true)
	local lamp = block(root, "Lamp", beacon.Position + V(0, 4, 0), V(3.3, 1.4, 1.6), hot, false)
	lamp.Material = Enum.Material.Neon
	local function leave(player: Player)
		Actors.cancel(worker, player.UserId)
		local pet = pets[player]
		if pet then
			pet.model:Destroy()
			pets[player] = nil
		end
		used[player], completedJobs[player], recovered[player] = nil, nil, nil
	end
	local left = Players.PlayerRemoving:Connect(leave)
	local elapsed = 0
	local tickConnection = game:GetService("RunService").Heartbeat:Connect(function(dt)
		elapsed += dt
		if elapsed < 0.12 then
			return
		end
		local delta = math.min(elapsed, 0.22)
		elapsed = 0
		local now = workspace:GetServerTimeNow()
		local eye = scout.model:GetPivot()
		local nearest = math.huge
		local sensed: string? = nil
		local participants, successes = 0, 0
		local seen: number? = nil
		local target: Humanoid? = nil
		local damageBlocked = false
		local customer: Player? = nil
		for _, player in Players:GetPlayers() do
			local p, h = character(player)
			local pet = pets[player]
			if p and h then
				participants += 1
				successes += completedJobs[player] or 0
				if worker.owner == player.UserId then
					customer = player
				end
				local pos = p.Position - origin
				local cell = Actors.closest(pos.X, pos.Z)
				if pet then
					move(pet, cell, delta * 20)
				end
				local offset = p.Position - eye.Position
				local d = offset.Magnitude
				if d < nearest and d <= 30 then
					local clear = not workspace:Raycast(eye.Position, offset, ray)
					local mode = Actors.sense(
						d,
						p.AssemblyLinearVelocity.Magnitude > 3,
						clear,
						eye.LookVector:Dot(offset) / math.max(d, 0.001)
					)
					if mode then
						nearest, seen, sensed = d, cell, mode
						target = if clear then h else nil
						damageBlocked = pet ~= nil
							and (pet.model:GetPivot().Position - p.Position).Magnitude < 10
					end
				end
			else
				if pet then
					pet.model:Destroy()
					pets[player] = nil
				end
				Actors.cancel(worker, player.UserId)
			end
		end
		if target then
			local damage = Actors.strike(guard, now, nearest, true, damageBlocked)
			if damage > 0 then
				target:TakeDamage(damage)
			end
		end
		if seen then
			Actors.track(guard, now, seen)
		end
		local behavior, speed =
			Actors.think(mind, now, sensed, participants, successes, config.temper or "calm")
		if seen then
			guard.expires = mind.timeout
		end
		local chase = Actors.destination(guard, now)
		if escort then
			local flank = patrol[(waypoint + 1) % #patrol + 1]
			if chase then
				local x, z = Actors.coords(chase)
				flank = Actors.cell(x + 1, z) or Actors.cell(x - 1, z) or chase
			end
			move(escort, flank, delta * speed * 0.9)
			escort.title.Text = if chase then "Cerrando el paso" else "Rastreador"
		end
		scout.title.Text = if target
			then "¡Te ha visto!"
			elseif chase then "Investigando"
			elseif behavior == "rest" then "Vigía · Relevo"
			else "Vigía · Patrulla"
		if
			move(scout, chase or (if behavior == "rest" then patrol[1] else patrol[waypoint]), delta * speed)
			and not chase
			and behavior ~= "rest"
		then
			waypoint = waypoint % #patrol + 1
		end
		local arrived = move(helper, if worker.owner then relay else home, delta * 10)
		if customer and character(customer) and Actors.repair(worker, now, arrived) then
			completedJobs[customer] = (completedJobs[customer] or 0) + 1
			customer:SetAttribute("BeaconRepairs", completedJobs[customer])
			completed:Fire(customer)
		end
		local waitLeft = math.ceil(worker.ready - now)
		lamp.Color = if waitLeft > 0 then secondary else hot
		helper.title.Text = if worker.started
			then "Reparando el faro"
			elseif worker.owner then "En ruta al faro"
			else "Técnico"
		board.Text = if waitLeft > 0
			then "¡Faro reparado! · " .. waitLeft .. " s"
			elseif worker.owner then "Técnico en servicio"
			elseif config.hunt then "Recupera la radio y vuelve"
			else "Faro sin señal · Solicita ayuda"
	end)
	root.Destroying:Connect(function()
		tickConnection:Disconnect()
		left:Disconnect()
	end)
end
return Runtime
