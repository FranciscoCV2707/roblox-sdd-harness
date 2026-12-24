--!strict
-- Solo se ejecuta en Lune. El lanzador inyecta los módulos de la copia de trabajo.
type Emit = (event: { [string]: any }) -> ()
local Bots = {}

local function controller(players: number, rounds: number, seed: number, suite: string, emit: Emit)
	local stats = {
		players = players,
		rounds = rounds,
		seed = seed,
		suite = suite,
		completed = 0,
		events = 0,
		rejected = 0,
	}
	local n = seed + 1
	local function roll(maximum: number): number
		n = (n * 48271) % 2147483647
		return n % maximum + 1
	end
	local function each(visit: (id: number) -> ())
		local ids: { number } = {}
		for i = 1, players do
			ids[i] = i
		end
		for i = players, 1, -1 do
			local j = roll(i)
			local id = ids[j]
			ids[j] = ids[i]
			visit(id)
		end
	end
	local function record(round: number, id: number, kind: string, accepted: boolean, detail: string)
		stats.events += 1
		if not accepted then
			stats.rejected += 1
		end
		emit({
			index = stats.events,
			round = round,
			player = id,
			kind = kind,
			accepted = accepted,
			detail = detail,
		})
		return string.format(
			"seed=%d ronda=%d jugador=%d evento=%d %s %s",
			seed,
			round,
			id,
			stats.events,
			kind,
			detail
		)
	end
	return stats, roll, each, record
end

function Bots.Base(
	players: number,
	rounds: number,
	seed: number,
	emit: Emit,
	spawn: { centerY: (number, number) -> number }
)
	local stats, roll, each, record = controller(players, rounds, seed, "Base", emit)
	for round = 1, rounds do
		each(function(i)
			local height = roll(201) - 101
			local thickness = roll(100) / 2
			local center = spawn.centerY(height, thickness)
			local key = record(
				round,
				i,
				"aparición",
				true,
				string.format("base=%g grosor=%g centro=%g", height, thickness, center)
			)
			assert(center - thickness / 2 == height, key)
			local ok = pcall(spawn.centerY, height, 0)
			local reject = record(round, i, "sin grosor", ok, "0")
			assert(not ok, reject)
			stats.completed += 1
		end)
	end
	return stats
end
-- La demo opcional aporta su propio módulo, aislado de la plantilla.
function Bots.Pico(
	players: number,
	rounds: number,
	seed: number,
	emit: Emit,
	runner: any,
	orders: any,
	rules: any
)
	return runner(players, rounds, seed, emit, orders, rules, controller)
end

type Check = (string, boolean, boolean) -> ()
type Test = (number, number, (number) -> number, Check) -> ()

function Bots.Custom(players: number, rounds: number, seed: number, emit: Emit, test: Test)
	local stats, roll, each, record = controller(players, rounds, seed, "Custom", emit)
	for round = 1, rounds do
		each(function(id)
			local count = 0
			local function check(kind: string, actual: boolean, expected: boolean)
				assert(type(kind) == "string" and #kind > 0 and #kind <= 80, "Nombre de acción inválido")
				assert(type(actual) == "boolean" and type(expected) == "boolean", "Se requieren booleanos")
				count += 1
				assert(count <= 64, "Máximo 64 acciones por recorrido")
				local key = record(round, id, kind, actual, "esperado=" .. tostring(expected))
				assert(actual == expected, key .. " · resultado incorrecto")
			end
			local function random(maximum: number): number
				assert(maximum >= 1 and maximum <= 2147483646 and maximum % 1 == 0, "Rango inválido")
				return roll(maximum)
			end
			test(id, round, random, check)
			assert(count > 0, "El adaptador no comprobó acciones")
			stats.completed += 1
		end)
	end
	return stats
end
return Bots
