--!strict
-- El plano usa Y=0 como piso. Se separan las superficies transitables de los adornos.
local Lighting = game:GetService("Lighting")
local Tween = game:GetService("TweenService")
local Scene = {}
local V, hex = Vector3.new, Color3.fromHex
local metal, neon, oak = Enum.Material.Metal, Enum.Material.Neon, Enum.Material.Wood
local dark, brass, milk, teal, tomato =
	hex("1B2733"), hex("E2A95A"), hex("FFF0CA"), hex("38D7BF"), hex("FF6549")
local function box(
	parent: Instance,
	id: string,
	p: Vector3,
	s: Vector3,
	color: Color3,
	mat: Enum.Material?,
	solid: boolean?
): Part
	local b = Instance.new("Part")
	b.Name, b.Position, b.Size, b.Color = id, p, s, color
	b.Anchored, b.CanCollide, b.CanQuery, b.CanTouch = true, solid == true, solid == true, false
	b.Material = mat or Enum.Material.SmoothPlastic
	b.Parent = parent
	return b
end
local function disc(
	parent: Instance,
	p: Vector3,
	r: number,
	h: number,
	color: Color3,
	mat: Enum.Material?
): Part
	local d = box(parent, "Ring", p, V(h, r * 2, r * 2), color, mat)
	d.Shape = Enum.PartType.Cylinder
	d.CFrame = CFrame.new(p) * CFrame.Angles(0, 0, math.pi / 2)
	return d
end
local function light(p: Part, c: Color3, range: number, brightness: number): PointLight
	local l = Instance.new("PointLight")
	l.Color, l.Range, l.Brightness = c, range, brightness
	l.Parent = p
	return l
end
local function board(root: Instance, p: Vector3, size: Vector3, title: string, bg: Color3, ink: Color3)
	local b = box(root, "Marquee", p, size, bg, metal)
	local g = Instance.new("SurfaceGui")
	g.Face, g.PixelsPerStud = Enum.NormalId.Back, 42
	g.LightInfluence = 0.1
	g.Parent = b
	local t = Instance.new("TextLabel")
	t.Position, t.Size = UDim2.fromScale(0.05, 0.08), UDim2.fromScale(0.9, 0.84)
	t.BackgroundTransparency, t.TextScaled = 1, true
	t.Font, t.Text, t.TextColor3 = Enum.Font.GothamBold, title, ink
	t.Parent = g
end

-- Figuras propias de sobremesa, con caras de esmalte, extremidades y prendas.
local function person(parent: Instance, p: Vector3, yaw: number, style: number, seated: boolean)
	local m = Instance.new("Model")
	m.Name = "Guest"
	local body = box(
		m,
		"Jacket",
		V(0, 2.4, 0),
		V(1.65, 1.65, 0.85),
		({ teal, tomato, brass, hex("557ABC") })[style % 4 + 1]
	)
	m.PrimaryPart = body
	local skin = ({ hex("AE653C"), hex("FFCA95"), hex("E29467") })[style % 3 + 1]
	local hair = if style % 2 == 1 then hex("663523") else dark
	disc(m, V(0, 3.9, 0), 0.78, 1.35, skin, nil)
	disc(m, V(0, 4.5, 0), 0.81, 0.45, hair, nil)
	if style % 2 == 0 then
		disc(m, V(0, 4.68, 0), 0.79, 0.39, body.Color, nil)
		box(m, "Visor", V(0, 4.48, -0.56), V(1.5, 0.13, 1.2), body.Color)
	else
		box(m, "Bun", V(0.3, 4.92, 0.2), V(0.87, 0.82, 0.86), hair).Shape = Enum.PartType.Ball
	end
	for _, side in { -1, 1 } do
		box(m, "Eye", V(side * 0.32, 3.96, -0.715), V(0.13, 0.21, 0.12), dark)
		box(m, "Sleeve", V(side * 1, 2.57, -0.08), V(0.45, 1.13, 0.62), body.Color)
		box(m, "Cuff", V(side * 1, 2.12, -0.43), V(0.45, 0.48, 0.94), skin)
		if seated then
			box(m, "Knee", V(side * 0.42, 1.38, -0.52), V(0.75, 0.57, 1.85), dark)
		end
		local z = if seated then -1.17 else 0
		box(m, "Leg", V(side * 0.42, 0.8, z), V(0.7, 1.5, 0.68), dark)
		box(m, "Boot", V(side * 0.42, 0.2, z - 0.16), V(0.75, 0.36, 1.03), hair)
	end
	box(m, "Scarf", V(0, 3.11, -0.39), V(1.46, 0.25, 0.21), milk)
	box(m, "Smile", V(0, 3.58, -0.76), V(0.31, 0.06, 0.08), hair)
	m:PivotTo(CFrame.new(p + V(0, 2.4, 0)) * CFrame.Angles(0, yaw, 0))
	m.Parent = parent
