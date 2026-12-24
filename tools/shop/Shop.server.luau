--!strict
local Catalog = require(game:GetService("ReplicatedStorage").Shared.ShopCatalog)
local Ledger = require(script.Parent.ShopLedger)
if
	game:GetService("RunService"):IsStudio()
	or not Catalog.Enabled
	or game.GameId ~= Catalog.UniverseId
	or game.GameId <= 0
	or Catalog.ProductId <= 0
	or Catalog.PassId <= 0
then
	return
end

local market = game:GetService("MarketplaceService")
local players = game:GetService("Players")
-- Esta clave es exclusiva del módulo. Nunca sobrescribir desde una copia en memoria.
local store = game:GetService("DataStoreService"):GetDataStore("SupportStars_v1")

local function reflect(player: Player, balance: number)
	local before = player:GetAttribute("SupportStars")
	if type(before) ~= "number" or balance > before then
		player:SetAttribute("SupportStars", balance)
	end
end

market.ProcessReceipt = function(receipt)
	local balance = Ledger.grant(function(key, transform)
		local result = store:UpdateAsync(key, function(old)
			return transform(old), { receipt.PlayerId }, nil
		end)
		return result
	end, receipt, Catalog.ProductId)
	if not balance then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end

	local player = players:GetPlayerByUserId(receipt.PlayerId)
	if player then
		reflect(player, balance)
	end
	return Enum.ProductPurchaseDecision.PurchaseGranted
end

local function refreshPass(player: Player)
	local owns = Ledger.owns(function(uid, pass)
		return market:UserOwnsGamePassAsync(uid, pass)
	end, player.UserId, Catalog.PassId)
	if owns then
		player:SetAttribute("SupporterTitle", true)
	end
end

local function onJoin(player: Player)
	task.spawn(refreshPass, player)
	local ok, balance = pcall(function()
		local row = store:GetAsync(tostring(player.UserId))
		return Ledger.balance(row)
	end)
	if ok then
		reflect(player, balance)
	end
end

market.PromptGamePassPurchaseFinished:Connect(function(player, id, purchased)
	if purchased and id == Catalog.PassId then
		refreshPass(player)
	end
end)
players.PlayerAdded:Connect(onJoin)
for _, player in players:GetPlayers() do
	task.spawn(onJoin, player)
end
