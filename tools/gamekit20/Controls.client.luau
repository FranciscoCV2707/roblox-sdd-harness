-- Local camera, touch/mouse/controller input and capped cosmetic feedback.
local Players = game:GetService("Players")
local Storage = game:GetService("ReplicatedStorage")
local Input = game:GetService("UserInputService")
local Run = game:GetService("RunService")
local Debris = game:GetService("Debris")
local player = Players.LocalPlayer
local c = require(Storage:WaitForChild("Shared"):WaitForChild("Config"))
local remote = Storage:WaitForChild("Gunner")
local arena = workspace:WaitForChild("Arena")
while player:GetAttribute("Side") == nil do
	player:GetAttributeChangedSignal("Side"):Wait()
end
local side = player:GetAttribute("Side")
local allies = {}
for i = 1, c.units do
	allies[i] = arena:WaitForChild("U" .. (side * c.units + i))
end

local ui = Instance.new("ScreenGui")
ui.Name = "Command"
ui.ResetOnSpawn = false
ui.Parent = player:WaitForChild("PlayerGui")
local function label(className, width, height, x, y)
	local obj = Instance.new(className)
	obj.AnchorPoint = Vector2.new(0.5, 0.5)
	obj.Position = UDim2.fromScale(x, y)
	obj.Size = UDim2.new(width, 0, 0, height)
	obj.BackgroundColor3 = Color3.fromHex("102739")
	obj.BackgroundTransparency = 0.12
	obj.TextColor3 = Color3.new(1, 1, 1)
	obj.TextSize = 15
	obj.TextWrapped = true
	obj.Font = Enum.Font.GothamBold
	obj.Parent = ui
	return obj
end
local status = label("TextLabel", 0.93, 50, 0.5, 0.10)
local aimGui = Instance.new("ScreenGui")
aimGui.Name = "Aim"
aimGui.IgnoreGuiInset = true
aimGui.ResetOnSpawn = false
aimGui.Parent = ui.Parent
local sight = label("TextLabel", 0.07, 20, 0.5, 0.5)
sight.Parent = aimGui
local marker = Instance.new("Highlight")
marker.FillTransparency = 1
marker.OutlineColor = Color3.fromHex("FFF799")
marker.DepthMode = Enum.HighlightDepthMode.Occluded
marker.Parent = workspace
sight.BackgroundTransparency = 1
sight.TextStrokeTransparency = 0.3
sight.Text = "+"
local function button(x, text, fn)
	local btn = label("TextButton", 0.23, 48, x, 0.9)
	btn.Text = text
	btn.Activated:Connect(fn)
	return btn
end

local selected, mode = 1, 1
local reduced, muted = false, false
local yaw = if side == 0 then -math.pi / 2 else math.pi / 2
local pitch = 0
local stick = Vector2.zero
local cursor = Vector2.new(0.5, 0.5)
local modes = { "Táctica", "Hombro", "Primera" }
local function cycle()
	selected = selected % c.units + 1
end
local function switch()
	mode = mode % 3 + 1
end
local function reduce()
	reduced = not reduced
end
local function mute()
	muted = not muted
end
local switchBtn = button(0.14, "C · Cámara", switch)
button(0.38, "Q · Unidad", cycle)
local reduceBtn = button(0.62, "R · Efectos", reduce)
local muteBtn = button(0.86, "M · Sonido", mute)

local function filter(model)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { model }
	return params
end

local function shoot(point)
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	if not point and mode == 1 then
		point = Vector2.new(camera.ViewportSize.X * cursor.X, camera.ViewportSize.Y * cursor.Y)
	end
	local ray = if point
		then camera:ViewportPointToRay(point.X, point.Y)
		else camera:ViewportPointToRay(camera.ViewportSize.X / 2, camera.ViewportSize.Y / 2)
	local model = allies[selected]
	local hit = workspace:Raycast(ray.Origin, ray.Direction * 1200, filter(model))
	remote:FireServer(
		model:GetAttribute("Index"),
		if hit then hit.Position else ray.Origin + ray.Direction * 100
	)
