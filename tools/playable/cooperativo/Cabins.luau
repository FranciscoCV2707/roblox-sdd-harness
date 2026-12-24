--!strict
-- Orden de plazas estable hasta el fin de la pareja.
local Cabins = {}
export type Seats = { number }

function Cabins.join(seats: Seats, actor: number): boolean
	if #seats >= 2 or table.find(seats, actor) then
		return false
	end
	table.insert(seats, actor)
	return true
end

function Cabins.leave(seats: Seats, actor: number): boolean
	local slot = table.find(seats, actor)
	if not slot then
		return false
	end
	table.remove(seats, slot)
	return true
end

return Cabins
