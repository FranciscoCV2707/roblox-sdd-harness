--!strict
-- Panel independiente. Los únicos cambios de estado en el cliente son de presentación.
local useOnyx = false
local players = game:GetService("Players")
local player = players.LocalPlayer
local root = player:WaitForChild("PlayerGui")
local replicated = game:GetService("ReplicatedStorage")
local packages = replicated:WaitForChild("Packages")

local function waitModule(parent: Instance, name: string): ModuleScript
	local module = parent:WaitForChild(name, 20)
	assert(module and module:IsA("ModuleScript"), "Falta el módulo " .. name)
	return module
end

local function load(parent: Instance, name: string): any
	local loadModule: (ModuleScript) -> any = require
	return loadModule(waitModule(parent, name))
end

local model = load(script.Parent, "DashboardModel")
local config = load(replicated:WaitForChild("Shared"), "Config")
local Fusion = load(packages, "Fusion")
if useOnyx then
	-- OnyxUI requiere este hermano al cargar su propio árbol de componentes.
	waitModule(packages, "ColorUtils")
end
local widgets = if useOnyx then load(packages, "OnyxUI").Components else nil
local scope = Fusion.scoped(Fusion)
local english = config.lang == "en"
local venue = config.venue ~= nil
local metric = if venue then "VenueActions" else "Score"
local ink = Color3.fromHex("122435")
local bright = Color3.fromHex("89F1CF")
local paper = Color3.fromHex("F4FAFF")

local gui = Instance.new("ScreenGui")
gui.Name = "TeamDashboard"
gui.ResetOnSpawn = false
gui.DisplayOrder = 8
gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
local opened = scope:Value(false)
local team = scope:Value(model.team(0, config.players, english))
local activity = scope:Value("")
local profile = scope:Value("")
local layout = scope:Value(model.layout(640, 480))

local function listen(connection: RBXScriptConnection)
	table.insert(scope, connection)
end

local function place()
	local size = gui.AbsoluteSize
	layout:set(model.layout(size.X, size.Y))
end

local function readStats()
	activity:set(model.activity(venue, player:GetAttribute(metric), english))
	profile:set(
		model.profile(
			player:GetAttribute("HarnessProfileStatus"),
			player:GetAttribute("HarnessProfileMode"),
			player:GetAttribute("HarnessProfileWins"),
			player:GetAttribute("HarnessProfileBest"),
			english
		)
	)
end

-- PlayerRemoving puede dispararse antes de que GetPlayers refleje la salida.
local members: { [Player]: boolean } = {}
local count = 0
local function membership(member: Player, present: boolean)
	if (members[member] == true) == present then
		return
	end
	members[member] = if present then true else nil
	count += if present then 1 else -1
	team:set(model.team(count, config.players, english))
end

local function rounded(px: number)
	return scope:New("UICorner")({ CornerRadius = UDim.new(0, px) })
end

local function label(name: string, row: number, text: any, color: Color3)
	local props: { [any]: any } = {
		Name = name,
		Position = scope:Computed(function(use: any)
			local box = use(layout)
			return UDim2.fromOffset(12, if row == 0 then 8 else box.padding + (row - 1) * box.step)
		end),
		Size = scope:Computed(function(use: any)
			return UDim2.new(1, -24, 0, if row == 0 then 20 else use(layout).line)
		end),
		AutomaticSize = Enum.AutomaticSize.None,
		BackgroundTransparency = 1,
		TextXAlignment = Enum.TextXAlignment.Left,
		TextYAlignment = Enum.TextYAlignment.Center,
		TextColor3 = color,
		Text = text,
		TextSize = 14,
		TextScaled = true,
		TextWrapped = false,
		RichText = false,
		[Fusion.Children] = { scope:New("UITextSizeConstraint")({ MaxTextSize = 14 }) },
	}
	if widgets then
		return widgets.Text(scope, props)
	end
	props.Font = Enum.Font.BuilderSansMedium
	return scope:New("TextLabel")(props)
end

local function meter()
	local fill = scope:Computed(function(use: any)
		return use(team).fill
	end)
	local position = UDim2.fromOffset(9, 33)
	if widgets then
		return widgets.ProgressBar(scope, {
			Name = "GroupFill",
			Position = position,
			Length = UDim.new(1, -18),
			Progress = fill,
			Color = bright,
		})
	end
	return scope:New("Frame")({
		Name = "GroupFill",
		Position = position,
		Size = UDim2.new(1, -18, 0, 5),
		BackgroundColor3 = Color3.fromHex("375063"),
		[Fusion.Children] = {
			rounded(3),
			scope:New("Frame")({
				Name = "ProgressFill",
				Size = scope:Computed(function(use: any)
					return UDim2.fromScale(use(fill), 1)
				end),
				BackgroundColor3 = bright,
				[Fusion.Children] = { rounded(3) },
			}),
		},
	})
