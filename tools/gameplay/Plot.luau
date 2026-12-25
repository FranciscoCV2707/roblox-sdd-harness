--!strict
-- Un único escritor en el servidor. Una revisión sustituye todos los controles de la parcela.
local Plot = { price = 12, yieldCredits = 6, seconds = 10 }
export type Unit = { second: number, readyAt: number }
export type Lot = {
	owner: number?,
	revision: number,
	balance: number,
	vertical: boolean,
	unlock: number,
	cells: { [number]: number },
	units: { [number]: Unit },
}
export type Yard = { lots: { Lot }, home: { [number]: number } }

local function empty(revision: number): Lot
	return {
		owner = nil,
		revision = revision,
		balance = Plot.price * 2,
		vertical = false,
		unlock = 0,
		cells = {},
		units = {},
	}
end

function Plot.new(count: number): Yard
	assert(count >= 1 and count <= 16 and count % 1 == 0, "Número de parcelas inválido")
	local yard: Yard = { lots = {}, home = {} }
	for i = 1, count do
		yard.lots[i] = empty(0)
	end
	return yard
end

function Plot.inside(x: number, y: number, z: number): boolean
	return math.abs(x) <= 10.5 and math.abs(z) <= 10.5 and math.abs(y) <= 8
end

function Plot.pair(lot: Lot, tile: number): number?
	if not (tile >= 1 and tile <= 9 and tile % 1 == 0) or lot.cells[tile] then
		return nil
	end
	local second = tile + (if lot.vertical then 3 else 1)
	if second > 9 or (not lot.vertical and tile % 3 == 0) or lot.cells[second] then
		return nil
	end
	return second
end

function Plot.apply(
	yard: Yard,
	slot: number,
	user: number,
	revision: number,
	op: string,
	tile: number,
	now: number,
	distance: number
): boolean
	local lot = yard.lots[slot]
	if
		not lot
		or lot.revision ~= revision
		or not (distance >= 0 and distance <= 6 and now >= lot.unlock and now < math.huge)
		or not (tile >= 0 and tile <= 9 and tile % 1 == 0 and math.abs(user) < math.huge and user % 1 == 0)
	then
		return false
	end
	if op == "claim" then
		if lot.owner ~= nil or yard.home[user] or tile ~= 0 then
			return false
		end
		lot.owner, yard.home[user] = user, slot
	elseif lot.owner ~= user or yard.home[user] ~= slot then
		return false
	elseif op == "rotate" and tile == 0 then
		lot.vertical = not lot.vertical
	elseif op == "place" then
		local second = Plot.pair(lot, tile)
		if not second or lot.balance < Plot.price then
			return false
		end
		lot.balance -= Plot.price
		lot.cells[tile], lot.cells[second] = tile, tile
		lot.units[tile] = { second = second, readyAt = now + Plot.seconds }
	else
		local unit = lot.units[tile]
		if not unit then
			return false
		end
		if op == "collect" and now >= unit.readyAt then
			lot.balance += Plot.yieldCredits
			unit.readyAt = now + Plot.seconds
		elseif op == "remove" then
			lot.cells[tile], lot.cells[unit.second], lot.units[tile] = nil, nil, nil
			lot.balance += Plot.price
		else
			return false
		end
	end
	lot.revision += 1
	lot.unlock = now + 0.24
	return true
end

function Plot.release(yard: Yard, user: number): number?
	local slot = yard.home[user]
	if slot then
		yard.home[user] = nil
		yard.lots[slot] = empty(yard.lots[slot].revision + 1)
	end
	return slot
end
return Plot
