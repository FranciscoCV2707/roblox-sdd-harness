--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local config = require(ReplicatedStorage.LabConfig)
local Rules = require(script.Parent.Rules)

local world = workspace:WaitForChild("LabWorld")
local targets = world:WaitForChild("Targets")
local start = world:WaitForChild("Start")
assert(start:IsA("SpawnLocation"), "Falta la salida del laboratorio.")
local spawnPoint = start :: SpawnLocation
local room = Rules.new(config.mechanics :: Rules.Mechanics)
local team = room.team
assert(
	room.count == config.count and config.mode == (if team then "team" else "collect"),
	"La receta y las metas difieren."
)

local function sync(player: Player)
	local state = Rules.read(room, player.UserId)
	player:SetAttribute("LabBalance", state.balance)
	player:SetAttribute("LabScore", state.score)
	player:SetAttribute("LabMask", state.mask)
	player:SetAttribute("LabProgress", state.progress)
	player:SetAttribute("LabRound", state.round)
	player:SetAttribute("LabRestartAt", state.restartAt)
	player:SetAttribute("LabWon", state.restartAt > 0)
end

local function affected(player: Player, reset: boolean)
	for _, member in if team then Players:GetPlayers() else { player } do
		if room.members[member.UserId] then
			sync(member)
			if reset then
				local character = member.Character
				local root = character and character:FindFirstChild("HumanoidRootPart")
				if character and root and root:IsA("BasePart") then
					local slot = member.UserId % 9
					character:PivotTo(
						spawnPoint.CFrame * CFrame.new((slot % 3 - 1) * 3, 4, (math.floor(slot / 3) - 1) * 3)
					)
					root.AssemblyLinearVelocity = Vector3.zero
					root.AssemblyAngularVelocity = Vector3.zero
				end
			end
		end
	end
end

local connections: { RBXScriptConnection } = {}
local function join(player: Player)
	if player.Parent == Players and Rules.join(room, player.UserId) then
		sync(player)
	end
end
table.insert(connections, Players.PlayerAdded:Connect(join))
table.insert(
	connections,
	Players.PlayerRemoving:Connect(function(player: Player)
		Rules.leave(room, player.UserId)
	end)
)
for _, player in Players:GetPlayers() do
	join(player)
end

local function touched(target: BasePart, index: number, limb: BasePart)
	local actor = limb.Parent
	if not actor or not actor:IsA("Model") then
		return
	end
	local player = Players:GetPlayerFromCharacter(actor)
	local humanoid = actor:FindFirstChildOfClass("Humanoid")
	local root = actor:FindFirstChild("HumanoidRootPart")
	if
		not player
		or player.Character ~= actor
		or not humanoid
		or humanoid.Health <= 0
		or not root
		or not root:IsA("BasePart")
	then
		return
	end
	local distance = (root.Position - target.Position).Magnitude
	if Rules.touch(room, player.UserId, index, distance, workspace:GetServerTimeNow()) then
		affected(player, false)
	end
end

for i = 1, config.count do
	local node = targets:WaitForChild(string.format("N%02d", i), 10)
	assert(
		node and node:IsA("BasePart") and node.Anchored and node.CanTouch and node:GetAttribute("Index") == i,
		"Revisa la placa " .. i
	)
	local plate = node :: BasePart
	table.insert(
		connections,
		plate.Touched:Connect(function(limb: BasePart)
			touched(plate, i, limb)
		end)
	)
end

-- El temporizador del equipo también termina si el primer jugador se desconecta.
local running = true
script.Destroying:Connect(function()
	running = false
	for _, connection in connections do
		connection:Disconnect()
	end
end)
while running do
	local now = workspace:GetServerTimeNow()
	for _, player in Players:GetPlayers() do
		if Rules.reset(room, player.UserId, now) then
			affected(player, true)
		end
	end
	task.wait(0.2)
end
