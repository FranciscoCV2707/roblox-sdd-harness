--!strict
export type Goal = { kind: string, count: number, reward: number, cost: number, grant: number }
export type State = {
	index: number,
	count: number,
	score: number,
	inventory: number,
	won: boolean,
	round: number,
	unlock: number,
	restart: number,
}
local Rules = {}

function Rules.new(round: number): State
	return {
		index = 1,
		count = 0,
		score = 0,
		inventory = 0,
		won = false,
		round = round,
		unlock = 0,
		restart = 0,
	}
end

function Rules.open(kind: string, now: number, index: number): boolean
	local phase = (now + index) % 4
	return (kind ~= "stealth" and kind ~= "puzzle") or phase < 2.25
end

function Rules.access(alive: boolean, ready: boolean, distance: number): boolean
	return alive and ready and distance >= 0 and distance <= 11
end

function Rules.act(s: State, config: any, index: number, now: number): boolean
	if s.won or index ~= s.index or not (now >= s.unlock and now < math.huge) then
		return false
	end
	local goal: Goal = config.goals[index]
	if not goal or s.inventory < goal.cost or not Rules.open(goal.kind, now, index) then
		return false
	end
	s.unlock = now + (if goal.kind == "survive" then 0.95 else 0.32)
	s.count += 1
	if s.count == goal.count then
		s.inventory += goal.grant - goal.cost
		s.score += goal.reward
		s.index += 1
		s.count = 0
		if s.index > #config.goals then
			s.won = true
			s.restart = now + config.reset_seconds
		end
	end
	return true
end

-- Coins belong to contributors for this objective. The win belongs to the whole participating team.
function Rules.credit(contributed: boolean, played: boolean, won: boolean, amount: number): number?
	if contributed then
		return amount
	end
	return if played and won then 0 else nil
end

function Rules.spawnPoint(slot: number, cooperative: boolean): (number, number)
	if not cooperative then
		return 0, 0
	end
	return (slot % 4 - 1.5) * 5, (math.floor(slot / 4) - 1.5) * 5
end

function Rules.reset(s: State, now: number): boolean
	if not s.won or now < s.restart or now ~= now then
		return false
	end
	s.index, s.count, s.score, s.inventory = 1, 0, 0, 0
	s.won, s.round, s.unlock, s.restart = false, s.round + 1, 0, 0
	return true
end
return Rules
