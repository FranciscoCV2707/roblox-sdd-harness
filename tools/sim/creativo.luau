local Garden = require("./Garden")
local History = require("./History")
local Mode = require("./GardenMode")
local board = table.create(144, 0)
local history = {}
for owner = 1, rounds do
	for i = 1, 644 do
		local index = if i <= 144 then i else math.random(1, 144)
		local x, y = (index - 1) % 12 + 1, math.ceil(index / 12)
		local material = board[index] % 6 + 1
		assert(not Garden.edit(board, owner, owner + 1, x, y, material), "Editor ajeno")
		local change = Garden.edit(board, owner, owner, x, y, material)
		assert(change and board[index] == material, "Edición perdida")
		History.push(history, change)
		assert(#board == 144 and #history == math.min(i, 20), "Historial o tamaño incorrecto")
	end
	assert(not Mode.allowed("view", "place") and Mode.allowed("confirm", "clear"), "Modo inválido")
	for _ = 1, 20 do
		local last = history[#history]
		History.undo(history, board)
		assert(board[last.index] == last.previous, "Fallo al deshacer")
	end
	History.clear(history, board)
	for _, value in board do
		assert(value == 0, "Quedaron baldosas")
	end
end
