-- Simulación de reglas sin red, física ni clientes de Studio.
local Plot = require("../Plot")
local Bag = require("../Inventory")
local terrain = Plot.new(16)
local bags, collected, wealth = {}, {}, {}
local ops = { "place", "rotate", "collect", "remove", "place", "place", "remove" }
local tasks = { "mine", "trade", "craft", "equip", "sell", "buy", "mine", "mine" }
local now = 0
math.randomseed(3312)
for user = 1, 16 do
	bags[user] = Bag.new(user)
	collected[user], wealth[user] = 0, 0
	assert(Plot.apply(terrain, user, user, 0, "claim", 0, 0, 5), "Missing lot")
end
local iterations = 50000
for step = 1, iterations do
	now += 0.1
	local slot = math.random(16)
	local lot = terrain.lots[slot]
	local op = ops[math.random(#ops)]
	local tile = if op == "rotate" then 0 else math.random(9)
	local old = lot.revision
	local user = if step % 11 == 0 then slot % 16 + 1 else slot
	local distance = if step % 7 == 0 then 25 else 5
	local accepted = Plot.apply(terrain, slot, user, old, op, tile, now, distance)
	if accepted then
		assert(user == slot and distance <= 6, "Unauthorized plot change")
		if op == "collect" then
			collected[slot] += 1
		end
	end
	assert(lot.revision == old + (if accepted then 1 else 0), "Plot revision drift")
	local cells = 0
	for cell, anchor in lot.cells do
		cells += 1
		local unit = lot.units[anchor]
		assert(unit and (cell == anchor or cell == unit.second) and cell >= 1 and cell <= 9, "Invalid cell")
	end
	local units = 0
	for first, unit in lot.units do
		units += 1
		local second = unit.second
		assert((second == first + 1 and first % 3 ~= 0) or second == first + 3, "Disconnected cells")
		assert(lot.cells[first] == first and lot.cells[second] == first, "Overlapping footprints")
	end
	assert(cells == units * 2 and units <= 4, "Invalid occupancy")
	assert(
		lot.balance >= 0 and lot.balance + units * 12 == 24 + collected[slot] * 6,
		"Unexpected credit or loss"
	)
	local bag = bags[slot]
	local rev = bag.revision
	local action = tasks[math.random(#tasks)]
	local yield = math.min(if bag.equipped then 2 else 1, 12 - bag.ore)
	local approved = Bag.apply(bag, user, rev, action, now, distance)
	if approved then
		assert(user == slot and distance <= 7, "Unauthorized bag change")
		if action == "mine" then
			wealth[slot] += 2 * yield
		end
		if action == "sell" then
			wealth[slot] -= 2
		end
	end
	assert(bag.revision == rev + (if approved then 1 else 0), "Bag revision drift")
	assert(bag.ore <= 12 and bag.ore >= 0 and bag.wood <= 8 and bag.wood >= 0, "Material capacity")
	assert(
		bag.coins >= 0 and bag.coins <= 9999 and bag.pick >= 0 and bag.pick <= 3,
		"Wallet or tool capacity"
	)
	assert(not bag.equipped or bag.pick > 0, "Equipped a missing item")
	-- Un material vale dos fichas y una herramienta vale tres materiales. Vender descuenta dos fichas.
	assert(2 * (bag.ore + bag.wood) + 6 * bag.pick + bag.coins == wealth[slot], "Lost or duplicated items")
end
print("PASS WorkshopStress " .. (2 * iterations))
