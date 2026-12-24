--!strict
local World = {}
local Spawn = require(game:GetService("ReplicatedStorage").Shared.Spawn)

function World.part(name: string, size: Vector3, pos: Vector3, color: Color3, material: Enum.Material): Part
	local model = Instance.new("Part")
	model.Name = name
	model.Size = size
	model.Anchored = true
	model.Position = pos
	model.Color = color
	model.Material = material
	model.Parent = workspace
	return model
end

function World.spawn(floor: number)
	local pad = Instance.new("SpawnLocation")
	pad.Name = "Start"
	pad.Size = Vector3.new(6, 1, 6)
	pad.Anchored = true
	pad.Neutral = true
	pad.Duration = 0
	pad.Position = Vector3.new(0, Spawn.centerY(floor, pad.Size.Y), 0)
	pad.Transparency = 1
	pad.CanCollide = false
	pad.Parent = workspace
end

function World.open(name: string): RemoteEvent
	local remote = Instance.new("RemoteEvent")
	remote.Name = "HarnessGame"
	remote.Parent = game:GetService("ReplicatedStorage")
	workspace:SetAttribute("HarnessScenario", name)
	return remote
end

function World.limit(): (Player) -> boolean
	local last: { [Player]: number } = {}
	game:GetService("Players").PlayerRemoving:Connect(function(player)
		last[player] = nil
	end)
	return function(player: Player): boolean
		local now = os.clock()
		if now - (last[player] or -1) < 0.04 then
			return false
		end
		last[player] = now
		return true
	end
end

return World
