--!strict
local Orders = require("../../src/server/Orders")
local rules = require("../../src/shared/Config")

local count = 0
local function test(name: string, run: () -> ())
	count = count + 1
	local ok, err = pcall(run)
	if not ok then
		print(string.format("not ok %d - %s", count, name))
		error(tostring(err), 0)
	end
	print(string.format("ok %d - %s", count, name))
end

local function sell(state: Orders.State, start: number)
	assert(Orders.apply(state, "Antena", start, rules), "Antena")
	assert(Orders.apply(state, "PC", start + 1, rules), "PC")
	assert(Orders.apply(state, "Caja", start + 5, rules), "Caja")
end

test("PICO-R1 Sesión inicial en cero", function()
	local s = Orders.new()
	assert(
		s.nextStation == "Antena" and s.readyAt == 0 and not s.hasPico,
		"La sesión debe empezar en la antena, sin Pico"
	)
	assert(s.balance == 0 and s.sales == 0 and s.receipt == 0, "El perfil inicial tiene créditos")
end)

test("PICO-R2 Rechaza estaciones fuera de secuencia", function()
	local s = Orders.new()
	assert(not Orders.apply(s, "Otra", 1, rules), "Se aceptó una estación desconocida")
	assert(not Orders.apply(s, "PC", 2, rules), "La PC aceptó un pedido inexistente")
	assert(not Orders.apply(s, "Caja", 3, rules), "La caja pagó sin pedido")
	assert(Orders.apply(s, "Antena", 4, rules), "La antena rechazó el primer pedido")
	assert(not Orders.apply(s, "Antena", 5, rules), "La antena duplicó el pedido")
	assert(s.nextStation == "PC" and s.sales == 0, "Pedido alterado por una acción inválida")
end)

test("PICO-R3 PC procesa una vez y la caja espera cuatro segundos", function()
	local s = Orders.new()
	assert(Orders.apply(s, "Antena", 0, rules), "Falló la recogida")
	assert(Orders.apply(s, "PC", 1, rules), "No inició el procesamiento")
	assert(not Orders.apply(s, "PC", 2, rules), "Se procesó el mismo pedido dos veces")
	assert(s.readyAt == 5, "El plazo cambió")
	assert(not Orders.apply(s, "Caja", 4.999, rules), "Pago antes del plazo")
	assert(s.balance == 0 and s.receipt == 0, "Un pago rechazado emitió un recibo o alteró el saldo")
	assert(Orders.apply(s, "Caja", 5, rules), "La caja rechazó un pedido a tiempo")
	assert(s.balance == 10 and s.receipt == 1, "Importe o recibo incorrecto")
end)

test("PICO-R4 Repetir la entrega conserva un solo recibo", function()
	local s = Orders.new()
	sell(s, 0)
	assert(not Orders.apply(s, "Caja", 6, rules), "La caja aceptó una entrega duplicada")
	assert(s.balance == 10 and s.sales == 10 and s.receipt == 1, "El duplicado modificó el perfil")
end)

test("PICO-R5 Con veinte monedas todavía no se compra a Pico", function()
	local s = Orders.new()
	sell(s, 0)
	sell(s, 6)
	assert(not Orders.apply(s, "Pico", 12, rules), "Pico aceptó un saldo insuficiente")
	assert(s.balance == 20 and s.sales == 20 and not s.hasPico, "La compra rechazada alteró el perfil")
end)

test("PICO-R6 Tres ventas y compra única de Pico", function()
	local s = Orders.new()
	sell(s, 0)
	sell(s, 6)
	sell(s, 12)
	assert(
		s.nextStation == "Pico" and s.balance == 30 and s.sales == 30,
		"Las tres entregas deben sumar treinta monedas"
	)
	assert(Orders.apply(s, "Pico", 19, rules), "La compra de Pico falló")
	assert(not Orders.apply(s, "Pico", 20, rules), "Pico se compró dos veces")
	assert(
		s.hasPico and s.balance == 0 and s.sales == 30 and s.receipt == 3,
		"La compra debe conservar ventas y recibos"
	)
end)

test("PICO-R7 Dos perfiles en memoria conservan pedidos independientes", function()
	local a, b = Orders.new(), Orders.new()
	assert(Orders.apply(b, "Antena", 0, rules), "El segundo perfil no recogió su pedido")
	sell(a, 0)
	assert(a.balance == 10 and b.balance == 0, "Saldos compartidos")
	assert(b.nextStation == "PC" and b.receipt == 0, "Se alteró el pedido de otro jugador")
	assert(not Orders.apply(b, "Caja", 10, rules), "Se usó el proceso de un pedido ajeno")
end)

print(string.format("1..%d", count))
