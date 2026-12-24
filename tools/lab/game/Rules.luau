--!strict
-- Cada sala existe solo durante la sesión de un servidor.
export type Progress = { progress: number, mask: number, round: number, restartAt: number }
export type Room = {
	mode: string,
	count: number,
	resetSeconds: number,
	members: { [number]: Progress },
	shared: Progress,
}

local Rules = {}

local function fresh(): Progress
	return { progress = 0, mask = 0, round = 1, restartAt = 0 }
end

function Rules.new(mode: string, count: number, resetSeconds: number): Room
	assert(mode == "route" or mode == "collect" or mode == "team", "Modo desconocido")
	assert(count >= 3 and count <= 16 and count % 1 == 0, "Número de objetivos inválido")
	assert(resetSeconds > 0 and resetSeconds <= 60, "Duración inválida")
	return { mode = mode, count = count, resetSeconds = resetSeconds, members = {}, shared = fresh() }
end

function Rules.join(room: Room, user: number): boolean
	if room.members[user] then
		return false
	end
	room.members[user] = if room.mode == "team" then room.shared else fresh()
	return true
end

function Rules.leave(room: Room, user: number)
	room.members[user] = nil
	if room.mode == "team" and not next(room.members) then
		room.shared = fresh()
	end
end

function Rules.read(room: Room, user: number): Progress
	return assert(room.members[user], "El jugador no pertenece a la sala")
end

local function validTime(now: number): boolean
	return now >= 0 and now < math.huge
end

function Rules.touch(
	room: Room,
	user: number,
	index: number,
	distance: number,
	now: number
): (boolean, string)
	local state = room.members[user]
	if not state then
		return false, "unknown"
	end
	if index % 1 ~= 0 or index < 1 or index > room.count then
		return false, "index"
	end
	if not (distance >= 0 and distance <= 8) then
		return false, "distance"
	end
	if not validTime(now) then
		return false, "time"
	end
	if state.restartAt > 0 then
		return false, "finished"
	end
	local bit = bit32.lshift(1, index - 1)
	if bit32.btest(state.mask, bit) then
		return false, "repeat"
	end
	if room.mode == "route" and index ~= state.progress + 1 then
		return false, "order"
	end

	state.mask = bit32.bor(state.mask, bit)
	state.progress += 1
	if state.progress == room.count then
		state.restartAt = now + room.resetSeconds
		return true, "won"
	end
	return true, "accepted"
end

function Rules.reset(room: Room, user: number, now: number): boolean
	local state = room.members[user]
	if not state or state.restartAt == 0 or not validTime(now) or now < state.restartAt then
		return false
	end
	state.round += 1
	state.progress = 0
	state.mask = 0
	state.restartAt = 0
	return true
end

return table.freeze(Rules)