end

local function dining(root: Instance)
	for i = -6, 6 do
		local x = i * 4
		box(
			root,
			"Awning",
			V(x, 9.6, -22),
			V(3.99, 0.35, 6),
			if i % 2 == 1 then milk else tomato,
			Enum.Material.Fabric
		).Orientation =
			V(12, 0, 0)
		box(
			root,
			"Hem",
			V(x, 8.56, -19.1),
			V(3.99, 0.94, 0.22),
			if i % 2 == 1 then milk else tomato,
			Enum.Material.Fabric
		)
	end
	for _, s in { -1, 1 } do
		for z = -12, 12, 6 do
			local pot = V(s * 29, 0, z)
			disc(root, pot + V(0, 0.9, 0), 1, 1.8, hex("C46C42"), nil)
			disc(root, pot + V(0, 1.76, 0), 1.11, 0.3, milk, nil)
			for k = -1, 1 do
				box(
					root,
					"Leaf",
					pot + V(k * 0.68, 3, 0),
					V(0.75, 3.4, 0.55),
					if k == 0 then hex("41886C") else hex("66AC75")
				).Orientation =
					V(k * 6, 0, -k * 25)
			end
		end
		for _, z in { -8, 8 } do
			local p = V(13 * s, 0, z)
			box(root, "Rug", p + V(0, 0.025, 0), V(14, 0.05, 10), hex("A44531"), Enum.Material.Fabric)
			box(root, "RugInlay", p + V(0, 0.065, 0), V(13.3, 0.04, 9.3), hex("C95835"), Enum.Material.Fabric)
			disc(root, p + V(0, 1.21, 0), 0.41, 2.45, brass, metal)
			disc(root, p + V(0, 0.16, 0), 1.4, 0.18, dark, metal)
			for _, a in { -1, 1 } do
				box(
					root,
					"Booth",
					p + V(4 * a, 0.93, 0),
					V(2.34, 1.83, 4.75),
					hex("066E64"),
					Enum.Material.Fabric,
					true
				)
				box(
					root,
					"Back",
					p + V(5.3 * a, 1.9, 0),
					V(0.48, 3.82, 4.75),
					hex("095D57"),
					Enum.Material.Fabric,
					true
				)
				disc(root, p + V(1.78 * a, 2.85, 0), 0.83, 0.09, milk, nil)
			end
		end
	end
end

