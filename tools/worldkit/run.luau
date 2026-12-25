--!strict
-- WORLD-R1..R5 exercise the generated game configuration, independent of Studio services.
local Rules = require("../../src/server/Rules")
local config = require("../../src/shared/Config")
local state, other = Rules.new(1), Rules.new(1)
assert(not Rules.act(state, config, 2, 0), "No puede saltar un objetivo")
assert(not Rules.act(state, config, 1, 0 / 0), "El reloj no puede ser NaN")
assert(not Rules.access(false, true, 1), "El avatar debe estar vivo")
assert(not Rules.access(true, false, 1), "La sesión debe estar lista")
assert(not Rules.access(true, true, 20), "Demasiado lejos")
assert(not Rules.access(true, true, 0 / 0), "La distancia no puede ser NaN")
assert(Rules.access(true, true, 2), "Acción válida bloqueada")
print("ok 1 - WORLD-R1 only alive players near the active objective")

local now, total, balance = 0, 0, 0
for index, goal in config.goals do
	assert(state.index == index, "Orden incorrecto")
	for n = 1, goal.count do
		if goal.kind == "stealth" or goal.kind == "puzzle" then
			local closed = now
			for _ = 1, 8 do
				if not Rules.open(goal.kind, closed, index) then
					break
				end
				closed += 0.5
			end
			assert(not Rules.act(state, config, index, closed), "Ventana cerrada")
			now = closed + 0.5
		end
		for _ = 1, 8 do
			if Rules.open(goal.kind, now, index) then
				break
			end
			now += 0.5
		end
		assert(Rules.act(state, config, index, now), goal.id)
		assert(not Rules.act(state, config, state.index, now), "Acción duplicada")
		if n < goal.count then
			assert(
				state.score == total and state.inventory == balance and state.count == n,
				"Premio anticipado"
			)
		else
			total += goal.reward
			balance += goal.grant - goal.cost
			assert(
				state.score == total and state.inventory == balance and state.index == index + 1,
				"Faltan puntos o materiales"
			)
		end
		now += 3
	end
end
print("ok 2 - WORLD-R2 every objective completed without double grants")
assert(state.won and other.index == 1 and other.score == 0 and not other.won, "Rondas independientes")
assert(not Rules.act(state, config, state.index, now), "La ronda terminó")
assert(Rules.credit(true, true, false, 70) == 70, "Crédito por contribución")
assert(Rules.credit(true, true, true, 70) == 70, "Crédito por contribución final")
assert(Rules.credit(false, true, true, 70) == 0, "Victoria sin premio duplicado")
assert(Rules.credit(false, true, false, 70) == nil, "No debe haber premio intermedio")
assert(Rules.credit(false, false, true, 70) == nil, "No hay premio por observar")
local used: { [string]: boolean } = {}
for slot = 0, 15 do
	local x, z = Rules.spawnPoint(slot, true)
	local key = tostring(x) .. "/" .. tostring(z)
	assert(
		not used[key] and math.abs(x) < 10 and math.abs(z) < 10,
		"Aparición compartida o fuera del inicio"
	)
	used[key] = true
end
print("ok 3 - WORLD-R3 room isolation, team credit, spawn points and finality")
local deadline = state.restart
assert(not Rules.reset(state, deadline - 0.01), "Reinicio anticipado")
assert(
	Rules.reset(state, deadline) and state.round == 2 and state.inventory == 0 and state.score == 0,
	"No se reiniciaron los saldos"
)
assert(not state.won and state.index == 1 and state.count == 0, "No se reinició el objetivo")
print("ok 4 - WORLD-R4 exact reset deadline")
local blocked =
	{ reset_seconds = 2, goals = { { kind = "trade", count = 1, reward = 10, cost = 1, grant = 0 } } }
assert(not Rules.act(other, blocked, 1, 0), "Faltan materiales para el intercambio")
assert(other.inventory == 0 and other.score == 0, "Saldo incorrecto tras rechazo")
print("ok 5 - WORLD-R5 insufficient materials")
print("1..5")
