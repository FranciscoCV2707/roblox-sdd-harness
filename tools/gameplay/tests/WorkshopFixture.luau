-- Doble mínimo de servicios. Los vectores, colores y transformaciones usan los tipos reales de Lune.
local r = require("@lune/roblox")
local V = r.Vector3.new
local function Signal()
	local sig = {}
	local slots = {}
	function sig:Connect(callback)
		slots[callback] = true
		return {
			Disconnect = function()
				slots[callback] = nil
			end,
		}
	end
	function sig:empty()
		return not next(slots)
	end
	function sig:Fire(...)
		for cb in slots do
			cb(...)
		end
	end
	return sig
end
local instances, workers, clock = {}, {}, 0
local task = {
	delay = function(t, cb)
		table.insert(workers, { t = clock + t, cb = cb })
	end,
}
local Instance = {}
function Instance.new(name, parent)
	local object = {
		Parent = parent,
		ClassName = name,
		Name = name,
		CFrame = r.CFrame.new(),
		Size = V(1, 1, 1),
		Position = V(0, 0, 0),
		Destroying = Signal(),
		Triggered = Signal(),
		Enabled = true,
	}
	table.insert(instances, object)
	function object:FindFirstChild(key)
		for _, o in instances do
			if o.Parent == self and o.Name == key then
				return o
			end
		end
	end
	function object:WaitForChild(key)
		return assert(self:FindFirstChild(key), "Missing child " .. key)
	end
	function object:FindFirstChildOfClass(key)
		for _, o in instances do
			if o.Parent == self and o.ClassName == key then
				return o
			end
		end
	end
	function object:ClearAllChildren()
		for _, o in instances do
			if o.Parent == self then
				o:Destroy()
			end
		end
	end
	function object:Destroy()
		self.Destroying:Fire()
		self:ClearAllChildren()
		self.Parent = nil
	end
	function object:IsA(k)
		return self.ClassName == k or (k == "BasePart" and self.ClassName == "Part")
	end
	function object:IsDescendantOf(p)
		return self.Parent and (self.Parent == p or self.Parent:IsDescendantOf(p))
	end
	function object:SetAttribute(k, v)
		self[k] = v
	end
	function object:GetAttribute(k)
		return self[k]
	end
	return object
end
local workspace = Instance.new("Workspace")
local services = { RunService = { Heartbeat = Signal() }, Players = { PlayerRemoving = Signal(), list = {} } }
local game = {
	GetService = function(_, k)
		return services[k]
	end,
}
function workspace:GetServerTimeNow()
	return clock
end
function services.Players:GetPlayers()
	return self.list
end
local function player(id)
	local user = Instance.new("Player", services.Players)
	user.Name = "Tester" .. id
	user.UserId = id
	user.Character = Instance.new("Model", workspace)
	user.human = Instance.new("Humanoid", user.Character)
	user.human.Health = 100
	user.part = Instance.new("Part", user.Character)
	user.part.Name = "HumanoidRootPart"
	Instance.new("Part", user.Character).Name = "Torso"
	user.gui = Instance.new("PlayerGui", user)
	table.insert(services.Players.list, user)
	return user
end
local function advance(dt)
	clock += dt
	services.RunService.Heartbeat:Fire(dt)
	for i = #workers, 1, -1 do
		local job = workers[i]
		if job.t <= clock then
			table.remove(workers, i)
			job.cb()
		end
	end
end
local function room()
	local folder = Instance.new("Folder", workspace)
	local signal = Instance.new("BindableEvent", folder)
	signal.Name = "Completed"
	function signal:Fire(user)
		user.points = (user.points or 0) + 1
	end
	return folder
end
local function prompt(folder, name)
	for _, o in instances do
		if
			o.ClassName == "ProximityPrompt"
			and o.Parent
			and o.Parent.Name == name
			and o:IsDescendantOf(folder)
		then
			return o
		end
	end
	error("Missing prompt: " .. name)
end
local function trigger(p, user, dt)
	user.part.Position = p.Parent.Position + V(0, 2, 0)
	advance(dt or 1)
	assert(p.Enabled, "disabled " .. p.Parent.Name)
	p.Triggered:Fire(user)
end

return {
	roblox = r,
	Instance = Instance,
	game = game,
	workspace = workspace,
	task = task,
	script = { Parent = { Plot = "./Plot", Inventory = "./Inventory" } },
	services = services,
	player = player,
	advance = advance,
	room = room,
	prompt = prompt,
	trigger = trigger,
}