local function lab(root: Instance, horror: boolean)
	local color = if horror then tomato else teal
	box(root, "Ceiling", V(0, 15, 0), V(64, 1, 52), dark, metal, true)
	for j = -2, 2 do
		local x = j * 12
		box(root, "Truss", V(x, 14, 0), V(1.45, 1.4, 52), hex("44505C"), metal)
		for _, s in { -1, 1 } do
			local z = s * 9
			box(root, "Duct", V(x + 2, 13.5, z), V(1, 1.25, 19), hex("3B4F5A"), metal)
			box(root, "Tube", V(x, 13.22, z), V(0.34, 0.21, 9), if horror then hex("735053") else milk, neon)
		end
	end
	for _, s in { -1, 1 } do
		for _, j in { 1, 2, 3 } do
			local p = V(s * 31, 2 * j, 0)
			box(root, "Pipe", p, V(0.68, 0.65, 49), if j == 2 then color else dark, metal)
			for k = -3, 3 do
				box(root, "Collar", p + V(0, 0, 6 * k), V(0.95, 0.96, 0.4), brass, metal)
			end
		end
		for j = -1, 1 do
			box(root, "Floor paint", V(s * 4, 0.035, 15 * j), V(0.22, 0.05, 14.2), color)
		end
		if horror then
			local p = V(s * 12, 0, 0)
			box(
				root,
				"Screen",
				p + V(0, 4.6, 0),
				V(2, 9.2, 22),
				hex("414B4B"),
				Enum.Material.DiamondPlate,
				true
			)
			for z = -10, 10, 4 do
				box(root, "Cover", p + V(0, 4.6, z), V(2.3, 9.4, 0.39), dark, metal)
				box(root, "Caution", p + V(0, 2, z), V(2.35, 0.45, 0.43), brass)
			end
		end
	end
end

function Scene.build(room: Model, cfg: any): SpawnLocation
	local restaurant, horror = cfg.venue == "restaurant", cfg.venue == "horror"
	local accent = hex(cfg.palette.accent)
	local floorColor = if restaurant then hex("B9815B") else hex("465664")
	local beam = if restaurant then hex("733B29") else dark
	local root = Instance.new("Folder")
	root.Name = "Interior"
	root.Parent = room
	Lighting.ClockTime = if restaurant then 16.2 elseif horror then 1 else 7
	Lighting.Brightness = if horror then 1 else 2
	Lighting.Ambient = if horror then hex("35344C") else hex("8A8682")
	Lighting.OutdoorAmbient = if horror then hex("373742") else hex("BFCBE0")
	box(
		root,
		"Floor",
		V(0, -0.5, 0),
		V(64, 1, 52),
		floorColor,
		if restaurant then Enum.Material.WoodPlanks else metal,
		true
	)
	for _, s in { -1, 1 } do
		box(
			root,
			"Wall",
			V(0, 7, 26 * s),
			V(65, 15, 1),
			if restaurant then hex("F6C889") else hex("3B4856"),
			nil,
			true
		)
		box(root, "Wainscot", V(0, 1.6, 25.25 * s), V(64, 3.3, 0.54), beam, if restaurant then oak else metal)
		box(root, "Border", V(0, 3.3, 25 * s), V(63, 0.18, 0.4), accent)
		box(root, "Sill", V(32 * s, 1.6, 0), V(1, 3.25, 52), beam, metal, true)
		box(
			root,
			"Glass",
			V(32 * s, 8.7, 0),
			V(0.5, 11, 52),
			if horror then dark else hex("A6D8DF"),
			Enum.Material.Glass,
			true
		).Transparency = if horror
			then 0
			else 0.55
		box(root, "Beam", V(32 * s, 14, 0), V(1, 1.2, 52), beam, metal)
		for j = -3, 3 do
			box(root, "Post", V(32 * s, 8, 8 * j), V(1.1, 12, 0.46), beam, metal)
			local h = ((cfg.seed or 1) + 13 * j + j * j) % 17 + 6
			local p = V(s * (53 + j % 2 * 5), h * 0.5 - 6, j * 12)
			box(root, "Skyline", p, V(10, h, 11), if j % 2 == 0 then hex("58778F") else hex("7899A5"))
			for n = -1, 1 do
				box(root, "Light", p + V(-s * 5, 0.36 * h, n * 2), V(0.15, 1.5, 1.05), milk, neon)
			end
		end
		for _, z in { -13, 13 } do
			local p = V(20 * s, 10, z)
			disc(root, p + V(0, 2, 0), 0.1, 4, dark, metal)
			disc(root, p + V(0, 0.34, 0), 1.2, 0.6, beam, metal)
			local bulb = disc(root, p, 0.84, 0.35, if horror then tomato else milk, neon)
			light(bulb, if horror then tomato else milk, 26, if horror then 0.65 else 1.2)
		end
	end
	board(root, V(0, 12, -25.12), V(29, 2.84, 0.55), cfg.title, dark, milk)
	board(root, V(0, 7, -25.12), V(19, 1.87, 0.53), cfg.specialty or "", dark, accent)
	if restaurant then
		dining(root)
	else
		lab(root, horror)
	end
	local spawn = Instance.new("SpawnLocation")
	spawn.Size, spawn.Position = V(5, 0.5, 4), V(0, -0.2, 13)
	spawn.Anchored, spawn.Neutral, spawn.Duration, spawn.Transparency = true, true, 0, 1
	spawn.Parent = room
	return spawn
