--!strict
-- Mezclador por cliente. El adaptador decide qué efectos usan audio posicional.
type Gains = { [string]: number }
export type Config = {
	music: { [string]: string },
	effects: { [string]: string },
	banks: { [string]: { [string]: { string } } }?,
	ambient: { [string]: boolean }?,
	states: { [string]: Gains },
	initial: string,
	duration: number?,
	bpm: number?,
}
type Stem = { id: string, sound: Sound, level: number }
type Voice = { sound: Sound, age: number, loopId: string?, level: number, stopping: boolean }
type Backend = { mix: (Gains) -> (), volume: (number) -> (), close: () -> () }
local Mixer = {}

local function clamp(value: number?): number
	if value == nil or value ~= value then
		return 0
	end
	return math.clamp(value, 0, 1)
end

local function valid(uri: string?): boolean
	return type(uri) == "string" and string.match(uri, "^rbxassetid://[1-9]%d*$") ~= nil
end

-- Puente opcional para gmoddev/AudioEngine. Requiere propiedad exclusiva de su singleton.
local function attach(engine: any, config: Config, ids: { string }, log: (string) -> ()): Backend?
	if not engine or #ids == 0 then
		return nil
	end
	local owned = false
	local function connect(): Backend
		local length = assert(config.duration, "Falta duration")
		local tracks, layers = {}, {}
		for i, id in ids do
			local key = "Stem" .. i
			table.insert(tracks, {
				Id = key,
				AssetId = config.music[id],
				Bus = "Music",
				Looped = true,
				Transition = "Blend",
				SyncGroup = "Score",
			})
			table.insert(
				layers,
				{ Id = key, Track = key, DefaultWeight = clamp(config.states[config.initial][id]) }
			)
		end
		local result = engine.Init({
			Buses = { { Id = "Master", Volume = 1 }, { Id = "Music", Parent = "Master", Volume = 1 } },
			Transitions = {
				{ Id = "Immediate", FadeIn = 0, FadeOut = 0, Curve = "Linear" },
				{ Id = "Blend", FadeIn = 0.35, FadeOut = 0.35, Curve = "SmoothStep" },
			},
			Tracks = tracks,
			LayerGroups = {
				{
					Id = "Score",
					LoopStart = 0,
					LoopEnd = length,
					BPM = config.bpm or 120,
					BeatsPerBar = 4,
					Layers = layers,
				},
			},
			States = { { Id = "Running", Default = true } },
			Rules = {
				{
					Id = "EnableScore",
					Priority = 10,
					Conditions = { State = "Running", Equals = true },
					Actions = { { Type = "SetLayerGroupActive", Group = "Score", Active = true } },
				},
			},
		})
		assert(result.Success, "AudioEngine.Init")
		owned = true
		assert(engine.Start().Success, "AudioEngine.Start")
		local bus: any = engine:GetBus("Music")
		assert(bus, "AudioEngine.Music")
		local handles: { any } = {}
		local function clear()
			for _, h in handles do
				h:Release()
			end
			table.clear(handles)
		end
		return {
			mix = function(gains: Gains)
				clear()
				for i, id in ids do
					handles[i] = engine:SetLayerWeight(
						"Score",
						"Stem" .. i,
						clamp(gains[id]),
						{ Transition = "Blend" }
					)
				end
			end,
			volume = function(level: number)
				bus:SetVolume(level)
			end,
			close = function()
				clear()
				engine.Destroy()
			end,
		}
	end
	local ok, backend = pcall(connect)
	if ok then
		return backend
	end
	if owned then
		pcall(engine.Destroy)
	end
	log("AudioEngine indisponible, se activa el mezclador local: " .. tostring(backend))
	return nil
end

