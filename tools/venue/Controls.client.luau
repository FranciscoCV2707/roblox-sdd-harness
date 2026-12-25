--!strict
-- El cliente propone únicamente un grupo y una mesa. La reserva pertenece al servidor.
local store = game:GetService("ReplicatedStorage")
local input = game:GetService("UserInputService")
local selection = game:GetService("GuiService")
local frames = game:GetService("RunService")
local prompts = game:GetService("ProximityPromptService")
local player = game:GetService("Players").LocalPlayer
store:WaitForChild("Shared"):WaitForChild("Config")
local config = require(game:GetService("ReplicatedStorage").Shared.Config)
local venue = workspace:WaitForChild("Venue")
local restaurant = config.venue == "restaurant"
local function label(es: string, en: string): string
	return if config.lang == "en" then en else es
end
local controls = Instance.new("ScreenGui")
controls.Name, controls.DisplayOrder, controls.ResetOnSpawn = "VenueControls", 8, false
controls.Parent = player:WaitForChild("PlayerGui")
local ink = Color3.fromRGB(18, 28, 37)
local white = Color3.fromRGB(252, 248, 236)
local mint = Color3.fromRGB(143, 243, 197)
local function key(name: string, title: string, x: number, y: number, width: number): TextButton
	local b = Instance.new("TextButton")
	b.Name, b.Text = name, title
	b.AnchorPoint = Vector2.new(0.5, 0.5)
	b.Position = UDim2.new(0.5, x, 1, y)
	b.Size = UDim2.fromOffset(width, 44)
	b.Font, b.TextSize = Enum.Font.GothamBold, 13
	b.BackgroundColor3, b.TextColor3 = ink, white
	Instance.new("UICorner", b).CornerRadius = UDim.new(0, 12)
	local edge = Instance.new("UIStroke", b)
	edge.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	edge.Color, edge.Transparency = white, 0.68
	b.Parent = controls
	return b
end
local view = key("Perspective", "", if restaurant then -46 else 0, -38, 82)
local map = key("Overhead", "", 44, -38, 86)
local group = key("Group", "", 0, -42, 160)
group.BackgroundColor3, group.TextColor3 = mint, ink
local drag = key("Drag", label("Grupo", "Party"), 0, 0, 74)
drag.ZIndex, drag.Visible, drag.Selectable, drag.Interactable = 5, false, false, false
drag.BackgroundColor3, drag.TextColor3 = white, ink
local caption = Instance.new("TextLabel")
caption.BackgroundColor3, caption.TextColor3 = ink, white
caption.Name = "Instructions"
caption.Size, caption.Position = UDim2.new(1, -116, 0, 44), UDim2.fromOffset(10, 10)
caption.Font, caption.TextSize, caption.TextWrapped = Enum.Font.GothamMedium, 13, true
Instance.new("UICorner", caption).CornerRadius = UDim.new(0, 12)
caption.Parent = controls
local tables: { BasePart } = {}
local buttons: { TextButton } = {}
local queue: Instance? = nil
local remote: RemoteEvent? = nil
local first, overhead = false, false
local pending: number? = nil
local changedAt, lastSent = 0, -2
local previous, focus = CFrame.identity, CFrame.identity
local dragSource: InputObject? = nil
local onQueue: RBXScriptConnection? = nil
local defaultPrompts = prompts.Enabled
local function gamepad()
	return input:GetLastInputType().Name:match("^Gamepad") ~= nil
end
local function allowed(): boolean
	return player:GetAttribute("VenuePanel") ~= true and venue:GetAttribute("Status") == "active"
end
local function perspective()
	local locked = first and allowed() and not overhead
	player.CameraMode = if locked then Enum.CameraMode.LockFirstPerson else Enum.CameraMode.Classic
	player.CameraMinZoomDistance = if locked then 0.5 else 5
	player.CameraMaxZoomDistance = 34
	view.Text = if first then label("3ª pers.", "3rd person") else label("1ª pers.", "1st person")
	controls.Enabled = allowed()
