-- Sustituye servicios y transporte para probar el controlador y el escenario reales.
local r = require("@lune/roblox")
local Vector3, Color3, Enum, Instance, CFrame = r.Vector3, r.Color3, r.Enum, r.Instance, r.CFrame
local world = Instance.new("Folder")
local clock = 1
local os = {
	clock = function()
		return clock
	end,
}
local task = {
	wait = function(dt)
		clock += dt or 0.01
	end,
}
local function signal()
	local listeners = {}
	return {
		Connect = function(_, callback)
			table.insert(listeners, callback)
		end,
		Fire = function(_, ...)
			for _, callback in listeners do
				callback(...)
			end
		end,
	}
end
local voices, views = {}, {}
local players = { PlayerAdded = signal(), PlayerRemoving = signal() }
local occupied = {}
function players:GetPlayers()
	return occupied
end
function players:GetPlayerByUserId(id)
	for _, player in occupied do
		if player.UserId == id then
			return player
		end
	end
end
local relay = { OnServerEvent = signal() }
function relay:FireClient(player, view)
	views[player] = view
	voices[player].OnClientEvent:Fire(view)
end
local running = { Heartbeat = signal() }
local game = {
	GetService = function(_, key)
		if key == "Players" then
			return players
		end
		return running
	end,
}
local workspace = {
	SetAttribute = function(_, k, v)
		world:SetAttribute(k, v)
	end,
	GetServerTimeNow = function()
		return clock
	end,
	FindFirstChild = function(_, k)
		return world:FindFirstChild(k)
	end,
}
local Spawn = require("./Spawn")
-- WORLD
function World.open(name)
	world:SetAttribute("HarnessScenario", name)
	return relay
end
-- LIMIT
local function client(player)
	local channel = { OnClientEvent = signal() }
	voices[player] = channel
	function channel:FireServer(...)
		relay.OnServerEvent:Fire(player, ...)
	end
	local game = {
		GetService = function()
			return {
				WaitForChild = function()
					return channel
				end,
			}
		end,
	}
	-- CLIENT
	return faro
end
local function add(id)
	local player = {
		UserId = id,
		CharacterAdded = signal(),
		WaitForChild = function(self)
			return self
		end,
	}
	player.faro = client(player)
	table.insert(occupied, player)
	players.PlayerAdded:Fire(player)
	return player
end
local function server()
	-- SERVER
end
local function scenario()
	-- SCENARIO
end

server()
assert(
	world:GetAttribute("HarnessReady") and world:GetAttribute("HarnessScenario") == "cooperativo",
	"Arranque"
)
local a, b = add(-1), add(-2)
local measure = {
	InvokeClient = function(_, p, t)
		return p.faro(t.faro)
	end,
}
local function play()
	local report = {}
	local hud = scenario()(a, b, measure, report)
	assert(
		report.victory and report.firstWaits and report.replay and hud.gui == "HarnessUI",
		"Victoria y revancha"
	)
end
for _ = 1, rounds do
	play()
end
local old = views[a].id
players.PlayerRemoving:Fire(b)
table.remove(occupied, 2)
assert(not views[a].ready and views[a].score == 0, "No volvió al inicio")
b = add(-3)
assert(views[a].ready and views[b].slot == 2 and views[b].score == 0, "No llegó reemplazo")
task.wait(0.1)
voices[a]:FireServer("hint", old, 2)
assert(views[b].hint == nil, "Pista antigua")
play()
local parts, lights = 0, 0
for _, obj in world:GetDescendants() do
	if obj:IsA("BasePart") then
		parts += 1
	elseif obj:IsA("Light") then
		lights += 1
	end
end
assert(parts > 0 and parts <= 240 and lights <= 6, "Presupuesto de escena")
