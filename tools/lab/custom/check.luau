--!strict
-- Simulación de reglas con Lune. Este archivo se queda fuera del modelo de Roblox.
local process = require("@lune/process")
local serde = require("@lune/serde")
local Rules = require("./Rules")

local mode = process.args[1]
local function integer(i: number, low: number, high: number): number
	local n = tonumber(process.args[i])
	assert(n and n % 1 == 0 and n >= low and n <= high, "Argumento fuera de rango")
	return n
end
assert(#process.args == 4, "Usa modo, número de puntos, jugadores y semilla.")
local count = integer(2, 3, 16)
local players = integer(3, 1, 128)
local seed = integer(4, 0, 4294967295)
local random = seed % 2147483646 + 1
local mechanics = require("./Mechanics")
local room = Rules.new(mechanics)
assert(
	room.count == count and mode == (if room.team then "team" else "collect"),
	"La receta y las metas difieren."
)
local assertions, rejected, accepted = 0, 0, 0
local function expect(ok: boolean)
	assertions += 1
	assert(ok, "Prueba del laboratorio fallida · " .. assertions)
end
local function reject(user: number, index: number, distance: number, now: number, why: string)
	local state = Rules.read(room, if room.members[user] then user else 1)
	local before = table.clone(state)
	local ok, reason = Rules.touch(room, user, index, distance, now)
	expect(not ok and reason == why)
	for key, value in before do
		expect(state[key] == value)
	end
	rejected += 1
end

for i = 1, players do
	expect(Rules.join(room, i))
	expect(not Rules.join(room, i))
	expect(Rules.read(room, i).round == 1 and Rules.read(room, i).progress == 0)
end
reject(players + 1, 1, 0, 10, "unknown")
reject(1, 0, 0, 10, "index")
reject(1, count + 1, 0, 10, "index")
reject(1, 1.5, 0, 10, "index")
reject(1, 1, -0.1, 10, "distance")
reject(1, 1, 8.001, 10, "distance")
reject(1, 1, math.huge, 10, "distance")
reject(1, 1, 0 / 0, 10, "distance")
reject(1, 1, 0, math.huge, "time")
-- Oráculo independiente. Recorrer sólo metas disponibles y ensayar también las bloqueadas.
local visited: { [number]: boolean } = {}
local order: { number } = {}
local score, balance, mask = 0, 0, 0
for step = 1, count do
	local available: { number } = {}
	for i = 1, count do
		if not visited[i] then
			local goal = mechanics.steps[i]
			local locked = false
			for _, dep in goal.requires do
				if not visited[dep] then
					locked = true
					break
				end
			end
			if locked then
				reject(1, i, 0, 10 + step, "locked")
			elseif balance < goal.cost then
				reject(1, i, 0, 10 + step, "funds")
			else
				table.insert(available, i)
			end
		end
	end
	assert(#available > 0, "Ronda sin salida en el paso " .. step)
	random = (random * 16807) % 2147483647
	local index = available[1 + random % #available]
	table.insert(order, index)
	visited[index] = true
	local goal = mechanics.steps[index]
	mask += 2 ^ (index - 1)
	score += goal.points
	balance = balance - goal.cost + goal.grant
	expect(balance >= 0)
	local turns = if mode == "team" then 1 else players
	for turn = 1, turns do
		local who = if mode == "team" then ((step - 1) % players) + 1 else turn
		local ok, reason = Rules.touch(room, who, index, 8, 10 + step)
		accepted += 1
		expect(ok and reason == (if step == count then "won" else "accepted"))
		local state = Rules.read(room, who)
		expect(state.progress == step and state.mask == mask)
		expect(state.score == score and state.balance == balance)
		if step < count then
			reject(if mode == "team" then players else who, index, 1, 10 + step, "repeat")
		else
			reject(who, index, 1, 10 + step, "finished")
		end
		if who == 1 then
			expect(not Rules.join(room, who))
			expect(Rules.read(room, who).progress == step)
			if players > 1 then
				expect(Rules.read(room, 2).progress == (if mode == "team" then step else step - 1))
			end
		end
	end
	for i = 1, players do
		local member = Rules.read(room, i)
		expect(member.progress == step and member.mask == mask)
		expect(member.score == score and member.balance == balance)
	end
end
local deadline = 10 + count + 8
-- Un nuevo miembro del equipo ve el mismo premio, sin volver a concederlo.
local late = players + 1
expect(Rules.join(room, late))
local joined = Rules.read(room, late)
if room.team then
	expect(joined.score == score and joined.balance == balance and joined.restartAt == deadline)
	reject(late, order[count], 0, deadline - 1, "finished")
else
	expect(joined.score == 0 and joined.balance == 0 and joined.progress == 0)
end
Rules.leave(room, late)
for i = 1, players do
	local state = Rules.read(room, i)
	expect(state.restartAt == deadline and state.mask == 2 ^ count - 1)
	expect(not Rules.reset(room, i, deadline - 0.001))
	expect(state.balance == balance and state.score == score)
end
expect(Rules.reset(room, 1, deadline))
for i = 2, players do
	if mode == "team" then
		expect(not Rules.reset(room, i, deadline + 1))
	else
		expect(Rules.read(room, i).progress == count)
		expect(Rules.reset(room, i, deadline + 1))
	end
end
for i = 1, players do
	local state = Rules.read(room, i)
	expect(state.round == 2 and state.progress == 0 and state.mask == 0 and state.restartAt == 0)
	expect(state.balance == 0 and state.score == 0)
	expect(not Rules.reset(room, i, deadline + 1))
end
expect(Rules.touch(room, 1, order[1], 0, deadline + 2))
expect(Rules.read(room, 1).score == mechanics.steps[order[1]].points)
for i = 1, players do
	Rules.leave(room, i)
end
expect(Rules.join(room, 1) and Rules.read(room, 1).progress == 0)
-- Comprobar la misma secuencia mediante eventos verificados del servidor sin geometría.
for _, index in order do
	expect(Rules.complete(room, 1, index, deadline + 10))
	expect(not Rules.complete(room, 1, index, deadline + 10))
end
expect(Rules.read(room, 1).score == score and Rules.read(room, 1).balance == balance)
print(serde.encode("json", {
	passed = true,
	mode = mode,
	count = count,
	players = players,
	seed = seed,
	assertions = assertions,
	rejected = rejected,
	accepted = accepted,
	order = order,
	balance = balance,
	score = score,
	rounds = 1,
	reset = true,
	studio = "pending",
}))
