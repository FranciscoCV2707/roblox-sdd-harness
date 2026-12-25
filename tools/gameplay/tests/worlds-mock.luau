--!strict
-- Prueba de dos jugadores, objetivos y controles. El reloj y las señales son locales.
local r = require("@lune/roblox")
local v = r.Vector3.new
local Clock = 10
local function signal()
	local con: any = {}
	function con:Connect(callback)
		self.handler = callback
		return {
			Disconnect = function()
				con.handler = nil
			end,
		}
	end
	function con:Fire(...)
		if self.handler then
			self.handler(...)
		end
	end
	return con
end
local instances: { any } = {}
local methods: any = {}
local objects: any = {}
function objects.new(kind, parent)
	local i = setmetatable(
		{
			Kind = kind,
			Parent = parent,
			attributes = {},
			Triggered = signal(),
			Destroying = signal(),
			OnServerEvent = signal(),
		},
		{ __index = methods }
	)
	table.insert(instances, i)
	return i
end
function methods:FindFirstChildOfClass(kind)
	return self[kind]
end
function methods:WaitForChild(name)
	return self[name]
end
function methods:FindFirstChild(name)
	return self[name]
end
function methods:IsA(kind)
	return self.Kind == kind or (self.Kind == "Part" and kind == "BasePart")
end
function methods:GetAttribute(k)
	return self.attributes[k]
end
function methods:SetAttribute(k, value)
	self.attributes[k] = value
end
function methods:Destroy()
	self.Destroying:Fire()
	self.Parent = nil
end
function methods:PivotTo(cf)
	self.PrimaryPart.Position = cf.Position
	self.PrimaryPart.LookVector = cf.LookVector
	if self.PrimaryPart.Occupant then
		self.PrimaryPart.Occupant.RootPart.Position = cf.Position
	end
end
function methods:Sit(human)
	self.Occupant = human
	human.Sit = true
end
local A = objects.new("Player")
local B = objects.new("Player")
local Players = {
	PlayerAdded = signal(),
	PlayerRemoving = signal(),
	GetPlayers = function()
		return { A, B }
	end,
}
local function avatar(user)
	user.Parent = Players
	user.PlayerGui = objects.new("PlayerGui", user)
	user.Character = objects.new("Character")
	local c = user.Character
	c.Humanoid = objects.new("Humanoid", c)
	c.Humanoid.Health = 100
	c.Humanoid.Sit = false
	c.HumanoidRootPart = objects.new("Part", c)
	c.PrimaryPart = c.HumanoidRootPart
	c.PrimaryPart.Position = v(0, 0, 0)
	c.Humanoid.RootPart = c.HumanoidRootPart
end
avatar(A)
avatar(B)
local RunService = { Heartbeat = signal() }
local services = {
	Players = Players,
	ReplicatedStorage = {},
	RunService = RunService,
	Debris = { AddItem = function() end },
}
local scene = {
	GetServerTimeNow = function()
		return Clock
	end,
}
local server = {
	GetService = function(_, k)
		return assert(services[k], k)
	end,
}
local scheduler = {
	spawn = function(cb, player)
		cb(player)
	end,
}
local context = {
	game = server,
	workspace = scene,
	Instance = objects,
	Enum = r.Enum,
	Vector3 = r.Vector3,
	Color3 = r.Color3,
	CFrame = r.CFrame,
	UDim2 = r.UDim2,
	task = scheduler,
}
local cfg = { palette = { ink = "101010", accent = "FFBF00", secondary = "00FFFF" }, seed = 234 }
local finished: { [any]: number } = {}
local function start(runtime)
	table.clear(instances)
	table.clear(finished)
	local root = objects.new("Folder", scene)
	root.Completed = {
		Fire = function(_, p)
			finished[p] = (finished[p] or 0) + 1
		end,
	}
	runtime.start(root, v(240, 0, 0), cfg)
	return root
