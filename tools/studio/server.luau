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
	character(a)
	character(b)
	local report = { players = #players:GetPlayers() }

	local function action(name)
		task.wait(0.35)
		local handle = assert(game.ServerStorage:FindFirstChild("QA_" .. name), "Falta " .. name)
		local target = assert(handle:FindFirstChild("Station"), "Falta estación").Value
		character(a).CFrame = target.CFrame * CFrame.new(0, 1.8, 3.3)
		handle:Invoke(a)
	end

	local pico = script.Name:sub(1, 5) == "Pico_"
	if pico then
		action("Antena")
		assert(a:GetAttribute("NextStation") == "PC", "La antena no aceptó el pedido")
	end
	local previous = a.Character
	a:LoadCharacterAsync()
	local root = character(a)
	report.respawned = a.Character ~= previous
	task.wait(0.5)
	if pico then
		local resumed = measure:InvokeClient(a)
		report.resumedStage = resumed.stage
		report.hudAfterRespawn = resumed.hud
		local duplicates = 0
		for i = 1, 3 do
			if i > 1 then
				action("Antena")
			end
			action("PC")
			local readyAt = a:GetAttribute("ReadyAt")
			assert(a:GetAttribute("NextStation") == "Caja" and readyAt > 0, "Error de PC")
			task.wait(math.max(0, readyAt - workspace:GetServerTimeNow()))
			action("Caja")
			local balance = a:GetAttribute("Balance")
			assert(balance == i * 10, "Saldo incorrecto")
			action("Caja")
			if a:GetAttribute("Balance") ~= balance then
				duplicates += 1
			end
		end
		action("Pico")
		report.duplicateCredits = duplicates
		report.purchased = a:GetAttribute("HasPico")
	elseif script.Name:sub(1, 5) == "Base_" then
		local pad = assert(workspace:FindFirstChild("Start"), "Falta la plataforma")
		local pos = pad.CFrame:PointToObjectSpace(root.Position)
		report.onPad = math.abs(pos.X) <= pad.Size.X / 2
			and math.abs(pos.Z) <= pad.Size.Z / 2
			and pos.Y > 0
			and pos.Y < 10
	end
	report.clients = { measure:InvokeClient(a), measure:InvokeClient(b) }
	assert(a.Parent == players and b.Parent == players, "Se desconectó un cliente")
	return report
end

local success, value = pcall(test)
if success then
	finish(value)
else
	finish({ error = tostring(value):sub(1, 400) })
end
