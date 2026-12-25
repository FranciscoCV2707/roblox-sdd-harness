-- Only inserted in the disposable Studio test file.
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 or game.GameId ~= 0 then
	return
end
local player = game:GetService("Players").LocalPlayer
local channel = assert(game:GetService("ReplicatedStorage"):WaitForChild("__TICKET__", 40))
local measure = assert(channel:WaitForChild("Measure", 10))
local gui = assert(player:WaitForChild("PlayerGui", 10))
local hud = assert(gui:WaitForChild("CourseHUD", 20))
local frames, elapsed, worst, peak = 0, 0, 0, 0
local sawWin = false
local winScore = 0
local function reading()
	local title = hud:FindFirstChild("Goal", true)
	return hud.Enabled and title and title:IsA("TextLabel") and title.Visible and title.Text or ""
end

local metrics = game:GetService("Stats")
run.RenderStepped:Connect(function(dt)
	frames += 1
	elapsed += dt
	worst = math.max(worst, dt)
	if frames % 30 == 0 then
		peak = math.max(peak, metrics:GetTotalMemoryUsageMb())
	end
	if player:GetAttribute("Won") == true and reading() == "¡Misión completa!" then
		sawWin = true
		winScore = player:GetAttribute("Score")
	end
end)
measure.OnClientInvoke = function()
	local count = 0
	for _, child in gui:GetChildren() do
		if child.Name == "CourseHUD" and child:IsA("ScreenGui") and child.Enabled then
			count += 1
		end
	end
	return {
		hud = count,
		frames = frames,
		fps = frames / elapsed,
		worstFrameMs = worst * 1000,
		memoryMb = peak,
		sawWin = sawWin,
		winScore = winScore,
		round = player:GetAttribute("Round"),
		score = player:GetAttribute("Score"),
		inventory = player:GetAttribute("Inventory"),
		objective = player:GetAttribute("GoalIndex"),
		visible = reading():match("^1/") ~= nil,
	}
end
repeat
	task.wait(0.10)
until frames >= 60 and reading():match("^1/") ~= nil
channel:FireServer()
