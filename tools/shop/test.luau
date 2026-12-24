--!strict
local process = require("@lune/process")
local Ledger = if process.args[1] == "installed"
	then require("../../src/server/ShopLedger")
	else require("./ShopLedger")

local step = 0
local function check(condition)
	step += 1
	assert(condition, "Falló comprobación de tienda " .. step)
end

local rows = {}
local function update(key, transform)
	local after = transform(rows[key])
	rows[key] = after
	return after
end
local a = { PlayerId = 24, ProductId = 7, PurchaseId = "A" }
local b = { PlayerId = 24, ProductId = 7, PurchaseId = "B" }
local c = { PlayerId = 24, ProductId = 7, PurchaseId = "C" }

check(not Ledger.grant(function()
	error("Offline")
end, a, 7))
check(not next(rows))
check(not Ledger.grant(update, { PlayerId = -1, ProductId = 7, PurchaseId = "X" }, 7))
check(not Ledger.grant(update, { PlayerId = "24", ProductId = 7, PurchaseId = "Y" }, 7))
check(not Ledger.grant(update, a, 19))
check(not Ledger.grant(update, { PlayerId = 24, ProductId = 7, PurchaseId = "" }, 7))
check(not next(rows))
check(not Ledger.grant(function(key, _transform)
	return rows[key]
end, a, 7))
print("ok 1 - Sin confirmación ni saldo ante fallo de escritura, producto desconocido o recibo vacío")

check(not Ledger.grant(function(key, transform)
	update(key, transform)
	error("Cierre tras escritura")
end, a, 7))
check(Ledger.grant(update, a, 7) == 5)
check(Ledger.grant(update, a, 7) == 5)
print("ok 2 - Cierre tras guardar, reconexión y recibo repetido")

local function concurrent(key, transform)
	local first = transform(rows[key])
	check(first.stars == 10 and rows[key].stars == 5 and not rows[key].purchases.B)
	check(Ledger.grant(update, b, 7) == 10)
	return update(key, transform)
end
check(Ledger.grant(concurrent, b, 7) == 10)
print("ok 3 - Intercalado de dos servidores con reejecución del mismo recibo")

local external = { PlayerId = 24, ProductId = 7, PurchaseId = "E" }
local function mixed(key, transform)
	local first = transform(rows[key])
	check(first.stars == 15)
	check(Ledger.grant(update, external, 7) == 15)
	return update(key, transform)
end
check(Ledger.grant(mixed, c, 7) == 20)
check(Ledger.grant(update, external, 7) == 20)
check(not Ledger.grant(update, { PlayerId = 24, ProductId = 8, PurchaseId = "C" }, 8))
check(Ledger.grant(update, { PlayerId = 12, ProductId = 7, PurchaseId = "D" }, 7) == 5)
check(rows["24"].stars == 20 and rows["12"].stars == 5)
print("ok 4 - Compras distintas del mismo producto y perfiles aislados")
rows["24"].stars = -1
check(not Ledger.grant(update, c, 7))
check(rows["24"].stars == -1)
print("ok 5 - Perfil inválido conservado sin nuevas concesiones")
local function owns(user, pass)
	return user == 24 and pass == 33
end
check(Ledger.owns(owns, 24, 33) == true)
check(Ledger.owns(owns, 12, 33) == false)
check(Ledger.owns(owns, 24, 0) == nil)
check(Ledger.owns(function()
	return "yes"
end, 24, 33) == nil)
check(Ledger.owns(function()
	error("Sin servicio")
end, 24, 33) == nil)
print("ok 6 - Pase confirmado por el servidor y fallo sin concesión")
print("1..6")
