--!strict
local Signals = {}

function Signals.peer(seats: { number }, actor: number, symbol: unknown): number?
	local slot = table.find(seats, actor)
	if #seats ~= 2 or not slot or type(symbol) ~= "number" then
		return nil
	end
	if symbol % 1 ~= 0 or symbol < 1 or symbol > 4 then
		return nil
	end
	return seats[3 - slot]
end

return Signals
