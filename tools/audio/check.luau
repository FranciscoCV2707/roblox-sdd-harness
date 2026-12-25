--!strict
-- AUDIO-R1 El mezclador espera la carga, arranca las capas juntas y corrige el desfase.
local Mixer = require("./Mixer")
local config = require("./Config.fixture") :: Mixer.Config
local notes: { string } = {}
local sounds: { any } = {}
local assertions = 0
local function expect(ok: boolean)
	assertions += 1
	assert(ok, "AUDIO " .. assertions)
end
local function creator(): any
	local sound = {
		IsLoaded = true,
		IsPlaying = false,
		TimeLength = 8,
		TimePosition = 0,
		starts = 0,
		dead = false,
		PlaybackSpeed = 1,
		Play = function(self: any)
			self.starts += 1
			self.IsPlaying = true
		end,
		Destroy = function(self: any)
			expect(not self.dead)
			self.dead = true
		end,
	}
	table.insert(sounds, sound)
	return sound
end
local function log(message: string)
	table.insert(notes, message)
end
local m = Mixer.start(config, creator, log)
local base, pulse, lead = sounds[1], sounds[2], sounds[3]
expect(base.SoundId == "rbxassetid://1")
lead.IsLoaded = false
m.update(0.1)
expect(base.starts == 0)
lead.IsLoaded = true
m.update(1)
expect(base.starts == 1 and lead.starts == 1 and base.Volume > 0.95 and lead.Volume == 0)
expect(not m.setState("bad") and m.setState("race"))
m.update(0.03)
expect(lead.Volume > 0 and lead.Volume < 1)
base.TimePosition = 5
pulse.TimePosition = 4.97
lead.TimePosition = 3
m.update(1)
expect(lead.TimePosition == 5 and lead.starts == 1 and pulse.PlaybackSpeed > 1)
pulse.TimePosition = 5
m.update(1)
expect(pulse.PlaybackSpeed == 1)
pulse.TimePosition = 7.998
base.TimePosition = 0.002
m.update(1)
expect(pulse.TimePosition == 7.998 and pulse.PlaybackSpeed == 1)
-- AUDIO-R2 Las voces caducan, no se crean efectos arbitrarios y los volúmenes tienen límites.
expect(not m.play("rbxassetid://999") and #sounds == 3)
for _ = 1, 20 do
	m.play("click")
end
local active = 0
for _, sound in sounds do
	if not sound.dead then
		active += 1
	end
end
expect(active == 11)
m.setVolume(0.5, 0.5, 2)
m.update(1)
expect(math.abs(lead.Volume - 0.25) < 0.01 and sounds[#sounds].Volume == 0.5)
m.setVolume(0, 1, 1)
expect(lead.Volume == 0 and sounds[#sounds].Volume == 0 and not m.play("click"))
m.update(12)
expect(sounds[#sounds].dead)
m.destroy()
m.destroy()
m.update(1)
expect(not m.play("click") and not m.setState("calm"))
for _, sound in sounds do
	expect(sound.dead)
end
-- AUDIO-R3 Permisos denegados, longitudes distintas y sesiones simultáneas.
table.clear(sounds)
local a = Mixer.start(config, creator, log)
local b = Mixer.start(config, creator, log)
sounds[1].IsLoaded = false
sounds[3].TimeLength = 15
a.update(13)
expect(sounds[1].dead and sounds[2].starts == 1 and sounds[3].dead)
expect(#notes >= 2 and a.setState("race"))
b.update(1)
expect(sounds[6].Volume == 0)
a.destroy()
expect(not sounds[6].dead)
b.destroy()
-- AUDIO-R4 El adaptador libera sus propios mandos y respeta un motor ya inicializado.
local releases, stops, weights, gain = 0, 0, 0, 0
local engine: any = {
	Init = function(defs: any)
		expect(#defs.Tracks == 3 and #defs.LayerGroups[1].Layers == 3)
		expect(defs.LayerGroups[1].LoopEnd == 8)
		return { Success = true }
	end,
	Start = function()
		return { Success = true }
	end,
	GetBus = function()
		return {
			SetVolume = function(_: any, v: number)
				gain = v
			end,
		}
	end,
	SetLayerWeight = function(_: any, group: string, _: string, value: number)
		expect(group == "Score" and value >= 0 and value <= 1)
		weights += 1
		return {
			Release = function()
				releases += 1
			end,
		}
	end,
	Destroy = function()
		stops += 1
	end,
}
table.clear(sounds)
local external = Mixer.start(config, creator, log, engine)
expect(#sounds == 0 and external.setState("race"))
external.setVolume(0.5, 0.5, 1)
expect(gain == 0.25 and external.play("click"))
external.destroy()
expect(weights >= 3 and releases == weights and stops == 1)
engine.Init = function()
	return { Success = false }
end
local native = Mixer.start(config, creator, log, engine)
native.update(1)
expect(#sounds == 4 and sounds[2].starts == 1)
native.destroy()
expect(stops == 1)
-- AUDIO-R5 Un ambiente en bucle sobrevive a los efectos breves y permite detenerse en silencio.
table.clear(sounds)
local env = Mixer.start(config, creator, log)
expect(not env.play("click", true) and env.play("wind", true))
expect(env.play("wind", true) and #sounds == 4)
local wind = sounds[4]
expect(wind.Looped and wind.starts == 1)
for _ = 1, 20 do
	env.play("click")
end
env.update(15)
expect(not wind.dead and wind.Volume == 1)
env.setVolume(0, 1, 1)
expect(env.play("wind", false))
env.update(1)
expect(wind.dead and not env.play("wind", false))
expect(env.play("wind", true))
env.setVolume(1, 1, 0.4)
env.update(0.25)
expect(sounds[#sounds].Volume == 0.4)
env.destroy()
expect(sounds[#sounds].dead)
print("AUDIO-R1..R5 OK")
-- AUDIO-R6 Alternancia por material, reducción de música y transiciones a pulso.
table.clear(sounds)
local bankConfig = table.clone(config)
bankConfig.effects = {
	paso = "rbxassetid://6",
	paso_v2 = "rbxassetid://7",
	metal_a = "rbxassetid://8",
	metal_b = "rbxassetid://9",
}
bankConfig.banks = { paso = { default = { "paso", "paso_v2" }, metal = { "metal_a", "metal_b" } } }
local banks = Mixer.start(bankConfig, creator, log)
banks.update(1)
expect(banks.play("paso") and sounds[#sounds].SoundId == "rbxassetid://6")
expect(banks.play("paso") and sounds[#sounds].SoundId == "rbxassetid://7")
expect(banks.play("paso") and sounds[#sounds].SoundId == "rbxassetid://6")
expect(banks.play("paso", nil, "metal") and sounds[#sounds].SoundId == "rbxassetid://8")
expect(banks.play("paso", nil, "metal") and sounds[#sounds].SoundId == "rbxassetid://9")
expect(banks.play("paso", nil, "missing") and sounds[#sounds].SoundId == "rbxassetid://7")
banks.setDialogue(true)
banks.update(1)
expect(sounds[1].Volume < 0.35 and sounds[1].Volume > 0.15)
banks.setDialogue(false)
banks.update(2)
expect(sounds[1].Volume > 0.95)
sounds[1].TimePosition = 1.15
expect(banks.setState("race", true))
banks.update(0.1)
expect(sounds[3].Volume == 0)
banks.update(0.4)
expect(sounds[3].Volume > 0.9)
banks.destroy()
print("AUDIO-R6 OK")
