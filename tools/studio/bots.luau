--!strict
-- Solo se ejecuta en Lune. El lanzador inyecta los módulos de la copia de trabajo.
type State = {
	nextStation: string,
	receipt: number,
	readyAt: number,
	balance: number,
	sales: number,
	hasPico: boolean,
}
type Rules = { price: number, seconds: number, payment: number }
type Orders = { new: () -> State, apply: (State, string, number, Rules) -> boolean }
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

local function equal(a: State, b: State): boolean
	return a.balance == b.balance
		and a.sales == b.sales
		and a.receipt == b.receipt
		and a.nextStation == b.nextStation
		and a.readyAt == b.readyAt
		and a.hasPico == b.hasPico
end

function Bots.Pico(players: number, rounds: number, seed: number, emit: Emit, orders: Orders, rules: Rules)
	local stats, roll, each, record = controller(players, rounds, seed, "Pico", emit)
	for _, value in { rules.price, rules.payment, rules.seconds } do
		assert(value > 0 and value <= 1000000, "Revisa la configuración de la demo.")
	end
	assert(rules.price % 1 == 0 and rules.payment % 1 == 0, "Usa moneda entera en la demo.")
	local count = math.ceil(rules.price / rules.payment)
	assert(count * players * rounds <= 12500, "Reduce jugadores, rondas o pedidos.")
	local now = 0
	for round = 1, rounds do
		local profiles: { State } = {}
		local wanted: { State } = {}
		for i = 1, players do
			profiles[i] = orders.new()
			wanted[i] =
				{ nextStation = "Antena", readyAt = 0, receipt = 0, balance = 0, sales = 0, hasPico = false }
			assert(equal(profiles[i], wanted[i]), "Perfil inicial incorrecto")
		end
		local function step(id: number, station: string, kind: string, accept: boolean)
			local s = wanted[id]
			if accept then
				if station == "Antena" then
					s.nextStation = "PC"
				elseif station == "PC" then
					s.readyAt = now + rules.seconds
					s.nextStation = "Caja"
				elseif station == "Caja" then
					s.receipt += 1
					s.sales = s.receipt * rules.payment
					s.balance = s.sales
					s.nextStation = if s.receipt == count then "Pico" else "Antena"
					s.readyAt = 0
				else
					s.hasPico = true
					s.nextStation = "Fin"
					s.balance = s.sales - rules.price
				end
			end
			local ok = orders.apply(profiles[id], station, now, rules)
			local key = record(
				round,
				id,
				kind,
				ok,
				string.format("%s t=%g saldo=%g", station, now, profiles[id].balance)
			)
			assert(ok == accept, key .. " · aceptación incorrecta")
			for i, other in profiles do
				if not equal(other, wanted[i]) then
					error(key .. " · cambio incorrecto en perfil " .. i)
				end
			end
		end
		local malformed = { "", "pico", "Caja ", "PC-1", "Desconocida" }
		for _ = 1, count do
			now += roll(3)
			each(function(i)
				step(i, malformed[roll(#malformed)], "inválida", false)
				step(i, "Pico", "sin saldo", false)
				step(i, "Antena", "recogida", true)
			end)
			each(function(i)
				step(i, "PC", "proceso", true)
				step(i, "PC", "reintento", false)
			end)
			local readyAt = now + rules.seconds
			now += rules.seconds / 2
			each(function(i)
				step(i, "Caja", "temprana", false)
			end)
			now = readyAt
			each(function(i)
				step(i, "Caja", "venta", true)
				step(i, "Caja", "doble", false)
			end)
		end
		each(function(i)
			step(i, "Pico", "compra", true)
			step(i, "Pico", "recompra", false)
			step(i, "Antena", "final", false)
			stats.completed += 1
		end)
	end
	return stats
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
return Bots
