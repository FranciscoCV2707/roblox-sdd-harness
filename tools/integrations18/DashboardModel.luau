--!strict
-- La referencia es la cantidad de jugadores del diseño, no el límite del servidor.
local Model = {}

local function integer(value: any): number
	if type(value) ~= "number" or value ~= value or value <= 0 or value == math.huge then
		return 0
	end
	return math.floor(math.min(value, 2147483647))
end

function Model.team(online: number, target: number, english: boolean)
	local count = integer(online)
	local goal = math.max(1, integer(target))
	return {
		title = (if english then "Team  " else "Equipo  ") .. count,
		detail = string.format(
			if english then "Team size   %d / %d" else "Grupo previsto   %d / %d",
			count,
			goal
		),
		fill = math.min(1, count / goal),
	}
end

function Model.activity(venue: boolean, value: any, english: boolean): string
	local label = if venue
		then (if english then "My actions" else "Mis acciones")
		else (if english then "Round points" else "Puntos de ronda")
	return label .. "   " .. (if type(value) == "number" then tostring(integer(value)) else "—")
end

function Model.profile(status: any, mode: any, wins: any, best: any, english: boolean): string
	if status == nil then
		return if english then "ProfileStore disabled" else "Sin ProfileStore"
	elseif status == "failed" then
		return if english then "Profile unavailable" else "Perfil no disponible"
	elseif status == "closed" then
		return if english then "Profile closed" else "Perfil cerrado"
	elseif
		status ~= "ready"
		or (mode ~= "mock" and mode ~= "live")
		or type(wins) ~= "number"
		or type(best) ~= "number"
	then
		return if english then "Loading profile…" else "Cargando perfil…"
	end
	local prefix = if mode == "mock" then (if english then "Test  ·  " else "Prueba  ·  ") else ""
	local format = if english then "Wins %d  ·  Best %d" else "Triunfos %d  ·  Récord %d"
	return prefix .. string.format(format, integer(wins), integer(best))
end

function Model.layout(width: number, height: number)
	-- Los tres HUD del generador ocupan como máximo los primeros 119 px.
	local side = width >= 416 or height < 262
	local top = math.clamp(height - (if side then 84 else 134), 8, 126)
	return {
		top = top,
		right = if side then 126 else 8,
		detailTop = if side then top else top + 50,
		width = math.max(1, math.min(280, width - (if side then 134 else 16))),
	}
end

return Model
