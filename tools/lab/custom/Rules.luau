--!strict
-- Cada sala existe solo durante la sesión de un servidor.
export type Progress = {
	progress: number,
	mask: number,
	round: number,
	restartAt: number,
	balance: number,
	score: number,
}
export type Step = {
	label: string,
	requires: { number },
	cost: number,
	grant: number,
	points: number,
}
export type Mechanics = { shared: boolean, resetSeconds: number, steps: { Step } }
type Goal = { deps: number, cost: number, grant: number, points: number }

export type Room = {
	team: boolean,
	goals: { Goal },
	count: number,
	resetSeconds: number,
	members: { [number]: Progress },
	shared: Progress,
}

local Rules = {}

local function fresh(): Progress
	return { progress = 0, mask = 0, round = 1, restartAt = 0, balance = 0, score = 0 }
end

local function validQuantity(n: number): boolean
	return n >= 0 and n <= 999 and n % 1 == 0
end

function Rules.new(mechanics: Mechanics): Room
	local count = #mechanics.steps
	assert(count >= 3 and count <= 16, "Número de objetivos inválido")
	assert(
		mechanics.resetSeconds == 8 and type(mechanics.shared) == "boolean",
		"Revisa la configuración de la ronda."
	)
	local goals: { Goal } = {}
	for i = 1, count do
		local goal = mechanics.steps[i]
		assert(
			#goal.label > 0
				and validQuantity(goal.cost)
				and validQuantity(goal.grant)
				and validQuantity(goal.points),
			"Revisa el objetivo " .. i
		)
		local deps = 0
		for _, dep in goal.requires do
			assert(dep >= 1 and dep < i and dep % 1 == 0, "Requisito inválido")
			local bit = bit32.lshift(1, dep - 1)
			assert(not bit32.btest(deps, bit), "Requisito repetido")
			deps = bit32.bor(deps, bit)
		end
		goals[i] = { deps = deps, cost = goal.cost, grant = goal.grant, points = goal.points }
	end
	return {
		team = mechanics.shared,
		goals = goals,
		count = count,
		resetSeconds = mechanics.resetSeconds,
		members = {},
		shared = fresh(),
	}
end

function Rules.join(room: Room, user: number): boolean
	if room.members[user] then
		return false
	end
	room.members[user] = if room.team then room.shared else fresh()
	return true
end

function Rules.leave(room: Room, user: number)
	room.members[user] = nil
	if room.team and not next(room.members) then
		room.shared = fresh()
	end
end

function Rules.read(room: Room, user: number): Progress
	return assert(room.members[user], "El jugador no pertenece a la sala")
end

local function validTime(now: number): boolean
	return now >= 0 and now < math.huge
end

-- Solo para eventos que el servidor ya validó, por ejemplo entregar un objeto o resolver un reto.
function Rules.complete(room: Room, user: number, index: number, now: number): (boolean, string)
	local state = room.members[user]
	if not state then
		return false, "unknown"
	end
	if index % 1 ~= 0 or index < 1 or index > room.count then
		return false, "index"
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
	local goal = room.goals[index]
	if bit32.band(state.mask, goal.deps) ~= goal.deps then
		return false, "locked"
	end
	if state.balance < goal.cost then
		return false, "funds"
	end

	-- Un solo cambio de estado sin esperas. El premio nunca financia su propio coste.
	state.balance += goal.grant - goal.cost
	state.score += goal.points
	state.mask = bit32.bor(state.mask, bit)
	state.progress += 1
	if state.progress == room.count then
		state.restartAt = now + room.resetSeconds
		return true, "won"
	end
	return true, "accepted"
end

function Rules.touch(
	room: Room,
	user: number,
	index: number,
	distance: number,
	now: number
): (boolean, string)
	if not (distance >= 0 and distance <= 8) then
		return false, "distance"
	end
	return Rules.complete(room, user, index, now)
end

function Rules.reset(room: Room, user: number, now: number): boolean
	local state = room.members[user]
	if not state or state.restartAt == 0 or not validTime(now) or now < state.restartAt then
		return false
	end
	state.round += 1
	state.balance = 0
	state.score = 0
	state.progress = 0
	state.mask = 0
	state.restartAt = 0
	return true
end

return table.freeze(Rules)
