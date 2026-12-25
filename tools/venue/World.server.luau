--!strict
local Replicated = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local cfg: any = require(game:GetService("ReplicatedStorage").Shared.Config)
local rules = require(script.Parent.Rules)
local scene = require(script.Parent.Scenery)
local V = Vector3.new
local function tr(es: string, en: string): string
	return if cfg.lang == "en" then en else es
end
local function clock(): number
	return workspace:GetServerTimeNow()
end
local room = Instance.new("Model")
room.Name = "Venue"
room.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
local spawnPoint = scene.build(room, cfg)
local kind: string = cfg.venue
local restaurant, tycoon = kind == "restaurant", kind == "tycoon"
local s = rules.new(kind, cfg.target, cfg.difficulty, 1)
local queue: Part? = nil
local watcher: Model? = nil
type Station = { part: Part, key: ProximityPrompt, sign: TextLabel, verb: string, index: number, tag: string }
local sites: { Station } = {}
local function station(
	id: string,
	verb: string,
	i: number,
	pos: Vector3,
	offset: Vector3,
	title: string,
	size: Vector3?
)
	local b = scene.station(room, id, pos, V(pos.X, 0, pos.Z) + offset, size or V(4, 4, 2.2), verb)
	local key = Instance.new("ProximityPrompt")
	key.ObjectText, key.RequiresLineOfSight, key.MaxActivationDistance = title, false, 7
	key.KeyboardKeyCode, key.GamepadKeyCode = Enum.KeyCode.E, Enum.KeyCode.ButtonR1
	key.ClickablePrompt, key.Enabled = true, false
	key.Parent = b
	local label = Instance.new("BillboardGui")
	label.MaxDistance, label.Size = 40, UDim2.fromOffset(142, 37)
	label.StudsOffsetWorldSpace = V(0, if verb == "rack" then 8.4 else 4.2, 0)
	label.Parent = b
	local tag = Instance.new("TextLabel")
	tag.Size, tag.Font, tag.TextSize = UDim2.fromScale(1, 1), Enum.Font.GothamBold, 13
	tag.TextWrapped, tag.TextColor3 = true, Color3.fromRGB(250, 247, 229)
	tag.BackgroundColor3, tag.BackgroundTransparency = Color3.fromRGB(22, 35, 49), 0.09
	Instance.new("UICorner", tag)
	tag.Parent = label
	if verb == "table" then
		b:SetAttribute("TableId", i)
	end
	table.insert(sites, { part = b, key = key, sign = tag, verb = verb, index = i, tag = title })
end
if restaurant then
	local q = Instance.new("Part")
	q.Name, q.Position, q.Size = "Queue", V(0, 1, 20), V(5, 2, 2)
	q.Anchored, q.CanCollide, q.CanTouch, q.CanQuery, q.Transparency = true, false, false, false, 1
	q.Parent = room
	queue = q
	for i = 1, 4 do
		local x = if i % 2 == 1 then -13 else 13
		local z = if i > 2 then 8 else -8
		station(
			"Table" .. i,
			"table",
			i,
			V(x, 2.58, z),
			V(0, 0, 4.6),
			tr("Mesa ", "Table ") .. i,
			V(5.9, 0.4, 4)
		)
		station(
			"Stove" .. i,
			"stove",
			i,
			V((i - 2.5) * 9, 2.81, -21),
			V(0, 0, 4.5),
			tr("Cocina ", "Stove ") .. i,
			V(6.9, 0.47, 4.5)
		)
	end
elseif tycoon then
	for i = 1, 6 do
		station(
			"Rack" .. i,
			"rack",
			i,
			V(if i % 2 == 1 then -11 else 11, 0.15, -13 + 12 * math.floor((i - 1) / 2)),
			V(0, 0, 4.65),
			"Rack " .. i,
			V(5, 0.3, 4.5)
		)
	end
	station("Tech", "tech", 1, V(-6, 2, -22), V(0, 0, 4), tr("Técnico", "Technician"))
	station("Upgrade", "upgrade", 1, V(6, 2, -22), V(0, 0, 4), tr("Expansión", "Expansion"))
