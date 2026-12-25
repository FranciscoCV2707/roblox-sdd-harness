--!strict
-- Transformaciones puras del almacén de progreso. Cada ingreso recibe un identificador nuevo.
local Profile = { LEASE = 120 }
export type Row = {
	schema: number,
	owner: string,
	expires: number,
	revision: number,
	wins: number,
	xp: number,
	coins: number,
}
local function natural(n: any): boolean
	return type(n) == "number" and n >= 0 and n <= 2 ^ 53 - 1 and n % 1 == 0
end
local function valid(row: any): boolean
	if type(row) ~= "table" or row.schema ~= 2 or type(row.owner) ~= "string" or #row.owner > 64 then
		return false
	end
	for _, k in { "wins", "xp", "coins", "expires", "revision" } do
		if not natural(row[k]) then
			return false
		end
	end
	for k in row do
		if not table.find({ "schema", "owner", "expires", "wins", "xp", "coins", "revision" }, k) then
			return false
		end
	end
	return true
end
function Profile.open(old: any, token: string, now: number): Row?
	if token == "" or #token > 64 then
		return nil
	end
	local row: Row = {
		schema = 2,
		owner = token,
		expires = now + Profile.LEASE,
		revision = 0,
		wins = 0,
		xp = 0,
		coins = 0,
	}
	if old == nil then
		return row
	end
	if type(old) == "table" and old.schema == 1 then
		if not natural(old.wins) or not natural(old.points) then
			return nil
		end
		for k in old do
			if k ~= "schema" and k ~= "points" and k ~= "wins" then
				return nil
			end
		end
		row.wins, row.xp = old.wins, old.points
		return row
	end
	if not valid(old) or (old.owner ~= "" and old.owner ~= token and old.expires > now) then
		return nil
	end
	row.wins, row.xp, row.coins, row.revision = old.wins, old.xp, old.coins, old.revision
	return row
end
function Profile.ready(row: Row, now: number): boolean
	return row.owner ~= "" and now < row.expires
end
function Profile.award(old: Row, amount: number, won: boolean): Row?
	if not natural(amount) then
		return nil
	end
	local row = table.clone(old)
	row.wins += if won then 1 else 0
	row.coins += amount
	row.xp += amount
	return if valid(row) then row else nil
end
function Profile.save(old: any, snapshot: Row, now: number, release: boolean, retry: boolean?): Row?
	if
		not valid(old)
		or not valid(snapshot)
		or old.owner ~= snapshot.owner
		or not Profile.ready(old, now)
	then
		return nil
	end
	-- Si se perdió la respuesta, reconoce el guardado previo sin volver a avanzar la revisión.
	if
		retry
		and not release
		and old.revision == snapshot.revision + 1
		and old.wins == snapshot.wins
		and old.xp == snapshot.xp
		and old.coins == snapshot.coins
	then
		return table.clone(old)
	end
	if not Profile.ready(snapshot, now) or old.revision ~= snapshot.revision then
		return nil
	end
	local row = table.clone(snapshot)
	row.revision += 1
	row.expires = if release then 0 else now + Profile.LEASE
	row.owner = if release then "" else snapshot.owner
	return if valid(row) then row else nil
end
function Profile.retry(operation: () -> any, pause: (number) -> ()): any
	for attempt = 1, 3 do
		local ok, row = pcall(operation)
		if ok then
			return row
		end
		if attempt < 3 then
			pause(2 ^ (attempt - 1))
		end
	end
	return nil
end
return Profile
