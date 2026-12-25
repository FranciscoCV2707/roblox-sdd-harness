-- Fragmento de Client para una partida local. Solo usa entradas y navegación de avatar.
assert(run:IsRunning() and run:IsClient(), "Se requiere una simulación de cliente")
local player = assert(game:GetService("Players").LocalPlayer)
local gui = assert(player:WaitForChild("PlayerGui", 10))
local hud = assert(gui:WaitForChild("CourseHUD", 10))
local camera = assert(workspace.CurrentCamera)
local start = os.clock()
local endTime = start + cmd.timeout
local function check()
	assert(os.clock() < endTime, "Límite de etapa")
	assert(game.PlaceId == 0 and game.GameId == 0 and run:IsRunning(), "Terminó la prueba local")
end
local function untilReady(fn, seconds, reason)
	local deadline = math.min(endTime, os.clock() + seconds)
	repeat
		check()
		if fn() then
			return
		end
		task.wait(0.06)
	until os.clock() >= deadline
	error(reason)
end
local function visible()
	local goal = hud:FindFirstChild("Goal", true)
	if not goal or not goal:IsA("TextLabel") or goal.Text == "" or not (goal.Visible and hud.Enabled) then
		return false
	end
	local pos, size, vp = goal.AbsolutePosition, goal.AbsoluteSize, camera.ViewportSize
	return size.X > 0
		and size.Y > 0
		and pos.X >= 0
		and pos.Y >= 0
		and pos.X + size.X <= vp.X + 1
		and pos.Y + size.Y <= vp.Y + 1
end
untilReady(visible, 6, "El objetivo del HUD no está visible")
local uis = game:GetService("UserInputService")
local input = assert(uis:CreateVirtualInput())
local mobile = cmd.profile == "mobile"
local sent = 0
local function controls()
	check()
	assert(not uis:GetFocusedTextBox(), "Hay un campo de texto activo")
end
local keys = {}
local function hold(k, down)
	if keys[k] ~= down and (down or keys[k]) then
		if down then
			controls()
			sent += 1
		end
		input:SendKey(down, k, false)
		keys[k] = down
	end
end
local function press(k, seconds)
	hold(k, true)
	task.wait(seconds)
	hold(k, false)
end
local function tap(pos, seconds)
	controls()
	input.ScreenInsets = Enum.ScreenInsets.None
	if mobile then
		input:SendTouch(1, Enum.UserInputState.Begin, pos)
		task.wait(seconds)
		input:SendTouch(1, Enum.UserInputState.End, pos)
	else
		input:SendMousePosition(pos)
		input:SendMouseButton(pos, Enum.UserInputType.MouseButton1, true, 0)
		task.wait(seconds)
		input:SendMouseButton(pos, Enum.UserInputType.MouseButton1, false, 0)
	end
	sent += 1
end

local function actor()
	local c = assert(player.Character, "Falta el avatar")
	local h = assert(c:FindFirstChildOfClass("Humanoid"))
	assert(h.Health > 0 and h.RootPart, "El avatar cayó")
	return h, h.RootPart
end
-- Recorrer el mapa con la física habilitada, sin saltar paredes ni teletransportarse.
local function approach(target, radius)
	local human, root = actor()
	local delta = root.Position - target
	if delta.Magnitude <= radius then
		return
	end
	local path = game:GetService("PathfindingService"):CreatePath({ AgentRadius = 2, AgentHeight = 5 })
	local flat = Vector3.new(delta.X, 0, delta.Z)
	local offset = if radius > 4 and flat.Magnitude > 0.01
		then flat.Unit * math.min(radius * 0.55, 3.8)
		else Vector3.zero
	path:ComputeAsync(root.Position, target + offset)
	assert(path.Status == Enum.PathStatus.Success, "No se encontró un camino")
	for _, point in path:GetWaypoints() do
		check()
		if (root.Position - target).Magnitude <= radius then
			human:MoveTo(root.Position)
			return
		end
		if point.Action == Enum.PathWaypointAction.Jump then
			press(Enum.KeyCode.Space, 0.1)
		end
		human:MoveTo(point.Position)
		untilReady(function()
			local gap = (root.Position - point.Position) * Vector3.new(1, 0, 1)
			return gap.Magnitude <= 1.2 or (root.Position - target).Magnitude <= radius
		end, 4, "Bloqueo en la ruta")
	end
	human:MoveTo(root.Position)
	assert((root.Position - target).Magnitude <= radius + 0.7, "Control fuera de alcance")
