--!strict
local Spawn = {}

function Spawn.centerY(floorTop: number, thickness: number): number
	assert(thickness > 0, "El grosor debe ser positivo")
	return floorTop + thickness / 2
end

return Spawn
