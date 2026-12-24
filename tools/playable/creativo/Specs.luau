--!strict
local Garden = require("./Garden")
local History = require("./History")
local GardenMode = require("./GardenMode")
local board: { number } = table.create(144, 0)
local history: { History.Change } = {}
assert(not GardenMode.allowed("notice", "place"), "Aviso previo")
History.push(history, Garden.edit(board, 1, 1, 12, 12, 2))
History.push(history, Garden.edit(board, 1, 1, 12, 12, 2))
assert(not Garden.edit(board, 1, 1, 0, 1, 1), "Fuera de rango")
assert(not Garden.edit(board, 1, 1, 2.5, 1, 1), "Fracción")
assert(not Garden.edit(board, 1, 1, 12, 12, 7), "Material")
assert(not Garden.edit(board, 1, 2, 12, 12, 1), "Visitante")
assert(#history == 1 and board[144] == 2, "Pieza repetida")
print("ok 1 - RBX-001-R1 Se valida propietario, coordenadas y material")
History.clear(history, board)
History.push(history, Garden.edit(board, 1, 1, 1, 1, 4))
for i = 1, 20 do
	History.push(history, Garden.edit(board, 1, 1, 1, 1, if i % 2 == 0 then 3 else 6))
end
assert(#history == 20, "Historial lleno")
for _ = 1, 21 do
	History.undo(history, board)
end
assert(board[1] == 4, "Último cambio")
History.push(history, Garden.edit(board, 1, 1, 1, 1, 0))
History.undo(history, board)
assert(board[1] == 4, "Deshacer borrado")
assert(not GardenMode.allowed("view", "place") and not GardenMode.allowed("edit", "clear"), "Solo lectura")
assert(GardenMode.allowed("confirm", "clear") and GardenMode.allowed("confirm", "cancel"), "Confirmación")
for i = 1, 500 do
	History.push(history, Garden.edit(board, 1, 1, 1 + i % 12, 1 + math.floor(i / 12) % 12, 1 + i % 6))
end
assert(#board == 144 and #history == 20, "Reemplazos")
History.clear(history, board)
assert(#history == 0 and not table.find(board, 4), "Reinicio")
print("ok 2 - RBX-002-R1 Se deshacen solo veinte cambios y se recupera un borrado")
print("1..2")
