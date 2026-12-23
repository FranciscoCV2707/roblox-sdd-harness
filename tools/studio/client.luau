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

measure.OnClientInvoke = function()
	local total = 0
	local worst = 0
	for _ = 1, 60 do
		local delta = run.RenderStepped:Wait()
		total += delta
		worst = math.max(worst, delta)
	end
	local hud = 0
	for _, gui in player.PlayerGui:GetChildren() do
		if gui:IsA("ScreenGui") and gui.Name == "Turno" and gui.Enabled then
			hud += 1
		end
	end
	return {
		frames = 60,
		fps = 60 / total,
		worstFrameMs = worst * 1000,
		memoryMb = game:GetService("Stats"):GetTotalMemoryUsageMb(),
		hud = hud,
		stage = player:GetAttribute("NextStation"),
		balance = player:GetAttribute("Balance"),
		sales = player:GetAttribute("Sales"),
	}
end
channel:FireServer()
