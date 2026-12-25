--!strict
local S = {}
export type State = {
	index: number,
	step: number,
	stock: number,
	ready: number,
	deadline: number,
	hp: number,
	credits: number,
	tower: number,
	wave: number,
	progress: number,
	enemies: number,
	armor: number,
	earned: number,
}
function S.new(): State
	return {
		index = 1,
		step = 1,
		stock = 0,
		ready = 0,
		deadline = 0,
		hp = 3,
		credits = 2,
		tower = 0,
		wave = 0,
		progress = 0,
		enemies = 0,
		armor = 0,
		earned = 0,
	}
end
local function advance(s: State)
	s.index += 1
	s.step, s.stock, s.ready, s.deadline = 1, 0, 0, 0
end
function S.act(s: State, circuits: any, index: number, action: number, t: number): boolean
	local recipe = circuits[index]
	if not recipe or index ~= s.index or not (t >= s.ready and t < math.huge) then
		return false
	end
	if recipe.mode == "defense" then
		if action == 1 and s.credits > 0 then
			s.tower += 1
			s.credits -= 1
		elseif action == 2 and s.enemies == 0 and s.tower > 0 then
			s.wave += 1
			s.progress = 0
			s.enemies = 2 + math.ceil(s.wave / 2)
			s.armor = 2 + s.wave
		else
			return false
		end
		return true
	end
	if s.deadline > 0 and t > s.deadline then
		s.step, s.stock, s.deadline = 1, 0, 0
	end
	local op = recipe.steps[action]
	if action ~= s.step or not op or s.stock < op.cost then
		return false
	end
	s.stock += op.gain - op.cost
	s.step += 1
	s.ready = t + op.wait
	local nextOp = recipe.steps[s.step]
	if nextOp then
		s.deadline = if nextOp.limit > 0 then s.ready + nextOp.limit else 0
	else
		s.earned += s.stock
		advance(s)
	end
	return true
end
-- Tiempo discreto del servidor. El disparo ocurre dentro del alcance de la torre.
function S.tick(s: State, waves: number)
	if s.enemies == 0 then
		return
	end
	s.progress += 1
	if s.progress >= 3 and s.progress <= 6 then
		s.armor -= s.tower
	end
	if s.progress >= 8 or s.armor <= 0 then
		if s.armor > 0 then
			s.hp -= 1
		end
		if s.hp == 0 then
			s.hp, s.tower, s.credits, s.wave, s.enemies, s.progress = 3, 0, 2, 0, 0, 0
			return
		end
		s.enemies -= 1
		s.progress = 0
		s.armor = 2 + s.wave
		if s.enemies == 0 then
			s.credits += 1
			if s.wave == waves then
				s.earned += s.hp * waves
				advance(s)
			end
		end
	end
end
return S
