--!strict
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local root = script.Parent
root:WaitForChild("Mixer")
root:WaitForChild("AudioConfig")
local Mixer = require(script.Parent.Mixer)
local config = require(script.Parent.AudioConfig) :: Mixer.Config

local function optionalEngine(): any
	if root:GetAttribute("Backend") ~= "AudioEngine" then
		return nil
	end
	local modules = game:GetService("ReplicatedStorage"):FindFirstChild("Modules")
	local engine = modules and modules:FindFirstChild("AudioEngine")
	if engine and engine:IsA("ModuleScript") then
		local ok, value = pcall(require, engine)
		if ok then
			return value
		end
	end
	warn("Falta el módulo externo AudioEngine. Usando audio nativo.")
	return nil
end

local function create(): Sound
	local sound = Instance.new("Sound")
	sound.Parent = SoundService
	return sound
end

local function level(name: string): number
	local value = root:GetAttribute(name)
	return if type(value) == "number" then value else 1
end

local materials: { [string]: string } = {
	Wood = "wood",
	WoodPlanks = "wood",
	Metal = "metal",
	DiamondPlate = "metal",
	CorrodedMetal = "metal",
	Foil = "metal",
	Grass = "grass",
	LeafyGrass = "grass",
	Water = "water",
	Mud = "dirt",
	Ground = "dirt",
	Sand = "dirt",
	Concrete = "concrete",
	Cobblestone = "concrete",
	Asphalt = "concrete",
	Brick = "concrete",
}
-- Presupuesto fijo por disparo. Los ambientes largos conservan la acústica al entrar.
local function spatial(sound: Sound, emitter: BasePart)
	sound.RollOffMinDistance = 6
	sound.RollOffMaxDistance = 95
	sound.Parent = emitter
	local room = root:GetAttribute("Room")
	if room == "hall" or room == "room" then
		local reverb = Instance.new("ReverbSoundEffect")
		reverb.DecayTime = if room == "hall" then 1.8 else 0.65
		reverb.WetLevel = if room == "hall" then -13 else -20
		reverb.Parent = sound
	end
	local camera = workspace.CurrentCamera
	if camera then
		local origin = camera.CFrame.Position
		local ray = RaycastParams.new()
		ray.RespectCanCollide = true
		local ignore: { Instance } = { emitter }
		local character = game:GetService("Players").LocalPlayer.Character
		if character then
			table.insert(ignore, character)
		end
		ray.FilterDescendantsInstances = ignore
		local offset = emitter.Position - origin
		if offset.Magnitude > 0.01 and offset.Magnitude < 95 and workspace:Raycast(origin, offset, ray) then
			local filter = Instance.new("EqualizerSoundEffect")
			filter.HighGain = -15
			filter.MidGain = -6
			filter.Parent = sound
		end
	end
end

local mixer = Mixer.start(config, create, warn, optionalEngine(), spatial)
local function apply()
	local state = root:GetAttribute("State")
	mixer.setState(
		if type(state) == "string" then state else config.initial,
		root:GetAttribute("BeatSync") ~= false
	)
	mixer.setDialogue(root:GetAttribute("Dialogue") == true)
	mixer.setVolume(level("Master"), level("Music"), level("SFX"))
end
apply()
local effect = Instance.new("BindableEvent")
effect.Name = "Effect"
local tickConnection: RBXScriptConnection
local attrConnection = root.AttributeChanged:Connect(apply)
local effectConnection = effect.Event:Connect(function(id, active, emitter, surface)
	if type(id) ~= "string" or (active ~= nil and type(active) ~= "boolean") then
		return
	end
	local part: BasePart? = nil
	if emitter ~= nil then
		if typeof(emitter) ~= "Instance" then
			return
		end
		local source = emitter :: Instance
		if not source:IsA("BasePart") or not source:IsDescendantOf(workspace) then
			return
		end
		part = source
	end
	local material = if type(surface) == "string" then surface else root:GetAttribute("Surface")
	local selected = if type(material) == "string"
		then material
		else if part then materials[part.Material.Name] else nil
	if part and active == false and not (config.ambient and config.ambient[id]) then
		active = nil
	end
	mixer.play(id, active, selected, part)
end)
local function finish()
	tickConnection:Disconnect()
	attrConnection:Disconnect()
	effectConnection:Disconnect()
	effect:Destroy()
	mixer.destroy()
end

tickConnection = RunService.Heartbeat:Connect(function(dt)
	if script.Parent ~= root or not root:IsDescendantOf(game) then
		finish()
		return
	end
	mixer.update(dt)
end)
script.Destroying:Connect(finish)
effect.Parent = root
