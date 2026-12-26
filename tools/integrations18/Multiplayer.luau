-- Ensayo determinista. Las acciones reales del módulo Rules se serializan como en el servidor.
-- La entrega de un estado a los clientes se simula y no sustituye una medición de la red de Studio.
local serde = require("@lune/serde")
local options = serde.decode("json", require("@lune/fs").readFile("scenario.json"))
local rules = require("./Rules")
local count = options.clients
local cfg = options.config
local venue = cfg.venue
local shared = venue ~= nil or cfg.cooperative
local function fresh()
	return if venue then rules.new(venue, cfg.target, cfg.difficulty, 1) else rules.new(1)
end

local state = fresh()
local function score(s)
	return { round = s.round, score = s.score, progress = s.progress or s.index, turns = s.count or 0 }
end

local function equal(a, b)
	return a.round == b.round and a.score == b.score and a.progress == b.progress and a.turns == b.turns
end

local clients = {}
local revision = 0
local function join(id)
	local session = if shared then state else fresh()
	clients[id] = { session = session, current = score(session), sequence = revision }
end
for id = 1, count do
	join(id)
end

local accepted, rejected, stale, late, reconnects = 0, 0, 0, 0, 0
local function apply(client, seq, data)
	if seq <= client.sequence then
		return false
	end
	client.current, client.sequence = data, seq
	return true
end

local function contest(action)
	-- En cada turno rota el primer cliente que accede a la estación.
	local before = clients[1].current
	local winning = 0
	for i = 1, count do
		local id = (revision + i - 1) % count + 1
		local session = clients[id].session
		if action(session) then
			winning += 1
			accepted += 1
		else
			rejected += 1
		end
		local old = score(session)
		assert(not action(session), "Se aceptó el reenvío en el mismo instante")
		assert(equal(old, score(session)), "El reenvío cambió el saldo o el progreso")
		rejected += 1
	end
	assert(winning == (if shared then 1 else count), "Colisión o aislamiento incorrectos")
	revision += 1
	for _, client in clients do
		assert(apply(client, revision, score(client.session)))
		assert(not apply(client, revision - 1, before), "Una entrega tardía revirtió el marcador")
		stale += 1
		assert(equal(client.current, score(client.session)))
	end
	if revision == 1 then
		-- Un espectador entra cuando la primera acción ya quedó registrada.
		join(count + 1)
		local observer = clients[count + 1]
		assert(equal(observer.current, score(if shared then state else fresh())))
		clients[count + 1] = nil
		late += 1
		if shared then
			local current = clients[1].current
			clients[1] = nil
			join(1)
			assert(equal(current, clients[1].current))
			reconnects += 1
		end
	end
end

local function perform(verb, slot, now, group)
	contest(function(s)
		return rules.act(s, verb, slot, now, group)
	end)
end

if venue == "restaurant" then
	for i = 1, state.target do
		local t = 1 + 10 * (i - 1)
		local slot = (i - 1) % 4 + 1
		perform("seat", slot, t, state.nextGroup)
		perform("table", slot, t + 1)
		perform("stove", slot, t + 2)
		perform("table", slot, t + 6)
		perform("table", slot, t + 9)
	end
elseif venue == "tycoon" then
	perform("rack", 1, 1)
	perform("rack", 2, 2)
	perform("tech", 1, 14)
	perform("upgrade", 1, 32)
	for i = 3, state.target do
		perform("rack", i, 32 + 4 * (i - 2))
	end
elseif venue == "horror" then
	for i = 1, 3 do
		perform("fuse", i, i)
	end
	perform("panel", 1, 4)
	perform("exit", 1, 5)
else
	local now = 0
	local expected = 0
	assert(not rules.access(true, true, 12))
	assert(rules.credit(false, false, true, 10) == nil, "Un espectador cobró la victoria")
	for index, goal in cfg.goals do
		for _ = 1, goal.count do
			now += 1
			while not rules.open(goal.kind, now, index) do
				now += 0.5
			end
			contest(function(s)
				return rules.act(s, cfg, index, now)
			end)
		end
		expected += goal.reward
	end
	for _, client in clients do
		assert(client.session.won and client.session.score == expected)
	end
end
if venue then
	assert(state.status == "won" and state.progress == state.target and state.score >= 0)
end
assert(revision > 0 and late == 1 and stale == revision * count)
print(serde.encode("json", {
	clients = count,
	shared = shared,
	turns = revision,
	accepted = accepted,
	rejected = rejected,
	stale_snapshots = stale,
	late_joins = late,
	reconnects = reconnects,
	score = clients[1].session.score,
	won = true,
}))
