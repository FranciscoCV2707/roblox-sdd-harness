-- Pure rules. The camera and client never choose a target, origin, damage or score.
local Battle = {}

function Battle.new(c)
	local b =
		{ tick = 0, shots = 0, hits = 0, pos = table.clone(c.starts), hp = table.create(c.units * 2, 100) }
	return b
end

local function coords(c, i)
	return (i - 1) % c.size, math.floor((i - 1) / c.size)
end

local function visible(c, a, b)
	local x, z = coords(c, a)
	local u, v = coords(c, b)
	local dx, dz = math.abs(u - x), math.abs(v - z)
	local sx, sz = if x < u then 1 else -1, if z < v then c.size else -c.size
	local ix, iz = 0, 0
	while ix < dx or iz < dz do
		local cross = (2 * ix + 1) * dz - (2 * iz + 1) * dx
		if (cross <= 0 and c.cells[a + sx] == 1) or (cross >= 0 and c.cells[a + sz] == 1) then
			return false
		end
		if cross <= 0 then
			a += sx
			ix += 1
		end
		if cross >= 0 then
			a += sz
			iz += 1
		end
		if c.cells[a] == 1 then
			return false
		end
	end
	return true
end

local function target(c, b, i, side, focus)
	local x, z = coords(c, b.pos[i])
	local choice, best = nil, -1
	for j = (1 - side) * c.units + 1, (2 - side) * c.units do
		if b.hp[j] <= 0 then
			continue
		end
		local cell = b.pos[j]
		local u, v = coords(c, cell)
		local d = math.abs(u - x) + math.abs(v - z)
		local score = 160 - b.hp[j] - 3 * d + (if j == focus then 25 else 0) - 8 * c.cover[cell]
		if d <= 10 and score > best and visible(c, b.pos[i], cell) then
			choice, best = j, score
		end
	end
	return choice
end

local function advance(c, b, i, dist)
	local a, best = b.pos[i], -math.huge
	for _, cell in c.edges[a] do
		if dist[cell] > dist[a] then
			continue
		end
		local occupied = false
		for j, p in b.pos do
			if b.hp[j] > 0 and p == cell then
				occupied = true
				break
			end
		end
		local score = -4 * dist[cell] + 3 * c.cover[cell]
		if not occupied and score > best then
			b.pos[i], best = cell, score
		end
	end
end

function Battle.alive(c, b, side)
	local count = 0
	for i = side * c.units + 1, (side + 1) * c.units do
		if b.hp[i] > 0 then
			count += 1
		end
	end
	return count
end

function Battle.canFire(c, b, side, index)
	if b.winner or type(index) ~= "number" or index % 1 ~= 0 or index < 1 or index > 2 * c.units then
		return false
	end
	return side == (if index <= c.units then 0 else 1) and b.hp[index] > 0
end

function Battle.hit(c, b, j, amount)
	b.hp[j] = math.max(0, b.hp[j] - amount + 8 * c.cover[b.pos[j]])
	if Battle.alive(c, b, 0) == 0 then
		b.winner = "red"
	end
	if Battle.alive(c, b, 1) == 0 then
		b.winner = "blue"
	end
end

function Battle.step(c, b, emit)
	if b.winner then
		return
	end
	b.tick += 1
	for turn = 0, 1 do
		local side = (b.tick + c.seed + turn) % 2
		local dist = if side == 0 then c.redDist else c.blueDist
		local focus = nil
		for i = side * c.units + 1, (side + 1) * c.units do
			if b.hp[i] <= 0 then
				continue
			end
			local j = target(c, b, i, side, focus)
			if j then
				focus = j
				b.shots += 1
				local hit = (c.seed + b.tick * 7 + ((i - 1) % c.units) * 3) % 5 ~= 0
				if hit then
					b.hits += 1
					Battle.hit(c, b, j, 34)
				end
				if emit then
					emit(i, j, hit)
				end
			else
				advance(c, b, i, dist)
			end
		end
		if b.winner then
			return
		end
		for i = side * c.units + 1, (side + 1) * c.units do
			if b.hp[i] > 0 and dist[b.pos[i]] == 0 then
				b.winner = if side == 0 then "blue" else "red"
				return
			end
		end
	end
	if b.tick >= 120 then
		b.winner = "draw"
	end
end

return Battle
