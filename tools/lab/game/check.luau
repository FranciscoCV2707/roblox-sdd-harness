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
local room = Rules.new(mode, count, 8)
local assertions, rejected, accepted = 0, 0, 0
local function expect(ok: boolean)
	assertions += 1
	assert(ok, "Prueba del laboratorio fallida · " .. assertions)
end
local function reject(user: number, index: number, distance: number, now: number, why: string)
	local state = Rules.read(room, if room.members[user] then user else 1)
	local mask, progress, round, restart = state.mask, state.progress, state.round, state.restartAt
	local ok, reason = Rules.touch(room, user, index, distance, now)
	expect(not ok and reason == why)
	expect(
		state.mask == mask
			and state.progress == progress
			and state.round == round
			and state.restartAt == restart
	)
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
if mode == "route" then
	reject(1, 2, 0, 10, "order")
end
local order = { 1 }
for k = 2, count do
	table.insert(order, k)
end
if mode ~= "route" then
	for i = count, 2, -1 do
		random = (random * 16807) % 2147483647
		local j = (random % i) + 1
		order[i], order[j] = order[j], order[i]
	end
	if order[1] == 1 then
		order[1], order[2] = order[2], order[1]
	end
end

for step, index in order do
	local turns = if mode == "team" then 1 else players
	for turn = 1, turns do
		local who = if mode == "team" then ((step - 1) % players) + 1 else turn
		local ok, reason = Rules.touch(room, who, index, 8, 10 + step)
		accepted += 1
		expect(ok and reason == (if step == count then "won" else "accepted"))
		local state = Rules.read(room, who)
		expect(state.progress == step and bit32.btest(state.mask, bit32.lshift(1, index - 1)))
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
		expect(Rules.read(room, i).progress == step)
	end
end
local deadline = 10 + count + 8
for i = 1, players do
	local state = Rules.read(room, i)
	expect(state.restartAt == deadline and state.mask == 2 ^ count - 1)
	expect(not Rules.reset(room, i, deadline - 0.001))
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
end
expect(Rules.touch(room, 1, 1, 0, deadline + 2))
for i = 1, players do
	Rules.leave(room, i)
end
expect(Rules.join(room, 1) and Rules.read(room, 1).progress == 0)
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
	rounds = 1,
	reset = true,
	studio = "pending",
}))
