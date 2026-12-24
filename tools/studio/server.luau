-- Se inserta exclusivamente en una copia local de QA. El nombre incluye el ID de la prueba.
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 then
	return
end
local service = game:GetService("StudioTestService")
if service:GetTestArgs() ~= script.Name then
	return
end

local players = game:GetService("Players")
local done = false
local function finish(report)
	if done then
		return
	end
	done = true
	report.ticket = script.Name
	service:EndTest(game:GetService("HttpService"):JSONEncode(report))
end

task.delay(90, function()
	finish({ error = "Tiempo agotado al esperar a dos clientes o medirlos" })
end)

local function character(p)
	local model = p.Character or p.CharacterAdded:Wait()
	return assert(model:WaitForChild("HumanoidRootPart", 10), "Falta HumanoidRootPart")
end

local function test()
	local channel = Instance.new("RemoteEvent")
	channel.Name = "HarnessTelemetry"
	local measure = Instance.new("RemoteFunction")
	measure.Name = "Measure"
	measure.Parent = channel
	local ready = {}
	channel.OnServerEvent:Connect(function(p)
		ready[p] = true
	end)
	channel.Parent = game:GetService("ReplicatedStorage")
	local a, b
	repeat
		task.wait(0.1)
		local list = players:GetPlayers()
		a, b = list[1], list[2]
	until a and b and ready[a] and ready[b]
	local report = { players = #players:GetPlayers() }
	local options
	local scenario = script:FindFirstChild("Scenario")
	if script.Name:sub(1, 5) == "Faro_" then
		assert(scenario, "Falta el módulo de Faro")
		options = require(scenario)(a, b, measure, report)
	elseif script.Name:sub(1, 5) == "Pico_" then
		character(a)
		character(b)
		assert(scenario, "Falta el módulo de QA")
		options = require(scenario)(a, measure, report, character)
	elseif script.Name:sub(1, 7) == "Custom_" then
		assert(scenario, "Falta el módulo de QA")
		report.checks = require(scenario)(a, b)
	elseif script.Name:sub(1, 5) == "Base_" then
		character(a)
		character(b)
		local previous = a.Character
		a:LoadCharacterAsync()
		local root = character(a)
		report.respawned = a.Character ~= previous
		task.wait(0.5)
		local pad = assert(workspace:FindFirstChild("Start"), "Falta la plataforma")
		local pos = pad.CFrame:PointToObjectSpace(root.Position)
		report.onPad = math.abs(pos.X) <= pad.Size.X / 2
			and math.abs(pos.Z) <= pad.Size.Z / 2
			and pos.Y > 0
			and pos.Y < 10
	end
	report.clients = { measure:InvokeClient(a, options), measure:InvokeClient(b, options) }
	assert(a.Parent == players and b.Parent == players, "Se desconectó un cliente")
	return report
end

local success, value = pcall(test)
if success then
	finish(value)
else
	finish({ error = tostring(value):sub(1, 400) })
end
