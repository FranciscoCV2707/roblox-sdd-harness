--!strict
-- Lune local. Sustituimos desplazamientos por segundos sintéticos. Las transiciones,
-- los plazos, la caja y las recompensas proceden de las mismas reglas que en Studio.
local args = require("@lune/process").args
local serde = require("@lune/serde")
local rules = require("./Rules")
local function integer(arg: string?, default: number, low: number, high: number): number
	local n = if arg == nil then default else tonumber(arg)
	assert(n and n >= low and n <= high and n % 1 == 0, "Número fuera del rango permitido")
	return n
end
local perGame = integer(args[1], 1024, 1, 8192)
local seed = integer(args[2], 42, 0, 2147483647)
local filter = args[3] or "all"
local difficulty = args[5] or "normal"
assert(difficulty == "normal" or difficulty == "hard" or difficulty == "easy", "Dificultad inválida")
assert(#args <= 5 and (filter ~= "all" or args[4] == nil), "Una sola meta requiere elegir un juego")

-- Perfiles de ensayo. Sus demoras son hipótesis, nunca datos de jugadores.
local profiles = {
	{ name = "fast", low = 1, high = 3, mistake = 3, exposure = 7 },
	{ name = "regular", low = 3, high = 6, mistake = 12, exposure = 23 },
	{ name = "careful", low = 5, high = 12, mistake = 20, exposure = 36 },
	{ name = "distracted", low = 8, high = 26, mistake = 35, exposure = 65 },
}
local function counters(): { [string]: number }
	return {
		sessions = 0,
		wins = 0,
		losses = 0,
		play_seconds = 0,
		actions = 0,
		rejected = 0,
		initial = 0,
		remaining = 0,
		earned = 0,
		spent = 0,
		purchases = 0,
		strikes = 0,
		missed = 0,
		repairs = 0,
	}
end

local function simulate(
	kind: string,
	target: number,
	id: number,
	profile: number,
	bucket: { [string]: number }
): number
	local s = rules.new(kind, target, difficulty, id)
	local pace = profiles[profile]
	local now = 0
	-- Semilla independiente del orden en que se simulan los otros juegos.
	local rng = (seed + id * 104729) % 2147483646 + 1
	local function sample(a: number, b: number): number
		rng = (rng * 48271) % 2147483647
		return a + rng % (b - a + 1)
	end
	local function account(before: number)
		local delta = s.score - before
		assert(s.score >= 0, "Saldo negativo")
		bucket.earned += math.max(delta, 0)
		bucket.spent += math.max(-delta, 0)
	end
	local function waitSeconds(dt: number)
		now = if s.endsAt == 0 then now + dt else math.min(s.endsAt, now + dt)
		local old = s.score
		rules.tick(s, now)
		account(old)
	end
	local function act(verb: string, i: number, group: number?)
		local old = s.score
		local repair = verb == "rack" and s.racks[i] == "hot"
		if rules.act(s, verb, i, now, group) then
			bucket.actions += 1
			if repair then
				bucket.repairs += 1
			end
		else
			bucket.rejected += 1
		end
		account(old)
	end
	bucket.sessions += 1
	bucket.initial += s.score
	if kind == "restaurant" then
		act("seat", 1, s.nextGroup)
	elseif kind == "tycoon" then
		act("rack", 1, nil)
	else
		act("fuse", 1, nil)
	end
	local turn = 1
	while s.status == "active" do
		waitSeconds(sample(pace.low, pace.high))
		if s.status ~= "active" then
			break
		end
		if sample(1, 100) <= pace.mistake then
			-- Intentos fuera de orden. No se modifica ningún dato para rescatar al jugador.
			if kind == "restaurant" then
				act("seat", 1, s.nextGroup - 1)
			elseif kind == "tycoon" then
				act("upgrade", 1, nil)
			else
				act("fuse", 1, nil)
			end
			continue
		end
		if kind == "restaurant" then
			local i = if profile == 2 then 1 + turn % 2 else 1
			turn += 1
			local ticket = s.tables[i]
			if ticket.stage == "empty" and not rules.free(s) then
				i = 3 - i
				ticket = s.tables[i]
			end
			if ticket.stage == "empty" then
				local group = s.nextGroup
				act("seat", i, group)
				if sample(1, 5) == 1 then
					act("seat", 3, group)
				end
			elseif ticket.stage == "ordered" then
				act("stove", i, nil)
			else
				act("table", i, nil)
			end
		elseif kind == "tycoon" then
			if s.racks[1] == "hot" then
				act("rack", 1, nil)
			elseif s.racks[2] == "hot" or s.progress < 2 then
				act("rack", 2, nil)
			elseif not s.tech then
				act("tech", 1, nil)
			elseif not s.upgrade then
				act("upgrade", 1, nil)
			else
				act("rack", s.progress + 1, nil)
			end
		else
			if sample(1, 100) <= pace.exposure then
				local old = s.score
				if rules.strike(s, now) then
					bucket.strikes += 1
					account(old)
					continue
				end
			end
			if s.progress < 3 then
				act("fuse", s.progress + 1, nil)
			elseif not s.power then
				act("panel", 1, nil)
			else
				act("exit", 1, nil)
			end
		end
	end
	if s.status == "won" then
		bucket.wins += 1
	else
		bucket.losses += 1
	end
	bucket.missed += s.missed
	bucket.remaining += s.score
	bucket.play_seconds += s.finished
	return s.finished
end

local results = {}
local games = {
	{ kind = "restaurant", goal = 6, min = 1, max = 30, unit = "tips_and_meals" },
	{ kind = "tycoon", goal = 5, min = 3, max = 6, unit = "credits" },
	{ kind = "horror", goal = 5, min = 5, max = 5, unit = "health" },
}
for _, gameSpec in games do
	if filter ~= "all" and filter ~= gameSpec.kind then
		continue
	end
	local target = integer(args[4], gameSpec.goal, gameSpec.min, gameSpec.max)
	local all = counters()
	local durations = {}
	local groups = {}
	for _, _profile in profiles do
		table.insert(groups, counters())
	end
	for i = 1, perGame do
		local p = 1 + (i - 1) % #profiles
		table.insert(durations, simulate(gameSpec.kind, target, i, p, groups[p]))
	end
	table.sort(durations)
	local rows = {}
	for i, count in groups do
		assert(count.initial + count.earned - count.spent == count.remaining, "Descuadre de saldo")
		local row: any = table.clone(count)
		row.profile = profiles[i].name
		row.input = profiles[i]
		table.insert(rows, row)
		for k, n in count do
			all[k] += n
		end
	end
	local result: any = all
	result.kind = gameSpec.kind
	result.unit = gameSpec.unit
	result.profiles = rows
	result.difficulty = difficulty
	result.target = target
	result.median_seconds = durations[math.ceil(perGame * 0.5)]
	result.p90_seconds = durations[math.ceil(perGame * 0.9)]
	table.insert(results, result)
end
assert(#results > 0, "Juego desconocido")
print(
	serde.encode(
		"json",
		{ simulated = true, purchases = false, seed = seed, sessions = #results * perGame, results = results }
	)
)
