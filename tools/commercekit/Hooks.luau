--!strict
local Players = game:GetService("Players")
local Profile = require(script.Parent.Profile)
local config: any = require(game:GetService("ReplicatedStorage").Shared.Config)
local preview = game:GetService("RunService"):IsStudio() or game.GameId == 0
local store = if preview then nil else game:GetService("DataStoreService"):GetDataStore("Progress_GAMEKEY")
type Session = { row: Profile.Row, busy: boolean, closing: boolean, initialized: boolean }
local sessions: { [Player]: Session } = {}
local closing = false
local Hooks = { codec = Profile }
local function reflect(player: Player, row: Profile.Row)
	player:SetAttribute("TotalWins", row.wins)
	player:SetAttribute("TotalXP", row.xp)
	player:SetAttribute("TotalCoins", row.coins)
end

local function transaction(player: Player, transform: (any, boolean) -> Profile.Row?): Profile.Row?
	local target = store
	if not target then
		return nil
	end
	local retry = false
	return Profile.retry(function()
		local updated = target:UpdateAsync(tostring(player.UserId), function(old)
			local value = transform(old, retry)
			if not value then
				return nil, nil, nil
			end
			return value, { player.UserId }, nil
		end)
		return updated
	end, function(n)
		retry = true
		task.wait(n)
	end)
end

local function save(player: Player, session: Session)
	if session.busy or sessions[player] ~= session then
		return
	end
	session.busy = true
	local snapshot = table.clone(session.row)
	if session.initialized then
		local milestones: { [string]: any } = {}
		for key in config.activities or {} do
			milestones["Done_" .. key] = player:GetAttribute("Done_" .. key) == true
		end
		snapshot = assert(Profile.patch(snapshot, milestones))
	end
	local release = session.closing
	local saved: Profile.Row? = nil
	if preview then
		saved = Profile.save(snapshot, snapshot, os.time(), release)
	else
		saved = transaction(player, function(old, retry)
			return Profile.save(old, snapshot, os.time(), release, retry)
		end)
	end
	session.busy = false
	if saved then
		-- La partida puede haber avanzado durante la espera. Solo renueva el control de sesión.
		session.row.expires = saved.expires
		session.row.revision = saved.revision
	else
		session.closing = true
		warn("No se confirmó el guardado. Se detiene el perfil para no sobrescribir otra sesión.")
		if player.Parent == Players then
			player:Kick("No se pudo sincronizar tu progreso. Vuelve a entrar.")
		end
	end
	if release or not saved then
		sessions[player] = nil
	elseif session.closing then
		save(player, session)
	end
end

function Hooks.ready(player: Player): boolean
	local session = sessions[player]
	return not closing and session ~= nil and not session.closing and Profile.ready(session.row, os.time())
end

function Hooks.memory(player: Player): { [string]: any }
	return table.clone(sessions[player].row.state)
end
function Hooks.update(player: Player, changes: { [string]: any })
	local session = sessions[player]
	if not session or not Hooks.ready(player) then
		return
	end
	session.row = assert(Profile.patch(session.row, changes), "Cambios de campaña no válidos")
end
function Hooks.resume(player: Player, s: any)
	if not config.cooperative then
		assert(
			Profile.resume(sessions[player].row.state, config.goals, s),
			"Estación de campaña incompatible"
		)
	end
end
function Hooks.join(player: Player): boolean
	if closing or sessions[player] then
		return false
	end
	local token = game:GetService("HttpService"):GenerateGUID(false)
	local function open(old: any, _retry: boolean?)
		return Profile.open(old, token, os.time())
	end
	local row = if preview then open(nil) else transaction(player, open)
	if not row then
		if player.Parent == Players then
			player:Kick("Perfil no disponible o en uso. Inténtalo en dos minutos.")
		end
		return false
	end
	local session: Session =
		{ row = row, busy = false, initialized = false, closing = closing or player.Parent ~= Players }
	sessions[player] = session
	if session.closing then
		save(player, session)
		return false
	end
	Profile.align(row, "ROUTE_VERSION", "STORY_VERSION")
	local state = row.state
	for key in config.activities or {} do
		if state["Done_" .. key] then
			player:SetAttribute("Done_" .. key, true)
		end
	end
	player:SetAttribute("PowerOn", state.plot ~= nil and state.plot ~= "000000000")
	player:SetAttribute("HasTool", (state.pick or 0) > 0)
	player:SetAttribute("PreferredTitle", state.title or "")
	if (state.last or 0) > 0 then
		player:SetAttribute("StoryEnding", state.last)
	end
	session.initialized = true
	reflect(player, row)
	task.spawn(function()
		while sessions[player] == session and not session.closing do
			task.wait(35 + math.random(0, 8))
			if sessions[player] == session and not session.closing then
				save(player, session)
			end
		end
	end)
	return true
end

function Hooks.progress(
	player: Player,
	index: number,
	_score: number,
	_inventory: number,
	won: boolean,
	reward: number
)
	local session = sessions[player]
	if not session or not Hooks.ready(player) then
		return
	end
	local nextRow = Profile.award(session.row, reward, won)
	if nextRow then
		if not config.cooperative then
			nextRow = assert(Profile.patch(nextRow, { checkpoint = if won then 0 else index }))
		end
		session.row = nextRow
		reflect(player, nextRow)
	end
end

function Hooks.leave(player: Player)
	local session = sessions[player]
	if session then
		session.closing = true
		task.spawn(save, player, session)
	end
end

game:BindToClose(function()
	closing = true
	for player in sessions do
		Hooks.leave(player)
	end
	local untilTime = os.clock() + 24
	while next(sessions) and os.clock() < untilTime do
		task.wait(0.1)
	end
end)
return Hooks
