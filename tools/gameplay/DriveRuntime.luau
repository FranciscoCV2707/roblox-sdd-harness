--!strict
local Drive = require(script.Parent.Drive)
local Players = game:GetService("Players")
local Runtime = {}
type Vehicle = { model: Model, seat: VehicleSeat, pilot: Humanoid, physics: Drive.State, grace: number }
local V = Vector3.new

local function block(parent: Instance, pos: Vector3, size: Vector3, color: Color3, glow: boolean): Part
	local p = Instance.new("Part")
	p.Name = "Circuit"
	p.CanCollide, p.CanTouch = false, false
	p.Anchored = true
	p.Color, p.Size, p.Position = color, size, pos
	p.Material = if glow then Enum.Material.Neon else Enum.Material.Metal
	p.Parent = parent
	return p
end

local function sign(part: Part, name: string)
	local board = Instance.new("BillboardGui")
	board.Adornee = part
	board.MaxDistance = 105
	board.Size = UDim2.fromOffset(90, 29)
	board.Parent = part
	local text = Instance.new("TextLabel")
	text.Size = UDim2.fromScale(1, 1)
	text.Font = Enum.Font.GothamBold
	text.TextColor3 = Color3.new(1, 1, 1)
	text.BackgroundColor3 = Color3.fromRGB(18, 31, 46)
	text.TextSize, text.Text = 16, name
	text.Parent = board
	Instance.new("UICorner", text)
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local active: { [Player]: Vehicle } = {}
	local cooldown: { [Player]: number } = {}
	local ink, accent, trim =
		Color3.fromHex(config.palette.ink),
		Color3.fromHex(config.palette.accent),
		Color3.fromHex(config.palette.secondary)
	local event = Instance.new("RemoteEvent")
	event.Name = "HarnessPilot"
	event.Parent = game:GetService("ReplicatedStorage")
	local function remove(player: Player)
		local v = active[player]
		if not v then
			return
		end
		active[player] = nil
		if v.seat.Occupant == v.pilot then
			v.pilot.Sit = false
		end
		v.model:Destroy()
		player:SetAttribute("DriveGate", nil)
	end
	local function seated(v: Vehicle, player: Player): boolean
		local part = v.pilot.RootPart
		return v.seat.Occupant == v.pilot
			and v.pilot.Parent == player.Character
			and v.pilot.Health > 0
			and part ~= nil
			and (part.Position - v.seat.Position).Magnitude <= 12
	end
	event.OnServerEvent:Connect(function(player: Player, seat: unknown, gas: unknown, steer: unknown)
		local v = active[player]
		if
			not v
			or seat ~= v.seat
			or type(gas) ~= "number"
			or type(steer) ~= "number"
			or not seated(v, player)
		then
			return
		end
		Drive.input(v.physics, gas, steer, workspace:GetServerTimeNow())
	end)
	for _, side in { -1, 1 } do
		block(root, origin + V(50 * side, 0.25, -2), V(0.8, 0.5, 96), trim, true)
		block(root, origin + V(0, 0.25, 48 * side - 2), V(100, 0.5, 0.8), trim, true)
	end
	for i, gate in Drive.gates do
		local center = origin + V(gate.x, 0, gate.z)
		local color = if i == 3 then accent else trim
		for _, side in { -1, 1 } do
			block(root, center + V(7 * side, 5, 0), V(0.6, 10, 0.6), color, true)
		end
		sign(block(root, center + V(0, 10, 0), V(15, 0.7, 1), ink, false), "Arco " .. i)
		block(root, center + V(0, 0.08, 0), V(13, 0.15, 4), color, false)
	end
	local function launch(player: Player, pad: Part)
		local now = workspace:GetServerTimeNow()
		local avatar = player.Character
		local human = avatar and avatar:FindFirstChildOfClass("Humanoid")
		local body = human and human.RootPart
		if
			active[player]
			or now < (cooldown[player] or 0)
			or not human
			or human.Health <= 0
			or human.Sit
			or not body
			or not ((body.Position - pad.Position).Magnitude <= 9)
		then
			return
		end
		cooldown[player] = now + 2
		local model = Instance.new("Model")
		model.Name = "Skimmer"
		local seat = Instance.new("VehicleSeat")
		seat.Name = "SkimmerSeat"
		seat.Anchored, seat.CanCollide, seat.CanTouch = true, false, false
		seat.Color, seat.Size = ink, V(2.5, 0.5, 2.8)
		local position = pad.Position + V(0, 0.5, -5)
		seat.Position, seat.Parent = position, model
		model.PrimaryPart = seat
		block(model, position + V(0, -0.6, 0), V(4, 0.8, 6), ink, false)
		block(model, position + V(0, 0, -2.6), V(3.7, 0.6, 1), accent, false)
		for _, side in { -1, 1 } do
			block(model, position + V(side * 2.1, 0, 0), V(0.7, 0.9, 5), accent, false)
			block(model, position + V(side * 2.1, 0, 2.6), V(0.65, 0.5, 0.4), trim, true)
		end
		model.Parent = root
		active[player] = {
			model = model,
			seat = seat,
			pilot = human,
			physics = Drive.new(position.X - origin.X, now),
			grace = now + 1,
		}
		player:SetAttribute("DriveGate", 1)
		seat:Sit(human)
	end
	for _, x in { -27, -9, 9, 27 } do
		local pad = block(root, origin + V(x, 1.5, 35), V(4, 3, 2.5), accent, false)
		local prompt = Instance.new("ProximityPrompt")
		prompt.ObjectText = "Arcos 1 → 2 → 3 · " .. (config.laps or 1) .. " vuelta(s)"
		prompt.ActionText = "Pilotar · salta para salir"
		prompt.MaxActivationDistance = 8
		prompt.HoldDuration = 0.25
		prompt.Parent = pad
		prompt.Triggered:Connect(function(player: Player)
			launch(player, pad)
		end)
	end
	local leaving = Players.PlayerRemoving:Connect(function(player: Player)
		remove(player)
		cooldown[player] = nil
	end)
	local listener = game:GetService("RunService").Heartbeat:Connect(function()
		local now = workspace:GetServerTimeNow()
		for player, v in active do
			if not seated(v, player) then
				if now >= v.grace then
					remove(player)
				end
				continue
			end
			local state = v.physics
			local before = state.nextGate
			local laps = tonumber(player:GetAttribute("DriveLaps")) or 0
			local finish = Drive.step(state, now, if config.laps then laps else 0)
			v.model:PivotTo(CFrame.new(origin + V(state.x, 2, state.z)) * CFrame.Angles(0, -state.yaw, 0))
			if before ~= state.nextGate then
				player:SetAttribute("DriveGate", state.nextGate)
			end
			if finish then
				player:SetAttribute("DriveLaps", laps + 1)
				if laps + 1 >= (config.laps or 1) then
					completed:Fire(player)
				end
			end
		end
	end)
	root.Destroying:Connect(function()
		listener:Disconnect()
		leaving:Disconnect()
		event:Destroy()
		for player in active do
			remove(player)
		end
	end)
end

return Runtime
