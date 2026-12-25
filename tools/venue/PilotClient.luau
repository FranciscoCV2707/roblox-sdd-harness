-- Acciones de QA en Studio. Sólo navega al punto accesible y usa controles de juego.
local run = game:GetService("RunService")
if not run:IsStudio() or game.PlaceId ~= 0 or game.GameId ~= 0 then
	return
end
local cfg = game:GetService("HttpService"):JSONDecode([=[__PILOT_CONFIG__]=])
local ticket = cfg.ticket
local marker = assert(game:GetService("ReplicatedStorage"):WaitForChild(ticket, 10))
local rpc = assert(marker:WaitForChild("Controls", 35))
local player = game:GetService("Players").LocalPlayer
local gui = assert(player:WaitForChild("PlayerGui", 15))
local venue = assert(workspace:WaitForChild("Venue", 20))
local uis = game:GetService("UserInputService")
local input
local mobile = false
local frames, elapsed, worst, sent = 0, 0, 0, 0
-- Histograma acotado de intervalos de medio ms. Las sesiones largas usan el
-- mismo espacio que las cortas. Se conserva también el máximo sin redondear.
local buckets = table.create(4001, 0)
local slowFrames, readings, firstMb, peakMb, lastMb, nextRead = 0, 0, 0, 0, 0, 0
local stats = game:GetService("Stats")
local function memory()
	local mb = stats:GetTotalMemoryUsageMb()
	if mb > 0 and mb < math.huge then
		readings += 1
		if readings == 1 then
			firstMb = mb
		end
		peakMb, lastMb = math.max(peakMb, mb), mb
	end
	nextRead = elapsed + 1
end

local function percentile(fraction)
	local total, rank = 0, math.ceil(frames * fraction)
	for i, count in buckets do
		total += count
		if total >= rank then
			return if i == 4001 then worst * 1000 else math.min(worst * 1000, i / 2)
		end
	end
	return worst * 1000
end

local sampling = run.RenderStepped:Connect(function(dt)
	if dt <= 0 or dt >= math.huge then
		return
	end
	buckets[math.min(4001, math.ceil(dt * 2000))] += 1
	if dt >= 0.1 then
		slowFrames += 1
	end
	frames += 1
	elapsed += dt
	worst = math.max(worst, dt)
	if elapsed >= nextRead then
		memory()
	end
end)

local function waitFor(seconds, fn, message)
	local stop = os.clock() + seconds
	repeat
		if fn() then
			return
		end
		task.wait(0.06)
	until os.clock() >= stop
	error(message)
end

local function visible(screen, name)
	local obj = screen:FindFirstChild(name, true)
	if not obj or not screen.Enabled then
		return false
	end
	local item = obj
	while item and item ~= screen do
		if item:IsA("GuiObject") and not item.Visible then
			return false
		end
		item = item.Parent
	end
	return obj.AbsoluteSize.X > 0 and obj.AbsoluteSize.Y > 0
end

local function tap(point, duration)
	assert(not uis:GetFocusedTextBox(), "Hay un campo de texto activo")
	if mobile then
		input:SendTouch(1, Enum.UserInputState.Begin, point)
		task.wait(duration)
		input:SendTouch(1, Enum.UserInputState.End, point)
	else
		input:SendMousePosition(point)
		task.wait(0.06)
		input:SendMouseButton(point, Enum.UserInputType.MouseButton1, true, 0)
		task.wait(duration)
		input:SendMouseButton(point, Enum.UserInputType.MouseButton1, false, 0)
	end
	sent += 1
end

local function button(screen, name)
	waitFor(6, function()
		return visible(screen, name)
	end, "No se ve " .. name)
	local obj = assert(screen:FindFirstChild(name, true))
	assert(obj:IsA("GuiButton") and obj.Interactable and obj.Active, "Control desactivado")
	local inset = if screen.IgnoreGuiInset then Vector2.zero else game:GetService("GuiService"):GetGuiInset()
	local point = obj.AbsolutePosition + obj.AbsoluteSize / 2 + inset
	local viewport = workspace.CurrentCamera.ViewportSize
	assert(
		point.X >= 0 and point.Y >= 0 and point.X < viewport.X and point.Y < viewport.Y,
		"Control fuera de pantalla"
	)
	tap(point, 0.09)
	task.wait(0.12)
end

