--!strict
local Checkpoints = require("./Checkpoints")
local Laps = require("./Laps")
local lap = Laps.new(10, nil)
local other = Laps.new(11, nil)
local expected = { 1, 2, 2, 3, 3 }
for index, island in { 3, 2, 2, 3, 2 } do
	lap.island = Checkpoints.touch(lap.island, island)
	assert(lap.island == expected[index] and other.island == 1, "Orden de progreso")
end
print("ok 1 - RBX-001-R1 Se recorren los faros en orden por corredor")
lap.island = Checkpoints.touch(lap.island, 5)
assert(not Laps.finish(lap, 70), "Final anticipado")
lap.island = Checkpoints.touch(lap.island, 4)
lap.island = Checkpoints.touch(lap.island, 5)
assert(Laps.finish(lap, 85), "Llegada válida")
assert(not Laps.finish(lap, 86) and lap.finish == 75, "Doble llegada")
for _, time in { 100, 50 } do
	lap = Laps.new(100, lap.best)
	assert(lap.island == 1 and lap.finish == nil and lap.best == 75, "Repetición")
	for i = 2, 5 do
		lap.island = Checkpoints.touch(lap.island, i)
	end
	assert(Laps.finish(lap, 100 + time) and lap.best == math.min(75, time), "Mejor vuelta")
end
print("ok 2 - RBX-003-R1 Una llegada por vuelta y la mejor marca de la sesión")
print("1..2")
