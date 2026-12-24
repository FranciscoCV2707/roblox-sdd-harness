--!strict
local Catalog = require(game:GetService("ReplicatedStorage").Shared.ShopCatalog)
local preview = game:GetService("RunService"):IsStudio()
if
	not preview
	and (
		not Catalog.Enabled
		or game.GameId ~= Catalog.UniverseId
		or game.GameId <= 0
		or Catalog.ProductId <= 0
		or Catalog.PassId <= 0
	)
then
	return
end

local player = game:GetService("Players").LocalPlayer
local market = game:GetService("MarketplaceService")
local gui = Instance.new("ScreenGui")
gui.Name = "SupportShop"
gui.ResetOnSpawn = false
gui.Parent = player:WaitForChild("PlayerGui")

local function button(y: number, text: string): TextButton
	local b = Instance.new("TextButton")
	b.Text = text
	b.Name = "SupportButton" .. y
	b.AnchorPoint = Vector2.new(1, 1)
	b.Position = UDim2.new(1, -12, 1, -y)
	b.Size = UDim2.fromOffset(244, 46)
	b.TextSize = 15
	b.TextWrapped = true
	b.BackgroundColor3 = Color3.fromRGB(31, 44, 76)
	b.TextColor3 = Color3.fromRGB(255, 255, 255)
	b.Parent = gui
	return b
end

local toggle = button(12, "Tienda")
local stars = button(62, "Cargando producto")
local title = button(112, "Cargando pase")
local mockStars = 0
local mockTitle = false

local function refresh()
	local balance = if preview then mockStars else player:GetAttribute("SupportStars")
	local owns = if preview then mockTitle else player:GetAttribute("SupporterTitle") == true
	toggle.Text = (if preview then "Prueba" else "Tienda")
		.. (if owns then " · Mecenas" else "")
		.. " · "
		.. tostring(balance or "…")
		.. " estrellas"
	title.Interactable = not owns and title:GetAttribute("Available") == true
	if owns then
		title.Text = "Título Mecenas adquirido"
	end
end

local function offer(b: TextButton, label: string, id: number, pass: boolean)
	b.Interactable = false
	if preview then
		b.Text = label .. " · Simular sin Robux"
		b:SetAttribute("Available", true)
	else
		local ok, info = pcall(function()
			return market:GetProductInfoAsync(
				id,
				if pass then Enum.InfoType.GamePass else Enum.InfoType.Product
			)
		end)
		if
			not ok
			or not info
			or not info.IsForSale
			or type(info.PriceInRobux) ~= "number"
			or info.PriceInRobux <= 0
		then
			b.Text = label .. " · No disponible"
			return
		end
		b.Text = label .. " · " .. tostring(info.PriceInRobux) .. " Robux"
		b:SetAttribute("Available", true)
	end
	b.Interactable = true
	b.Activated:Connect(function()
		if not b.Interactable then
			return
		end
		if preview then
			if pass then
				mockTitle = true
			else
				mockStars += 5
			end
			refresh()
		elseif pass then
			market:PromptGamePassPurchase(player, id)
		else
			market:PromptProductPurchase(player, id)
		end
	end)
	refresh()
end

stars.Visible = false
title.Visible = false
stars.Interactable = false
title.Interactable = false
toggle.Activated:Connect(function()
	stars.Visible = not stars.Visible
	title.Visible = stars.Visible
end)
player:GetAttributeChangedSignal("SupportStars"):Connect(refresh)
player:GetAttributeChangedSignal("SupporterTitle"):Connect(refresh)
refresh()
task.spawn(offer, stars, "5 estrellas", Catalog.ProductId, false)
task.spawn(offer, title, "Título Mecenas", Catalog.PassId, true)
