--!strict
local Combat = require(script.Parent.Combat)
local Players = game:GetService("Players")
local Runtime = {}
local V = Vector3.new
local function sign(parent: Instance, host: BasePart, text: string, y: number, range: number): TextLabel
	local gui = Instance.new("BillboardGui")
	gui.Name = "CombatTag"
	gui.Adornee = host
	gui.Size = UDim2.fromOffset(220, 40)
	gui.StudsOffsetWorldSpace = V(0, y, 0)
	gui.AlwaysOnTop = true
	gui.MaxDistance = range
	gui.Parent = parent
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundColor3 = Color3.fromHex("102030")
	label.BackgroundTransparency = 0.12
	label.TextColor3 = Color3.new(1, 1, 1)
	label.Font = Enum.Font.GothamBold
	label.TextWrapped = true
	label.TextSize = 14
	label.Text = text
	label.Parent = gui
	Instance.new("UICorner", label)
	return label
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local state = Combat.new()
	local accent = Color3.fromHex(config.palette.accent)
	local secondary = Color3.fromHex(config.palette.secondary)
	local ink = Color3.fromHex(config.palette.ink)
	local warning = Color3.fromHex("FF5A49")
	local function piece(name: string, offset: Vector3, size: Vector3, color: Color3, solid: boolean): Part
		local part = Instance.new("Part")
		part.Name = name
		part.Position, part.Size, part.Color = origin + offset, size, color
		part.Anchored = true
		part.Material = if solid then Enum.Material.Metal else Enum.Material.SmoothPlastic
		part.CanCollide, part.CanTouch, part.CanQuery = solid, false, solid
		part.Parent = root
		return part
	end
	local field = piece("Pulse", V(0, 0.1, 0), V(0.12, Combat.RANGE * 2, Combat.RANGE * 2), accent, false)
	field.Shape = Enum.PartType.Cylinder
	field.CFrame = CFrame.new(field.Position) * CFrame.Angles(0, 0, math.pi / 2)
	field.Material = Enum.Material.Neon
	field.Transparency = 0.8
	local chassis = piece("Centinela", V(0, 4, 0), V(7, 8, 6), ink, true)
	piece("Brow", V(0, 8, 0), V(9, 1, 7), accent, false)
	local core = piece("Core", V(0, 5.8, 3.1), V(2.9, 2.9, 2.9), accent, false)
	core.Shape = Enum.PartType.Ball
	core.Material = Enum.Material.Neon
	for _, side in { -1, 1 } do
		local blade = piece("Blade", V(side * 3, 10, 0), V(1, 5, 1), secondary, false)
		blade.CFrame *= CFrame.Angles(0, 0, -0.4 * side)
		piece("Fist", V(side * 5.5, 3, 0), V(3, 4, 4), ink, true)
		piece("Band", V(side * 5.5, 5.2, 0), V(3.4, 0.8, 4.4), accent, false)
	end
	local title = sign(root, chassis, "Centinela", 6, 68)
	local tags: { [Player]: TextLabel } = {}
	local wins: { [Player]: number } = {}
	local function locate(player: Player): (BasePart?, Humanoid?)
		local char = player.Character
		local p = char and char:FindFirstChild("HumanoidRootPart")
		local h = char and char:FindFirstChildOfClass("Humanoid")
		if p and p:IsA("BasePart") and h and h.Health > 0 and player.Parent == Players then
			local offset = p.Position - origin
			if offset.Y > 0 and offset.Y <= 14 and math.abs(offset.X) <= 58 and math.abs(offset.Z) <= 58 then
				return p, h
			end
		end
		return nil, nil
	end
	local function withdraw(player: Player)
		local tag = tags[player]
		if tag and tag.Parent then
			tag.Parent:Destroy()
		end
		tags[player] = nil
		Combat.leave(state, player.UserId)
	end
	local removing = Players.PlayerRemoving:Connect(function(player)
		withdraw(player)
		wins[player] = nil
	end)
	local function resolve()
		for _, player in Players:GetPlayers() do
			if locate(player) and Combat.claim(state, player.UserId) then
				wins[player] = (wins[player] or 0) + 1
				player:SetAttribute("SentinelWins", wins[player])
				completed:Fire(player)
			end
		end
	end
	local function station(action: string, caption: string, spot: Vector3, color: Color3)
		local base = piece(action, spot, V(4.5, 1.8, 3), ink, true)
		piece("Rune", spot + V(0, 0.95, 0), V(4.7, 0.3, 3.2), color, false).Material = Enum.Material.Neon
		local prompt = Instance.new("ProximityPrompt")
		prompt.ActionText = caption
		prompt.ObjectText = "Centinela"
		prompt.MaxActivationDistance = 9
		prompt.RequiresLineOfSight = false
		prompt.Parent = base
		prompt.Triggered:Connect(function(player: Player)
			local part, human = locate(player)
			if not part or not human then
				return
			end
			local now = workspace:GetServerTimeNow()
			local ok, heal =
				Combat.act(state, player.UserId, action, now, (part.Position - base.Position).Magnitude, true)
			if not ok then
				return
			end
			if heal > 0 then
				human.Health = math.min(human.MaxHealth, human.Health + heal)
			end
			if state.health == 0 then
				resolve()
			end
		end)
	end
	station("hit", "Golpear · +1 energía", V(0, 0.9, 7), accent)
	station("guard", "Escudo · 1 energía", V(-13, 0.9, 8), secondary)
	station("pulse", "Pulso · 3 energía", V(13, 0.9, 8), warning)
	station("heal", "Recuperar · 1 energía", V(0, 0.9, 26), secondary)
	local guide = piece("Guide", V(-9, 1.5, 34), V(3, 3, 3), ink, true)
	sign(root, guide, "Golpea en el centro. Escudo a la izquierda, pulso a la derecha.", 3, 28)

	local elapsed = 0
	local blastUntil = 0
	local ticks = game:GetService("RunService").Heartbeat:Connect(function(dt)
		elapsed += dt
		if elapsed < 0.12 then
			return
		end
		elapsed = 0
		local now = workspace:GetServerTimeNow()
		Combat.reset(state, now)
		local base = Combat.wave(state, now)
		if base > 0 then
			blastUntil = now + 0.25
		end
		for _, player in Players:GetPlayers() do
			local id = player.UserId
			local f = state.fighters[id]
			if not f and not tags[player] then
				continue
			end
			local p, h = locate(player)
			if not p or not h or not f then
				withdraw(player)
				continue
			end
			local delta = p.Position - origin
			local distance = V(delta.X, 0, delta.Z).Magnitude
			local amount = Combat.damage(state, id, base, now, distance)
			if amount > 0 then
				h:TakeDamage(amount)
			end
			local tag = tags[player]
			if not tag then
				tag = sign(root, p, "", 4, 25)
				tags[player] = tag
			end
			local status = if f.shield > now
				then "Escudo"
				elseif distance > Combat.RANGE then "A salvo"
				else "En peligro"
			local guard = math.max(0, math.ceil(f.guardAt - now))
			local recovery = math.max(0, math.ceil(f.healAt - now))
			tag.Text = string.format(
				"%d/5 energía · %s\nEscudo %ds · Cura %ds",
				f.energy,
				status,
				guard,
				recovery
			)
		end
		local nextAttack = state.nextWave - now
		local dead = state.health == 0
		local active = not dead and state.nextWave > 0
		local color = if dead
			then ink
			elseif active and now < state.stunUntil then secondary
			elseif active and (nextAttack < 1.5 or now < blastUntil) then warning
			else accent
		core.Color, field.Color = color, color
		field.Transparency = if now < blastUntil
			then 0.2
			elseif active and nextAttack < 1.5 then 0.52
			else 0.86
		if dead then
			title.Text = "¡Victoria! · Reinicio en " .. math.ceil(state.restart - now) .. " s"
		elseif active then
			local status = if now < state.stunUntil
				then "Aturdido"
				else "Onda en " .. math.ceil(nextAttack) .. " s"
			title.Text = string.format(
				"Centinela · Fase %d · %d PV\n%s · Sal del círculo",
				Combat.phase(state),
				state.health,
				status
			)
		else
			title.Text = "Centinela · " .. Combat.MAX_HEALTH .. " PV\nAcércate para golpear"
		end
	end)
	root.Destroying:Connect(function()
		removing:Disconnect()
		ticks:Disconnect()
	end)
end
return Runtime