end
local function dismiss()
	if overhead then
		overhead = false
		prompts.Enabled = defaultPrompts
		local camera = workspace.CurrentCamera
		if camera then
			camera.CFrame, camera.Focus, camera.CameraType = previous, focus, Enum.CameraType.Custom
		end
		player:SetAttribute("VenueOverhead", false)
		if gamepad() and allowed() then
			selection.SelectedObject = map
		end
	end
	pending, dragSource = nil, nil
	drag.Visible, group.Visible, caption.Visible = false, false, false
	for _, b in buttons do
		b.Visible = false
	end
	map.Visible, view.Visible = restaurant, true
	map.Position = UDim2.new(0.5, 44, 1, -38)
	map.Text = label("Mesas", "Tables")
	perspective()
end
dismiss()
local function toggle()
	if allowed() and not overhead then
		first = not first
		perspective()
	end
end
view.Activated:Connect(toggle)
local function objectID(): number?
	return if queue then tonumber(queue:GetAttribute("GroupId")) else nil
end
local function open()
	if overhead then
		dismiss()
		return
	end
	local camera = workspace.CurrentCamera
	if not (camera and restaurant and queue and allowed()) then
		return
	end
	previous, focus = camera.CFrame, camera.Focus
	overhead, changedAt = true, os.clock()
	defaultPrompts, prompts.Enabled = prompts.Enabled, false
	camera.CameraType = Enum.CameraType.Scriptable
	player:SetAttribute("VenueOverhead", true)
	perspective()
	input.MouseBehavior = Enum.MouseBehavior.Default
	view.Visible, group.Visible, caption.Visible = false, true, true
	map.Position = UDim2.new(1, -54, 0, 32)
	map.Text = label("Volver", "Back")
	if gamepad() then
		selection.SelectedObject = group
	end
end
local function choose()
	if not overhead then
		return
	end
	pending = objectID()
	if gamepad() then
		for _, b in buttons do
			if b.Selectable then
				selection.SelectedObject = b
				break
			end
		end
	end
end
local function assign(index: number)
	local request = remote
	local id = pending
	if not (id and request and overhead and allowed() and id == objectID()) then
		return
	end
	if tables[index]:GetAttribute("Stage") ~= "empty" or os.clock() - lastSent < 0.3 then
		return
	end
	lastSent = os.clock()
	request:FireServer(index, id)
end
map.Activated:Connect(open)
group.Activated:Connect(choose)
group.InputBegan:Connect(function(event)
	if
		overhead
		and not dragSource
		and (
			event.UserInputType == Enum.UserInputType.MouseButton1
			or event.UserInputType == Enum.UserInputType.Touch
		)
	then
		dragSource = event
		choose()
	end
end)
local function pointer(event: InputObject, ending: boolean)
	local source = dragSource
	if not source or not overhead then
		return
	end
	if
		event ~= source
		and not (
			source.UserInputType == Enum.UserInputType.MouseButton1
			and event.UserInputType == Enum.UserInputType.MouseMovement
			and not ending
		)
	then
		return
	end
	local point = Vector2.new(event.Position.X, event.Position.Y)
	drag.Position = UDim2.fromOffset(point.X, point.Y)
	drag.Visible = not ending
	if ending then
		dragSource = nil
	end
	for i, b in buttons do
		if not b.Selectable then
			continue
		end
		local delta = point - (b.AbsolutePosition + b.AbsoluteSize / 2)
		local inside = math.abs(delta.X) <= b.AbsoluteSize.X / 2 + 6
			and math.abs(delta.Y) <= b.AbsoluteSize.Y / 2 + 6
		b.BackgroundColor3, b.TextColor3 = if inside then mint else ink, if inside then ink else white
		if ending and inside then
			assign(i)
		end
	end