local function navigate(host)
	local actor = assert(player.Character, "Falta avatar")
	local human = assert(actor:FindFirstChildOfClass("Humanoid"))
	local root = assert(human.RootPart, "Falta pivote")
	local target = assert(host:GetAttribute("Approach"))
	local function gap(point)
		return ((root.Position - point) * Vector3.new(1, 0, 1)).Magnitude
	end
	if gap(target) > 1.4 then
		local path = game:GetService("PathfindingService"):CreatePath({ AgentRadius = 2, AgentHeight = 5 })
		path:ComputeAsync(root.Position, target)
		assert(path.Status == Enum.PathStatus.Success, "Ruta bloqueada")
		for _, point in path:GetWaypoints() do
			if point.Action == Enum.PathWaypointAction.Jump then
				human.Jump = true
			end
			human:MoveTo(point.Position)
			waitFor(4, function()
				return gap(point.Position) <= 1.35
			end, "No se alcanzó " .. host.Name)
		end
		human:MoveTo(root.Position)
	end
	assert(human.Health > 0 and gap(target) <= 2, "Avatar fuera de posición")
	return root
end

local function interact(host)
	local root = navigate(host)
	local prompt = assert(host:FindFirstChildOfClass("ProximityPrompt"))
	assert(
		prompt.Enabled and (root.Position - host.Position).Magnitude <= prompt.MaxActivationDistance,
		"Sin alcance"
	)
	local camera = workspace.CurrentCamera
	local original, pos = camera.CameraType, camera.CFrame
	local ok, err = pcall(function()
		local dir = (root.Position - host.Position) * Vector3.new(1, 0, 1)
		local offset = if dir.Magnitude < 0.05 then Vector3.zAxis else dir.Unit
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame = CFrame.lookAt(root.Position + offset * 7 + Vector3.yAxis * 6, host.Position)
		task.wait(0.35)
		assert(not uis:GetFocusedTextBox(), "Campo activo")
		if mobile then
			tap(camera.ViewportSize / 2, prompt.HoldDuration + 0.15)
		else
			input:SendKey(true, prompt.KeyboardKeyCode, false)
			task.wait(prompt.HoldDuration + 0.15)
			input:SendKey(false, prompt.KeyboardKeyCode, false)
			sent += 1
		end
	end)
	camera.CameraType, camera.CFrame = original, pos
	if not ok then
		error(err)
	end
end

local stages = { Order = "seated", Serve = "ready", Collect = "bill" }
local function step(action, count)
	local hud = assert(gui:WaitForChild("VenueHUD", 10))
	if action == "Play" then
		mobile = cfg.mobile and count == 1
		input = assert(uis:CreateVirtualInput(), "Studio no ofrece entradas virtuales")
		input.ScreenInsets = Enum.ScreenInsets.None
		button(hud, "Play")
		waitFor(6, function()
			return not visible(hud, "Play") and visible(hud, "Objective") and visible(hud, "Counter")
		end, "No se ve el HUD")
	elseif action == "Results" then
		waitFor(4, function()
			return visible(hud, "Results") and visible(hud, "ResultTitle")
		end, "Falta el resultado visible")
		sampling:Disconnect()
		memory()
		local errors = 0
		for _, item in game:GetService("LogService"):GetLogHistory() do
			if item.messageType == Enum.MessageType.MessageError then
				errors += 1
			end
		end
		return {
			visible = true,
			inputs = sent,
			frames = frames,
			fps = frames / elapsed,
			worst_ms = 1000 * worst,
			p50_ms = percentile(0.5),
			p95_ms = percentile(0.95),
			p99_ms = percentile(0.99),
			stalls = slowFrames,
			memory_samples = readings,
			first_mb = firstMb,
			peak_mb = peakMb,
			last_mb = lastMb,
			errors = errors,
		}
	elseif action == "Seat1" then
		local controls = assert(gui:WaitForChild("VenueControls", 5))
		button(controls, "Overhead")
		button(controls, "Group")
		button(controls, "Seat1")
		waitFor(4, function()
			return venue.Table1:GetAttribute("Stage") == "seated"
				and player:GetAttribute("VenueOverhead") == false
		end, "No se confirmó la reserva")
	else
		local stage = stages[action]
		local host = assert(venue:FindFirstChild(if stage then "Table1" else action))
		if stage then
			waitFor(10, function()
				return host:GetAttribute("Stage") == stage
			end, "No llegó la etapa " .. stage)
		elseif cfg.genre == "tycoon" then
			local price = if action == "Tech" then 20 elseif action == "Upgrade" then 30 else 10
			waitFor(32, function()
				return venue:GetAttribute("Score") >= price
			end, "Faltan recursos")
		end
		interact(host)
	end
	return { sent = sent }
end
rpc.OnClientInvoke = function(action, count)
	local ok, data = pcall(step, action, count)
	return if ok then data else { error = string.sub(tostring(data), 1, 190) }
end
marker:WaitForChild("Ready", 5):FireServer()
