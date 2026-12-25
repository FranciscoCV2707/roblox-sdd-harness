--!strict
-- Variaciones por distancia en el suelo. No generar pasos al saltar ni al conducir.
local root = script.Parent
root:WaitForChild("AudioConfig")
local config: any = require(script.Parent.AudioConfig)
local player = game:GetService("Players").LocalPlayer
local event = root:WaitForChild("Effect", 10)
if not event or not event:IsA("BindableEvent") or not config.effects.step then
	return
end
local effect = event :: BindableEvent
for _, key in { "wind", "rain" } do
	if config.effects[key] and config.ambient[key] then
		effect:Fire(key, true)
	end
end
local surfaces: { [string]: string } = {
	Grass = "grass",
	LeafyGrass = "grass",
	Ground = "dirt",
	Mud = "dirt",
	Metal = "metal",
	DiamondPlate = "metal",
	Wood = "wood",
	WoodPlanks = "wood",
	Slate = "concrete",
	Concrete = "concrete",
}
local distance = 0
local elapsed = 0
local connection = game:GetService("RunService").Heartbeat:Connect(function(dt)
	elapsed += dt
	if elapsed < 0.06 then
		return
	end
	local seconds = math.min(0.12, elapsed)
	elapsed = 0
	local character = player.Character
	local human = character and character:FindFirstChildOfClass("Humanoid")
	local part = character and character:FindFirstChild("HumanoidRootPart")
	if
		not human
		or not part
		or not part:IsA("BasePart")
		or human.Health <= 0
		or human.Sit
		or human.FloorMaterial == Enum.Material.Air
		or human.MoveDirection.Magnitude < 0.1
	then
		distance = 0
		return
	end
	local velocity = part.AssemblyLinearVelocity
	distance += math.min(24, Vector3.new(velocity.X, 0, velocity.Z).Magnitude) * seconds
	if distance >= 5 then
		distance -= 5
		effect:Fire("step", nil, part, surfaces[human.FloorMaterial.Name] or "default")
	end
end)
script.Destroying:Connect(function()
	connection:Disconnect()
end)