end

function Scene.station(
	room: Model,
	name: string,
	p: Vector3,
	approach: Vector3,
	size: Vector3,
	verb: string
): Part
	local b = box(
		room,
		name,
		p,
		size,
		if verb == "table" then hex("EFBA72") else dark,
		if verb == "table" then oak else metal,
		true
	)
	b:SetAttribute("Approach", approach)
	if verb == "stove" then
		box(b, "Oven", p - V(0, 1.4, 0), V(6.7, 2.55, 4), hex("334952"), metal, true)
		disc(b, p + V(0, 0.28, 0), 1.48, 0.15, dark, metal)
		for _, s in { -1, 1 } do
			box(b, "Handle", p + V(s * 1.55, -0.69, 2.14), V(2.5, 0.19, 0.34), brass, metal)
		end
	elseif verb == "rack" then
		for _, s in { -1, 1 } do
			box(b, "Lane", p + V(s * 2.34, 0.21, 0), V(0.16, 0.19, 4), brass)
		end
	elseif verb == "exit" then
		b.Transparency, b.CanCollide, b.CanQuery = 1, false, false
		for _, side in { -1, 1 } do
			box(b, "Frame", p + V(side * 4.25, 2.5, 0), V(0.54, 9.1, 1.3), brass, metal, true)
		end
	elseif verb ~= "table" then
		box(b, "Glass", p + V(0, 0.32, size.Z / 2), V(size.X * 0.77, 1.45, 0.18), hex("21707A"), metal)
		for j = -1, 1 do
			box(
				b,
				"Key",
				p + V(0.72 * j, -0.83, size.Z / 2),
				V(0.48, 0.39, 0.42),
				if j == 0 then milk else tomato
			)
		end
	end
	return b
end

function Scene.queue(queue: Part, group: number?)
	local old = queue:FindFirstChild("Waiting")
	if old then
		old:Destroy()
	end
	if not group then
		return
	end
	local line = Instance.new("Folder")
	line.Name = "Waiting"
	for _, s in { -1, 1 } do
		person(line, V(1.55 * s, 0, 20), 0, group + s, false)
	end
	line.Parent = queue
end

