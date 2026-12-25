--!strict
-- Una sola llamada local para las reglas de la copia que se va a entregar.
-- Todo es memoria de ensayo. Sin DataStore, avatar, transporte o tienda conectada.
local serde = require("@lune/serde")
local fs = require("@lune/fs")
local job = serde.decode("json", fs.readFile(require("@lune/process").args[1]))
local cfg = job.config
local Rules = require("./Rules")

local results = {}
local function record(profile, details)
	assert(not results[profile], "Perfil repetido")
	results[profile] = details
end
local styles = {
	{ "beginner", 1.25 },
	{ "experienced", 0.65 },
	{ "explorer", 0.9 },
	{ "competitive", 0.41 },
	{ "mobile", 0.7 },
}
if cfg.cooperative and cfg.players > 1 then
	table.insert(styles, { "cooperative", 0.8 })
end

local function campaign(profile, interval)
	local s = Rules.new(1)
	local now, accepted, rejected, expected, stock = 0, 0, 0, 0, 0
	local players = if profile == "cooperative" then 2 else 1
	local contributors = { 0, 0 }
	local function deny(i)
		local score, count, index = s.score, s.count, s.index
		assert(not Rules.act(s, cfg, i, now), "Se aceptó una acción fuera de orden o repetida")
		assert(
			s.score == score and s.count == count and s.index == index and s.inventory == stock,
			"Un rechazo modificó los saldos"
		)
		rejected += 1
	end
	for i, goal in cfg.goals do
		if profile == "beginner" or profile == "explorer" then
			deny(i + 1)
		end
		if profile == "explorer" then
			assert(
				not Rules.access(true, true, 11.01) and Rules.access(true, true, 11),
				"Falló la comprobación de distancia"
			)
			assert(not Rules.access(false, true, 0), "Se permitió interactuar a un avatar inactivo")
		end
		for _ = 1, goal.count do
			local done = false
			for _ = 1, 40 do
				now += interval
				if Rules.act(s, cfg, i, now) then
					local actor = (accepted % players) + 1
					contributors[actor] += 1
					accepted += 1
					done = true
					break
				end
				rejected += 1
			end
			assert(done, "No hay avance en la campaña")
			if profile == "mobile" or profile == "competitive" or players > 1 then
				stock = s.inventory
				deny(i)
			end
		end
		expected += goal.reward
		assert(s.index == i + 1 and s.score == expected and s.inventory >= 0, "Saldo o índice incorrecto")
		stock = s.inventory
	end
	assert(s.won and not Rules.reset(s, s.restart - 0.01), "Reinicio prematuro")
	if players > 1 then
		assert(Rules.credit(true, true, true, expected) == expected, "Falta un premio cooperativo")
		assert(
			Rules.credit(false, true, true, expected) == 0
				and Rules.credit(false, false, true, expected) == nil,
			"Se repartieron créditos indebidos"
		)
	end
	assert(Rules.reset(s, s.restart) and not s.won and s.score == 0, "Reinicio de la ronda incompleto")
	local summary = {
		seconds = now,
		actions = accepted,
		rejected = rejected,
		score = expected,
		contributors = contributors,
	}
	record(profile, summary)
end

