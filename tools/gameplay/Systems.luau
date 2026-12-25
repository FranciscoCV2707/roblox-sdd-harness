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
	talent: string,
	faction: string,
	fish: number,
	harvest: number,
	pet: boolean,
	forge: boolean,
	builder: boolean,
	tiles: { number },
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
		talent = "",
		faction = "",
		fish = 0,
		harvest = 0,
		pet = false,
		forge = false,
		builder = false,
		tiles = table.create(9, 0),
	}
end
local function advance(s: State)
	s.index += 1
	s.step, s.stock, s.ready, s.deadline = 1, 0, 0, 0
end
function S.expire(s: State, t: number)
	if s.deadline > 0 and t > s.deadline then
		s.step, s.stock, s.deadline, s.ready = 1, 0, 0, 0
	end
end

function S.place(s: State, cell: number): boolean
	if not s.builder or not (cell >= 1 and cell <= 9 and cell % 1 == 0) then
		return false
	end
	s.tiles[cell] = (s.tiles[cell] + 1) % 4
	return true
end

local function yieldBonus(s: State, mode: string, t: number)
	if mode == "fish" then
		local reaction = t - s.ready
		s.fish = if reaction <= 1.5 then 3 elseif reaction <= 3 then 2 else 1
		s.stock += s.fish - 1
	elseif mode == "farm" then
		s.harvest = s.stock + (if t - s.ready <= 3 then 1 else 0) + (if s.talent == "Cultivo" then 2 else 0)
		s.stock = s.harvest
	elseif mode == "mine" then
		s.forge = true
	elseif mode == "pet" then
		s.pet = true
	elseif mode == "factory" then
		s.stock += if s.forge then 3 else 0
	elseif mode == "sandbox" then
		s.builder = true
		s.tiles[5] = 3
	end
	if s.faction == "Mercado" and (mode == "factory" or mode == "mine" or mode == "fish") then
		s.stock += 2
	end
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
	S.expire(s, t)
	local mode = recipe.mode
	local fork = mode == "talent" or mode == "faction"
	local option = if fork and action == 4 then 2 else action
	local op = recipe.steps[option]
	if option ~= s.step or not op or s.stock < op.cost then
		return false
	end
	if option == 2 then
		if mode == "talent" then
			s.talent = if action == 4 then "Puntería" else "Cultivo"
		elseif mode == "faction" then
			s.faction = if action == 4 then "Guardia" else "Mercado"
		end
	end
	s.stock += op.gain - op.cost
	s.step += 1
	local nextOp = recipe.steps[s.step]
	if nextOp then
		s.ready = t + op.wait
		s.deadline = if nextOp.limit > 0 then s.ready + nextOp.limit + (if s.pet then 3 else 0) else 0
	else
		yieldBonus(s, mode, t)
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
		s.armor -= s.tower + (if s.talent == "Puntería" then 1 else 0)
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
			if s.faction == "Guardia" then
				s.hp = math.min(3, s.hp + 1)
			end
			if s.wave == waves then
				s.earned += s.hp * waves
				advance(s)
			end
		end
	end
end
return S
