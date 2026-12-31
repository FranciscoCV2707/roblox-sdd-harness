-- Adaptador local de Soundstage. Solo acepta eventos del contrato.
local service = game:GetService("SoundService")
if service:FindFirstChild("GameAudio") then
	warn("GameAudio ya existe. Revisa los controladores locales.")
	return
end
local function create(): Sound
	local sound = Instance.new("Sound")
	sound.Parent = service
	return sound
end
local function spatial(sound: Sound, part: BasePart)
	sound.RollOffMinDistance = 6
	sound.RollOffMaxDistance = 90
	sound.Parent = part
end
local mixer = Mixer.start(config, create, warn, nil, spatial)
mixer.setVolume(1, 0.6, 0.7)
local bus = Instance.new("BindableEvent")
bus.Name = "GameAudio"
local cooldown: { [string]: number } = {}
local function receive(action: any, id: any, origin: any, level: any)
	if
		action == "volume"
		and type(id) == "number"
		and type(origin) == "number"
		and type(level) == "number"
	then
		mixer.setVolume(id, origin, level)
	elseif action == "dialogue" and type(id) == "boolean" then
		mixer.setDialogue(id)
	elseif type(id) == "string" then
		if action == "state" then
			mixer.setState(id, true)
		elseif
			config.banks
			and config.banks[id]
			and (action == "play" or action == "loop" or action == "stop")
		then
			local part: BasePart? = nil
			if origin ~= nil then
				if typeof(origin) ~= "Instance" then
					return
				end
				local source = origin :: Instance
				if not source:IsA("BasePart") or not source:IsDescendantOf(workspace) then
					return
				end
				part = source
			end
			local active: boolean? = nil
			if action == "play" then
				local now = os.clock()
				if now < (cooldown[id] or 0) then
					return
				end
				cooldown[id] = now + 0.04
			else
				active = action == "loop"
			end
			mixer.play(id, active, nil, part)
		end
	end
end
local commands = bus.Event:Connect(receive)
local tickAudio = game:GetService("RunService").Heartbeat:Connect(mixer.update)
script.Destroying:Connect(function()
	tickAudio:Disconnect()
	commands:Disconnect()
	bus:Destroy()
	mixer.destroy()
end)
bus.Parent = service
