--!strict
local Drive = require("./Drive")
local a, b = Drive.new(-9, 0), Drive.new(9, 0)
assert(not Drive.input(a, 1, 0 / 0, 0), "Dirección no numérica")
assert(not Drive.input(a, 1.5, 0, 0), "Aceleración fuera de rango")
assert(not Drive.input(a, 1, 1, math.huge), "Reloj inválido")
assert(not Drive.input(a, 1, 1, -1), "Reloj anterior")
assert(Drive.input(a, 1, 0, 0), "Entrada válida")
assert(not Drive.input(a, -1, 0, 0.01), "Ráfaga")
assert(not Drive.step(a, 0.1) and a.z < b.z, "Avance independiente")
assert(a.x == -9 and b.x == 9 and b.speed == 0, "Aislamiento")
assert(not Drive.step(a, 2) and a.speed == 0, "Caducidad y freno")
assert(Drive.input(a, -1, 0, 2.1), "Reversa")
local z = a.z
Drive.step(a, 2.1)
assert(a.z > z, "Retroceso")
a.z, a.speed = -46.9, 15
Drive.input(a, 1, 0, 2.2)
Drive.step(a, 2.2)
assert(a.z == -47 and a.speed == 0, "Límite")
a.x, a.z = Drive.gates[2].x, Drive.gates[2].z
a.speed = 0
Drive.step(a, 3)
assert(a.nextGate == 1, "No saltar arcos")
-- Conductor determinista. Recorre cada objetivo con las mismas órdenes que transmite el asiento.
local d = Drive.new(27, 0)
local finishes = 0
for i = 1, 900 do
	local t = i / 10
	local gate = Drive.gates[d.nextGate]
	local desired = math.atan2(gate.x - d.x, d.z - gate.z)
	local turn = (desired - d.yaw + math.pi) % (2 * math.pi) - math.pi
	local gas = if math.abs(turn) > 0.3 then 0 else 0.8
	assert(Drive.input(d, gas, math.clamp(turn * 3, -1, 1), t), "Entrada durante ruta")
	if Drive.step(d, t) then
		finishes += 1
	end
	if finishes == 2 then
		break
	end
end
assert(finishes == 2 and d.nextGate == 1, "Dos vueltas completas")
print("PASS Drive")
