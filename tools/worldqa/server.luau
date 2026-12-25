-- Exercise an instrumented, unpublished copy only.
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 or game.GameId ~= 0 then
	return
end
local service = game:GetService("StudioTestService")
if service:GetTestArgs() ~= script.Name then
	return
end
local players = game:GetService("Players")
local finished = false
local function finish(report)
	if finished then
		return
	end
	finished = true
	report.ticket = script.Name
	service:EndTest(game:GetService("HttpService"):JSONEncode(report))
end
task.delay(tonumber("__LIMIT__"), function()
	finish({ error = "Se agotó el tiempo de la prueba local." })
end)
local function untilReady(check, seconds, message)
	local stop = os.clock() + seconds
	repeat
		if check() then
			return
		end
		task.wait(0.06)
	until os.clock() > stop
	error(message)
end

local function character(player)
	local model = player.Character or player.CharacterAdded:Wait()
	assert(model:WaitForChild("HumanoidRootPart", 10))
	assert(model:WaitForChild("Humanoid", 10).Health > 0, "El avatar murió durante el recorrido.")
	return model
end

local function test()
	local config = require(game:GetService("ReplicatedStorage").Shared.Config)
	local channel = Instance.new("RemoteEvent")
	channel.Name = script.Name
	local measure = Instance.new("RemoteFunction")
	measure.Name = "Measure"
	measure.Parent = channel
	local ready = {}
	channel.OnServerEvent:Connect(function(player)
		ready[player] = true
	end)
	channel.Parent = game:GetService("ReplicatedStorage")
	local users = {}
	local wanted = tonumber("__COUNT__")
	untilReady(function()
		users = players:GetPlayers()
		if #users ~= wanted then
			return false
		end
		for _, player in users do
			if not ready[player] or player:GetAttribute("GoalIndex") ~= 1 then
				return false
			end
		end
		return true
	end, 55, "Falta un jugador con interfaz y perfil activo.")
	local first = users[1]
	local visited = {}
	local rooms, simulated = {}, 0
	if config.activities then
		local plaza = assert(workspace:WaitForChild("Activities", 10))
		for key in config.activities do
			local room = assert(plaza:WaitForChild(key, 10))
			untilReady(function()
				return room:GetAttribute("Ready") == true
			end, 5, "No inició la sala " .. key)
			assert(plaza:FindFirstChild("Gate_" .. key) and room:FindFirstChild("Return"), "Falta un portal")
			local parts = 0
			for _, obj in room:GetDescendants() do
				if obj:IsA("BasePart") then
					parts += 1
				end
			end
			rooms[key] = parts
		end
	end
	local points, items = 0, 0
	for index, goal in config.goals do
		local player = if config.cooperative then users[1 + (index - 1) % #users] else first
		local station = assert(workspace.Course:FindFirstChild("Goal_" .. index))
		local invoke = assert(game:GetService("ServerStorage"):FindFirstChild("CourseQA" .. index))
		local model = character(player)
		if goal.requires and goal.requires ~= "" then
			-- Solo en la copia de Studio. La prueba de la ruta simula el hito y lo declara.
			local key = goal.requires
			if not player:GetAttribute("Done_" .. key) then
				model:PivotTo(CFrame.new(station.Position + Vector3.new(0, 4, 0)))
				task.wait(0.36)
				invoke:Invoke(player)
				task.wait(0.24)
				assert(player:GetAttribute("GoalIndex") == index, "La misión aceptó un hito ausente")
				player:SetAttribute("Activity", key)
				workspace.Activities[key].Completed:Fire(player)
				untilReady(function()
					return player:GetAttribute("Done_" .. key) == true
				end, 3, "No llegó el hito de prueba")
				player:SetAttribute("Activity", "")
			end
			simulated += 1
		end
		for n = 1, goal.count do
			if n == 1 or goal.kind == "race" then
				local target = if goal.kind == "race" and n % 2 == 0 then station.Return else station
				model:PivotTo(CFrame.new(target.Position + Vector3.new(0, 4, 0)))
			end
			untilReady(function()
				assert(player.Parent == players, "Se perdió el cliente.")
				local progress = player:GetAttribute("GoalIndex")
				if progress == index + 1 or (progress == index and player:GetAttribute("GoalCount") == n) then
					return true
				end
				if goal.kind ~= "race" and goal.kind ~= "survive" then
					invoke:Invoke(player)
					task.wait(0.24)
				end
				return false
			end, 12, "Sin avance en " .. goal.id .. " · acción " .. n)
		end
		points += goal.reward
		items += goal.grant - goal.cost
		for _, user in users do
			local active = config.cooperative or user == first
			assert(
				user:GetAttribute("GoalIndex") == (if active then index + 1 else 1),
				"Orden o aislamiento incorrecto."
			)
			assert(user:GetAttribute("Score") == (if active then points else 0), "Puntuación incorrecta.")
			assert(user:GetAttribute("Inventory") == (if active then items else 0), "Inventario incorrecto.")
		end
		table.insert(visited, { index = index, score = points, inventory = items, actions = goal.count })
	end
	assert(first:GetAttribute("Won") == true, "Sin victoria")
	untilReady(function()
		return first:GetAttribute("Round") == 2
	end, config.reset_seconds + 4, "Falta el reinicio.")
	task.wait(0.55) -- Let replicated attributes and the HUD catch up.
	local samples = {}
	for slot, player in users do
		local active = config.cooperative or player == first
		assert(
			player:GetAttribute("GoalIndex") == 1
				and player:GetAttribute("Score") == 0
				and player:GetAttribute("Inventory") == 0
				and player:GetAttribute("Won") == false,
			"Reinicio incompleto."
		)
		local start = os.clock()
		local sample = measure:InvokeClient(player, active)
		sample.latencyMs = (os.clock() - start) * 1000
		sample.slot = slot
		table.insert(samples, sample)
	end
	assert(#players:GetPlayers() == wanted, "Cambió el grupo de prueba.")
	return {
		players = wanted,
		steps = visited,
		rooms = rooms,
		simulated = simulated,
		clients = samples,
		victory = true,
		reset = true,
	}
end
local ok, value = pcall(test)
finish(if ok then value else { error = string.sub(tostring(value), 1, 360) })
