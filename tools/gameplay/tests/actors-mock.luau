--!strict
-- Prueba de los adaptadores del servidor sin motor de física, cliente o conexión.
local roblox = require("@lune/roblox")
local v = roblox.Vector3.new
local function signal()
	local event: any = { listeners = {} }
	function event:Connect(fn)
		self.listeners[fn] = true
		return {
			Disconnect = function()
				self.listeners[fn] = nil
			end,
		}
	end
	function event:Fire(...)
		for fn in self.listeners do
			fn(...)
		end
	end
	return event
end
local prompts: { any } = {}
local models: { any } = {}
local objects = {}
function objects.new(kind: string, parent: any?): any
	local obj: any = { Parent = parent, ClassName = kind, Triggered = signal(), Destroying = signal() }
	function obj:Destroy()
		self.Destroying:Fire()
		self.Parent = nil
	end
	function obj:IsA(expected: string)
		return kind == expected or (kind == "Part" and expected == "BasePart")
	end
	function obj:GetPivot()
		return self.CFrame or roblox.CFrame.new(self.PrimaryPart.Position)
	end
	function obj:PivotTo(cf)
		self.CFrame = cf
	end
	function obj:WaitForChild(name: string)
		return self[name]
	end
	function obj:SetAttribute(name: string, value: any)
		self[name] = value
	end
	if kind == "ProximityPrompt" then
		table.insert(prompts, obj)
	end
	if kind == "Model" then
		table.insert(models, obj)
	end
	if kind == "Part" then
		obj.CFrame = roblox.CFrame.new()
	end
	return obj
end

local run = { Heartbeat = signal() }
local players = { PlayerRemoving = signal(), list = {} :: { any } }
function players:GetPlayers()
	return self.list
end
local origin = v(220, 0, -240)
local now = 0
local world = {}
function world:GetServerTimeNow()
	return now
end
function world:Raycast()
	return nil
end
local services = {}
function services:GetService(name: string)
	if name == "Players" then
		return players
	end
	if name == "RunService" then
		return run
	end
	error("Unexpected service " .. name)
end
for i = 1, 2 do
	local player = objects.new("Player", players)
	player.UserId = i
	player.DisplayName = "Tester " .. i
	player.Character = objects.new("Model")
	local body = objects.new("Part")
	body.Position = origin + v(0, 3, 45)
	body.AssemblyLinearVelocity = roblox.Vector3.zero
	local human = objects.new("Humanoid")
	human.Health, human.MaxHealth = 100, 100
	function human:TakeDamage(n)
		self.Health -= n
	end
	player.Character.body, player.Character.human = body, human
	function player.Character:FindFirstChild(name)
		if name == "HumanoidRootPart" then
			return self.body
		end
		return nil
	end
	function player.Character:FindFirstChildOfClass(name)
		if name == "Humanoid" then
			return self.human
		end
		return nil
	end
	table.insert(players.list, player)
end
local function advance(n: number)
	for _ = 1, n do
		now += 0.125
		run.Heartbeat:Fire(0.125)
	end
end
local function find(prefix: string): any
	for _, prompt in prompts do
		if string.sub(prompt.ActionText, 1, #prefix) == prefix then
			return prompt
		end
	end
	error("Missing action " .. prefix)
end
local function press(player: any, prefix: string)
	local prompt = find(prefix)
	player.Character.body.Position = prompt.Parent.Position + v(0, 2, 3)
	prompt.Triggered:Fire(player)
end
local config = { palette = { ink = "102030", accent = "04A0ED", secondary = "56D694" } }
local a, b = players.list[1], players.list[2]
local context = {
	Instance = objects,
	game = services,
	workspace = world,
	Enum = roblox.Enum,
	Vector3 = roblox.Vector3,
	Color3 = roblox.Color3,
	CFrame = roblox.CFrame,
	UDim2 = roblox.UDim2,
	RaycastParams = {
		new = function()
			return {}
		end,
	},
}
local function exercise(loadModule: any)
	table.clear(prompts)
	table.clear(models)
	local root = objects.new("Folder")
	root.Completed = signal()
	root.Completed:Connect(function(player)
		player.count += 1
	end)
	a.count, b.count = 0, 0
	loadModule(context).start(root, origin, config)
	return root
end
local function close(root: any)
	root:Destroy()
	assert(not next(run.Heartbeat.listeners), "The room kept its heartbeat")
	assert(not next(players.PlayerRemoving.listeners), "The room retained player connections")
end

local room = exercise(require("./ActorsRuntime"))
find("Enviar").Triggered:Fire(a)
advance(100)
assert(a.count == 0, "A distant order must be rejected")
press(a, "Enviar")
press(b, "Enviar")
advance(6)
local before = #models
press(b, "Activar")
assert(#models == before + 1 and models[#models].Parent == room, "Companion must spawn in the correct room")
advance(140)
assert(
	a.count == 1 and a.BeaconRepairs == 1 and b.count == 0,
	"Only the owner receives credit for the repair"
)
advance(168)
press(b, "Enviar")
advance(3)
b.Character.body.Position = origin + v(5, 3, 200)
advance(140)
assert(b.count == 0 and models[#models].Parent == nil, "Leaving the zone cancels orders and pets")
close(room)
config.hunt = true
local hunt = exercise(require("./ActorsRuntime"))
press(a, "Enviar")
advance(136)
assert(a.count == 0)
press(a, "Recuperar")
assert(a.RadioFound == true and not b.RadioFound)
press(a, "Enviar")
advance(138)
assert(a.count == 1)
close(hunt)
config.hunt = false
a.Character.human.Health = 100
b.Character.human.Health = 100
print("PASS ActorsRuntime")

local arena = exercise(require("./CombatRuntime"))
find("Golpear").Triggered:Fire(b)
b.Character.body.Position = origin + v(2, 3, 9)
press(a, "Golpear")
advance(33)
assert(a.Character.human.Health == 85 and b.Character.human.Health == 100, "Only participants take damage")
press(a, "Golpear")
advance(17)
press(a, "Escudo")
advance(16)
assert(a.Character.human.Health == 85, "Shield absorbs the second wave")
press(a, "Recuperar")
assert(a.Character.human.Health == 100, "Healing is capped at maximum health")
for _ = 1, 11 do
	press(a, "Golpear")
	press(b, "Golpear")
	advance(6)
end
assert(a.count == 1 and b.count == 1 and a.SentinelWins == 1 and b.SentinelWins == 1, "Shared boss victory")
for _ = 1, 40 do
	press(a, "Golpear")
end
assert(a.count == 1 and b.count == 1, "No duplicate credit")
advance(100)
close(arena)
print("PASS CombatRuntime")
