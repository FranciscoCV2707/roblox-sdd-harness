--!strict
local offers = require(game:GetService("ReplicatedStorage").Shared.Offers)
local Receipt = require(script.Parent.Receipt)
local Players = game:GetService("Players")
local preview = game:GetService("RunService"):IsStudio()
if not preview and (not offers.enabled or game.GameId <= 0 or game.GameId ~= offers.universe) then
	return
end
local journal: any = require(script.Parent.Hooks)
local equip = Instance.new("RemoteEvent")
equip.Name = "SelectSupportTitle"
equip.Parent = game:GetService("ReplicatedStorage")
local last: { [Player]: number } = {}
local function selected(player: Player, key: unknown)
	return Receipt.title(offers.passes, key, function(name)
		return player:GetAttribute("HasPass_" .. name) == true
	end)
end
local function draw(player: Player)
	local pass = selected(player, player:GetAttribute("PreferredTitle"))
	player:SetAttribute("EquippedTitle", if pass then pass.key else "")
	local character = player.Character
	local head = character and character:FindFirstChild("Head")
	if not head or not head:IsA("BasePart") then
		return
	end
	local old = head:FindFirstChild("SupportTitle")
	if old then
		old:Destroy()
	end
	if not pass then
		return
	end
	local tag = Instance.new("BillboardGui")
	tag.Name = "SupportTitle"
	tag.Size = UDim2.fromOffset(170, 26)
	tag.StudsOffsetWorldSpace = Vector3.new(0, 2.7, 0)
	tag.MaxDistance = 45
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.Text = pass.label
	label.Font = Enum.Font.GothamBold
	label.TextColor3 = Color3.fromRGB(255, 224, 139)
	label.BackgroundColor3 = Color3.fromRGB(24, 35, 47)
	label.BackgroundTransparency = 0.18
	label.TextSize = 14
	label.TextTruncate = Enum.TextTruncate.AtEnd
	label.Parent = tag
	Instance.new("UICorner", label)
	tag.Parent = head
end
local function watch(player: Player)
	player:GetAttributeChangedSignal("PreferredTitle"):Connect(function()
		draw(player)
	end)
	for _, pass in offers.passes do
		player:GetAttributeChangedSignal("HasPass_" .. pass.key):Connect(function()
			if player:GetAttribute("PreferredTitle") == pass.key then
				draw(player)
			end
		end)
	end
	player.CharacterAdded:Connect(function(character)
		character:WaitForChild("Head", 10)
		if player.Parent == Players and player.Character == character then
			draw(player)
		end
	end)
	draw(player)
end
Players.PlayerAdded:Connect(watch)
for _, player in Players:GetPlayers() do
	watch(player)
end
Players.PlayerRemoving:Connect(function(player)
	last[player] = nil
end)
equip.OnServerEvent:Connect(function(player: Player, key: unknown)
	local now = os.clock()
	if player.Parent ~= Players or now < (last[player] or 0) or not journal.ready(player) then
		return
	end
	last[player] = now + 0.35
	local pass = Receipt.title(offers.passes, key, function(name)
		return preview or player:GetAttribute("HasPass_" .. name) == true
	end)
	if not pass then
		return
	end
	if preview then
		player:SetAttribute("HasPass_" .. pass.key, true)
	end
	local title = if player:GetAttribute("EquippedTitle") == pass.key then "" else pass.key
	if journal.memory ~= nil then
		journal.update(player, { title = title })
	end
	player:SetAttribute("PreferredTitle", title)
end)
if preview then
	return
end
local granted = Instance.new("BindableEvent")
granted.Name = "CommerceGranted"
granted.Parent = script.Parent
local market = game:GetService("MarketplaceService")
local store = game:GetService("DataStoreService"):GetDataStore("SupportStars_v1")
local function reflect(player: Player, value: number, count: number)
	local prior = player:GetAttribute("SupportStars")
	if type(prior) ~= "number" or prior < value then
		player:SetAttribute("SupportStars", value)
		-- Reserva para recibos ya emitidos mientras el titular migra el historial.
		player:SetAttribute("CanSupport", count < Receipt.MAX - 100)
		if count >= Receipt.MAX - 100 then
			warn("Tienda en pausa. Se requiere migrar los recibos.")
		end
	end
end
local function refresh(player: Player, id: number, purchase: boolean)
	for _, pass in offers.passes do
		if id ~= 0 and id ~= pass.id then
			continue
		end
		local ok, owns = pcall(function()
			return market:UserOwnsGamePassAsync(player.UserId, pass.id)
		end)
		if not ok or player.Parent ~= Players then
			continue
		end
		local attribute = "HasPass_" .. pass.key
		local prior = player:GetAttribute(attribute)
		player:SetAttribute(attribute, owns)
		if purchase and owns and prior ~= true then
			granted:Fire(player, "pass", pass.key, 1)
		end
	end
end
market.ProcessReceipt = function(ticket)
	for _, product in offers.products do
		if ticket.ProductId ~= product.id then
			continue
		end
		local stars, fresh, count = Receipt.grant(function(key, transform)
			local updated = store:UpdateAsync(key, function(old)
				return transform(old), { ticket.PlayerId }, nil
			end)
			return updated
		end, ticket, product, game:GetService("HttpService"):GenerateGUID(false))
		if stars and count then
			local player = Players:GetPlayerByUserId(ticket.PlayerId)
			if player then
				reflect(player, stars, count)
				if fresh then
					granted:Fire(player, "product", product.key, product.amount)
				end
			end
			return Enum.ProductPurchaseDecision.PurchaseGranted
		end
	end
	return Enum.ProductPurchaseDecision.NotProcessedYet
end
market.PromptGamePassPurchaseFinished:Connect(function(player, id, purchased)
	if purchased then
		refresh(player, id, true)
	end
end)
local function join(player: Player)
	task.spawn(refresh, player, 0, false)
	local ok, row = pcall(function()
		local saved = store:GetAsync(tostring(player.UserId))
		return Receipt.read(saved)
	end)
	if ok and player.Parent == Players then
		reflect(player, row.stars, row.count)
	end
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do
	task.spawn(join, player)
end