-- Reconstruir solo al pasar a otra etapa, no en cada fotograma.
function Scene.stage(b: Part, verb: string, stage: string, group: number)
	local old = b:FindFirstChild("StageModel")
	if old then
		old:Destroy()
	end
	local model = Instance.new("Folder")
	model.Name = "StageModel"
	local p = b.Position
	local color = if stage == "hot"
		then tomato
		elseif stage == "locked" then hex("617286")
		elseif stage == "active" then teal
		else brass
	if verb == "table" then
		local guests = b:FindFirstChild("Party")
		if guests and stage == "empty" then
			guests:Destroy()
		end
		if not guests and stage ~= "empty" then
			local party = Instance.new("Folder")
			party.Name = "Party"
			for _, s in { -1, 1 } do
				person(party, V(p.X + s * 4, 0.86, p.Z), s * math.pi / 2, group + s, true)
			end
			party.Parent = b
		end
		for _, s in { -1, 1 } do
			if stage == "served" then
				local plate = p + V(1.8 * s, 0.35, 0)
				disc(model, plate, 0.59, 0.17, tomato, nil)
				disc(model, plate + V(0, 0.18, 0), 0.53, 0.21, brass, nil)
			end
		end
		if stage == "bill" then
			local bill = box(model, "Bill", p + V(0, 1.3, 0), V(1, 0.08, 1.53), milk)
			Tween:Create(bill, TweenInfo.new(0.35), { Position = p + V(0, 0.32, 0) }):Play()
		end
	elseif verb == "stove" then
		if stage == "cooking" or stage == "ready" or stage == "ordered" then
			disc(model, p + V(0, 0.37, 0), 1.36, 0.15, if stage == "ready" then teal else tomato, neon)
			disc(model, p + V(0, 0.9, 0), 1.02, 1, hex("667B89"), metal)
			disc(model, p + V(0, 1.47, 0), 1.12, 0.18, milk, metal)
			if stage == "cooking" then
				local steam = Instance.new("Smoke")
				steam.Opacity, steam.Size, steam.RiseVelocity = 0.12, 1.5, 1.6
				steam.Parent = b
				game:GetService("Debris"):AddItem(steam, 3)
			end
		end
	elseif verb == "rack" then
		box(model, "Beacon", p + V(0, 0.22, 2), V(3.74, 0.17, 0.25), color, neon)
		if stage == "hot" or stage == "active" then
			box(model, "Cabinet", p + V(0, 3.79, 0), V(4.1, 7.3, 3.1), dark, metal, true)
			for i = 1, 6 do
				local q = p + V(0, 1.02 * i + 0.29, 1.55)
				box(model, "Node", q, V(3.79, 0.88, 0.18), hex("435360"), Enum.Material.DiamondPlate)
				local strip = box(model, "Strip", q + V(-1.34, 0, 0.12), V(0.66, 0.23, 0.12), color, neon)
				strip.Transparency = 0.85
				Tween:Create(strip, TweenInfo.new(i * 0.21), { Transparency = 0 }):Play()
				box(model, "Slot", q + V(0.45, 0, 0.12), V(2, 0.28, 0.11), dark)
			end
		end
	else
		box(
			model,
			"Status",
			p + V(0, if verb == "exit" then 7.2 else b.Size.Y * 0.5, 0),
			V(b.Size.X * 0.7, 0.32, b.Size.Z * 0.7),
			color,
			neon
		)
		if verb == "tech" then
			person(model, p + V(3.5, -p.Y, 0), math.pi, 1, false)
		end
		if verb == "exit" then
			local door = box(model, "Door", p + V(0, 2, 0), V(8, 9, 1.1), hex("30465B"), metal, true)
			if stage == "off" or stage == "active" then
				door.CanCollide = false
				Tween:Create(door, TweenInfo.new(0.94), { Position = door.Position + V(-8.5, 0, 0) }):Play()
			end
		end
	end
	model.Parent = b
end

function Scene.hunter(room: Model): Model
	local m = Instance.new("Model")
	m.Name = "Watcher"
	local core = box(m, "Core", V(0, 0, 0), V(2.5, 4.95, 1.63), hex("141727"), Enum.Material.Slate)
	m.PrimaryPart = core
	for _, s in { -1, 1 } do
		local wing = box(m, "Wing", V(s * 1.8, 0.4, 0.4), V(1.2, 4.9, 0.8), hex("262E42"), metal)
		wing.Orientation = V(0, s * 12, s * 22)
		box(m, "Claw", V(s * 2, -1.8, -0.3), V(0.47, 2.9, 0.53), dark, metal).Orientation = V(15, 0, -s * 14)
		box(m, "Antler", V(s * 1.05, 3, 0), V(0.29, 2.37, 0.39), brass, metal).Orientation = V(0, 0, -s * 20)
	end
	local eye = box(m, "Eye", V(0, 1.5, -0.89), V(1.6, 0.39, 0.38), tomato, neon)
	light(eye, tomato, 13, 2.6)
	m:PivotTo(CFrame.new(0, 3.3, 0))
	m.Parent = room
	return m
end

return Scene
