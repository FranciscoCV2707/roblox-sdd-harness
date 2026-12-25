--!strict
local Receipt = require("./Receipt")
local n = 0
local function check(ok: boolean)
	n += 1
	assert(ok, "COMMERCE-" .. n)
end
local product = { id = 4, amount = 7, version = 3 }
local ticket = { PlayerId = 43, PurchaseId = "X-01", ProductId = 4 }
local row: any = nil
local function store(key, callback)
	assert(key == "43", "perfil equivocado")
	local a = callback(row)
	local b = callback(row)
	assert(a and b and a.stars == b.stars, "transformación no idempotente")
	row = b
	return b
end
local amount, first = Receipt.grant(store, ticket, product, "a")
check(amount == 7 and first)
local again, duplicate = Receipt.grant(store, ticket, product, "b")
check(again == 7 and not duplicate)
check(Receipt.grant(store, ticket, { id = 8, amount = 3, version = 1 }, "bad") == nil)
local collision = table.clone(ticket)
collision.ProductId = 8
check(Receipt.grant(store, collision, { id = 8, amount = 3, version = 1 }, "bad") == nil)
local second = table.clone(ticket)
second.PurchaseId = "X-02"
local lost = Receipt.grant(function(key, cb)
	store(key, cb)
	error("disconnected")
end, second, product, "lost")
check(lost == nil and row.stars == 14)
local replay, added = Receipt.grant(store, second, product, "replay")
check(replay == 14 and not added)
local firstRow = row
local secondRow: any = nil
local function concurrent(_key, cb)
	local old = row
	local a = cb(old)
	ticket.PurchaseId = "XX-03"
	Receipt.grant(store, ticket, product, "other")
	secondRow = row
	local b = cb(secondRow)
	check(b.stars == a.stars + 7 and old.stars == 14)
	row = b
	return b
end
second.PurchaseId = "XX-04"
local final = Receipt.grant(concurrent, second, product, "both")
check(final == 28 and firstRow.stars == 14 and secondRow.stars == 21)
row = { stars = 5, purchases = { ["old"] = 4 } }
ticket.PurchaseId = "old"
local migrated, fresh = Receipt.grant(store, ticket, product, "new")
check(migrated == 5 and not fresh and row.schema == 2)
check(Receipt.grant(store, second, product, "X") == 12)
for _, broken in { 0, -1, math.huge, 0 / 0 } do
	local invalid = table.clone(second)
	invalid.PlayerId = broken
	check(Receipt.grant(store, invalid, product, "bad") == nil)
end
row = { stars = 0, purchases = {} }
for i = 1, Receipt.MAX do
	row.purchases[tostring(i)] = 4
end
check(Receipt.grant(store, second, product, "cap") == nil)
ticket.PurchaseId = "1"
check(Receipt.grant(store, ticket, product, "ok") == 0)
row = { schema = 42, stars = 0, purchases = {} }
check(Receipt.grant(store, ticket, product, "unknown") == nil)
check(Receipt.grant(function()
	return { stars = 15, purchases = {} }
end, ticket, product, "lost") == nil)
local passes = { { key = "gold", label = "Campeón" }, { key = "crew", label = "Tripulación" } }
local function owns(key: string)
	return key == "crew"
end
check(Receipt.title(passes, "crew", owns) == passes[2])
check(Receipt.title(passes, "gold", owns) == nil)
check(Receipt.title(passes, "fake", function()
	return true
end) == nil)
check(Receipt.title(passes, {}, owns) == nil)
check(Receipt.title(passes, "crew", function()
	return false
end) == nil)
print("RECEIPT OK", n)
