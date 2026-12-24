--!strict
local Garden = {}
export type Tile = { index: number, previous: number }

function Garden.edit(
	board: { number },
	owner: number,
	actor: number,
	x: number,
	y: number,
	material: number
): Tile?
	if owner ~= actor or x % 1 ~= 0 or y % 1 ~= 0 or x < 1 or y < 1 or x > 12 or y > 12 then
		return nil
	end
	if material % 1 ~= 0 or material < 0 or material > 6 then
		return nil
	end
	local index = (y - 1) * 12 + x
	local previous = board[index]
	if previous == material then
		return nil
	end
	board[index] = material
	return { index = index, previous = previous }
end

return Garden
