--!strict
-- La demo se ejecuta en memoria con sus módulos reales. No abre Studio.
local serde = require("@lune/serde")
local config = require("../../src/shared/Config")
local orders = require("../../src/server/Orders")
local state = orders.new()
assert(config.seconds > 0 and config.payment > 0 and config.price > 0)
local clock = 0
local cycles = math.ceil(config.price / config.payment)
assert(cycles <= 10000, "Revisa el coste de la primera compra")
for _ = 1, cycles do
	assert(orders.apply(state, "Antena", clock, config))
	assert(orders.apply(state, "PC", clock, config))
	clock += config.seconds
	assert(orders.apply(state, "Caja", clock, config))
	assert(not orders.apply(state, "Caja", clock, config))
end
assert(orders.apply(state, "Pico", clock, config))
assert(state.hasPico and state.sales == cycles * config.payment)
assert(state.balance == state.sales - config.price)
print(serde.encode("json", {
	orders = cycles,
	balance = state.balance,
	sales = state.sales,
	processing_seconds = clock,
	price = config.price,
}))