end

local toggle = scope:New("TextButton")({
	Name = "TeamToggle",
	Parent = gui,
	AnchorPoint = Vector2.new(1, 0),
	Position = scope:Computed(function(use: any)
		return UDim2.new(1, -8, 0, use(layout).top)
	end),
	Size = UDim2.fromOffset(110, 46),
	Visible = scope:Computed(function(use: any)
		return use(layout).available
	end),
	BackgroundColor3 = ink,
	Selectable = true,
	Text = "",
	[Fusion.OnEvent("Activated")] = function()
		opened:set(not Fusion.peek(opened))
	end,
	[Fusion.Children] = {
		rounded(11),
		label(
			"TeamCount",
			0,
			scope:Computed(function(use: any)
				return use(team).title .. (if use(opened) then "   −" else "   +")
			end),
			bright
		),
		meter(),
	},
})

scope:New("Frame")({
	Name = "TeamDetails",
	Parent = gui,
	AnchorPoint = Vector2.new(1, 0),
	Position = scope:Computed(function(use: any)
		local box = use(layout)
		return UDim2.new(1, -box.right, 0, box.detailTop)
	end),
	Size = scope:Computed(function(use: any)
		local box = use(layout)
		return UDim2.fromOffset(box.width, box.height)
	end),
	BackgroundColor3 = ink,
	Visible = scope:Computed(function(use: any)
		return use(opened) and use(layout).available
	end),
	[Fusion.Children] = {
		rounded(11),
		label(
			"GroupTarget",
			1,
			scope:Computed(function(use: any)
				return use(team).detail
			end),
			bright
		),
		label("MyContribution", 2, activity, paper),
		label("MyProfile", 3, profile, paper),
	},
})

local journal: GuiObject? = nil
local visibility: RBXScriptConnection? = nil
local function display()
	local hidden = player:GetAttribute("VenuePanel") or player:GetAttribute("VenueOverhead")
	gui.Enabled = not hidden and not (journal and journal.Visible)
	if not gui.Enabled then
		opened:set(false)
	end
end

local function observeJournal()
	local hud = root:FindFirstChild("CourseHUD")
	local page = if hud then hud:FindFirstChild("Journey") else nil
	if page ~= journal then
		if visibility then
			visibility:Disconnect()
		end
		journal = if page and page:IsA("GuiObject") then page else nil
		visibility = if journal then journal:GetPropertyChangedSignal("Visible"):Connect(display) else nil
	end
	display()
end

listen(players.PlayerAdded:Connect(function(member)
	membership(member, true)
end))
listen(players.PlayerRemoving:Connect(function(member)
	membership(member, false)
end))
for _, member in players:GetPlayers() do
	membership(member, true)
end
for _, attribute in
	{ metric, "HarnessProfileStatus", "HarnessProfileWins", "HarnessProfileBest", "HarnessProfileMode" }
do
	listen(player:GetAttributeChangedSignal(attribute):Connect(readStats))
end
listen(player:GetAttributeChangedSignal("VenuePanel"):Connect(display))
listen(player:GetAttributeChangedSignal("VenueOverhead"):Connect(display))
if not venue then
	listen(root.DescendantAdded:Connect(function(item)
		if item.Name == "Journey" or item.Name == "CourseHUD" then
			observeJournal()
		end
	end))
	listen(root.DescendantRemoving:Connect(function(item)
		if item == journal then
			if visibility then
				visibility:Disconnect()
			end
			visibility, journal = nil, nil
			display()
		end
	end))
end
listen(gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(place))
local stopped = false
local function cleanup()
	if stopped then
		return
	end
	stopped = true
	if visibility then
		visibility:Disconnect()
	end
	if game:GetService("GuiService").SelectedObject == toggle then
		game:GetService("GuiService").SelectedObject = nil
	end
	Fusion.doCleanup(scope)
end
listen(gui.Destroying:Connect(cleanup))
listen(script.Destroying:Connect(function()
	cleanup()
	gui:Destroy()
end))
gui.Parent = root
observeJournal()
readStats()
place()
