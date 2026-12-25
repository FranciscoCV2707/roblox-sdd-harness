--!strict
-- Pruebas deterministas de las reglas reales en Lune. No miden física ni red.
local Rules = require("../../src/server/Rules")
local config = require("../../src/shared/Config")
local runs = 0
for _, interval in { 0.21, 0.5, 0.92, 1.13 } do
	local state = Rules.new(1)
	local other = Rules.new(1)
	local now = 0
	for round = 1, 4 do
		local expected, materials = 0, 0
		assert(state.round == round and not Rules.reset(state, now), "unexpected reset")
		for index, goal in config.goals do
			for _ = 1, goal.count do
				-- Errores de orden, acciones adelantadas y reenvíos.
				local before = state.count
				assert(not Rules.act(state, config, index + 1, now), "invalid order accepted")
				local accepted = false
				for _ = 1, 30 do
					now += interval
					if Rules.act(state, config, index, now) then
						accepted = true
						break
					end
					assert(
						before == state.count and state.score == expected and state.inventory == materials,
						"failed action changed balances"
					)
				end
				assert(accepted, goal.id)
				assert(not Rules.act(state, config, index, now), "duplicate counted")
			end
			expected += goal.reward
			materials += goal.grant - goal.cost
			assert(
				state.score == expected and state.inventory == materials and materials >= 0,
				"wrong balance"
			)
			assert(state.index == index + 1 and state.count == 0, "wrong progress")
		end
		assert(state.won and not Rules.act(state, config, 1, now), "victory")
		assert(other.index == 1 and not other.won, "second profile was mutated")
		now = state.restart
		assert(not Rules.reset(state, now - 0.001), "premature restart")
		assert(Rules.reset(state, now) and state.score == 0 and state.inventory == 0, "restart")
		runs += 1
	end
end
assert(runs == 16, "incomplete runs")
print("ok 1 - PLAY-R1 sixteen complete rounds with late and duplicated inputs")
print("1..1")
