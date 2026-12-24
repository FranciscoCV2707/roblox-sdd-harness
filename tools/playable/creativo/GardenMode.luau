--!strict
local GardenMode = {}

function GardenMode.allowed(mode: string, action: string): boolean
	if mode == "notice" then
		return action == "start"
	elseif mode == "view" then
		return action == "back"
	elseif mode == "confirm" then
		return action == "clear" or action == "cancel"
	end
	return mode == "edit" and (action == "place" or action == "undo" or action == "ask" or action == "view")
end

return GardenMode