end

local function interact(host, n, delay)
	local prompt = assert(host:FindFirstChildOfClass("ProximityPrompt"), "Falta el control de " .. host.Name)
	untilReady(function()
		return prompt.Enabled
	end, 5, "Control desactivado")
	local limit = prompt.MaxActivationDistance
	approach(host.Position, math.min(limit - 0.65, 5))
	local _, root = actor()
	local original = camera.CameraType
	local pos = camera.CFrame
	local direction = (host.Position - root.Position) * Vector3.new(1, 0, 1)
	local offset = if direction.Magnitude < 0.05 then Vector3.zAxis else -direction.Unit
	camera.CameraType = Enum.CameraType.Scriptable
	camera.CFrame = CFrame.lookAt(root.Position + offset * 7 + Vector3.yAxis * 6, host.Position)
	task.wait(0.24)
	for i = 1, n or 1 do
		if mobile then
			tap(camera.ViewportSize / 2, prompt.HoldDuration + 0.13)
		else
			press(prompt.KeyboardKeyCode, prompt.HoldDuration + 0.12)
		end
		if i < (n or 1) then
			task.wait(delay or 0.35)
		end
	end
	camera.CameraType = original
	camera.CFrame = pos
end

local function drive(room)
	local h = actor()
	untilReady(function()
		return h.SeatPart and h.SeatPart.Name == "SkimmerSeat" and player:GetAttribute("DriveGate") ~= nil
	end, 3, "Falta el asiento o el primer arco")
	local gates = {}
	for _, child in room:GetChildren() do
		local board = child:FindFirstChildOfClass("BillboardGui")
		local label = board and board:FindFirstChildOfClass("TextLabel")
		local index = label and tonumber(label.Text:match("^Arco (%d+)$"))
		if index then
			gates[index] = child.Position
		end
	end
	while not player:GetAttribute("Done_drive") do
		check()
		local seat = assert(h.SeatPart, "Se perdió el asiento")
		local nextGate = assert(gates[player:GetAttribute("DriveGate")], "Puerta ausente")
		local d = seat.CFrame:VectorToObjectSpace(nextGate - seat.Position)
		local angle = math.atan2(d.X, -d.Z)
		hold(Enum.KeyCode.A, angle < -0.23)
		hold(Enum.KeyCode.D, angle > 0.23)
		hold(Enum.KeyCode.W, math.abs(angle) < 0.65)
		task.wait(0.09)
	end
	for _, key in { Enum.KeyCode.A, Enum.KeyCode.D, Enum.KeyCode.W } do
		hold(key, false)
	end
	press(Enum.KeyCode.Space, 0.15)
	untilReady(function()
		return h.SeatPart == nil
	end, 3, "No se pudo salir del aerodeslizador")
end

