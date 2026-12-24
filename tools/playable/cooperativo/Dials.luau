--!strict
-- Un intento identifica también los reintentos de la misma etapa.
local Dials = {}
export type Round = {
	id: number,
	score: number,
	symbols: { number },
	confirmed: { boolean },
	votes: { boolean },
	untilTime: number,
}

function Dials.new(id: number, symbols: { number }): Round
	return { id = id, score = 0, symbols = symbols, confirmed = {}, votes = {}, untilTime = 0 }
end

local function clear(state: Round)
	state.id += 1
	table.clear(state.confirmed)
	state.untilTime = 0
end

function Dials.expire(state: Round, now: number): boolean
	if state.untilTime > 0 and now > state.untilTime then
		clear(state)
		return true
	end
	return false
end

function Dials.confirm(state: Round, slot: number, id: number, symbol: number, now: number): string
	if state.score == 3 or (slot ~= 1 and slot ~= 2) or state.id ~= id then
		return "ignore"
	end
	if Dials.expire(state, now) then
		return "expired"
	end
	if state.confirmed[slot] or symbol % 1 ~= 0 or symbol < 1 or symbol > 4 then
		return "ignore"
	end
	if symbol ~= state.symbols[3 - slot] then
		clear(state)
		return "wrong"
	end
	state.confirmed[slot] = true
	if state.confirmed[3 - slot] then
		clear(state)
		state.score += 1
		return if state.score == 3 then "victory" else "advance"
	end
	state.untilTime = now + 5
	return "waiting"
end

function Dials.replay(state: Round, slot: number): boolean
	if state.score == 3 and (slot == 1 or slot == 2) then
		state.votes[slot] = true
		return state.votes[3 - slot] == true
	end
	return false
end

return Dials
