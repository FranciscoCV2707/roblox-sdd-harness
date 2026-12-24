--!strict
local Checkpoints = {}

function Checkpoints.touch(current: number, target: number): number
	if target == current + 1 and target <= 5 then
		return target
	end
	return current
end

return Checkpoints
