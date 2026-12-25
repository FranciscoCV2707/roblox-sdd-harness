--!strict
local Art = require(script.Parent.Art)
local World = {}
local verbs: { [string]: string } = {
	collect = "Recoger",
	quest = "Entregar",
	dialogue = "Hablar",
	trade = "Intercambiar",
	craft = "Fabricar",
	build = "Construir",
	combat = "Golpear",
	drive = "Conducir",
	survive = "Resistir",
	race = "Correr",
	stealth = "Cruzar",
	puzzle = "Activar",
}

local function block(
	parent: Instance,
	name: string,
	color: Color3,
	pos: Vector3,
	size: Vector3,
	solid: boolean
): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = solid
	p.CanQuery = solid
	p.CanTouch = false
	p.Size, p.Position, p.Color = size, pos, color
	p.Material = Enum.Material.SmoothPlastic
	p.Parent = parent
	return p
end

local function marker(part: Part, label: string, color: Color3)
	local sign = Instance.new("BillboardGui")
	sign.Size = UDim2.fromOffset(150, 46)
	sign.StudsOffsetWorldSpace = Vector3.new(0, 5.4, 0)
	sign.MaxDistance = 32
	sign.Name = "Marker"
	sign.Parent = part
	local caption = Instance.new("TextLabel")
	caption.BackgroundTransparency = 0.14
	caption.BackgroundColor3 = color
	caption.Size = UDim2.fromScale(1, 1)
	caption.TextColor3 = Color3.new(1, 1, 1)
	caption.Font = Enum.Font.GothamBold
	caption.Text = label
	caption.TextWrapped = true
	caption.TextSize = 14
	caption.Parent = sign
	Instance.new("UICorner", caption)
end

function World.spawn(config: any): { BasePart }
	local root = Instance.new("Folder")
	root.Name = "Course"
	root.Parent = workspace
	local c = config.palette
	local ground, accent, secondary, ink =
		Color3.fromHex(c.ground), Color3.fromHex(c.accent), Color3.fromHex(c.secondary), Color3.fromHex(c.ink)
	local depth = math.ceil(#config.goals / 6) * 24
	local floor =
		block(root, "Ground", ground, Vector3.new(60, -1, -depth / 2), Vector3.new(164, 2, depth + 44), true)
	floor.Material = Enum.Material.Slate
	local spawnPoint = Instance.new("SpawnLocation")
	spawnPoint.Anchored, spawnPoint.Neutral = true, true
	spawnPoint.Duration = 0
	spawnPoint.Size = Vector3.new(10, 1, 10)
	spawnPoint.Position = Vector3.new(0, 0.5, 0)
	spawnPoint.Color = secondary
	spawnPoint.Parent = root
	local stations: { BasePart } = {}
	local last = spawnPoint.Position
	for i, goal in config.goals do
		local row, column = math.floor((i - 1) / 6), (i - 1) % 6
		local pos = Vector3.new(24 * (if row % 2 == 0 then column else 5 - column), 0.5, -24 * (1 + row))
		local station = block(
			root,
			"Goal_" .. i,
			if i % 2 == 0 then secondary else accent,
			pos,
			Vector3.new(8, 1, 8),
			true
		)
		stations[i] = station
		local line = block(
			root,
			"Trail",
			secondary,
			(last + pos) / 2 - Vector3.new(0, 0.45, 0),
			Vector3.new(0.45, 0.08, 14),
			false
		)
		line.CFrame = CFrame.lookAt(line.Position, Vector3.new(pos.X, line.Position.Y, pos.Z))
		last = pos
		local kind = goal.kind
		marker(station, tostring(i) .. "  ·  " .. verbs[kind], ink)
		local prompt = Instance.new("ProximityPrompt")
		prompt.Name = "Use"
		prompt.ActionText = verbs[kind]
		prompt.ObjectText = goal.label
		prompt.MaxActivationDistance = 8
		prompt.RequiresLineOfSight = false
		prompt.HoldDuration = if kind == "craft" or kind == "build" then 0.7 else 0
		prompt.Enabled = kind ~= "race" and kind ~= "survive"
		prompt.Parent = station
		local token =
			block(station, "Token", secondary, pos + Vector3.new(0, 2, 0), Vector3.new(1.5, 1.5, 1.5), false)
		if kind == "combat" or kind == "dialogue" or kind == "quest" then
			token.Size = Vector3.new(2.8, 2.6, 1.8)
			token.Color = if kind == "combat" then Color3.fromRGB(189, 61, 79) else ink
			block(
				station,
				"Visor",
				accent,
				pos + Vector3.new(0, 2.4, 0.92),
				Vector3.new(1.9, 0.36, 0.18),
				false
			).Material =
				Enum.Material.Neon
			for _, side in { -1, 1 } do
				block(
					station,
					"Arm",
					ink,
					pos + Vector3.new(side * 1.96, 1.8, 0),
					Vector3.new(0.8, 1.5, 1.5),
					false
				)
			end
		elseif kind == "race" then
			token.Transparency = 1
			block(station, "Return", accent, pos + Vector3.new(0, 0, 10), Vector3.new(6, 1, 3), true)
		else
			token.CFrame *= CFrame.Angles(0.6, 0, 0.8)
			token.Material = Enum.Material.Neon
		end
	end
	Art.decorate(root, config, stations)
	return stations
end

-- One guided hovercraft per pilot. The server integrates throttle over a closed circular track.
function World.cart(station: BasePart, human: Humanoid): VehicleSeat
	local seat = Instance.new("VehicleSeat")
	seat.Anchored = true
	seat.CanCollide = false
	seat.CanTouch = false
	seat.Size = Vector3.new(3, 1, 4)
	seat.Name = "Runner"
	seat.Position = station.Position + Vector3.new(6, 2, 0)
	seat.Color = station.Color
	seat.Parent = station
	seat:Sit(human)
	return seat
end
return World
