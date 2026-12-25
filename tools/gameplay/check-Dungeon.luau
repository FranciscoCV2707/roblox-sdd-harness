--!strict
local Dungeon = require("./Dungeon")
local unique: { [string]: boolean } = {}
for seed = 0, 99 do
	local map = Dungeon.generate(seed)
	local replay = Dungeon.generate(seed)
	local queue = { map.entry }
	local distance: { [number]: number } = { [map.entry] = 0 }
	local passages = 0
	local codes = {}
	local cursor = 1
	while cursor <= #queue do
		local id = queue[cursor]
		cursor += 1
		for target in map.edges[id] do
			local delta = math.abs(target - id)
			assert(
				delta == map.width
					or (
						delta == 1
						and math.floor((target - 1) / map.width) == math.floor((id - 1) / map.width)
					),
				"Salto entre filas"
			)
			assert(map.edges[target][id] and replay.edges[id][target], "Simetría y semilla")
			passages += 1
			if not distance[target] then
				distance[target] = distance[id] + 1
				table.insert(queue, target)
			end
		end
	end
	for id = 1, #map.edges do
		table.insert(codes, if map.edges[id][id + 1] then "e" else "-")
		table.insert(codes, if map.edges[id][id + map.width] then "s" else "-")
	end
	unique[table.concat(codes)] = true
	assert(#queue == map.width ^ 2 and passages == 2 * (#queue - 1), "Todas las salas conectadas sin ciclos")
	assert(map.core == replay.core and map.key == replay.key, "Los objetivos son reproducibles")
	assert(distance[map.core] > distance[map.key] and distance[map.key] > 0, "Dos metas diferentes")
	assert(
		distance[map.core] + 1 == #map.route
			and map.route[1] == map.entry
			and map.route[#map.route] == map.core,
		"Camino mínimo"
	)
	assert(table.find(map.route, map.key) ~= nil, "Llave dentro de la ruta")
	for i = 2, #map.route do
		assert(map.edges[map.route[i - 1]][map.route[i]], "Ruta interrumpida")
	end
end
local count = 0
for _ in unique do
	count += 1
end
assert(count > 90, "Poca diversidad de mapas")
local a, b = Dungeon.new(), Dungeon.new()
assert(not Dungeon.act(a, "core", 1, 1), "Falta llave")
assert(not Dungeon.act(a, "key", 9, 1), "Demasiado lejos")
assert(not Dungeon.act(a, "key", 0 / 0, 1), "Distancia inválida")
assert(not Dungeon.act(a, "key", 1, math.huge), "Reloj inválido")
assert(Dungeon.act(a, "key", 1, 1), "Abrir")
assert(not Dungeon.act(a, "key", 1, 4) and not b.hasKey, "Estado aislado")
assert(not Dungeon.act(a, "core", 2, 1.1), "Enfriamiento")
assert(Dungeon.act(a, "core", 2, 5) and not a.hasKey, "Gastar llave")
assert(not Dungeon.act(a, "core", 2, 6), "No duplicar")
print("PASS Dungeon")