else
	for i, p in { V(-22, 2, 6), V(0, 2, -21), V(22, 2, 6) } do
		station("Fuse" .. i, "fuse", i, p, V(0, 0, 4.4), tr("Fusible ", "Fuse ") .. i)
	end
	station("Panel", "panel", 1, V(11, 2, 21), V(0, 0, -4), "Panel")
	station("Exit", "exit", 1, V(0, 2, 23), V(0, 0, -5), tr("Salida", "Exit"), V(6, 4, 1))
	watcher = scene.hunter(room)
end
local function update(site: Station, stage: string, action: string?, detail: string?, group: number?)
	local b = site.part
	if b:GetAttribute("Stage") ~= stage then
		scene.stage(b, site.verb, stage, group or 0)
		b:SetAttribute("Stage", stage)
	end
	local msg = detail or action or ""
	site.sign.Text = site.tag .. (if msg ~= "" then "\n" .. msg else "")
	site.sign.TextColor3 = if action then Color3.fromRGB(134, 255, 202) else Color3.fromRGB(248, 224, 171)
	site.key.ActionText = action or ""
	site.key.Enabled = action ~= nil and s.status == "active"
end
local function service(now: number): (string, string)
	local free = rules.free(s)
	local q = queue
	if q then
		local id = if free and s.status == "active" then s.nextGroup else nil
		if q:GetAttribute("GroupId") ~= id then
			scene.queue(q, id)
			q:SetAttribute("GroupId", id)
		end
	end
	local messages: { [string]: string } = {
		seated = tr("Tomar pedido", "Take order"),
		ordered = tr("Ir a cocina", "Go to stove"),
		cooking = tr("Preparando", "Cooking"),
		ready = tr("Servir", "Serve"),
		served = tr("Comiendo", "Eating"),
		bill = tr("Cobrar", "Collect"),
	}
	local hint = tr("Asigna un grupo a una mesa", "Seat a party at a table")
	local nextDue = math.huge
	for _, site in sites do
		local i = site.index
		local t = s.tables[i]
		local stage = t.stage
		local meal: string = cfg.menu[(t.meal - 1) % #cfg.menu + 1]
		local origin = tr("Mesa ", "Table ") .. i
		if site.verb == "stove" then
			local action = if stage == "ordered" then tr("Cocinar ", "Cook ") .. meal else nil
			local info = if stage == "cooking"
				then meal .. " · " .. math.ceil(t.changeAt - now) .. "s"
				elseif stage == "ready" then tr("Listo", "Ready")
				else nil
			update(site, stage, action, info)
		elseif stage == "empty" then
			update(site, stage, if free then tr("Sentar grupo", "Seat party") else nil, nil)
		else
			local prompt = if stage == "seated"
					or stage == "ready"
					or stage == "bill"
				then messages[stage]
				else nil
			local seconds = if stage == "bill" or stage == "served"
				then ""
				else " · " .. math.ceil(t.deadline - now) .. "s"
			update(site, stage, prompt, messages[stage] .. seconds, t.group)
			if t.deadline < nextDue then
				nextDue = t.deadline
				hint = origin .. " · " .. messages[stage]
				if stage == "ordered" or stage == "cooking" then
					hint = hint .. " " .. i .. " · " .. meal
				end
			end
		end
	end
	return hint, tr("Grupos perdidos ", "Lost parties ") .. s.missed .. "/3"
end
local function factory(): (string, string)
	local hint = if s.upgrade
		then tr("Instala más racks", "Install more racks")
		elseif s.tech then tr("Abre la ampliación", "Expand the hall")
		elseif s.progress >= 2 then tr("Contrata al técnico", "Hire the technician")
		else tr("Construye los dos primeros racks", "Build the first two racks")
	local income = 0
	for _, site in sites do
		if site.verb == "rack" then
			local i = site.index
			local state = s.racks[i]
			if state == "active" then
				income += if s.upgrade then 2 else 1
				local msg = if s.tech
					then tr("En línea", "Online")
					else tr("Calor ", "Heat ") .. math.floor(100 * s.heat[i] / s.capacity) .. "%"
				update(site, state, nil, msg)
			elseif state == "hot" then
				hint = tr("Enfría el rack ", "Cool rack ") .. i
				update(site, state, tr("Enfriar", "Cool"))
			elseif state == "off" then
				update(site, state, tr("Montar · 10", "Build · 10"))
			else
				update(site, state, nil, tr("Bloqueado", "Locked"))
			end
		elseif site.verb == "tech" then
			update(
				site,
				if s.tech then "active" elseif s.progress < 2 then "locked" else "off",
				if not s.tech and s.progress >= 2 then tr("Contratar · 20", "Hire · 20") else nil,
				nil
			)
		else
			update(
				site,
				if s.upgrade then "active" elseif not s.tech then "locked" else "off",
				if s.tech and not s.upgrade then tr("Ampliar · 30", "Expand · 30") else nil,
				nil
			)
		end
	end
	return hint, tr("Producción +", "Output +") .. income .. "/s"
end
local function escape(): (string, string)
	for _, site in sites do
		if site.verb == "fuse" then
			local done = s.fuses[site.index]
			update(site, if done then "active" else "off", if done then nil else tr("Recoger", "Collect"))
		elseif site.verb == "panel" then
			update(
				site,
				if s.progress == 3 then "off" elseif s.power then "active" else "locked",
				if s.progress == 3 then tr("Encender", "Restore") else nil
			)
		else
			update(
				site,
				if s.power then "off" else "locked",
				if s.power then tr("Escapar", "Escape") else nil
			)
		end
	end
	if room:GetAttribute("Power") ~= s.power then
		room:SetAttribute("Power", s.power)
		Lighting.Ambient = if s.power then Color3.fromRGB(152, 159, 164) else Color3.fromRGB(53, 52, 76)
		if watcher then
			watcher.Parent = if s.power then nil else room
		end
	end
	if s.power then
		return tr("Cruza la salida", "Reach the exit"), tr("Energía restaurada", "Power restored")
	end
	return if s.progress < 3
		then tr("Busca los tres fusibles", "Find all three fuses")
		else tr("Ve al panel", "Reach the panel"),
		tr("Usa los tabiques para ocultarte", "Hide behind partitions")
end

local participants: { [Player]: boolean } = {}
local cooldown: { [Player]: number } = {}
local function refresh(now: number)
	local hint, detail
	if restaurant then
		hint, detail = service(now)
	elseif tycoon then
		hint, detail = factory()
	else
		hint, detail = escape()
	end
	room:SetAttribute("Hint", hint)
	room:SetAttribute("Detail", detail)
	room:SetAttribute("Kind", kind)
	room:SetAttribute("Round", s.round)
	room:SetAttribute("Progress", s.progress)
	room:SetAttribute("Target", s.target)
	room:SetAttribute("Score", s.score)
	room:SetAttribute("EndsAt", s.endsAt)
	if s.status == "won" and room:GetAttribute("Status") ~= "won" then
		for player in participants do
			player:SetAttribute("VenueWins", (tonumber(player:GetAttribute("VenueWins")) or 0) + 1)
		end
	end
	room:SetAttribute("Status", s.status)
end
local function position(player: Player): Vector3?
	local avatar = player.Character
	if player.Parent ~= Players or not avatar then
		return nil
	end
	local human = avatar:FindFirstChildOfClass("Humanoid")
	local body = avatar:FindFirstChild("HumanoidRootPart")
	if not human or human.Health <= 0 or not body or not body:IsA("BasePart") then
		return nil
	end
	local p = body.Position
	if math.abs(p.X) <= 32 and math.abs(p.Z) <= 26 and p.Y >= 0 and p.Y <= 15 then
		return p
	end
	return nil
end
local function action(player: Player, verb: string, i: number, part: Part?, group: number?)
	local now = clock()
	if now < (cooldown[player] or 0) then
		return
	end
	cooldown[player] = now + 0.2
	local p = position(player)
	if not p or (part and not ((p - part.Position).Magnitude <= 8)) then
		return
	end
	if rules.act(s, verb, i, now, group) then
		participants[player] = true
		player:SetAttribute("VenueActions", (tonumber(player:GetAttribute("VenueActions")) or 0) + 1)
		player:SetAttribute(
			"VenueNotice",
			if verb == "stove" then tr("Comanda en cocina", "Cooking now") else ""
		)
		refresh(now)
	elseif tycoon then
		player:SetAttribute("VenueNotice", tr("Revisa los créditos disponibles", "Check available credits"))
	end
end
for _, site in sites do
	site.key.Triggered:Connect(function(player: Player)
		if site.key.Enabled then
			action(player, site.verb, site.index, site.part, nil)
		end
	end)
end
if restaurant then
	local seat = Instance.new("RemoteEvent")
	seat.Name = "SeatGroup"
	seat.OnServerEvent:Connect(function(player: Player, i: unknown, group: unknown)
		-- La vista cenital permite reservar desde todo el salón, pero nunca cobrar.
		if typeof(i) == "number" and typeof(group) == "number" and i >= 1 and i <= 4 and i % 1 == 0 then
			action(player, "seat", i, nil, group)
		end
	end)
	seat.Parent = Replicated
end
local function join(player: Player)
	player.RespawnLocation = spawnPoint
	player:SetAttribute("VenueActions", 0)
end
Players.PlayerRemoving:Connect(function(player)
	cooldown[player], participants[player] = nil, nil
end)
Players.PlayerAdded:Connect(join)
refresh(clock())
room.Parent = workspace
for _, player in Players:GetPlayers() do
	join(player)
end

-- Patrulla rectangular. Una pared sólida corta la línea de visión y la persecución.
local route = { V(0, 3, 16), V(20, 3, 16), V(20, 3, -16), V(-20, 3, -16), V(-20, 3, 16) }
local index, here = 1, V(0, 3, 0)
local sight = RaycastParams.new()
sight.FilterType = Enum.RaycastFilterType.Include
sight.FilterDescendantsInstances = { room }
local function pursue(enemy: Model, now: number, dt: number)
	if s.power or s.endsAt == 0 then
		return
	end
	local goal = route[index]
	local nearest = if cfg.difficulty == "hard" then 30 else 22
	local caught: Player? = nil
	for _, player in Players:GetPlayers() do
		local p = position(player)
		if p then
			local there = V(p.X, 3, p.Z)
			local gap = (there - here).Magnitude
			if gap < nearest and not workspace:Raycast(here, there - here, sight) then
				caught, nearest, goal = player, gap, there
			end
		end
	end
	if caught and nearest < 3.3 and rules.strike(s, now) then
		caught:SetAttribute("VenueNotice", tr("¡Te vio! Aléjate", "Spotted! Move away"))
		index, here = 1, V(0, 3, 0)
	elseif not caught and ((goal - here).Magnitude < 1 or workspace:Raycast(here, goal - here, sight)) then
		index = index % #route + 1
	else
		local d = goal - here
		local speed = if cfg.difficulty == "hard" then 9 elseif cfg.difficulty == "easy" then 4 else 6
		if d.Magnitude > 0.01 then
			here += d.Unit * math.min(d.Magnitude, dt * speed)
		end
	end
	local lift = V(0, 0.36 * math.sin(now * 4), 0)
	local facing = if (goal - here).Magnitude > 0.01 then goal else here + V(0, 0, 1)
	enemy:PivotTo(CFrame.lookAt(here + lift, facing + lift))
end

local elapsed = 0
local lastTick = 0
game:GetService("RunService").Heartbeat:Connect(function(dt: number)
	elapsed += dt
	if elapsed < 0.12 then
		return
	end
	local now = clock()
	if s.status == "active" then
		rules.tick(s, now)
		if watcher and s.status == "active" then
			pursue(watcher, now, math.min(0.25, elapsed))
		end
	elseif now >= s.finished + 12 then
		s = rules.new(kind, cfg.target, cfg.difficulty, s.round + 1)
		index, here = 1, V(0, 3, 0)
		if watcher then
			watcher:PivotTo(CFrame.new(here))
		end
		table.clear(participants)
		for n, player in Players:GetPlayers() do
			player:SetAttribute("VenueNotice", "")
			if player.Character then
				player.Character:PivotTo(
					CFrame.new((n - 1) % 4 * 3.4 - 5.1, 4, 13 + 4 * math.floor((n - 1) / 4))
				)
			end
		end
	end
	-- Los cambios por interacción se publican en el momento. Solo el enemigo
	-- necesita animación continua mientras no haya un temporizador activo.
	if
		room:GetAttribute("Status") ~= s.status
		or room:GetAttribute("Round") ~= s.round
		or (s.endsAt ~= 0 and s.status == "active" and now - lastTick >= 0.22)
	then
		refresh(now)
		lastTick = now
	end
	elapsed = 0
end)
