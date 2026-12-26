-- Dobles de señales y del contrato de los dos paquetes. No se ejecuta código externo.
local r = require("@lune/roblox")
local Color3, UDim2, UDim, Vector2, Enum = r.Color3, r.UDim2, r.UDim, r.Vector2, r.Enum
local model = require("./DashboardModel")
local function event()
	local callbacks = {}
	return {
		Connect = function(_, fn)
			callbacks[fn] = true
			return {
				Disconnect = function()
					callbacks[fn] = nil
				end,
			}
		end,
		Fire = function(_, ...)
			for fn in callbacks do
				fn(...)
			end
		end,
		size = function()
			return if next(callbacks) then 1 else 0
		end,
	}
end

local objects = {}
local Instance = {}
function Instance.new(kind)
	local changed = {}
	local obj = { Activated = event(), Destroying = event() }
	function obj:IsA(name)
		return kind == name
	end
	function obj:WaitForChild(name)
		return assert(self[name], name)
	end
	function obj:FindFirstChild(name)
		return self[name]
	end
	function obj:GetAttribute(name)
		return self[name]
	end
	function obj:GetAttributeChangedSignal(name)
		changed[name] = changed[name] or event()
		return changed[name]
	end
	obj.GetPropertyChangedSignal = obj.GetAttributeChangedSignal
	function obj:update(name, value)
		self[name] = value
		self:GetAttributeChangedSignal(name):Fire()
	end
	function obj:Destroy()
		self.Destroying:Fire()
		self.Parent = nil
	end
	if kind == "ScreenGui" then
		objects.screen = obj
		obj.AbsoluteSize = Vector2.new(640, 480)
	end
	return obj
end

local reads = {}
local function module(value)
	local m = Instance.new("ModuleScript")
	m.export = value
	return m
end
local function require(m)
	reads[m] = true
	return m.export
end
local function peek(value)
	if type(value) == "table" and value.get then
		return value:get()
	end
	return value
end
local Fusion = {
	peek = peek,
	Children = {},
	OnEvent = function(name)
		return "@" .. name
	end,
}
function Fusion.Value(_, value)
	return {
		get = function()
			return value
		end,
		set = function(_, v)
			value = v
		end,
	}
end
function Fusion.Computed(_, fn)
	return {
		get = function()
			return fn(peek)
		end,
	}
end
function Fusion.scoped(lib)
	return setmetatable({}, { __index = lib })
end
function Fusion.New(scope, class)
	return function(props)
		local obj = Instance.new(class)
		if props.Name then
			objects[props.Name] = obj
		end
		for k, v in props do
			if k == "@Activated" then
				table.insert(scope, obj.Activated:Connect(v))
			else
				obj[k] = v
			end
		end
		return obj
	end
end
local cleaned = 0
function Fusion.doCleanup(scope)
	cleaned += 1
	for _, conn in ipairs(scope) do
		conn:Disconnect()
	end
end
local widgets = {}
function widgets.Text(scope, props)
	assert(props.RichText == false and props.TextScaled)
	return scope:New("TextLabel")(props)
end
function widgets.ProgressBar(scope, props)
	assert(props.Length.Scale == 1 and props.Progress)
	return scope:New("Frame")(props)
end

local gui, store, script =
	Instance.new("PlayerGui"), Instance.new("ReplicatedStorage"), Instance.new("LocalScript")
gui.DescendantAdded, gui.DescendantRemoving = event(), event()
script.Parent = Instance.new("Folder")
script.Parent.DashboardModel = module(model)
store.Packages = Instance.new("Folder")
store.Packages.Fusion = module(Fusion)
store.Packages.OnyxUI = module({ Components = widgets })
local colorReady = false
local waitForChild = store.Packages.WaitForChild
function store.Packages:WaitForChild(name, timeout)
	if name == "ColorUtils" then
		assert(timeout == 20)
		self.ColorUtils = module({})
		colorReady = true
	elseif name == "OnyxUI" then
		assert(colorReady, "OnyxUI debe esperar a ColorUtils")
	end
	return waitForChild(self, name)
end
store.Shared = Instance.new("Folder")
store.Shared.Config =
	module(if isVenue then { players = 4, venue = "restaurant" } else { players = 4, lang = "en" })
local player, second = Instance.new("Player"), Instance.new("Player")
player.PlayerGui = gui
local players = { LocalPlayer = player, PlayerAdded = event(), PlayerRemoving = event() }
function players:GetPlayers()
	return { player, second }
end
local game = { Players = players, ReplicatedStorage = store, GuiService = {} }
function game:GetService(k)
	return assert(self[k])
end

local function mount()
	-- DASHBOARD_SOURCE
