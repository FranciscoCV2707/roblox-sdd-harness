--!strict
-- La demo se ejecuta en memoria con sus módulos reales. No abre Studio.
local config = require("../../src/shared/Config")
local orders = require("../../src/server/Orders")
local state = orders.new()
assert(config.seconds > 0 and config.payment > 0 and config.price > 0, "Configuración inválida")
local clock = 0
local cycles = math.ceil(config.price / config.payment)
assert(cycles <= 10000, "Revisa el coste de la primera compra")
for _ = 1, cycles do
	assert(orders.apply(state, "Antena", clock, config), "No se inició el pedido")
	assert(orders.apply(state, "PC", clock, config), "No se procesó el pedido")
	clock += config.seconds
	assert(orders.apply(state, "Caja", clock, config), "No se pudo cobrar")
	assert(not orders.apply(state, "Caja", clock, config), "Se aceptó un cobro duplicado")
end
assert(orders.apply(state, "Pico", clock, config), "No se pudo comprar a Pico")
assert(state.hasPico and state.sales == cycles * config.payment, "Ventas o compra incorrectas")
assert(state.balance == state.sales - config.price, "Saldo final incorrecto")
print(
	string.format(
		'{"orders":%d,"balance":%g,"sales":%g,"processing_seconds":%g,"price":%g}',
		cycles,
		state.balance,
		state.sales,
		clock,
		config.price
	)
)
