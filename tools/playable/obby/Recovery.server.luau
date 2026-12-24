--!strict
local Players = game:GetService("Players")
local Physics = game:GetService("PhysicsService")
local Islands = require(script.Parent.Islands)
local Laps = require(script.Parent.Laps)
local Checkpoints = require(script.Parent.Checkpoints)
local World = require(script.Parent.World)

local group = "Runners"
if not Physics:IsCollisionGroupRegistered(group) then
	Physics:RegisterCollisionGroup(group)
end
Physics:CollisionGroupSetCollidable(group, group, false)
local laps: { [Player]: Laps.Lap } = {}
local islands = Islands.build()
local remote = World.open("obby")
local allow = World.limit()

local function send(player: Player, lap: Laps.Lap)
	remote:FireClient(player, lap.island, lap.started, lap.finish, lap.best)
end

local function recover(character: Model, lap: Laps.Lap)
	local root = character:FindFirstChild("HumanoidRootPart")
	if root and root:IsA("BasePart") then
		character:PivotTo(CFrame.new(Islands.point(lap.island) + Vector3.new(0, 4, 0)))
		root.AssemblyLinearVelocity = Vector3.zero
		root.AssemblyAngularVelocity = Vector3.zero
	end
end

local function runner(part: Instance)
	if part:IsA("BasePart") then
		part.CollisionGroup = group
	end
end

local function join(player: Player)
	if laps[player] then
		return
	end
	if (table.find(Players:GetPlayers(), player) or 9) > 8 then
		player:Kick("Máximo de ocho corredores")
		return
	end
	local function respawn(character: Model)
		character.DescendantAdded:Connect(runner)
		for _, part in character:GetDescendants() do
			runner(part)
		end
		if not character:WaitForChild("HumanoidRootPart", 10) or player.Character ~= character then
			return
		end
		local lap = laps[player] or Laps.new(workspace:GetServerTimeNow(), nil)
		laps[player] = lap
		recover(character, lap)
		send(player, lap)
	end
	player.CharacterAdded:Connect(respawn)
	if player.Character then
		task.spawn(respawn, player.Character)
	end
end

for i, island in islands do
	island.Touched:Connect(function(part)
		local character = part.Parent
		if not character or not character:IsA("Model") then
			return
		end
		local player = Players:GetPlayerFromCharacter(character)
		local lap = player and laps[player]
		local root = character:FindFirstChild("HumanoidRootPart")
		if not player or not lap or player.Character ~= character or not root or not root:IsA("BasePart") then
			return
		end
		local distance = root.Position - Islands.point(i)
		if math.abs(distance.X) > 12 or math.abs(distance.Z) > 12 or distance.Y < 0 or distance.Y > 9 then
			return
		end
		if Checkpoints.touch(lap.island, i) == lap.island then
			return
		end
		lap.island = i
		Laps.finish(lap, workspace:GetServerTimeNow())
		send(player, lap)
	end)
end

game:GetService("RunService").Heartbeat:Connect(function()
	for player, lap in laps do
		local character = player.Character
		if character then
			local root = character:FindFirstChild("HumanoidRootPart")
			if root and root:IsA("BasePart") and root.Position.Y < -12 then
				recover(character, lap)
			end
		end
	end
end)

remote.OnServerEvent:Connect(function(player: Player, action: unknown)
	local lap = laps[player]
	if not lap or not allow(player) then
		return
	end
	if action == "restart" and lap.finish and player.Character then
		lap = Laps.new(workspace:GetServerTimeNow(), lap.best)
		laps[player] = lap
		recover(player.Character, lap)
	end
	send(player, lap)
end)
Players.PlayerAdded:Connect(join)
Players.PlayerRemoving:Connect(function(player)
	laps[player] = nil
end)
for _, player in Players:GetPlayers() do
	join(player)
end
workspace:SetAttribute("HarnessReady", true)