local function venue(profile, interval)
	local s = Rules.new(cfg.venue, cfg.target, cfg.difficulty, 1)
	local now, accepted, rejected = 0, 0, 0
	local players = if profile == "cooperative" then 2 else 1
	local contributors = { 0, 0 }
	local function deny(verb, index)
		local score, progress = s.score, s.progress
		assert(not Rules.act(s, verb, index, now, s.nextGroup), "Se aceptó una acción inválida")
		assert(s.score == score and s.progress == progress, "Cambió el progreso tras un rechazo")
		rejected += 1
	end
	local function doStep(verb, i, delay)
		now += interval + (delay or 0)
		local actor = (accepted % players) + 1
		assert(Rules.act(s, verb, i, now, s.nextGroup), verb)
		contributors[actor] += 1
		accepted += 1
		assert(s.score >= 0, "Saldo negativo")
		if accepted == 1 and (profile == "mobile" or profile == "competitive" or players > 1) then
			deny(verb, i)
		end
	end
	if profile == "beginner" or profile == "explorer" then
		deny(
			if cfg.venue == "restaurant" then "stove" elseif cfg.venue == "tycoon" then "upgrade" else "exit",
			1
		)
	end
	if cfg.venue == "restaurant" then
		for n = 1, s.target do
			local i = if profile == "explorer" then 4 - ((n - 1) % 4) else 1
			doStep("seat", i)
			doStep("table", i)
			doStep("stove", i)
			doStep("table", i, 3)
			doStep("table", i, 2)
		end
	elseif cfg.venue == "tycoon" then
		local first = if profile == "explorer" then 2 else 1
		doStep("rack", first)
		doStep("rack", 3 - first)
		doStep("tech", 1, 11)
		doStep("upgrade", 1, 16)
		for i = 3, s.target do
			doStep("rack", i, 5)
		end
	else
		for i = 1, 3 do
			doStep("fuse", if profile == "explorer" then 4 - i else i)
		end
		doStep("panel", 1)
		doStep("exit", 1)
	end
	assert(s.status == "won" and s.progress == s.target, "Partida incompleta")
	deny("exit", 1)
	local summary = {
		seconds = now,
		actions = accepted,
		rejected = rejected,
		score = s.score,
		contributors = contributors,
	}
	record(profile, summary)
end

for _, style in styles do
	if cfg.venue then
		venue(style[1], style[2])
	else
		campaign(style[1], style[2])
	end
end
if cfg.venue then
	local s = Rules.new(cfg.venue, cfg.target, cfg.difficulty, 2)
	assert(
		Rules.act(
			s,
			if cfg.venue == "restaurant" then "seat" elseif cfg.venue == "tycoon" then "rack" else "fuse",
			1,
			1,
			s.nextGroup
		),
		"Inicio de partida incompleto"
	)
	Rules.tick(s, s.endsAt)
	assert(s.status == "lost", "No se detectó el fin por tiempo")
	results.beginner.timeout_loss = true
end
if job.persistent then
	local Profile = require("./Profile")
	local row = assert(Profile.open(nil, "before", 1), "No se abrió el perfil")
	local cost = if cfg.venue then cfg.winReward else cfg.goals[1].reward
	local snapshot = assert(Profile.award(row, cost, true), "Fallo al premiar")
	local saved = assert(Profile.save(row, snapshot, 2, false), "Fallo de escritura")
	local retry = assert(Profile.save(saved, snapshot, 3, false, true), "No se pudo reintentar")
	assert(
		saved.revision == retry.revision and not Profile.open(saved, "after", 3),
		"La cuenta se abrió dos veces"
	)
	local resumed = assert(Profile.open(retry, "after", retry.expires + 1), "No se restauró la cuenta")
	assert(
		resumed.wins == 1 and resumed.xp == cost and resumed.coins == cost,
		"Progreso al reconectar incorrecto"
	)
	assert(
		not Profile.save(resumed, snapshot, retry.expires + 2, false),
		"Se aceptó una escritura de una sesión antigua"
	)
	record("disconnect", { score = cost, saved_once = true, stale_write_rejected = true })
end
if job.shop then
	local Receipt = require("./Receipt")
	local row, amount = nil, 0
	local function store(key, transform)
		assert(key == "91", "Cuenta incorrecta")
		row = transform(row)
		return row
	end
	for i, offer in job.products do
		local item = { id = i, amount = offer.amount, version = offer.version }
		local ticket = { PlayerId = 91, ProductId = i, PurchaseId = "virtual-" .. i }
		amount += item.amount
		local balance, granted = Receipt.grant(store, ticket, item, "first")
		assert(granted and balance == amount, "No se recibió el saldo")
		local repeated, duplicate = Receipt.grant(store, ticket, item, "repeat")
		assert(not duplicate and repeated == amount, "Se aplicó dos veces el recibo")
	end
	for _, offer in job.passes do
		assert(Receipt.title(job.passes, offer.key, function()
			return false
		end) == nil, "Se otorgó un pase sin permiso")
		assert(Receipt.title(job.passes, offer.key, function()
			return true
		end) == offer, "No se otorgó el pase simulado")
	end
	record("buyer", { products = #job.products, passes = #job.passes, credits = amount, purchases = 0 })
end
print(serde.encode("json", results))
