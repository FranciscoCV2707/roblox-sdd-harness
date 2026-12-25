--!strict
-- Una clave atómica acopla la recompensa al recibo. Nunca se retira una compra para hacer espacio.
local Receipt = { MAX = 12000 }
type Entry = { product: number, version: number, amount: number, token: string }
type Row = { schema: number, stars: number, purchases: { [string]: Entry }, count: number }
type Update = (string, (any) -> Row) -> any
type Product = { id: number, amount: number, version: number }

local function whole(n: any): boolean
	return type(n) == "number" and n % 1 == 0 and n >= 0 and n <= 2 ^ 53 - 1
end
local function validKey(s: any): boolean
	return type(s) == "string" and #s <= 128 and string.match(s, "^[%w_%-]+$") ~= nil
end
function Receipt.read(old: any): Row
	local row: Row = { schema = 2, stars = 0, purchases = {}, count = 0 }
	if old == nil then
		return row
	end
	assert(
		type(old) == "table"
			and (old.schema == nil or old.schema == 2)
			and whole(old.stars)
			and type(old.purchases) == "table",
		"Perfil de compras inválido"
	)
	for k in old do
		assert(
			k == "stars" or k == "purchases" or k == "schema" or k == "count",
			"Perfil de compras desconocido"
		)
	end
	row.stars = old.stars
	for id, item in old.purchases do
		assert(validKey(id), "Recibo inválido")
		if old.schema == nil then
			assert(whole(item) and item > 0, "Historial heredado inválido")
			row.purchases[id] = { product = item, version = 1, amount = 5, token = "legacy" }
		else
			assert(
				type(item) == "table"
					and whole(item.product)
					and item.product > 0
					and whole(item.version)
					and item.version > 0
					and whole(item.amount)
					and item.amount > 0
					and validKey(item.token),
				"Compra dañada"
			)
			row.purchases[id] = item
		end
		row.count += 1
	end
	assert(old.schema == nil or row.count == old.count, "Falta historial de compras")
	return row
end

function Receipt.grant(
	update: Update,
	ticket: { [string]: any },
	product: Product,
	token: string
): (number?, boolean, number?)
	local player, receipt = ticket.PlayerId, ticket.PurchaseId
	if
		not whole(player)
		or player == 0
		or ticket.ProductId ~= product.id
		or not whole(product.id)
		or product.id == 0
		or not whole(product.version)
		or product.version == 0
		or not whole(product.amount)
		or product.amount == 0
		or not validKey(receipt)
		or not validKey(token)
		or token == "legacy"
	then
		return nil, false, nil
	end
	local ok, committed = pcall(function(): Row
		local result = update(tostring(player), function(old)
			local row = Receipt.read(old)
			local existing = row.purchases[receipt]
			if existing then
				assert(existing.product == product.id, "Colisión de recibos")
				return row
			end
			assert(
				row.count < Receipt.MAX and whole(row.stars + product.amount),
				"Requiere migración del historial"
			)
			row.count += 1
			row.stars += product.amount
			row.purchases[receipt] =
				{ product = product.id, version = product.version, amount = product.amount, token = token }
			return row
		end)
		local row = Receipt.read(result)
		local saved = row.purchases[receipt]
		assert(saved and saved.product == product.id, "Falta confirmación")
		return row
	end)
	if not ok then
		return nil, false, nil
	end
	return committed.stars, committed.purchases[receipt].token == token, committed.count
end
-- Resuelve una clave exclusivamente contra el catálogo del servidor y la titularidad ya verificada.
function Receipt.title(passes: any, key: unknown, owns: (string) -> boolean): any
	if type(key) ~= "string" or #key < 1 or #key > 32 then
		return nil
	end
	for _, pass in passes do
		if pass.key == key and owns(key) then
			return pass
		end
	end
	return nil
end
return Receipt
