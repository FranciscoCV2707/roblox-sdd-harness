--!strict
local storage = game:GetService("ReplicatedStorage")
local UI = require(storage.Shared.UI)
local remote = storage:WaitForChild("HarnessGame") :: RemoteEvent
local input = game:GetService("UserInputService")
local rgb = Color3.fromRGB
local colors = {
	rgb(121, 182, 93),
	rgb(228, 131, 150),
	rgb(96, 174, 192),
	rgb(159, 161, 171),
	rgb(234, 187, 104),
	rgb(164, 112, 72),
}
local names = { "Hierba", "Flor", "Agua", "Piedra", "Arena", "Madera", "Borrar" }
local glyphs = { "▲", "✿", "≈", "◆", "••", "≡" }
local heights = { 0.42, 0.74, 0.12, 0.56, 0.19, 0.37 }
local items: { [number]: Part } = {}
local buttons: { TextButton } = {}
local outlines: { UIStroke } = {}
local selected = 1
local revision = -1
local mode = "notice"
local col, row = 0, 0

local function point(x: number, z: number, height: number): Vector3
	return Vector3.new(x * 2 - 13, height, z * 2 - 13)
end
local ghost = Instance.new("Part")
ghost.Name = "VistaPrevia"
ghost.Anchored = true
ghost.CanCollide = false
ghost.Size = Vector3.new(1.98, 0.08, 1.98)
ghost.Material = Enum.Material.Neon
ghost.Transparency = 0.35

local function tile(index: number, material: number)
	local old = items[index]
	if old then
		if old:GetAttribute("MaterialId") == material then
			return
		end
		old:Destroy()
		items[index] = nil
	end
	if material == 0 then
		return
	end
	local height = heights[material]
	local p = Instance.new("Part")
	p.Name = "Baldosa"
	p:SetAttribute("MaterialId", material)
	p.Anchored = true
	p.Position = point((index - 1) % 12 + 1, math.floor((index - 1) / 12) + 1, height / 2)
	p.Size = Vector3.new(1.90, height, 1.90)
	p.Material = Enum.Material.SmoothPlastic
	p.Color = colors[material]
	local surface = Instance.new("SurfaceGui")
	surface.Face = Enum.NormalId.Top
	surface.CanvasSize = Vector2.new(84, 84)
	surface.Parent = p
	local top = Instance.new("TextLabel")
	top.Size = UDim2.fromScale(0.96, 0.96)
	top.Position = UDim2.fromScale(0.02, 0.02)
	top.BackgroundColor3 = colors[material]:Lerp(UI.paper, 0.2)
	top.TextColor3 = UI.ink
	top.Text = glyphs[material]
	top.TextSize = 44
	top.Font = Enum.Font.GothamBold
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.25, 0)
	corner.Parent = top
	top.Parent = surface
	p.Parent = workspace
	items[index] = p
end

local function choose(index: number)
	selected = index
	ghost.Color = colors[index] or rgb(244, 94, 81)
	for i, outline in outlines do
		outline.Enabled = i == selected
	end
end
for i, name in names do
	local button = UI.button(name, 0.014 + (i - 1) * 0.14, 0.885, 0.131, 0.092, function()
		choose(i)
	end)
	button.BackgroundColor3 = colors[i] or rgb(236, 144, 128)
	button.TextColor3 = UI.ink
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 3
	stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	stroke.Color = UI.paper
	stroke.Parent = button
	buttons[i], outlines[i] = button, stroke
	button.Visible = false
end
choose(1)
local apply = UI.button("Colocar", 0.35, 0.77, 0.30, 0.085, function()
	if mode == "edit" and ghost.Parent then
		remote:FireServer("place", revision, col, row, selected % 7)
	end
end)
apply.Visible = false

local function preview(screen: Vector2)
	local camera = workspace.CurrentCamera
	if mode ~= "edit" or not camera then
		return
	end
	local ray = camera:ViewportPointToRay(screen.X, screen.Y)
	if ray.Direction.Y >= 0 then
		return
	end
	local hit = ray.Origin - ray.Direction * (ray.Origin.Y / ray.Direction.Y)
	col, row = math.floor(hit.X / 2) + 7, math.floor(hit.Z / 2) + 7
	local valid = col >= 1 and col <= 12 and row >= 1 and row <= 12
	ghost.Position = point(col, row, 0.85)
	ghost.Parent = if valid then workspace else nil
	apply.Visible = valid
	apply.Text = if selected == 7 then "Borrar" else "Colocar " .. names[selected]
end

input.TouchTapInWorld:Connect(function(position: Vector2, consumed: boolean)
	if not consumed then
		preview(position)
	end
end)
input.InputBegan:Connect(function(key: InputObject, consumed: boolean)
	if not consumed and key.UserInputType == Enum.UserInputType.MouseButton1 then
		preview(input:GetMouseLocation())
	end
end)

remote.OnClientEvent:Connect(function(id: number, nextMode: string, board: { number })
	if id < revision then
		return
	end
	revision, mode = id, nextMode
	for i, material in board do
		tile(i, material)
	end
	for _, button in buttons do
		button.Visible = mode == "edit"
	end
	ghost.Parent = nil
	apply.Visible = false
end)
remote:FireServer("sync")
