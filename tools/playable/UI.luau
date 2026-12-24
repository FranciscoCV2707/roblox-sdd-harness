--!strict
local Players = game:GetService("Players")
local GuiService = game:GetService("GuiService")
local input = game:GetService("UserInputService")
local UI = {}
local layer = Instance.new("ScreenGui")
layer.Name = "HarnessUI"
layer.ResetOnSpawn = false
layer.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
UI.layer = layer
UI.ink = Color3.fromRGB(14, 33, 49)
UI.paper = Color3.fromRGB(235, 250, 244)
UI.pine = Color3.fromRGB(28, 84, 91)
UI.gold = Color3.fromRGB(252, 201, 106)

function UI.box(item: GuiObject, x: number, y: number, w: number, h: number)
	item.Position = UDim2.fromScale(x, y)
	item.Size = UDim2.fromScale(w, h)
	item.BackgroundColor3 = UI.ink
	item.BorderSizePixel = 0
	local corners = Instance.new("UICorner")
	corners.CornerRadius = UDim.new(0.18, 0)
	corners.Parent = item
	item.Parent = layer
end

function UI.label(text: string, x: number, y: number, w: number, h: number): TextLabel
	local item = Instance.new("TextLabel")
	UI.box(item, x, y, w, h)
	item.TextColor3 = UI.paper
	item.Font = Enum.Font.GothamBold
	item.TextScaled = true
	item.Text = text
	local cap = Instance.new("UITextSizeConstraint")
	cap.MaxTextSize = 24
	cap.Parent = item
	return item
end

function UI.button(text: string, x: number, y: number, w: number, h: number, action: () -> ()): TextButton
	local item = Instance.new("TextButton")
	UI.box(item, x, y, w, h)
	item.TextColor3 = UI.paper
	item.BackgroundColor3 = UI.pine
	item.Font = Enum.Font.GothamBold
	item.TextScaled = true
	item.Text = text
	item.Activated:Connect(function()
		action()
	end)
	local cap = Instance.new("UITextSizeConstraint")
	cap.MaxTextSize = 21
	cap.Parent = item
	return item
end

function UI.focus(item: TextButton)
	if input.GamepadEnabled and not GuiService.SelectedObject then
		GuiService.SelectedObject = item
	end
end

return UI
