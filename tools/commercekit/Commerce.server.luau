--!strict
local offers = require(game:GetService("ReplicatedStorage").Shared.Offers)
local Receipt = require(script.Parent.Receipt)
local Players = game:GetService("Players")
if
	game:GetService("RunService"):IsStudio()
	or not offers.enabled
	or game.GameId <= 0
	or game.GameId ~= offers.universe
then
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
