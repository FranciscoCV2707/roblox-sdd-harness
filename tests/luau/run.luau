--!strict
local Spawn = require("../../src/shared/Spawn")

assert(Spawn.centerY(0, 1) == 0.5, "Altura inicial incorrecta")
assert(Spawn.centerY(3, 2) == 4, "Plataforma elevada incorrecta")
assert(not pcall(Spawn.centerY, 0, 0), "Se aceptó grosor cero")
print("ok 1 - BASE-R1 La base del punto de aparición toca el suelo")
print("1..1")
