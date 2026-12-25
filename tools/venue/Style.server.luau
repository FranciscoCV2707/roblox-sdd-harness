--!strict
-- Dos estilos de estela por catálogo. La propiedad se comprueba en Commerce.server.
local players = game:GetService("Players")
local cfg = require(game:GetService("ReplicatedStorage").Shared.Config)
local offers = require(game:GetService("ReplicatedStorage").Shared.Offers)
local function refresh(player: Player)
	local body = player.Character
	local root = if body then body:FindFirstChild("HumanoidRootPart") else nil
	if not root then
		return
	end
	for _, key in { "StyleRibbon", "RibbonTip", "RibbonBase" } do
		local item = root:FindFirstChild(key)
		if item then
			item:Destroy()
		end
	end
	local key = player:GetAttribute("EquippedTitle")
	for index, offer in offers.passes do
		if key ~= offer.key or player:GetAttribute("HasPass_" .. offer.key) ~= true then
			continue
		end
		local top = Instance.new("Attachment")
		top.Name, top.Position, top.Parent = "RibbonTip", Vector3.new(0, 0.8, 0.52), root
		local foot = Instance.new("Attachment")
		foot.Name, foot.Position, foot.Parent = "RibbonBase", Vector3.new(0, -0.23, 0.52), root
		local trail = Instance.new("Trail")
		trail.Name = "StyleRibbon"
		trail.Attachment0, trail.Attachment1 = top, foot
		trail.LightEmission = 0.65
		trail.Lifetime = 0.35
		trail.MinLength = 0.09
		trail.WidthScale = NumberSequence.new(1, 0)
		trail.Transparency = NumberSequence.new(0.58, 1)
		local primary = Color3.fromHex(cfg.palette.accent)
		local second = Color3.fromHex(cfg.palette.secondary)
		trail.Color = if index % 2 == 1
			then ColorSequence.new(primary, second)
			else ColorSequence.new(second, primary)
		trail.Parent = root
		break
	end
end
local function watch(player: Player)
	player:GetAttributeChangedSignal("EquippedTitle"):Connect(function()
		refresh(player)
	end)
	player.CharacterAdded:Connect(function(character)
		character:WaitForChild("HumanoidRootPart", 8)
		if player.Character == character then
			refresh(player)
		end
	end)
	refresh(player)
end
players.PlayerAdded:Connect(watch)
for _, player in players:GetPlayers() do
	watch(player)
end
