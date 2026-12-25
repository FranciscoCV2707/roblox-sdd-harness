--!strict
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local root = script.Parent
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

local mixer = Mixer.start(config, create, warn, optionalEngine())
local function apply()
	local state = root:GetAttribute("State")
	mixer.setState(if type(state) == "string" then state else config.initial)
	mixer.setVolume(level("Master"), level("Music"), level("SFX"))
end
apply()
local effect = Instance.new("BindableEvent")
effect.Name = "Effect"
local tickConnection: RBXScriptConnection
local attrConnection = root.AttributeChanged:Connect(apply)
local effectConnection = effect.Event:Connect(function(id, active)
	if type(id) == "string" and (active == nil or type(active) == "boolean") then
		mixer.play(id, active)
	end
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
