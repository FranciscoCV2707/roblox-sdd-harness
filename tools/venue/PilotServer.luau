-- Sólo existe en la copia de Studio. El canal de pruebas no entrega hitos ni fondos.
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 or game.GameId ~= 0 then
	return
end
local http = game:GetService("HttpService")
local cfg = http:JSONDecode([=[__PILOT_CONFIG__]=])
local ticket = cfg.ticket
local test = game:GetService("StudioTestService")
local inTest, args = pcall(function()
	return test:GetTestArgs()
end)
local count = if inTest and args == ticket then cfg.clients else 1
local finished = false

local function finish(data)
	if finished then
		return
	end
	finished = true
	data.ticket = ticket
	local raw = http:JSONEncode(data)
	if count > 1 then
		test:EndTest(raw)
	else
		script:SetAttribute("Report", raw)
	end
end

task.delay(cfg.timeout, function()
	finish({ error = "El recorrido excedió el plazo." })
end)

local function waitFor(seconds, fn, message)
	local stop = os.clock() + seconds
	repeat
		if fn() then
			return
		end
		task.wait(0.06)
	until finished or os.clock() >= stop
	error(message)
end

local function play()
	local storage = game:GetService("ReplicatedStorage")
	local marker = assert(storage:WaitForChild(ticket, 5))
	assert(script.Name == ticket, "Ticket incorrecto")
	local rpc = Instance.new("RemoteFunction")
	rpc.Name = "Controls"
	local handshake = Instance.new("RemoteEvent")
	handshake.Name = "Ready"
	local joined = {}
	handshake.OnServerEvent:Connect(function(player)
		joined[player] = true
	end)
	handshake.Parent = marker
	rpc.Parent = marker
	local players = game:GetService("Players")
	local team
	local venue = assert(workspace:WaitForChild("Venue", 30))
	waitFor(50 + 10 * math.max(0, count - 2), function()
		team = players:GetPlayers()
		if #team ~= count then
			return false
		end
		for _, player in team do
			if not joined[player] then
				return false
			end
		end
		return venue:GetAttribute("Kind") == cfg.genre and venue:GetAttribute("Target") == cfg.target
	end, "No se confirmó el escenario con sus jugadores.")
	local function doAction(player, action)
		local res = rpc:InvokeClient(player, action, count)
		assert(type(res) == "table", "Sin respuesta de controles")
		if res.error then
			error(action .. " · " .. tostring(res.error))
		end
		return res
	end
	local round = venue:GetAttribute("Round")
	assert(round and venue:GetAttribute("Status") == "active", "La partida no está en su inicio")
	for _, player in team do
		doAction(player, "Play")
	end
	local path = {}
	for i, action in cfg.route do
		local player = team[1 + (i - 1) % count]
		local before = player:GetAttribute("VenueActions") or 0
		assert(
			venue:GetAttribute("Round") == round and venue:GetAttribute("Status") == "active",
			"Cambió la ronda"
		)
		doAction(player, action)
		waitFor(4, function()
			return player:GetAttribute("VenueActions") == before + 1
		end, "El servidor no aceptó " .. action)
		table.insert(path, action)
		if i < #cfg.route then
			task.wait(0.42)
		end
	end
	assert(
		venue:GetAttribute("Status") == "won" and venue:GetAttribute("Round") == round,
		"Falta la victoria"
	)
	local clients = {}
	for i, p in team do
		local sample = doAction(p, "Results")
		sample.actions = p:GetAttribute("VenueActions")
		sample.wins = p:GetAttribute("VenueWins")
		clients[i] = sample
	end
	local errors = 0
	for _, item in game:GetService("LogService"):GetLogHistory() do
		if item.messageType == Enum.MessageType.MessageError then
			errors += 1
		end
	end
	return {
		won = venue:GetAttribute("Status") == "won" and venue:GetAttribute("Round") == round,
		target = venue:GetAttribute("Target"),
		genre = venue:GetAttribute("Kind"),
		players = #players:GetPlayers(),
		progress = venue:GetAttribute("Progress"),
		route = path,
		clients = clients,
		errors = errors,
	}
end
local ok, data = pcall(play)
finish(if ok then data else { error = string.sub(tostring(data), 1, 260) })
