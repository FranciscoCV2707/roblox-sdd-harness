--!strict
-- Esta sesión guarda estadísticas de victorias acreditadas. El inventario y las compras usan sus propios almacenes.
local ProfileSession = {}
local MAXIMUM = 2 ^ 53 - 1

type Settings = {
	key: string,
	live: boolean,
	studio: boolean,
	universe: number,
	winsAttribute: string,
	score: (Player) -> number?,
	now: () -> number,
}
type Entry = {
	profile: any,
	last: number,
	best: number,
	change: RBXScriptConnection?,
	ended: any,
}

local function counter(n: any): boolean
	return type(n) == "number" and n >= 0 and n <= MAXIMUM and n % 1 == 0
end

local function release(profile: any)
	if profile and profile:IsActive() then
		profile:EndSession()
	end
end

function ProfileSession.new(provider: any, players: Players, settings: Settings)
	assert(#settings.key <= 40 and settings.key:match("^[a-z][a-z0-9_-]*$"), "ID de juego no válido")
	local store = provider.New("H18_V1_" .. settings.key, { schema = 1, wins = 0, best = 0 })
	local live = settings.live == true and settings.studio == false and settings.universe > 0
	if not live then
		store = assert(store.Mock, "El proveedor no ofrece un almacén de ensayo")
	end
	local active: { [Player]: Entry } = {}
	local closing = false
	local sessions = {}

	local function finish(player: Player, row: Entry, status: string)
		if active[player] ~= row then
			return
		end
		active[player] = nil
		if row.change then
			row.change:Disconnect()
		end
		if row.ended then
			row.ended:Disconnect()
		end
		player:SetAttribute("HarnessProfileStatus", status)
		release(row.profile)
	end

	-- Las notificaciones pueden agruparse o llegar mientras StartSessionAsync está esperando.
	-- El servidor publica un contador ascendente que empieza en cero por instancia de Player.
	local function account(player: Player, row: Entry)
		if active[player] ~= row then
			return
		end
		local wins = player:GetAttribute(settings.winsAttribute)
		if type(wins) ~= "number" or not counter(wins) or wins <= row.last then
			return
		end
		local score = settings.score(player)
		if score and counter(score) then
			row.best = math.max(row.best, score)
		end
		local profile = row.profile
		if not profile or not profile:IsActive() then
			return
		end
		-- No esperar entre IsActive y la actualización de Data.
		local data = profile.Data
		data.wins = math.min(MAXIMUM, data.wins + (wins - row.last))
		data.best = math.max(data.best, row.best)
		row.last = wins
		player:SetAttribute("HarnessProfileWins", data.wins)
		player:SetAttribute("HarnessProfileBest", data.best)
	end

	function sessions.join(player: Player)
		-- PlayerAdded y la enumeración inicial pueden referirse al mismo Player incluso tras un fallo.
		if
			closing
			or active[player]
			or player.Parent ~= players
			or player:GetAttribute("HarnessProfileStatus") ~= nil
		then
			return
		end
		local row: Entry = { profile = nil, last = 0, best = 0, change = nil, ended = nil }
		active[player] = row
		player:SetAttribute("HarnessProfileMode", if live then "live" else "mock")
		player:SetAttribute("HarnessProfileStatus", "loading")
		row.change = player:GetAttributeChangedSignal(settings.winsAttribute):Connect(function()
			account(player, row)
		end)
		account(player, row)
		local deadline = settings.now() + 45
		local function cancel(): boolean
			return closing or active[player] ~= row or player.Parent ~= players or settings.now() >= deadline
		end
		local ok, profile = pcall(function(): any
			return store:StartSessionAsync("player_" .. tostring(player.UserId), { Cancel = cancel })
		end)
		if not ok or not profile then
			finish(player, row, "failed")
			return
		end
		if cancel() or not profile:IsActive() then
			finish(player, row, "failed")
			release(profile)
			return
		end
		row.profile = profile
		local data = profile.Data
		-- No reconciliar datos dañados ni convertir una versión futura en una fila nueva.
		if type(data) ~= "table" or data.schema ~= 1 or not counter(data.wins) or not counter(data.best) then
			finish(player, row, "failed")
			return
		end
		if player.UserId > 0 then
			profile:AddUserId(player.UserId)
		end
		row.ended = profile.OnSessionEnd:Connect(function()
			finish(player, row, "failed")
		end)
		account(player, row)
		player:SetAttribute("HarnessProfileWins", data.wins)
		player:SetAttribute("HarnessProfileBest", data.best)
		player:SetAttribute("HarnessProfileStatus", "ready")
	end

	function sessions.leave(player: Player)
		local row = active[player]
		if row then
			account(player, row)
			finish(player, row, "closed")
		end
	end

	function sessions.close()
		closing = true
		for player in active do
			sessions.leave(player)
		end
	end

	return sessions
end

return ProfileSession
