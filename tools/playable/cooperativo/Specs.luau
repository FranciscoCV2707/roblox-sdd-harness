--!strict
local Cabins = require("./Cabins")
local Signals = require("./Signals")
local Dials = require("./Dials")

local seats: { number } = {}
assert(Cabins.join(seats, 21) and not Cabins.join(seats, 21), "Reserva duplicada")
assert(Signals.peer(seats, 21, 1) == nil, "Pista sin compañero")
assert(Cabins.join(seats, 35) and not Cabins.join(seats, 42), "Capacidad de la sala")
assert(Signals.peer(seats, 21, 1) == 35, "Pista válida")
assert(Signals.peer(seats, 21, 5) == nil and Signals.peer(seats, 42, 1) == nil, "Símbolo o jugador ajeno")
assert(Signals.peer(seats, 35, 1.5) == nil, "Símbolo fraccionario")
assert(Cabins.leave(seats, 21) and Cabins.join(seats, 42), "Plaza de reemplazo")
assert(Signals.peer(seats, 35, 4) == 42, "Destino tras cambio")
print("ok 1 - RBX-002-R1 Solo se entrega el símbolo permitido a la otra plaza")

local round = Dials.new(1, { 1, 3 })
assert(Dials.confirm(round, 1, 1, 3, 10) == "waiting", "Primer dial")
assert(Dials.confirm(round, 1, 1, 3, 13) == "ignore", "Doble confirmación")
assert(Dials.confirm(round, 2, 1, 1, 15) == "advance" and round.score == 1, "Límite de cinco segundos")
local late = Dials.new(1, { 1, 3 })
assert(Dials.confirm(late, 1, 1, 3, 10) == "waiting", "Inicio tardío")
assert(Dials.confirm(late, 2, 1, 1, 15.01) == "expired" and late.score == 0, "Caducidad")
print("ok 2 - RBX-003-R1 Se aceptan cinco segundos exactos pero no 5.01")

assert(Dials.confirm(round, 1, 2, 1, 16) == "wrong", "Error de dial")
assert(Dials.confirm(round, 2, 1, 1, 17) == "ignore", "Intento anterior")
assert(not round.confirmed[1] and not round.confirmed[2] and round.score == 1, "Progreso previo")
for i = 2, 3 do
	assert(Dials.confirm(round, 1, round.id, 3, 18 + i) == "waiting", "Reintento")
	Dials.confirm(round, 2, round.id, 1, 18 + i)
	assert(round.score == i, "Acierto")
end
assert(Dials.confirm(round, 2, round.id, 1, 24) == "ignore", "Victoria única")
assert(not Dials.replay(round, 1), "Voto individual")
assert(not Dials.replay(round, 1) and Dials.replay(round, 2), "Dos votos")
print("ok 3 - RBX-003-R2 No avanza un mensaje antiguo ni se pierden aciertos")
print("1..3")
