local Laps = require("./Laps")
local Checkpoints = require("./Checkpoints")
local best = {}
for _ = 1, rounds do
	local players = {}
	for p = 1, 8 do
		players[p] = Laps.new(p, best[p])
	end
	for i = 2, 5 do
		for p, lap in players do
			local target = math.random(i + 1, 7)
			assert(Checkpoints.touch(lap.island, target) == i - 1, "Se saltó una isla")
			lap.island = Checkpoints.touch(lap.island, i)
			assert(lap.island == i and Checkpoints.touch(i, i) == i, "Contacto duplicado")
			local elapsed = math.random(30, 180)
			assert(Laps.finish(lap, p + elapsed) == (i == 5), "Marca en la isla incorrecta")
			if i == 5 then
				best[p] = math.min(best[p] or elapsed, elapsed)
				assert(
					not Laps.finish(lap, p + elapsed + 1) and lap.best == best[p],
					"Mejor vuelta incorrecta"
				)
			end
		end
	end
end
