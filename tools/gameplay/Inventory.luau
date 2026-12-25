--!strict
-- Todas las cantidades y recetas se resuelven en el servidor antes de modificar la bolsa.
local Inventory = {}
export type Bag = {
	owner: number,
	revision: number,
	unlock: number,
	wood: number,
	ore: number,
	pick: number,
	coins: number,
	equipped: boolean,
}

function Inventory.new(owner: number): Bag
	return {
		owner = owner,
		revision = 0,
		unlock = 0,
		wood = 0,
		ore = 0,
		pick = 0,
		coins = 0,
		equipped = false,
	}
end

function Inventory.apply(
	bag: Bag,
	user: number,
	revision: number,
	op: string,
	now: number,
	distance: number
): (boolean, string)
	if
		bag.owner ~= user
		or revision ~= bag.revision
		or not (now >= bag.unlock and now < math.huge and distance >= 0 and distance <= 7)
	then
		return false, "Operación caducada"
	end
	local wood, ore, pick, coins, equipped = bag.wood, bag.ore, bag.pick, bag.coins, bag.equipped
	local note: string
	if op == "mine" then
		if ore >= 12 then
			return false, "Cambia o utiliza el mineral antes de extraer más"
		end
		local amount = math.min(if equipped then 2 else 1, 12 - ore)
		ore += amount
		note = "+" .. amount .. " mineral"
	elseif op == "trade" then
		ore -= 1
		wood += 1
		note = "Intercambio · +1 madera"
	elseif op == "craft" then
		ore -= 2
		wood -= 1
		pick += 1
		note = "Pico fabricado · Equípalo para extraer más"
	elseif op == "equip" then
		if pick == 0 then
			return false, "Primero fabrica un pico"
		end
		equipped = not equipped
		note = if equipped then "Pico en uso · Doble extracción" else "Pico guardado"
	elseif op == "sell" then
		if pick <= (if equipped then 1 else 0) then
			return false, "Necesitas un pico sin equipar"
		end
		pick -= 1
		coins += 4
		note = "Venta · +4 fichas"
	elseif op == "buy" then
		coins -= 2
		wood += 1
		note = "Compra · +1 madera"
	else
		return false, "Acción inválida"
	end
	if ore < 0 or wood < 0 then
		return false, "Faltan materiales · Extrae mineral y cámbialo por madera"
	end
	if coins < 0 then
		return false, "Faltan fichas · Vende un pico"
	end
	if wood > 8 or pick > 3 or coins > 9999 then
		return false, "Inventario lleno"
	end
	bag.wood, bag.ore, bag.pick, bag.coins, bag.equipped = wood, ore, pick, coins, equipped
	bag.revision += 1
	bag.unlock = now + 0.4
	return true, note
end
return Inventory
