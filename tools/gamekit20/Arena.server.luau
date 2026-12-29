-- Standalone arena. Players act as gunners on moving squad members.
local Players = game:GetService("Players")
local Storage = game:GetService("ReplicatedStorage")
local Lighting = game:GetService("Lighting")
local c = require(Storage.Shared.Config)
local Battle = require(script.Parent.Battle)

Players.CharacterAutoLoads = false
local board = Instance.new("Folder")
board.Name = "Arena"
board.Parent = workspace
local remote = Instance.new("RemoteEvent")
remote.Name = "Gunner"
local colors = { Color3.fromHex("1173DA"), Color3.fromHex("DA372A") }
local tile = 10
local function center(id)
	local half = (c.size - 1) / 2
	return Vector3.new(((id - 1) % c.size - half) * tile, 0, (math.floor((id - 1) / c.size) - half) * tile)
end

local function part(parent, name, size, p, color, material)
	local item = Instance.new("Part")
	item.Name = name
	item.Size = size
	item.Position = p
	item.Anchored = true
	item.Color = color
	item.Material = material or Enum.Material.SmoothPlastic
	item.CanTouch = false
	item.Parent = parent
	return item
end

local palette = c.palette
Lighting.OutdoorAmbient = Color3.fromHex(palette[4])
Lighting.ClockTime = 15
part(
	board,
	"Ground",
	Vector3.new(tile * c.size, 1, tile * c.size),
	Vector3.new(0, -0.5, 0),
	Color3.fromHex(palette[1]),
	Enum.Material.Concrete
)
for i, cell in c.cells do
	if cell == 1 then
		local p = center(i)
		part(board, "Wall", Vector3.new(tile, 8, tile), p + Vector3.new(0, 4, 0), Color3.fromHex(palette[2]))
		part(
			board,
			"Cap",
			Vector3.new(tile, 0.25, tile),
			p + Vector3.new(0, 8, 0),
			Color3.fromHex(palette[3])
		)
	end
end
for side = 0, 1 do
	part(
		board,
		"Base",
		Vector3.new(tile, 0.15, tile),
		center(c.starts[side * c.units + 1]),
		colors[side + 1],
		Enum.Material.Neon
	)
end

local units = {}
for i = 1, c.units * 2 do
	local model = Instance.new("Model")
	model.Name = "U" .. i
	model:SetAttribute("Index", i)
	local side = if i <= c.units then 0 else 1
	local body = part(model, "Body", Vector3.new(4, 4, 4), Vector3.zero, colors[side + 1])
	part(model, "Visor", Vector3.new(3, 1, 3), Vector3.new(0, 2.4, -0.3), Color3.fromHex("152233"))
	part(model, "Barrel", Vector3.new(0.7, 0.7, 3), Vector3.new(0, 0, -2.4), Color3.fromHex("28333D"))
	model.PrimaryPart = body
	model.Parent = board
	units[i] = model
end

local state
local active = false
local function refresh()
	for i, model in units do
		local hp = state.hp[i]
		model:SetAttribute("HP", hp)
		local p = center(state.pos[i]) + Vector3.new(0, if hp > 0 then 2.25 else -40, 0)
		model:PivotTo(CFrame.lookAt(p, p + Vector3.new(if i <= c.units then 1 else -1, 0, 0)))
	end
	board:SetAttribute("Blue", Battle.alive(c, state, 0))
	board:SetAttribute("Red", Battle.alive(c, state, 1))
end

local function assign(player)
	if player:GetAttribute("Side") ~= nil then
		return
	end
	local balance = 0
	for _, p in Players:GetPlayers() do
		if p:GetAttribute("Side") == 0 then
			balance += 1
		end
		if p:GetAttribute("Side") == 1 then
			balance -= 1
		end
	end
	player:SetAttribute("Side", if balance > 0 then 1 else 0)
end
Players.PlayerAdded:Connect(assign)
for _, player in Players:GetPlayers() do
	assign(player)
end

local nextShot = {}
Players.PlayerRemoving:Connect(function(player)
	nextShot[player] = nil
end)
remote.OnServerEvent:Connect(function(player, index, aim)
	local now = os.clock()
	if not active or state.winner or now < (nextShot[player] or 0) then
		return
	end
	nextShot[player] = now + 0.35
	local side = player:GetAttribute("Side")
	if not Battle.canFire(c, state, side, index) or typeof(aim) ~= "Vector3" then
		return
	end
	local origin = units[index]:GetPivot().Position
	local delta = aim - origin
	if not (delta.Magnitude > 0.01 and delta.Magnitude < 2000) then
		return
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { units[index] }
	local ray = workspace:Raycast(origin, delta.Unit * 100, params)
	local target = ray and ray.Instance.Parent:GetAttribute("Index")
	local hit = target ~= nil
		and units[target] == ray.Instance.Parent
		and state.hp[target] > 0
		and (target <= c.units) ~= (index <= c.units)
	if hit then
		Battle.hit(c, state, target, 42)
		refresh()
	end
	remote:FireAllClients(origin, if ray then ray.Position else origin + delta.Unit * 100, hit, player)
end)

local function effect(i, j, hit)
	local origin = center(state.pos[i]) + Vector3.new(0, 2, 0)
	local target = center(state.pos[j]) + Vector3.new(0, 2, 0)
	remote:FireAllClients(origin, if hit then target else target + Vector3.new(0, 5, 0), hit, nil)
end
remote.Parent = Storage
while true do
	state = Battle.new(c)
	refresh()
	board:SetAttribute("Status", "Prepara el disparo")
	while #Players:GetPlayers() == 0 do
		Players.PlayerAdded:Wait()
	end
	task.wait(5)
	active = true
	board:SetAttribute("Status", "Captura la base rival")
	while not state.winner and #Players:GetPlayers() > 0 do
		Battle.step(c, state, effect)
		refresh()
		task.wait(0.8)
	end
	active = false
	local results = { blue = "Victoria azul", red = "Victoria roja", draw = "Empate" }
	board:SetAttribute("Status", results[state.winner] or "Pausa")
	task.wait(5)
end