end
Input.InputBegan:Connect(function(input, busy)
	if busy then
		return
	end
	local key = input.KeyCode
	if key == Enum.KeyCode.C or key == Enum.KeyCode.ButtonY then
		switch()
	elseif key == Enum.KeyCode.Q or key == Enum.KeyCode.ButtonX then
		cycle()
	elseif key == Enum.KeyCode.R or key == Enum.KeyCode.ButtonB then
		reduce()
	elseif key == Enum.KeyCode.M or key == Enum.KeyCode.ButtonL1 then
		mute()
	elseif key == Enum.KeyCode.ButtonR2 or key == Enum.KeyCode.Space then
		shoot(nil)
	elseif input.UserInputType == Enum.UserInputType.MouseButton1 then
		shoot(Input:GetMouseLocation())
	elseif input.UserInputType == Enum.UserInputType.MouseButton2 then
		Input.MouseBehavior = Enum.MouseBehavior.LockCurrentPosition
	end
end)
Input.InputEnded:Connect(function(input)
	if input.UserInputType == Enum.UserInputType.MouseButton2 then
		Input.MouseBehavior = Enum.MouseBehavior.Default
	end
	if input.KeyCode == Enum.KeyCode.Thumbstick2 then
		stick = Vector2.zero
	end
end)
Input.TouchTapInWorld:Connect(function(point, busy)
	if not busy then
		shoot(point)
	end
end)
local function orbit(dx, dy)
	yaw -= dx
	pitch = math.clamp(pitch - dy, -0.9, 0.5)
end
Input.InputChanged:Connect(function(input, busy)
	if input.KeyCode == Enum.KeyCode.Thumbstick2 then
		stick = Vector2.new(input.Position.X, -input.Position.Y)
	elseif
		not busy
		and (
			input.UserInputType == Enum.UserInputType.Touch
			or (
				input.UserInputType == Enum.UserInputType.MouseMovement
				and Input:IsMouseButtonPressed(Enum.UserInputType.MouseButton2)
			)
		)
	then
		orbit(input.Delta.X * 0.006, input.Delta.Y * 0.006)
	end
end)

local kick, marked, lastSound = 0, 0, 0
local ping = Instance.new("Sound")
ping.SoundId = "rbxasset://sounds/electronicpingshort.wav"
ping.Parent = ui
local budget, lastReset = 0, 0
remote.OnClientEvent:Connect(function(a, b, hit, shooter)
	local own = shooter == player
	local now = os.clock()
	if now - lastReset >= 0.25 then
		budget = 0
		lastReset = now
	end
	if own then
		kick = if hit then 0.035 else 0.01
		if hit then
			marked = now + 0.17
		end
	elseif budget >= 6 then
		return
	end
	budget += 1
	if hit and not muted and (own or now - lastSound > 0.24) then
		lastSound = now
		ping.Volume = if own then 0.3 else 0.08
		ping.PlaybackSpeed = if own then 1.25 else 0.9
		ping:Play()
	end
	if reduced or (b - a).Magnitude < 0.1 then
		return
	end
	local beam = Instance.new("Part")
	beam.Anchored = true
	beam.CanCollide, beam.CanTouch, beam.CanQuery = false, false, false
	beam.Material = Enum.Material.Neon
	beam.Color = if hit then Color3.fromHex("FFE495") else Color3.fromHex("BADEFF")
	beam.Size = Vector3.new(0.1, 0.1, (b - a).Magnitude)
	beam.CFrame = CFrame.lookAt((a + b) / 2, b)
	beam.Parent = workspace
	if hit then
		local spark = Instance.new("Attachment")
		spark.Position = Vector3.new(0, 0, -beam.Size.Z / 2)
		spark.Parent = beam
		local fx = Instance.new("ParticleEmitter")
		fx.Rate = 0
		fx.Size = NumberSequence.new(0.4, 0)
		fx.Parent = spark
		fx:Emit(if own then 6 else 2)
	end
	Debris:AddItem(beam, 0.14)
end)