end
local function project()
	local camera = workspace.CurrentCamera
	if not overhead or not camera then
		return
	end
	local size = camera.ViewportSize
	local width, height = math.max(1, size.X), math.max(1, size.Y)
	-- Mantiene las cuatro mesas en el encuadre incluso con un teléfono en vertical.
	local half = math.max(27, 23 * height / width)
	local origin = Vector3.new(0, 2, 0)
	local eye = origin + Vector3.yAxis * (half / math.tan(math.rad(camera.FieldOfView * 0.5)))
	local t = if player:GetAttribute("VenueReducedMotion")
		then 1
		else math.clamp((os.clock() - changedAt) / 0.3, 0, 1)
	camera.CFrame = previous:Lerp(CFrame.lookAt(eye, origin, -Vector3.zAxis), t * t * (3 - 2 * t))
	camera.Focus = CFrame.new(origin)
	local available = false
	local id = objectID()
	for i, part in tables do
		local point, seen = camera:WorldToScreenPoint(part.Position)
		local b = buttons[i]
		b.Position =
			UDim2.fromOffset(point.X, math.clamp(point.Y, 80, math.max(80, controls.AbsoluteSize.Y - 92)))
		b.Visible = seen and t == 1
		local empty = part:GetAttribute("Stage") == "empty"
		local free = empty and id ~= nil
		b.Selectable, b.Interactable = free, free
		b.Text = if empty then label("Mesa ", "Table ") .. i else label("Ocupada", "In use")
		b.BackgroundTransparency = if free then 0 else 0.4
		available = available or free
	end
	group.Interactable, group.Selectable = available, available
	group.Text = if id
		then label("Grupo ", "Party ") .. tostring(id % 10000)
		else label("Sin grupos", "No waiting parties")
	caption.Text = if not available
		then label("Atiende las mesas ocupadas.", "Serve your current guests.")
		elseif pending then label("Elige una mesa libre", "Choose an empty table")
		else label(
			"Arrastra el grupo o selecciónalo y toca una mesa",
			"Drag the party or select it and tap a table"
		)
end
if restaurant then
	local event = store:WaitForChild("SeatGroup")
	if not event:IsA("RemoteEvent") then
		error("SeatGroup")
	end
	remote = event :: RemoteEvent
	for i = 1, 4 do
		local part = venue:WaitForChild("Table" .. i)
		assert(part:IsA("BasePart"))
		tables[i] = part :: BasePart
		local seat = key("Seat" .. i, "", 0, 0, 80)
		seat.Visible = false
		seat.Activated:Connect(function()
			assign(i)
		end)
		buttons[i] = seat
	end
	local waiting = venue:WaitForChild("Queue")
	queue = waiting
	onQueue = waiting:GetAttributeChangedSignal("GroupId"):Connect(function()
		if pending and objectID() ~= pending then
			dismiss()
		end
	end)
end
local function changed()
	if not allowed() then
		dismiss()
	else
		perspective()
	end
end
local connections = {
	frames.RenderStepped:Connect(project),
	input.InputChanged:Connect(function(e)
		pointer(e, false)
	end),
	input.InputEnded:Connect(function(e)
		pointer(e, true)
	end),
	input.InputBegan:Connect(function(event, used)
		if input:GetFocusedTextBox() then
			return
		end
		if overhead and event.KeyCode == Enum.KeyCode.ButtonB then
			dismiss()
			return
		end
		if used then
			return
		end
		if event.KeyCode == Enum.KeyCode.C or event.KeyCode == Enum.KeyCode.ButtonR3 then
			toggle()
		end
		if event.KeyCode == Enum.KeyCode.V or event.KeyCode == Enum.KeyCode.ButtonY then
			open()
		end
	end),
	player:GetAttributeChangedSignal("VenuePanel"):Connect(changed),
	venue:GetAttributeChangedSignal("Status"):Connect(changed),
	player.CharacterAdded:Connect(dismiss),
}
changed()
script.Destroying:Connect(function()
	for _, connection in connections do
		connection:Disconnect()
	end
	dismiss()
	if onQueue then
		onQueue:Disconnect()
	end
	controls:Destroy()
end)
