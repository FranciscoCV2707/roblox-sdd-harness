--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local player = Players.LocalPlayer
local hints: { [string]: string } = {
	Antena = "1 · Recoge el pedido en la antena",
	PC = "2 · Lleva el pedido a la PC",
	Caja = string.format("3 · Entrega en la caja (+%d)", Config.payment),
	Pico = string.format("4 · Compra a Pico por %d monedas", Config.price),
	Fin = "¡Pico está despierto! Fin de la demo.",
}

local gui = Instance.new("ScreenGui")
gui.Name = "Turno"
gui.ResetOnSpawn = false
gui.Parent = player:WaitForChild("PlayerGui")

local panel = Instance.new("Frame")
panel.AnchorPoint = Vector2.new(0.5, 0)
panel.Position = UDim2.new(0.5, 0, 0, 6)
panel.Size = UDim2.new(0.94, 0, 0, 67)
panel.BackgroundColor3 = Color3.fromRGB(26, 42, 63)
panel.BorderSizePixel = 0
panel.Parent = gui
Instance.new("UICorner").Parent = panel
local cap = Instance.new("UISizeConstraint")
cap.MaxSize = Vector2.new(440, 67)
cap.Parent = panel

local function line(offset: number, color: Color3, size: number): TextLabel
	local label = Instance.new("TextLabel")
	label.Position = UDim2.fromOffset(10, offset)
	label.Size = UDim2.new(1, -20, 0, 26)
	label.BackgroundTransparency = 1
	label.TextColor3 = color
	label.Font = Enum.Font.GothamBold
	label.TextScaled = true
	label.Parent = panel
	local scale = Instance.new("UITextSizeConstraint")
	scale.MaxTextSize = size
	scale.Parent = label
	return label
end

local status = line(6, Color3.fromRGB(245, 225, 182), 15)
local goal = line(34, Color3.fromRGB(94, 246, 179), 19)

local function numberAttribute(key: string): number
	local value = player:GetAttribute(key)
	return type(value) == "number" and value or 0
end

local function render()
	local balance = numberAttribute("Balance")
	local sales = numberAttribute("Sales")
	status.Text = string.format("Solo esta sesión   ·   Saldo %d   ·   Ventas %d", balance, sales)
	local name = player:GetAttribute("NextStation")
	local station = type(name) == "string" and name or ""
	local ready = numberAttribute("ReadyAt")
	if station == "Caja" and ready > workspace:GetServerTimeNow() then
		goal.Text = "Procesando en la PC… Acércate a la caja."
	else
		goal.Text = hints[station] or "Abriendo el ciber…"
	end
end

for _, key in ipairs({ "Balance", "Sales", "NextStation" }) do
	player:GetAttributeChangedSignal(key):Connect(render)
end
local function renderOnReady()
	render()
	local remaining = (numberAttribute("ReadyAt")) - workspace:GetServerTimeNow()
	if remaining > 0 then
		task.delay(remaining + 0.1, render)
	end
end
player:GetAttributeChangedSignal("ReadyAt"):Connect(renderOnReady)
renderOnReady()
