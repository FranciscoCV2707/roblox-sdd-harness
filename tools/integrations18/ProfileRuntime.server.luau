--!strict
local Players = game:GetService("Players")
local ProfileStore = require(game:GetService("ServerScriptService").Packages.ProfileStore)
local ProfileSession = require(script.Parent.ProfileSession)
local config: any = require(game:GetService("ReplicatedStorage").Shared.Config)

local live = false
local key = "HARNESS_GAME_ID"
local venue = config.venue ~= nil
local sessions = ProfileSession.new(ProfileStore, Players, {
	key = key,
	live = live,
	studio = game:GetService("RunService"):IsStudio(),
	universe = game.GameId,
	winsAttribute = if venue then "VenueWins" else "HarnessCampaignWins",
	score = function(player: Player): number?
		if venue then
			local room = workspace:FindFirstChild("Venue")
			return if room then tonumber(room:GetAttribute("Score")) else nil
		end
		return tonumber(player:GetAttribute("HarnessCampaignBest"))
	end,
	now = os.clock,
})

Players.PlayerAdded:Connect(sessions.join)
Players.PlayerRemoving:Connect(sessions.leave)
game:BindToClose(sessions.close)
for _, player in Players:GetPlayers() do
	task.spawn(sessions.join, player)
end
