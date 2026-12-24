--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local Orders = require(script.Parent.Orders)
local Workshop = require(script.Parent.Workshop)

type Session = { order: Orders.State, nextInput: number }
local sessions: { [Player]: Session } = {}
local actions: { [string]: string } = {
	Antena = "Recoger",
	PC = "Procesar",
	Caja = "Entregar",
	Pico = string.format("Comprar por %d monedas", Config.price),
}

local function sync(player: Player, state: Orders.State)
	player:SetAttribute("Balance", state.balance)
	player:SetAttribute("Sales", state.sales)
	player:SetAttribute("ReadyAt", state.readyAt)
	player:SetAttribute("NextStation", state.nextStation)
	player:SetAttribute("HasPico", state.hasPico)
end

local function join(player: Player)
	if sessions[player] == nil then
		local state = Orders.new()
		sessions[player] = { order = state, nextInput = 0 }
		sync(player, state)
	end
end

Players.PlayerAdded:Connect(join)
Players.PlayerRemoving:Connect(function(player)
	sessions[player] = nil
end)
for _, player in ipairs(Players:GetPlayers()) do
	join(player)
end

for name, base in pairs(Workshop.build()) do
	local prompt = Instance.new("ProximityPrompt")
	prompt.ObjectText = name
	prompt.ActionText = actions[name]
	prompt.MaxActivationDistance = Config.reach
	prompt.RequiresLineOfSight = false
	prompt.Parent = base

	prompt.Triggered:Connect(function(player)
		local session = sessions[player]
		local character = player.Character
		local now = workspace:GetServerTimeNow()
		if not session or not character or now < session.nextInput or not prompt.Enabled then
			return
		end
		session.nextInput = now + Config.cooldown
		local root = character:FindFirstChild("HumanoidRootPart")
		local humanoid = character:FindFirstChildOfClass("Humanoid")
		if not root or not root:IsA("BasePart") or not humanoid or humanoid.Health <= 0 then
			return
		end
		local distance = (root.Position - base.Position).Magnitude
		if distance <= Config.reach and Orders.apply(session.order, name, now, Config) then
			sync(player, session.order)
		end
	end)
end