local hidden, anchor
local function hide(model)
	if hidden == model then
		return
	end
	for _, ally in allies do
		for _, p in ally:GetChildren() do
			if p:IsA("BasePart") then
				p.LocalTransparencyModifier = if ally == model then 1 else 0
			end
		end
	end
	hidden = model
end
local function render(dt)
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	camera.CameraType = Enum.CameraType.Scriptable
	for _ = 1, c.units do
		if (allies[selected]:GetAttribute("HP") or 0) > 0 then
			break
		end
		cycle()
	end
	local model = allies[selected]
	local hp = model:GetAttribute("HP") or 0
	local view = if hp > 0 then mode else 1
	local p = model:GetPivot().Position
	hide(if view == 3 then model else nil)
	marker.Adornee = model
	marker.Enabled = view ~= 3 and hp > 0
	if stick.Magnitude > 0.15 then
		if view == 1 then
			cursor = Vector2.new(
				math.clamp(cursor.X + stick.X * dt * 0.4, 0, 1),
				math.clamp(cursor.Y + stick.Y * dt * 0.4, 0, 1)
			)
		else
			orbit(stick.X * dt * 2.8, stick.Y * dt * 2.8)
		end
	end
	sight.Position = if view == 1 then UDim2.fromScale(cursor.X, cursor.Y) else UDim2.fromScale(0.5, 0.5)
	if not anchor or (anchor - p).Magnitude > 14 or reduced then
		anchor = p
	end
	anchor = anchor:Lerp(p, 1 - math.exp(-16 * dt))
	kick *= math.exp(-18 * dt)
	local look = CFrame.fromOrientation(pitch + (if reduced then 0 else kick), yaw, 0).LookVector
	if view == 1 then
		local aspect = camera.ViewportSize.X / math.max(camera.ViewportSize.Y, 1)
		local height = c.size * 10 * 1.03 / math.max(0.2, math.min(aspect, 1))
		camera.CFrame = CFrame.lookAt(Vector3.new(0, height, 0), Vector3.zero, Vector3.new(0, 0, -1))
		camera.Focus = CFrame.new()
	elseif view == 2 then
		local delta = -look * 12 + Vector3.new(0, 5, 0)
		local wall = workspace:Raycast(anchor, delta, filter(model))
		local eye = if wall then wall.Position - delta.Unit * 0.5 else anchor + delta
		camera.CFrame = CFrame.lookAt(eye, anchor + look * 30)
		camera.Focus = CFrame.new(anchor)
	else
		local eye = anchor + Vector3.new(0, 1, 0)
		camera.CFrame = CFrame.lookAt(eye, eye + look)
		camera.Focus = CFrame.new(eye + look * 30)
	end
	sight.Text = if os.clock() < marked then "✕" else "+"
end
Run:BindToRenderStep("ArenaCamera", Enum.RenderPriority.Camera.Value + 1, render)
while ui.Parent do
	status.Text = string.format(
		"%s  •  Azul %d / Rojo %d  •  %s %d (%d)\n%s",
		arena:GetAttribute("Status") or "",
		arena:GetAttribute("Blue") or 0,
		arena:GetAttribute("Red") or 0,
		if side == 0 then "Azul" else "Rojo",
		selected,
		allies[selected]:GetAttribute("HP") or 0,
		if mode == 1 then "Toca al rival para disparar" else "Arrastra para apuntar"
	)
	switchBtn.Text = "C · " .. modes[mode]
	reduceBtn.Text = if reduced then "R · Reducido" else "R · Efectos"
	muteBtn.Text = if muted then "M · Silencio" else "M · Sonido"
	task.wait(0.15)
end