local function align(sound: Sound, clock: number, length: number)
	-- Distancia circular para no saltar al cruzar el final del bucle.
	local delta = (clock - sound.TimePosition + length / 2) % length - length / 2
	if math.abs(delta) > 0.1 then
		sound.TimePosition = clock % sound.TimeLength
		sound.PlaybackSpeed = 1
	elseif math.abs(delta) > 0.015 then
		sound.PlaybackSpeed = 1 + math.clamp(delta * 0.4, -0.015, 0.015)
	else
		sound.PlaybackSpeed = 1
	end
end

function Mixer.start(
	config: Config,
	create: () -> Sound,
	log: (string) -> (),
	engine: any?,
	spatial: ((Sound, BasePart) -> ())?
)
	local target = assert(config.states[config.initial], "Estado musical desconocido")
	local voices: { Voice } = {}
	local stems: { Stem } = {}
	local music, sfx = 1, 1
	local cursor: { [{ string }]: number } = {}
	local duck, duckTarget = 1, 1
	local pending: Gains? = nil
	local remaining = 0
	local closed, ready = false, false
	local waitTime, sinceSync = 0, 0
	local ids: { string } = {}
	local rank: { [string]: number } = { base = 1, pulse = 2, lead = 3 }
	for id, uri in config.music do
		if valid(uri) then
			table.insert(ids, id)
		else
			log("Revisa el ID de " .. id)
		end
	end
	table.sort(ids, function(a, b)
		local left, right = rank[a] or 4, rank[b] or 4
		return if left == right then a < b else left < right
	end)
	local backend = attach(engine, config, ids, log)
	if not backend then
		for _, id in ids do
			local sound = create()
			sound.Volume = 0
			sound.Looped = true
			sound.SoundId = config.music[id]
			table.insert(stems, { id = id, sound = sound, level = 0 })
		end
	end

	local function startTogether()
		if waitTime < 12 then
			for _, stem in stems do
				if not stem.sound.IsLoaded or stem.sound.TimeLength <= 0 then
					return
				end
			end
		end
		local kept: { Stem } = {}
		local length = config.duration
		for _, stem in stems do
			local sound = stem.sound
			if not sound.IsLoaded or sound.TimeLength <= 0 then
				log("Capa sin cargar, revisa permisos de la experiencia: " .. stem.id)
			elseif length and math.abs(length - sound.TimeLength) > 0.1 then
				log("Duración incompatible: " .. stem.id)
			else
				length = length or sound.TimeLength
				table.insert(kept, stem)
			end
		end
		for _, stem in stems do
			if not table.find(kept, stem) then
				stem.sound:Destroy()
			end
		end
		stems = kept
		ready = true
		for _, stem in stems do
			stem.sound:Play()
		end
	end

	local function gains()
		if backend then
			backend.volume(music * duck)
		end
		for _, stem in stems do
			stem.sound.Volume = music * duck * stem.level
		end
	end
	local function setDialogue(enabled: boolean)
		duckTarget = if enabled then 0.28 else 1
	end
	local function update(dt: number)
		if closed then
			return
		end
		if duck ~= duckTarget then
			local rate = if duckTarget < duck then 18 else 5
			duck += (duckTarget - duck) * (1 - math.exp(-dt * rate))
			if math.abs(duckTarget - duck) < 0.001 then
				duck = duckTarget
			end
			gains()
		end
		if pending then
			remaining -= dt
			if remaining <= 0 then
				target = pending
				pending = nil
			end
		end
		-- No dejar efectos esperando una descarga tardía ni mantener voces huérfanas.
		for i = #voices, 1, -1 do
			local voice = voices[i]
			voice.age += dt
			local sound = voice.sound
			if voice.loopId and (voice.stopping or voice.level < 1) then
				voice.level = clamp(voice.level + dt * (if voice.stopping then -8 else 8))
				sound.Volume = sfx * voice.level
			end
			if
				(voice.stopping and voice.level <= 0)
				or (not sound.IsLoaded and voice.age >= 2)
				or (
					sound.IsLoaded
					and (not sound.IsPlaying or (not voice.loopId and voice.age > sound.TimeLength + 2))
				)
			then
				if not sound.IsLoaded and not voice.stopping then
					log("Efecto sin cargar: " .. sound.SoundId)
				end
				sound:Destroy()
				table.remove(voices, i)
			end
		end
		if #stems == 0 then
			return
		end
		if not ready then
			waitTime += dt
			startTogether()
			if not ready or #stems == 0 then
				return
			end
		end
		sinceSync += dt
		local clock = stems[1].sound
		local blend = 1 - math.exp(-dt * 8)
		for i, stem in stems do
			local sound = stem.sound
			local goal = clamp(target[stem.id])
			if goal ~= stem.level then
				stem.level += (goal - stem.level) * blend
				if math.abs(goal - stem.level) < 0.001 then
					stem.level = goal
				end
				sound.Volume = music * duck * stem.level
			end
			if sinceSync >= 0.4 and i > 1 and clock.TimeLength > 0 and sound.TimeLength > 0 then
				align(sound, clock.TimePosition, clock.TimeLength)
			end
		end
		if sinceSync >= 0.4 then
			sinceSync = 0
		end
	end
	local function setState(name: string, sync: boolean?): boolean
		if closed or not config.states[name] then
			return false
		end
		local nextState = config.states[name]
		if sync and ready and stems[1] and target ~= nextState and config.bpm and config.bpm > 0 then
			if pending == nextState then
				return true
			end
			local beat = 60 / config.bpm
			local phase = stems[1].sound.TimePosition % beat
			if phase > 0.01 then
				pending = nextState
				remaining = beat - phase
				return true
			end
		end
		pending = nil
		if target ~= nextState then
			target = config.states[name]
			if backend then
				backend.mix(target)
			end
		end
		return true
	end
	local function setVolume(master: number, score: number, effects: number)
		if closed then
			return
		end
		music = clamp(master) * clamp(score)
		sfx = clamp(master) * clamp(effects)
		gains()
		for _, voice in voices do
			voice.sound.Volume = sfx * voice.level
		end
	end
	local function play(id: string, active: boolean?, material: string?, emitter: BasePart?): boolean
		local family = config.banks and config.banks[id]
		local group = if family then family[material or "default"] or family.default else nil
		local index = if group then cursor[group] or 1 else 1
		local uri = config.effects[if group then group[index] else id]
		if closed or not valid(uri) then
			return false
		end
		if active ~= nil then
			if not config.ambient or not config.ambient[id] then
				return false
			end
			for _, voice in voices do
				if voice.loopId == id then
					voice.stopping = not active
					return true
				end
			end
			if not active then
				return false
			end
		elseif sfx <= 0 then
			return false
		end
		-- Mantener los ambientes ya iniciados, incluso con una ráfaga de clics.
		if #voices >= 8 then
			for i, voice in voices do
				if not voice.loopId or voice.stopping then
					voice.sound:Destroy()
					table.remove(voices, i)
					break
				end
			end
			if #voices >= 8 then
				return false
			end
		end
		local sound = create()
		local level = if active then 0 else 1
		sound.Looped = active == true
		sound.Volume = sfx * level
		sound.SoundId = uri
		if emitter and spatial then
			spatial(sound, emitter)
		end
		sound:Play()
		if group then
			cursor[group] = index % #group + 1
		end
		table.insert(
			voices,
			{ sound = sound, age = 0, level = level, stopping = false, loopId = if active then id else nil }
		)
		return true
	end
	local function destroy()
		if closed then
			return
		end
		closed = true
		for _, stem in stems do
			stem.sound:Destroy()
		end
		for _, voice in voices do
			voice.sound:Destroy()
		end
		table.clear(voices)
		table.clear(stems)
		if backend then
			backend.close()
		end
	end
	return {
		update = update,
		setState = setState,
		setVolume = setVolume,
		setDialogue = setDialogue,
		play = play,
		destroy = destroy,
	}
end

return Mixer
