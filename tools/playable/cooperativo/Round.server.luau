--!strict
local Players = game:GetService("Players")
local World = require(script.Parent.World)
local Cabins = require(script.Parent.Cabins)
local Signals = require(script.Parent.Signals)
local Dials = require(script.Parent.Dials)
local V = Vector3.new
local rgb = Color3.fromRGB
local glow = rgb(128, 238, 236)
local rock = rgb(43, 71, 95)
World.part("Lecho", V(84, 4, 82), V(0, -2, 0), rock, Enum.Material.Rock)
World.spawn(0)
local positions = { V(-12, 4, -12), V(12, 4, -12) }
for _, at in positions do
	for _, x in { -6, 6 } do
		local glass = World.part("Cristal", V(0.3, 12, 13), at + V(x, 2, 0), glow, Enum.Material.Glass)
		glass.Transparency = 0.65
	end
	local led = World.part("Cabina", V(12, 0.4, 13), at + V(0, 8, 0), glow, Enum.Material.Neon)
	local light = Instance.new("PointLight")
	light.Color = glow
	light.Brightness = 1
	light.Range = 20
	light.Parent = led
end
for i = 1, 19 do
	local stone = World.part("Arrecife", V(6, i % 5 + 4, 6), V(i * 4 - 40, 0, -39), rock, Enum.Material.Rock)
	stone.Shape = Enum.PartType.Ball
end
World.part("Faro", V(6, 12, 6), V(0, 6, -30), rgb(207, 164, 117), Enum.Material.Sandstone)
local lamp = World.part("Beacon", V(6, 6, 6), V(0, 15, -30), rock, Enum.Material.SmoothPlastic)
lamp.Shape = Enum.PartType.Ball
local light = Instance.new("PointLight")
light.Color = rgb(255, 224, 119)
light.Range = 40
light.Brightness = 4
light.Enabled = false
light.Parent = lamp

local remote = World.open("cooperativo")
local allow = World.limit()
local seats: Cabins.Seats = {}
local hints: { number } = {}
local function pair(): { number }
	return { math.random(1, 4), math.random(1, 4) }
end
local state = Dials.new(0, pair())
local message = ""

local function send()
	local won = state.score == 3
	light.Enabled = won
	lamp.Color = if won then light.Color else rock
	lamp.Material = if won then Enum.Material.Neon else Enum.Material.SmoothPlastic
	for slot, id in seats do
		local player = Players:GetPlayerByUserId(id)
		if player then
			remote:FireClient(player, {
				id = state.id,
				score = state.score,
				slot = slot,
				ready = #seats == 2,
				symbol = state.symbols[slot],
				hint = hints[slot],
				untilTime = state.untilTime,
				voted = state.votes[slot],
				confirmed = state.confirmed[slot],
				message = message,
			})
		end
	end
end

local function place(id: number)
	local player = Players:GetPlayerByUserId(id)
	local slot = table.find(seats, id)
	local character = player and player.Character
	if slot and character then
		local root = character:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") then
			root.Anchored = true
			character:PivotTo(CFrame.new(if #seats == 2 then positions[slot] else V(0, 4, 0)))
		end
	end
end

local function reset()
	state = Dials.new(state.id + 1, pair())
	table.clear(hints)
	message = ""
	for _, id in seats do
		place(id)
	end
	send()
end

local function join(player: Player)
	if table.find(seats, player.UserId) then
		return
	end
	if not Cabins.join(seats, player.UserId) then
		player:Kick("Las dos cabinas están ocupadas")
		return
	end
	local function spawnDiver(character: Model)
		if character:WaitForChild("HumanoidRootPart", 10) then
			place(player.UserId)
		end
	end
	player.CharacterAdded:Connect(spawnDiver)
	if player.Character then
		task.spawn(spawnDiver, player.Character)
	end
	reset()
end

remote.OnServerEvent:Connect(function(player: Player, action: unknown, id: unknown, symbol: unknown)
	local actor = player.UserId
	local slot = table.find(seats, actor)
	if not slot or not allow(player) then
		return
	end
	if action == "sync" then
		send()
		return
	end
	if id ~= state.id or #seats ~= 2 then
		return
	end
	if state.score == 3 then
		if action == "vote" and Dials.replay(state, slot) then
			reset()
		else
			send()
		end
	elseif action == "hint" and Signals.peer(seats, actor, symbol) then
		hints[3 - slot] = symbol :: number
		send()
	elseif action == "confirm" and type(symbol) == "number" then
		local outcome = Dials.confirm(state, slot, state.id, symbol, workspace:GetServerTimeNow())
		if outcome == "ignore" then
			return
		end
		if outcome == "advance" then
			state.symbols = pair()
			table.clear(hints)
		end
		message = if outcome == "wrong"
			then "Dial incorrecto"
			elseif outcome == "expired" then "Tiempo agotado"
			else ""
		send()
	end
end)
game:GetService("RunService").Heartbeat:Connect(function()
	if Dials.expire(state, workspace:GetServerTimeNow()) then
		message = "Tiempo agotado"
		send()
	end
end)
Players.PlayerRemoving:Connect(function(player)
	if Cabins.leave(seats, player.UserId) then
		reset()
	end
end)
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do
	join(player)
end
workspace:SetAttribute("HarnessReady", true)
