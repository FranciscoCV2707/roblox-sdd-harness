--!strict
local Spawn = require(game:GetService("ReplicatedStorage").Shared.Spawn)

local floor = Instance.new("Part")
floor.Name = "Floor"
floor.Size = Vector3.new(80, 1, 80)
floor.Anchored = true
floor.Position = Vector3.new(0, -0.5, 0)
floor.Color = Color3.fromRGB(48, 68, 83)
floor.Parent = workspace

local pad = Instance.new("SpawnLocation")
pad.Name = "Start"
pad.Size = Vector3.new(8, 1, 8)
pad.Anchored = true
pad.Neutral = true
pad.Color = Color3.fromRGB(45, 200, 166)
local top = floor.Position.Y + floor.Size.Y / 2
pad.Position = Vector3.new(0, Spawn.centerY(top, pad.Size.Y), 0)
pad.Parent = workspace
