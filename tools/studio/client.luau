-- Solo se carga en la copia de prueba.
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 then
	return
end

local player = game:GetService("Players").LocalPlayer
local channel = game:GetService("ReplicatedStorage"):WaitForChild("HarnessTelemetry", 40)
if not channel then
	return
end
local measure = channel:WaitForChild("Measure", 10)
if not measure then
	return
end

local remote
local view
local sequence = 0
local function faro(action)
	if not remote then
		assert(player:WaitForChild("PlayerGui", 10):WaitForChild("HarnessUI", 10), "Sin interfaz de Faro")
		remote = assert(game:GetService("ReplicatedStorage"):WaitForChild("HarnessGame", 10))
		remote.OnClientEvent:Connect(function(data)
			view = data
			sequence += 1
		end)
	end
	task.wait(0.15)
	local before = sequence
	if action == "sync" then
		remote:FireServer(action)
	else
		assert(view, "Sin estado de partida")
		remote:FireServer(action, view.id, if action == "hint" then view.symbol else view.hint)
	end
	local limit = os.clock() + 4
	repeat
		task.wait()
	until sequence > before or os.clock() > limit
	assert(sequence > before, "El servidor no respondió")
	return view
end

measure.OnClientInvoke = function(options)
	if options and options.faro then
		return faro(options.faro)
	end
	local total = 0
	local worst = 0
	for _ = 1, 60 do
		local delta = run.RenderStepped:Wait()
		total += delta
		worst = math.max(worst, delta)
	end
	local sample = {
		frames = 60,
		fps = 60 / total,
		worstFrameMs = worst * 1000,
		memoryMb = game:GetService("Stats"):GetTotalMemoryUsageMb(),
	}
	if options then
		local count = 0
		for _, gui in player.PlayerGui:GetChildren() do
			if gui:IsA("ScreenGui") and gui.Name == options.gui and gui.Enabled then
				count += 1
			end
		end
		sample.hud = count
		for key, name in options.attributes do
			sample[key] = player:GetAttribute(name)
		end
	end
	return sample
end
channel:FireServer()
