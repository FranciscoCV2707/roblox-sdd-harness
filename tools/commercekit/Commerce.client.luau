--!strict
game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Offers")
local offers = require(game:GetService("ReplicatedStorage").Shared.Offers)
local market = game:GetService("MarketplaceService")
local player = game:GetService("Players").LocalPlayer
local preview = game:GetService("RunService"):IsStudio()
if not preview and (not offers.enabled or offers.universe ~= game.GameId or game.GameId <= 0) then
	return
end
local equip = game:GetService("ReplicatedStorage"):WaitForChild("SelectSupportTitle", 10)
if not equip or not equip:IsA("RemoteEvent") then
	return
end
local titleRequest = equip :: RemoteEvent
local gui = Instance.new("ScreenGui")
gui.Name = "Support"
gui.ResetOnSpawn = false
gui.DisplayOrder = 5
gui.Parent = player:WaitForChild("PlayerGui")
local function corners(container: GuiObject)
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 10)
	corner.Parent = container
end
local function button(parent: Instance): TextButton
	local b = Instance.new("TextButton")
	b.Size = UDim2.new(1, -10, 0, 52)
	b.BackgroundColor3 = Color3.fromRGB(22, 40, 53)
	b.TextColor3 = Color3.fromRGB(228, 245, 239)
	b.Font = Enum.Font.GothamMedium
	b.TextSize = 14
	b.TextWrapped = true
	corners(b)
	b.Parent = parent
	return b
end
local toggle = button(gui)
toggle.TextScaled = true
Instance.new("UITextSizeConstraint", toggle).MaxTextSize = 15
toggle.Position = UDim2.new(1, -12, 0.45, 0)
toggle.AnchorPoint = Vector2.new(1, 0.5)
toggle.Size = UDim2.fromOffset(151, 46)
local frame = Instance.new("ScrollingFrame")
frame.AnchorPoint = Vector2.new(1, 0.5)
frame.Position = UDim2.new(1, -10, 0.58, 0)
frame.Size = UDim2.new(0.88, 0, 0.51, 0)
frame.BackgroundColor3 = Color3.fromRGB(14, 28, 39)
frame.CanvasSize = UDim2.new()
frame.AutomaticCanvasSize = Enum.AutomaticSize.Y
frame.ScrollBarThickness = 5
frame.Visible = false
frame.Parent = gui
local max = Instance.new("UISizeConstraint")
max.MaxSize = Vector2.new(330, 375)
max.Parent = frame
local list = Instance.new("UIListLayout")
list.Padding = UDim.new(0, 6)
list.SortOrder = Enum.SortOrder.LayoutOrder
list.Parent = frame
local mockStars = 0
local titles: { [string]: boolean } = {}
local function refresh()
	local qty = if preview then mockStars else player:GetAttribute("SupportStars")
	local badges = {}
	for _, pass in offers.passes do
		if titles[pass.key] or player:GetAttribute("HasPass_" .. pass.key) == true then
			table.insert(badges, pass.label)
		end
	end
	local title = if #badges == 0
		then ""
		else "\n" .. badges[1] .. (if #badges > 1 then " +" .. (#badges - 1) else "")
	toggle.Text = (if preview then "Ensayo" else "Apoyo") .. "  ·  ★ " .. tostring(qty or "…") .. title
end
toggle.Activated:Connect(function()
	frame.Visible = not frame.Visible
	toggle.Position = if frame.Visible then UDim2.new(1, -12, 0.22, 0) else UDim2.new(1, -12, 0.45, 0)
end)
player:GetAttributeChangedSignal("SupportStars"):Connect(refresh)
refresh()
local function render(offer: any, pass: boolean, index: number)
	local b = button(frame)
	b.LayoutOrder = index
	local suffix = if pass then " · título" else " · +" .. offer.amount .. " ★"
	local label = offer.label .. suffix
	local attr = "HasPass_" .. offer.key
	local simulation = false
	local quoted: number? = nil
	local function update()
		local owned = pass and (simulation or player:GetAttribute(attr) == true)
		local known = if pass
			then player:GetAttribute(attr) ~= nil
			else player:GetAttribute("CanSupport") == true
		b.Interactable = owned or preview or (known and quoted ~= nil)
		local price = if preview
			then "Simular sin Robux"
			elseif not known then "Sin confirmar"
			elseif quoted then tostring(quoted) .. " Robux"
			else "No disponible"
		local worn = player:GetAttribute("EquippedTitle") == offer.key
		b.Text = label
			.. "\n"
			.. (if owned then (if worn then "Quitar título" else "Equipar título") else price)
	end
	local function price()
		local ok, info = pcall(function()
			return market:GetProductInfoAsync(
				offer.id,
				if pass then Enum.InfoType.GamePass else Enum.InfoType.Product
			)
		end)
		quoted = if ok
				and info
				and info.IsForSale
				and type(info.PriceInRobux) == "number"
				and info.PriceInRobux > 0
			then info.PriceInRobux
			else nil
		update()
	end
	b.Activated:Connect(function()
		if not b.Interactable then
			return
		end
		if pass and (simulation or player:GetAttribute(attr) == true) then
			titleRequest:FireServer(offer.key)
			return
		end
		if preview then
			if pass then
				simulation = true
				titles[offer.key] = true
				titleRequest:FireServer(offer.key)
			else
				mockStars += offer.amount
			end
			refresh()
			update()
			return
		end
		local before = quoted
		b.Interactable = false
		price()
		if
			before ~= quoted
			or not quoted
			or not b.Interactable
			or not frame.Visible
			or (pass and player:GetAttribute(attr) == true)
		then
			return
		end
		if pass then
			market:PromptGamePassPurchase(player, offer.id)
		else
			market:PromptProductPurchase(player, offer.id)
		end
	end)
	if pass then
		player:GetAttributeChangedSignal("EquippedTitle"):Connect(update)
		player:GetAttributeChangedSignal(attr):Connect(update)
		player:GetAttributeChangedSignal(attr):Connect(refresh)
	else
		player:GetAttributeChangedSignal("CanSupport"):Connect(update)
	end
	update()
	if not preview then
		task.spawn(price)
	end
end
for i, product in offers.products do
	render(product, false, i)
end
for i, pass in offers.passes do
	render(pass, true, #offers.products + i)
end
