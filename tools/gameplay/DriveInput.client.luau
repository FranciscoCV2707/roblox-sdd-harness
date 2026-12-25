--!strict
local event = game:GetService("ReplicatedStorage"):WaitForChild("HarnessPilot", 30)
if not event or not event:IsA("RemoteEvent") then
	return
end
local input = event :: RemoteEvent
local player = game:GetService("Players").LocalPlayer
local hud = Instance.new("ScreenGui")
hud.Name = "PilotHUD"
hud.ResetOnSpawn, hud.Enabled = false, false
hud.Parent = player:WaitForChild("PlayerGui")
local line = Instance.new("TextLabel")
line.AnchorPoint = Vector2.new(0.5, 1)
line.Position = UDim2.fromScale(0.5, 0.86)
line.Size = UDim2.fromScale(0.58, 0.085)
line.Font = Enum.Font.GothamBold
line.BackgroundColor3 = Color3.fromRGB(18, 31, 46)
line.TextColor3 = Color3.fromRGB(230, 248, 241)
line.TextScaled = true
line.Parent = hud
Instance.new("UISizeConstraint", line).MaxSize = Vector2.new(390, 34)
Instance.new("UITextSizeConstraint", line).MaxTextSize = 16
Instance.new("UICorner", line)
local elapsed = 0
local listener = game:GetService("RunService").Heartbeat:Connect(function(dt)
	elapsed += dt
	if elapsed < 0.08 then
		return
	end
	elapsed = 0
	local avatar = player.Character
	local human = avatar and avatar:FindFirstChildOfClass("Humanoid")
	local seat = human and human.SeatPart
	if seat and seat:IsA("VehicleSeat") and seat.Name == "SkimmerSeat" and input.Parent then
		input:FireServer(seat, seat.ThrottleFloat, seat.SteerFloat)
		line.Text = string.format(
			"Arco %d de 3   ·   Vueltas %d   ·   Salta para bajar",
			tonumber(player:GetAttribute("DriveGate")) or 1,
			tonumber(player:GetAttribute("DriveLaps")) or 0
		)
		hud.Enabled = true
	else
		hud.Enabled = false
	end
end)
script.Destroying:Connect(function()
	listener:Disconnect()
	hud:Destroy()
end)