local function solve(room)
	local function use(name, n, delay)
		local target = assert(room:FindFirstChild(name, true), "Falta " .. name)
		interact(target, n, delay)
	end
	local function action(name)
		for _, obj in room:GetDescendants() do
			if obj:IsA("ProximityPrompt") and obj.ActionText == name then
				interact(obj.Parent)
				return
			end
		end
		error("Falta la acción " .. name)
	end
	if cmd.controls then
		for _, control in cmd.controls do
			check()
			if control.prompt then
				use(control.prompt)
			elseif control.action then
				action(control.action)
			elseif control.key then
				press(assert(Enum.KeyCode[control.key]), control.ms / 1000)
			elseif control.button then
				local button = assert(hud:FindFirstChild(control.button, true))
				assert(button:IsA("GuiButton") and button.Visible and button.Active)
				local inset = if hud.IgnoreGuiInset
					then Vector2.zero
					else game:GetService("GuiService"):GetGuiInset()
				tap(button.AbsolutePosition + button.AbsoluteSize / 2 + inset, 0.12)
			else
				task.wait(control.wait / 1000)
			end
		end
	elseif cmd.room == "systems" then
		for _, item in cmd.circuits do
			if item.mode == "defense" then
				for wave = 1, cmd.waves do
					use("defense_1", if wave == 1 then 2 else 1)
					task.wait(0.35)
					use("defense_2")
					local function invaded()
						local remaining = player:GetAttribute("ChallengeRemaining")
						if remaining ~= nil then
							return remaining > 0
						end
						return (player:GetAttribute("ChallengeHint") or ""):find("Invasores", 1, true)
					end
					untilReady(function()
						return invaded()
					end, 4, "No empezó la oleada")
					untilReady(function()
						return not invaded()
					end, 26, "La oleada sigue activa")
				end
			else
				for k, delay in item.delays do
					use(item.mode .. "_" .. k)
					task.wait(delay + 0.25)
				end
			end
		end
	elseif cmd.room == "inventory" then
		use("mine", 3)
		use("trade")
		use("craft")
		if cmd.profile == "collector" then
			use("equip")
			untilReady(function()
				return player.Character:FindFirstChild("MiningPick")
			end, 4, "Falta el pico equipado")
		end
	elseif cmd.room == "story" then
		for _, id in cmd.choices do
			use("Choice" .. id)
		end
	elseif cmd.room == "plot" then
		action("Reclamar")
		untilReady(function()
			return player:GetAttribute("PlotNumber")
		end, 3, "No quedó asignada la parcela")
		local plot = assert(room:FindFirstChild("Plot_" .. player:GetAttribute("PlotNumber")))
		interact(assert(plot:WaitForChild("Cell_5", 5)))
	elseif cmd.room == "actors" then
		if cmd.hunt then
			use("Radio")
		end
		action("Enviar al técnico")
	elseif cmd.room == "combat" then
		use("hit", 23, 0.54)
	elseif cmd.room == "drive" then
		action("Pilotar · salta para salir")
		drive(room)
	elseif cmd.room == "dungeon" then
		action("Recoger llave")
		untilReady(function()
			return player:GetAttribute("DungeonKey")
		end, 3, "No se obtuvo la llave")
		action("Desbloquear y salir")
	else
		error("Falta un recorrido local")
	end
	untilReady(function()
		return player:GetAttribute("Done_" .. cmd.room) == true
	end, 45, "No se completó la actividad")
end

local function goal()
	local course = assert(workspace:FindFirstChild("Course"))
	local station = assert(course:FindFirstChild("Goal_" .. cmd.index))
	local function advanced()
		return player:GetAttribute("GoalIndex") == cmd.index + 1
	end
	assert(player:GetAttribute("GoalIndex") == cmd.index, "Estación inesperada")
	if cmd.kind == "drive" then
		interact(station)
		hold(Enum.KeyCode.W, true)
		untilReady(advanced, cmd.count * 3 + 4, "Falta una vuelta")
		hold(Enum.KeyCode.W, false)
	elseif cmd.kind == "survive" then
		approach(station.Position, 6)
		untilReady(advanced, cmd.count * 2 + 3, "Sin supervivencia")
	elseif cmd.kind == "race" then
		while not advanced() do
			check()
			local count = player:GetAttribute("GoalCount")
			local dest = if count % 2 == 0 then station else station:FindFirstChild("Return")
			approach(dest.Position, 4.0)
			task.wait(0.25)
		end
	else
		while not advanced() do
			check()
			interact(station)
			task.wait(0.12)
		end
	end
end

local function visit()
	local plaza = workspace:FindFirstChild("Activities")
	if cmd.profile == "beginner" then
		task.wait(0.9)
	end
	if cmd.op == "goal" then
		goal()
	elseif cmd.op == "reset" then
		untilReady(function()
			return player:GetAttribute("Round") == 2
		end, cmd.seconds + 5, "No se reinició la ronda")
	elseif cmd.op == "enter" then
		interact(assert(plaza:FindFirstChild("Gate_" .. cmd.room)))
		untilReady(function()
			return player:GetAttribute("Activity") == cmd.room
		end, 5, "No se entró en la sala")
	elseif cmd.op == "leave" then
		interact(assert(plaza[cmd.room]:FindFirstChild("Return")))
		untilReady(function()
			return player:GetAttribute("Activity") == ""
		end, 5, "No se pudo regresar")
	elseif cmd.op == "solve" then
		solve(assert(plaza:WaitForChild(cmd.room, 5)))
	end
end

local original = camera.CameraType
local ok, err = pcall(visit)
for key in keys do
	hold(key, false)
end
camera.CameraType = original
if not ok then
	return result({ error = tostring(err) })
end
return result({ hud = visible(), sent = sent })
