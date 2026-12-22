--!strict
-- Dominio puro. El servidor inyecta su reloj y sus reglas en cada operación.
local Orders = {}

export type Rules = {
	price: number,
	payment: number,
	seconds: number,
}

export type State = {
	nextStation: string,
	receipt: number,
	readyAt: number,
	balance: number,
	sales: number,
	hasPico: boolean,
}

function Orders.new(): State
	return {
		nextStation = "Antena",
		receipt = 0,
		readyAt = 0,
		balance = 0,
		sales = 0,
		hasPico = false,
	}
end

-- Solo hay un pedido en curso por sesión. No se cede el hilo durante una transición.
function Orders.apply(state: State, station: string, now: number, rules: Rules): boolean
	if state.hasPico or station ~= state.nextStation then
		return false
	end

	if station == "Antena" then
		state.nextStation = "PC"
	elseif station == "PC" then
		state.readyAt = now + rules.seconds
		state.nextStation = "Caja"
	elseif station == "Caja" and now >= state.readyAt then
		state.balance = state.balance + rules.payment
		state.sales = state.sales + rules.payment
		state.receipt = state.receipt + 1
		state.readyAt = 0
		state.nextStation = state.balance >= rules.price and "Pico" or "Antena"
	elseif station == "Pico" and state.balance >= rules.price then
		state.balance = state.balance - rules.price
		state.hasPico = true
		state.nextStation = "Fin"
	else
		return false
	end
	return true
end

return Orders
