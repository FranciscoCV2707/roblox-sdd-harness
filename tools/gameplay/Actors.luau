--!strict
-- Robots de patrulla y asistencia sobre una red de pasillos de 13 × 13.
local Actors = {}
export type Worker = { owner: number?, started: number?, ready: number }
export type Guard = { memory: number?, expires: number, nextStrike: number }

function Actors.cell(x: number, z: number): number?
	if not (math.abs(x) <= 6 and math.abs(z) <= 6 and x % 1 == 0 and z % 1 == 0) then
		return nil
	end
	if (x == -1 and z >= -3 and z <= 1) or (x == 3 and z >= -1 and z <= 3) then
		return nil
	end
	return (z + 6) * 13 + x + 7
end

function Actors.coords(id: number): (number, number)
	return (id - 1) % 13 - 6, math.floor((id - 1) / 13) - 6
end

function Actors.closest(x: number, z: number): number
	local a = math.clamp(math.round(x / 7), -6, 6)
	local b = math.clamp(math.round(z / 7), -6, 6)
	return Actors.cell(a, b) or assert(Actors.cell(a + (if x < a * 7 then -1 else 1), b), "invalid grid")
end

-- Invertir las aristas permite guardar un mapa pequeño por destino mientras siga activo.
function Actors.routes(goal: number): { [number]: number }
	local result = { [goal] = goal }
	local queue = { goal }
	local head = 1
	while head <= #queue do
		local here = queue[head]
		local x, z = Actors.coords(here)
		local function visit(a: number, b: number)
			local cell = Actors.cell(a, b)
			if cell and not result[cell] then
				result[cell] = here
				table.insert(queue, cell)
			end
		end
		visit(x - 1, z)
		visit(x + 1, z)
		visit(x, z - 1)
		visit(x, z + 1)
		head += 1
	end
	return result
end

function Actors.guard(): Guard
	return { memory = nil, expires = 0, nextStrike = 0 }
end

function Actors.sense(distance: number, moving: boolean, clear: boolean, dot: number): string?
	if distance >= 0 and distance <= 30 and clear and (dot >= 0.25 or distance <= 6) then
		return "sight"
	elseif distance >= 0 and distance <= 13 and moving then
		return "noise"
	end
	return nil
end

function Actors.track(guard: Guard, now: number, target: number)
	guard.memory = target
	guard.expires = now + 3
end

function Actors.destination(guard: Guard, now: number): number?
	return if now < guard.expires then guard.memory else nil
end

function Actors.strike(guard: Guard, now: number, distance: number, clear: boolean, assisted: boolean): number
	if not (clear and distance >= 0 and distance <= 6 and now >= guard.nextStrike and now < math.huge) then
		return 0
	end
	guard.nextStrike = now + 2
	return if assisted then 5 else 10
end

function Actors.worker(): Worker
	return { owner = nil, started = nil, ready = 0 }
end

function Actors.hire(worker: Worker, user: number, now: number, distance: number): boolean
	if
		worker.owner ~= nil
		or not (distance >= 0 and distance <= 9 and now >= worker.ready and now < math.huge)
	then
		return false
	end
	worker.owner = user
	return true
end

function Actors.cancel(worker: Worker, user: number)
	if worker.owner == user then
		worker.owner, worker.started = nil, nil
	end
end

function Actors.repair(worker: Worker, now: number, atMachine: boolean): number?
	local user = worker.owner
	if not user or not atMachine or not (now >= worker.ready and now < math.huge) then
		worker.started = nil
		return nil
	end
	local start = worker.started or now
	worker.started = start
	if now - start < 3 then
		return nil
	end
	Actors.cancel(worker, user)
	worker.ready = now + 20
	return user
end
return Actors
