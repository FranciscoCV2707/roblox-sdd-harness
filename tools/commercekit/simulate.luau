--!strict
-- Se ejecutan las reglas locales. No hay acceso a cuentas ni servicios del motor.
local process = require("@lune/process")
local serde = require("@lune/serde")
local Rules = require("../worldkit/Rules")
local Receipt = require("./Receipt")
local Lot = require("../gameplay/Plot")
local Inventory = require("../gameplay/Inventory")
local input = serde.decode("json", process.args[1])
local config: any = { reset_seconds = 10, goals = {} }
for _, row in input.goals do
	table.insert(
		config.goals,
		{ kind = row[1], count = row[2], cost = row[3], grant = row[4], reward = row[5] }
	)
end
assert(#config.goals >= 1 and #config.goals <= 128, "Ruta fuera de rango")
local actors = 2048
local completes, granted, spent, scores, wallet, stars, duplicates, remaining = 0, 0, 0, 0, 0, 0, 0, 0
local plotGains, plotInvested, workshopIncome, workshopSpent = 0, 0, 0, 0
local function rehearsal(id: number, target: number)
	local state = Rules.new(1)
	local t = 0
	for index = 1, target do
		local goal = config.goals[index]
		for _ = 1, goal.count do
			t += 1
			if not Rules.open(goal.kind, t, index) then
				t += 2
			end
			assert(Rules.act(state, config, index, t), "Ruta imposible sin pago")
		end
		granted += goal.grant
		spent += goal.cost
		assert(state.inventory >= 0, "Inventario de ruta negativo")
	end
	if state.won then
		completes += 1
	end
	scores += state.score
	remaining += state.inventory
	if input.plot then
		local yard = Lot.new(1)
		local lot = yard.lots[1]
		local start = lot.balance
		assert(Lot.apply(yard, 1, id, 0, "claim", 0, 0, 1))
		assert(Lot.apply(yard, 1, id, 1, "place", 1, 1, 1))
		plotInvested += Lot.price
		assert(not Lot.apply(yard, 1, id, 2, "collect", 1, 2, 1))
		local cycles = 1 + id % 6
		for n = 1, cycles do
			assert(Lot.apply(yard, 1, id, lot.revision, "collect", 1, 1 + n * Lot.seconds, 1))
		end
		assert(lot.balance == start - Lot.price + cycles * Lot.yieldCredits)
		plotGains += cycles * Lot.yieldCredits
	end
	if input.inventory then
		local bag = Inventory.new(id)
		local step = 0
		for _ = 1, 1 + id % 4 do
			for _, op in { "mine", "mine", "mine", "trade", "craft", "sell", "buy" } do
				step += 1
				local before = bag.coins
				assert(Inventory.apply(bag, id, bag.revision, op, step, 1))
				workshopIncome += math.max(0, bag.coins - before)
				workshopSpent += math.max(0, before - bag.coins)
			end
		end
		wallet += bag.coins
	end
	return state.score
end
-- Cada pareja realiza la misma parte de la ruta. Solo el segundo jugador simula un recibo.
for i = 1, actors / 2 do
	local cap = if i % 2 == 0 then #config.goals else 1 + math.floor(i / 2) % #config.goals
	local first = rehearsal(i * 2 - 1, cap)
	if #input.products > 0 then
		local item = input.products[1 + i % #input.products]
		local product = { id = 1, amount = item[1], version = item[2] }
		local ticket = { PlayerId = i * 2, ProductId = 1, PurchaseId = "test-" .. i }
		local saved: any
		local function update(_key, callback)
			saved = callback(saved)
			return saved
		end
		local amount, fresh = Receipt.grant(update, ticket, product, "first")
		local again, repeated = Receipt.grant(update, ticket, product, "retry")
		assert(amount and again == amount and fresh and not repeated and saved.count == 1)
		duplicates += 1
		stars += amount
	end
	assert(first == rehearsal(i * 2, cap), "Dos rutas idénticas diferían en puntos")
end
assert(remaining == granted - spent and wallet == workshopIncome - workshopSpent)
print(
	serde.encode(
		"json",
		{
			players = actors,
			completed_planned = completes,
			paired_runs = actors / 2,
			points = scores,
			granted = granted,
			spent = spent,
			unused = remaining,
			stars = stars,
			duplicate_receipts_rejected = duplicates,
			workshop_income = workshopIncome,
			workshop_spent = workshopSpent,
			plot_production = plotGains,
			plot_invested = plotInvested,
		}
	)
)
