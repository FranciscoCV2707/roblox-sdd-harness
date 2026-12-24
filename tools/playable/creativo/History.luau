--!strict
local History = {}
export type Change = { index: number, previous: number }

function History.push(history: { Change }, change: Change?)
	if change then
		table.insert(history, change)
		if #history > 20 then
			table.remove(history, 1)
		end
	end
end

function History.undo(history: { Change }, board: { number })
	local change = table.remove(history)
	if change then
		board[change.index] = change.previous
	end
end

function History.clear(history: { Change }, board: { number })
	table.clear(history)
	for i = 1, 144 do
		board[i] = 0
	end
end

return History
