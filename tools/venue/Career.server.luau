--!strict
-- Solo el servidor emite VenueWins. Las victorias tempranas se aplican al terminar la carga.
local players = game:GetService("Players")
local cfg = require(game:GetService("ReplicatedStorage").Shared.Config)
local hooks = require(script.Parent.Hooks)
local started: { [Player]: boolean } = {}
local function enter(player: Player)
	if started[player] then
		return
	end
	started[player] = true
	if not hooks.join(player) or player.Parent ~= players then
		return
	end
	local recorded = 0
	local function flush()
		local wins = tonumber(player:GetAttribute("VenueWins")) or 0
		if not hooks.ready(player) then
			return
		end
		while recorded < wins do
			recorded += 1
			hooks.progress(player, 0, 0, 0, true, cfg.winReward)
		end
		local total = tonumber(player:GetAttribute("TotalWins")) or wins
		local rank = if total >= 15 then 4 elseif total >= 5 then 3 elseif total >= 1 then 2 else 1
		player:SetAttribute("CareerRank", rank)
		player:SetAttribute("CareerNext", ({ 1, 5, 15, 0 })[rank])
	end
	player:GetAttributeChangedSignal("VenueWins"):Connect(flush)
	flush()
end
players.PlayerAdded:Connect(enter)
players.PlayerRemoving:Connect(function(player)
	started[player] = nil
	hooks.leave(player)
end)
for _, player in players:GetPlayers() do
	task.spawn(enter, player)
end
