--!strict
-- Cada perfil pertenece a un usuario. El saldo y las compras se escriben en la misma clave.
local Ledger = {}

type Profile = { stars: number, purchases: { [string]: number } }
type AtomicUpdate = (string, (Profile?) -> Profile) -> Profile
type Receipt = { [string]: any }

local function positive(n: any): boolean
	return type(n) == "number" and n > 0 and n <= 2 ^ 53 - 1 and n % 1 == 0
end

function Ledger.balance(row: Profile?): number
	if row == nil then
		return 0
	end
	assert(type(row.purchases) == "table" and (row.stars == 0 or positive(row.stars)), "Perfil inválido")
	return row.stars
end

function Ledger.grant(update: AtomicUpdate, receipt: Receipt, product: number): number?
	local playerId, key = receipt.PlayerId, receipt.PurchaseId
	if not positive(product) or product ~= receipt.ProductId or not positive(playerId) then
		return nil
	end
	if type(key) ~= "string" or #key == 0 or #key > 200 then
		return nil
	end
	-- UpdateAsync puede ejecutar esta transformación varias veces. No emite eventos ni muta la entrada.
	local ok, stars = pcall(function(): number
		local committed = update(tostring(playerId), function(old: Profile?): Profile
			local balance = Ledger.balance(old)
			if old and old.purchases[key] ~= nil then
				assert(old.purchases[key] == product, "Recibo inconsistente")
				return old
			end
			local purchases = if old then table.clone(old.purchases) else {}
			assert(balance <= 2 ^ 53 - 6, "Saldo fuera de rango")
			purchases[key] = product
			return { stars = balance + 5, purchases = purchases }
		end)
		assert(committed and committed.purchases[key] == product, "Falta confirmar la escritura")
		return Ledger.balance(committed)
	end)
	return if ok then stars else nil
end

function Ledger.owns(lookup: (number, number) -> boolean, userId: number, pass: number): boolean?
	if not positive(userId) or not positive(pass) then
		return nil
	end
	local ok, owns = pcall(lookup, userId, pass)
	return if ok and type(owns) == "boolean" then owns else nil
end

return Ledger
