--!strict
-- La búsqueda en profundidad abre una arista por sala nueva. Las paredes restantes forman un árbol de recorridos.
local Dungeon = {}
export type Maze = {
	width: number,
	entry: number,
	edges: { { [number]: boolean } },
	route: { number },
	core: number,
	key: number,
}
export type State = { hasKey: boolean, ready: number }
local function connect(edges: { { [number]: boolean } }, first: number, second: number)
	edges[first][second] = true
	edges[second][first] = true
end
function Dungeon.generate(seed: number): Maze
	local width = 7
	local entry = width * (width - 1) + math.ceil(width / 2)
	local state = seed % 2147483646 + 1
	local edges: { { [number]: boolean } } = {}
	for i = 1, width ^ 2 do
		edges[i] = {}
	end
	local route = { entry }
	local stack = { entry }
	local visited: { [number]: boolean } = { [entry] = true }
	while #stack > 0 do
		local node = stack[#stack]
		local options: { number } = {}
		for _, delta in { -width, -1, 1, width } do
			local other = node + delta
			if (delta == -1 and node % width == 1) or (delta == 1 and node % width == 0) then
				continue
			end
			if edges[other] and not visited[other] then
				table.insert(options, other)
			end
		end
		if #options == 0 then
			table.remove(stack)
		else
			state = state * 48271 % 2147483647
			local other = options[state % #options + 1]
			connect(edges, node, other)
			visited[other] = true
			table.insert(stack, other)
			if #stack > #route then
				route = table.clone(stack)
			end
		end
	end
	return {
		width = width,
		entry = entry,
		edges = edges,
		route = route,
		core = route[#route],
		key = route[math.ceil(#route / 2)],
	}
end
function Dungeon.new(): State
	return { hasKey = false, ready = 0 }
end
function Dungeon.act(s: State, item: string, distance: number, now: number): boolean
	if not (distance >= 0 and distance <= 8 and now >= s.ready and now < math.huge) then
		return false
	end
	if item ~= (if s.hasKey then "core" else "key") then
		return false
	end
	s.hasKey = not s.hasKey
	s.ready = now + 0.55
	return true
end
return Dungeon