end
mount()
assert((reads[store.Packages.OnyxUI] == true) == onyx and colorReady == onyx)
local toggle = objects.TeamToggle
local panel = objects.TeamDetails
local screen = objects.screen
local function fraction()
	if onyx then
		return peek(objects.GroupFill.Progress)
	end
	return peek(objects.ProgressFill.Size).X.Scale
end
assert(screen.ResetOnSpawn == false and screen.Enabled and not peek(panel.Visible))
assert(toggle.Selectable and toggle.Size.Y.Offset >= 44)
assert(fraction() == 0.5)
players.PlayerAdded:Fire(second)
assert(fraction() == 0.5)
players.PlayerRemoving:Fire(second)
players.PlayerRemoving:Fire(second)
assert(fraction() == 0.25)
players.PlayerAdded:Fire(second)
assert(fraction() == 0.5)
toggle.Activated:Fire()
assert(peek(panel.Visible))
assert(peek(objects.GroupTarget.Text):find("2 / 4"))
for _, dims in
	{
		{ 304, 512 },
		{ 344, 700 },
		{ 568, 260 },
		{ 800, 340 },
		{ 1024, 672 },
		{ 1440, 840 },
		{ 320, 240 },
		{ 320, 263 },
		{ 320, 280 },
		{ 320, 321 },
		{ 320, 322 },
		{ 480, 277 },
		{ 480, 278 },
	}
do
	local w, h = unpack(dims)
	screen:update("AbsoluteSize", Vector2.new(w, h))
	local x = w + peek(toggle.Position).X.Offset - toggle.Size.X.Offset
	local y = peek(toggle.Position).Y.Offset
	local pos, size = peek(panel.Position), peek(panel.Size)
	local right, top = w + pos.X.Offset, pos.Y.Offset
	assert(x >= 0 and y >= 119 and y + toggle.Size.Y.Offset <= h - 70)
	assert(right - size.X.Offset >= 0 and top >= 119 and top + size.Y.Offset <= h - 70)
	assert(top >= y + toggle.Size.Y.Offset or right <= x)
	local previous = 0
	for _, name in { "GroupTarget", "MyContribution", "MyProfile" } do
		local line = objects[name]
		local offset = peek(line.Position).Y.Offset
		assert(offset >= previous)
		previous = offset + peek(line.Size).Y.Offset
		assert(previous <= size.Y.Offset)
	end
end
screen:update("AbsoluteSize", Vector2.new(280, 206))
assert(not peek(panel.Visible) and not peek(toggle.Visible))
screen:update("AbsoluteSize", Vector2.new(320, 240))
assert(peek(panel.Visible) and peek(toggle.Visible))
player:update(if isVenue then "VenueActions" else "Score", 56)
assert(peek(objects.MyContribution.Text):find(if isVenue then "Mis acciones   56" else "Round points   56"))
player:update("HarnessProfileStatus", "ready")
assert(peek(objects.MyProfile.Text):find(if isVenue then "Cargando" else "Loading"))
player:update("HarnessProfileWins", 7)
player:update("HarnessProfileBest", 450)
player:update("HarnessProfileMode", "mock")
assert(peek(objects.MyProfile.Text):find(if isVenue then "Prueba" else "Test"))
assert(peek(objects.MyProfile.Text):find("450"))
player:update("HarnessProfileMode", "live")
assert(not peek(objects.MyProfile.Text):find(if isVenue then "Prueba" else "Test"))
player:update("HarnessProfileStatus", "failed")
assert(not peek(objects.MyProfile.Text):find("450"))
if isVenue then
	player:update("VenuePanel", true)
	assert(not screen.Enabled and not peek(panel.Visible))
	player:update("VenuePanel", false)
	assert(screen.Enabled)
	player:update("VenueOverhead", true)
	assert(not screen.Enabled)
else
	gui.CourseHUD = Instance.new("Folder")
	local page = Instance.new("GuiObject")
	gui.CourseHUD.Journey = page
	page.Name, page.Visible = "Journey", true
	gui.DescendantAdded:Fire(page)
	assert(not screen.Enabled)
	page:update("Visible", false)
	assert(screen.Enabled)
	page:update("Visible", true)
	gui.DescendantRemoving:Fire(page)
	assert(screen.Enabled and page:GetPropertyChangedSignal("Visible"):size() == 0)
end
game.GuiService.SelectedObject = toggle
if isVenue then
	script:Destroy()
else
	screen:Destroy()
end
assert(cleaned == 1 and not game.GuiService.SelectedObject)
assert(players.PlayerAdded:size() == 0 and players.PlayerRemoving:size() == 0)
assert(toggle.Activated:size() == 0 and player:GetAttributeChangedSignal("HarnessProfileWins"):size() == 0)
print("OK")
