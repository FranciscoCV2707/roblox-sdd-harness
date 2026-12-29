local Battle = require("../../src/server/Battle")
local c = require("../../src/shared/Config")
local expected = require("./Expected")
local b = Battle.new(c)

for _ = 1, 120 do
	Battle.step(c, b)
	local occupied = {}
	for j, cell in b.pos do
		if b.hp[j] > 0 then
			assert(c.cells[cell] == 0 and not occupied[cell], "Movimiento inválido")
			occupied[cell] = true
		end
	end
	if b.winner then
		break
	end
end

assert(b.winner == expected.winner and b.tick == expected.ticks, "Resultado distinto a la referencia")
assert(b.shots == expected.shots and b.hits == expected.hits, "Disparos distintos a la referencia")
assert(
	Battle.alive(c, b, 0) == expected.blue_alive and Battle.alive(c, b, 1) == expected.red_alive,
	"Supervivientes distintos a la referencia"
)
print("ok 1 - GAMEKIT-R1 replay y ocupación")
assert(not Battle.canFire(c, b, 0, 1), "Partida terminada")
local live = Battle.new(c)
assert(Battle.canFire(c, live, 0, 1), "Artillero válido")
for _, bad in { 0, -1, 1.5, 0 / 0, math.huge, 2 * c.units + 1, "1", false } do
	assert(not Battle.canFire(c, live, 0, bad), "Índice inválido")
end
assert(not Battle.canFire(c, live, 1, 1), "Equipo rival")
live.hp[1] = 0
assert(not Battle.canFire(c, live, 0, 1), "Unidad eliminada")
print("ok 2 - GAMEKIT-R2 autorización de disparo")
print("1..2")
