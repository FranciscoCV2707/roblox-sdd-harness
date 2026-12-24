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

measure.OnClientInvoke = function(options)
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