end
local function get(kind, name)
	for _, i in instances do
		if i.Kind == kind and (not name or i.ActionText == name) then
			return i
		end
	end
	error("not found " .. kind)
end
local function trigger(user, text, near)
	local prompt = get("ProximityPrompt", text)
	if near then
		user.Character.PrimaryPart.Position = prompt.Parent.Position
	end
	Clock += 1
	prompt.Triggered:Fire(user)
end
local function clean(room)
	room:Destroy()
	assert(
		not RunService.Heartbeat.handler
			and not Players.PlayerRemoving.handler
			and not Players.PlayerAdded.handler,
		"Persisten conexiones"
	)
end
local room = start(require("./StoryRuntime")(context))
trigger(A, "Elegir 1", false)
trigger(A, "Activar baliza 1", true)
assert(not A:GetAttribute("StoryEnding"), "La consola lejana debe rechazar la acción")
trigger(A, "Elegir 1", true)
trigger(B, "Elegir 2", true)
trigger(A, "Activar baliza 2", true)
assert(not finished[A], "Baliza incorrecta")
trigger(A, "Activar baliza 1", true)
trigger(A, "Elegir 1", true)
assert(finished[A] == 1 and not finished[B] and A:GetAttribute("StoryEnding") == 4, "Rama A")
trigger(B, "Activar baliza 2", true)
trigger(B, "Elegir 1", true)
assert(finished[B] == 1 and B:GetAttribute("StoryEnding") == 5, "Rama B")
clean(room)
print("PASS StoryRuntime")
room = start(require("./DungeonRuntime")(context))
trigger(A, "Desbloquear y salir", true)
assert(not finished[A], "Falta la llave")
trigger(A, "Recoger llave", true)
assert(A:GetAttribute("DungeonKey") and not B:GetAttribute("DungeonKey"), "Llaves independientes")
trigger(B, "Desbloquear y salir", true)
trigger(A, "Desbloquear y salir", true)
assert(
	finished[A] == 1 and not finished[B] and not A:GetAttribute("DungeonKey"),
	"Solo A tiene acceso al núcleo"
)
clean(room)
print("PASS DungeonRuntime")
room = start(require("./DriveRuntime")(context))
trigger(A, "Pilotar · salta para salir", false)
assert(not A:GetAttribute("DriveGate"), "Piloto lejano")
trigger(A, "Pilotar · salta para salir", true)
local seat = get("VehicleSeat")
A.Character.PrimaryPart.Position = seat.Position
local event = get("RemoteEvent").OnServerEvent
event:Fire(B, seat, 1, 1)
event:Fire(A, seat, 2, 3)
Clock += 0.1
RunService.Heartbeat:Fire()
local before = seat.Position
assert(before.Z == 30, "Aceleración ajena o fuera de rango")
event:Fire(A, seat, 1, 0)
Clock += 0.1
RunService.Heartbeat:Fire()
assert(seat.Position.Z < 30, "Aceleración válida")
local course = require("./Drive")
for _ = 1, 400 do
	local gate = course.gates[A:GetAttribute("DriveGate")]
	local delta = v(240 + gate.x, 2, gate.z) - seat.Position
	local heading = seat.LookVector
	local desired = math.atan2(delta.X, -delta.Z)
	local facing = math.atan2(heading.X, -heading.Z)
	local turn = (desired - facing + math.pi) % (2 * math.pi) - math.pi
	event:Fire(A, seat, if math.abs(turn) > 0.3 then 0 else 0.8, math.clamp(turn * 3, -1, 1))
	Clock += 0.1
	RunService.Heartbeat:Fire()
	if finished[A] then
		break
	end
end
assert(finished[A] == 1 and not finished[B] and A:GetAttribute("DriveLaps") == 1, "Una vuelta completa")
clean(room)
assert(not A:GetAttribute("DriveGate") and not A.Character.Humanoid.Sit, "Desmontar al cerrar")
print("PASS DriveRuntime")
