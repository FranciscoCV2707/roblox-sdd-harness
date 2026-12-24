--!strict
local Players = game:GetService("Players")
local World = require(script.Parent.World)
local Garden = require(script.Parent.Garden)
local History = require(script.Parent.History)
local GardenMode = require(script.Parent.GardenMode)
local V = Vector3.new
local board: { number } = table.create(144, 0)
local history: { History.Change } = {}
local owner: Player? = nil
local mode = "notice"
local version = 0
World.part("Taller", V(70, 1, 70), V(0, -1.5, 0), Color3.fromRGB(46, 77, 74), Enum.Material.Wood)
World.part("Tablero", V(24, 1, 24), V(0, -0.5, 0), Color3.fromRGB(218, 195, 160), Enum.Material.Sand)
for i = -6, 6 do
	World.part("Grid", V(0.04, 0.02, 24), V(i * 2, 0, 0), Color3.fromRGB(136, 101, 64), Enum.Material.Wood)
	World.part("Grid", V(24, 0.02, 0.04), V(0, 0, i * 2), Color3.fromRGB(136, 101, 64), Enum.Material.Wood)
end
World.spawn(-1)
local remote = World.open("creativo")
local allow = World.limit()
local function send(player: Player)
	remote:FireClient(player, version, mode, board, #history)
end

local function join(player: Player)
	if owner == player then
		return
	end
	if owner then
		player:Kick("Este jardín es privado")
		return
	end
	owner = player
	local function respawn(character: Model)
		local root = character:WaitForChild("HumanoidRootPart", 10)
		if root and root:IsA("BasePart") and player == owner and player.Character == character then
			root.Anchored = true
			character:PivotTo(CFrame.new(0, 4, 30))
		end
	end
	player.CharacterAdded:Connect(respawn)
	if player.Character then
		task.spawn(respawn, player.Character)
	end
	send(player)
end
Players.PlayerAdded:Connect(join)
Players.PlayerRemoving:Connect(function(player)
	if owner == player then
		owner = nil
		History.clear(history, board)
		mode = "notice"
		version += 1
	end
end)
for _, player in Players:GetPlayers() do
	join(player)
end

remote.OnServerEvent:Connect(
	function(player: Player, action: unknown, revision: unknown, x: unknown, z: unknown, material: unknown)
		if player ~= owner or type(action) ~= "string" or not allow(player) then
			return
		end
		if action == "sync" or revision ~= version then
			send(player)
			return
		end
		if not GardenMode.allowed(mode, action) then
			return
		end
		if action == "place" then
			if type(x) ~= "number" or type(z) ~= "number" or type(material) ~= "number" then
				return
			end
			History.push(history, Garden.edit(board, player.UserId, player.UserId, x, z, material))
		elseif action == "undo" then
			History.undo(history, board)
		elseif action == "ask" then
			mode = "confirm"
		elseif action == "view" then
			mode = "view"
		else
			if action == "clear" then
				History.clear(history, board)
			end
			mode = "edit"
		end
		version += 1
		send(player)
	end
)
workspace:SetAttribute("HarnessReady", true)
