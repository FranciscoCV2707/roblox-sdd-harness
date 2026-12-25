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
	state: { [string]: any },
}
local function natural(n: any): boolean
	return type(n) == "number" and n >= 0 and n <= 2 ^ 53 - 1 and n % 1 == 0
end
-- Campos escalares para que una copia en vuelo nunca comparta estado mutable con la partida.
local limits: { [string]: number } = {
	ore = 12,
	wood = 8,
	pick = 3,
	coins = 9999,
	plotCredits = 2 ^ 53 - 1,
	node = 64,
	pending = 3,
	last = 64,
	checkpoint = 128,
}
local function validPlot(layout: any): boolean
	if type(layout) ~= "string" or #layout ~= 9 or not string.match(layout, "^%d+$") then
		return false
	end
	local taken: { [number]: boolean } = {}
	for cell = 1, 9 do
		local second = string.byte(layout, cell) - 48
		if second ~= 0 then
			if
				taken[cell]
				or taken[second]
				or not (second == cell + 3 or (cell % 3 ~= 0 and second == cell + 1))
			then
				return false
			end
			taken[cell], taken[second] = true, true
		end
	end
	return true
end
local function validState(data: any): boolean
	if type(data) ~= "table" then
		return false
	end
	local n = 0
	for key, value in data do
		n += 1
		if n > 128 or type(key) ~= "string" or #key > 40 then
			return false
		end
		if limits[key] then
			if not natural(value) or value > limits[key] or (key == "node" and value == 0) then
				return false
			end
		elseif key == "vertical" or key == "equipped" or string.match(key, "^Done_[a-z][a-z0-9_]*$") then
			if type(value) ~= "boolean" then
				return false
			end
		elseif key == "title" then
			if
				type(value) ~= "string"
				or #value > 32
				or (value ~= "" and not string.match(value, "^[a-z][a-z0-9_]*$"))
			then
				return false
			end
		elseif key == "plot" then
			if not validPlot(value) then
				return false
			end
		elseif key == "decisions" or key == "endings" then
			if
				type(value) ~= "string"
				or #value > 64
				or not string.match(value, if key == "decisions" then "^[0-3]*$" else "^[01]*$")
			then
				return false
			end
		elseif key == "routeID" or key == "storyID" then
			if type(value) ~= "string" or #value ~= 64 or not string.match(value, "^%x+$") then
				return false
			end
		else
			return false
		end
	end
	return not data.equipped or (data.pick or 0) > 0
end
local function same(a: any, b: any): boolean
	if type(a) ~= "table" or type(b) ~= "table" then
		return false
	end
	for k, v in a do
		if b[k] ~= v then
			return false
		end
	end
	for k, v in b do
		if a[k] ~= v then
			return false
		end
	end
	return true
end
function Profile.patch(old: Row, changes: { [string]: any }): Row?
	local row = table.clone(old)
	row.state = table.clone(old.state)
	for k, v in changes do
		row.state[k] = v
	end
	return if validState(row.state) then row else nil
end
function Profile.plot(lot: any): { [string]: any }
	local cells = {}
	for i = 1, 9 do
		cells[i] = if lot.units[i] then tostring(lot.units[i].second) else "0"
	end
	return { plotCredits = lot.balance, vertical = lot.vertical, plot = table.concat(cells) }
end
function Profile.restorePlot(data: any, lot: any, now: number, duration: number)
	if not data.plot then
		return
	end
	lot.balance, lot.vertical = data.plotCredits or lot.balance, data.vertical == true
	for cell = 1, 9 do
		local second = string.byte(data.plot, cell) - 48
		if second ~= 0 then
			lot.cells[cell], lot.cells[second] = cell, cell
			lot.units[cell] = { second = second, readyAt = now + duration }
		end
	end
end
-- El saldo y la puntuación se reconstruyen solo a partir de los objetivos completados.
function Profile.resume(data: any, goals: any, state: any): boolean
	local checkpoint = data.checkpoint or 0
	if not natural(checkpoint) or checkpoint >= #goals then
		return false
	end
	local score, items = 0, 0
	for i = 1, checkpoint do
		local goal = goals[i]
		if items < goal.cost then
			return false
		end
		score += goal.reward
		items += goal.grant - goal.cost
	end
	state.index, state.score, state.inventory = checkpoint + 1, score, items
	return true
end
function Profile.align(row: Row, routeID: string, storyID: string)
	local state = table.clone(row.state)
	if state.routeID ~= routeID then
		state.checkpoint = 0
		for k in state do
			if string.sub(k, 1, 5) == "Done_" then
				state[k] = nil
			end
		end
	end
	if state.storyID ~= storyID then
		state.node, state.pending, state.last, state.decisions, state.endings = 1, 0, 0, "", ""
		state.Done_story = nil
	end
	state.routeID, state.storyID = routeID, storyID
	assert(validState(state), "Firma de campaña inválida")
	row.state = state
end
local function valid(row: any): boolean
	if
		type(row) ~= "table"
		or (row.schema ~= 2 and row.schema ~= 3)
		or type(row.owner) ~= "string"
		or #row.owner > 64
	then
		return false
	end
	for _, k in { "wins", "xp", "coins", "expires", "revision" } do
		if not natural(row[k]) then
			return false
		end
	end
	if row.schema == 3 and not validState(row.state) then
		return false
	end
	for k in row do
		if k == "state" and row.schema == 3 then
			continue
		end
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
		schema = 3,
		state = {},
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
	if old.schema == 3 then
		row.state = table.clone(old.state)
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
		and same(old.state, snapshot.state)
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
