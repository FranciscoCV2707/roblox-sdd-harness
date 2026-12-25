--!strict
-- Escenografía no interactiva. Los volúmenes de juego siguen a cargo de World.
local Lighting = game:GetService("Lighting")
local Art = {}
local theme = "__THEME__"
local V = Vector3.new
local C = CFrame.new

function Art.decorate(world: Folder, config: any, stations: { BasePart })
	local orbit = theme == "orbit"
	local forest = theme == "grove"
	local dusk = theme == "dusk"
	local c = config.palette
	local sky, shade = Color3.fromHex(c.sky), Color3.fromHex(c.ink)
	local bright, soft = Color3.fromHex(c.accent), Color3.fromHex(c.secondary)
	local ground = Color3.fromHex(c.ground)
	local state: number = config.seed % 2147483646 + 1
	local function between(a: number, b: number): number
		state = state * 48271 % 2147483647
		return a + (b - a) * state / 2147483647
	end
	local group = Instance.new("Folder")
	group.Name = "Set_" .. theme
	group.Parent = world
	Lighting.ClockTime = if orbit then 0.6 elseif dusk then 17.7 elseif forest then 9.4 else 16.2
	Lighting.Brightness = if orbit then 1.5 else 2.5
	Lighting.Ambient = shade:Lerp(soft, 0.19)
	Lighting.OutdoorAmbient = sky:Lerp(Color3.fromRGB(155, 166, 169), 0.5)
	Lighting.EnvironmentDiffuseScale = 0.65
	Lighting.EnvironmentSpecularScale = 0.45
	Lighting.GlobalShadows = true
	local atmosphere = Instance.new("Atmosphere")
	atmosphere.Density = if forest then 0.29 elseif orbit then 0.11 else 0.24
	atmosphere.Color, atmosphere.Decay = sky, shade
	atmosphere.Haze = if orbit then 0 else 1.2
	atmosphere.Parent = Lighting
	local bloom = Instance.new("BloomEffect")
	bloom.Intensity, bloom.Size, bloom.Threshold = 0.14, 20, 1.15
	bloom.Parent = Lighting
	local function piece(
		name: string,
		cf: CFrame,
		size: Vector3,
		color: Color3,
		mat: Enum.Material,
		form: Enum.PartType?
	): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.CanCollide, p.CanTouch, p.CanQuery = false, false, false
		p.Material, p.Color = mat, color
		p.Size, p.CFrame = size, cf
		if form then
			p.Shape = form
		end
		p.CastShadow = mat ~= Enum.Material.Neon
		p.Parent = group
		return p
	end
	local metal, glow, stone, wood =
		Enum.Material.Metal, Enum.Material.Neon, Enum.Material.Slate, Enum.Material.WoodPlanks
	local function disk(center: Vector3, r: number, h: number, color: Color3, material: Enum.Material)
		piece(
			"Band",
			C(center) * CFrame.Angles(0, 0, math.pi / 2),
			V(h, r * 2, r * 2),
			color,
			material,
			Enum.PartType.Cylinder
		)
	end
	local function tree(center: Vector3, h: number)
		local lean = C(center) * CFrame.Angles(0, between(0, 1) * math.pi, 0.09)
		piece("Trunk", lean * C(0, h * 0.33, 0), V(1.5, h * 0.68, 1.5), shade, wood, nil)
		for j = 0, 3 do
			local a = j * 2.4
			local w = h * (0.41 - j * 0.028)
			piece(
				"Crown",
				lean * C(math.cos(a) * w * 0.28, h * (0.6 + j * 0.107), math.sin(a) * w * 0.28),
				V(w, w * 0.89, w * 0.92),
				ground:Lerp(soft, 0.09 + 0.08 * j),
				Enum.Material.Grass,
				Enum.PartType.Ball
			)
		end
	end
	local function tower(pos: Vector3, h: number)
		if forest then
			tree(pos, h)
			return
		end
		if orbit then
			for j = 1, 12 do
				local a = j * math.pi / 6
				local cf = C(pos + V(0, h * 0.7, 0)) * CFrame.Angles(0, 0, a) * C(0, h * 0.48, 0)
				piece(
					"Orbit",
					cf,
					V(h * 0.26, 1.1, 2.2),
					if j % 4 == 0 then bright else shade,
					if j % 4 == 0 then glow else metal,
					nil
				)
			end
		elseif dusk then
			for j = 0, 3 do
				piece(
					"Terrace",
					C(pos + V(0, h * (j + 0.5) / 4, 0)),
					V(11 - j * 2, h / 4, 11 - j * 2),
					ground:Lerp(shade, j * 0.18),
					stone,
					nil
				)
			end
			disk(pos + V(0, h + 0.3, 0), 2, 0.6, bright, glow)
		else
			for j = 0, 4 do
				disk(
					pos + V(0, h * (j + 0.5) / 5, 0),
					4.5 - j * 0.54,
					h / 5,
					if j % 2 == 0 then soft else shade,
					stone
				)
			end
			disk(pos + V(0, h, 0), 3.5, 1, shade, metal)
			disk(pos + V(0, h + 2, 0), 2.1, 3, bright, glow)
			disk(pos + V(0, h + 4, 0), 3, 0.9, shade, metal)
			disk(pos + V(0, h + 5.6, 0), 0.18, 3, bright, metal)
		end
	end
	local rows = math.ceil(#stations / 6)
	local depth = 24 * rows
	local floor = world:FindFirstChild("Ground")
	if floor and floor:IsA("Part") then
		floor.Material = if forest
			then Enum.Material.Grass
			elseif orbit then metal
			elseif dusk then Enum.Material.Ground
			else wood
	end
	for _, x in { -24, 144 } do
		for j = 0, math.min(rows + 1, 9) do
			local z = 9 - j * (depth + 25) / math.min(rows + 1, 9)
			tower(V(x + between(-3, 3), 0, z), between(12, 27))
		end
	end
	for i = 0, 8 do
		local pos = V(-11 + i * 18, 0, -depth - 26 - between(0, 11))
		if forest or i % 3 == 1 then
			tower(pos, between(18, 32))
		else
			piece(
				"Horizon",
				C(pos) * CFrame.Angles(0, 0.2, 0.35),
				V(18, between(13, 35), 20),
				shade:Lerp(ground, 0.35),
				stone,
				nil
			)
		end
	end
	if theme == "harbor" then
		piece(
			"Lagoon",
			C(60, -2.8, -depth / 2),
			V(420, 0.5, depth + 280),
			ground:Lerp(soft, 0.28),
			Enum.Material.Glass,
			nil
		)
	end
	for i, station in stations do
		local base = station.Position
		local color = if i == #stations then bright else soft
		local kind = config.goals[i].kind
		if kind == "race" or kind == "drive" or i == #stations then
			local half = if kind == "drive" then 9 else 5.5
			for _, side in { -1, 1 } do
				piece("Arch", C(base + V(side * half, 4, 0)), V(0.65, 9, 0.85), shade, metal, nil)
				piece("Stripe", C(base + V(side * half, 5, 0.45)), V(0.32, 4, 0.1), color, glow, nil)
			end
			piece("Lintel", C(base + V(0, 8.8, 0)), V(half * 2 + 0.7, 0.6, 0.86), shade, metal, nil)
		elseif kind == "craft" or kind == "trade" or kind == "build" then
			piece("Bench", C(base + V(0, 1.5, -2.8)), V(5, 0.35, 1.2), bright, wood, nil)
			for _, side in { -1, 1 } do
				piece("Support", C(base + V(side * 1.9, 0.8, -2.8)), V(0.45, 1.6, 0.85), shade, metal, nil)
			end
		elseif kind == "dialogue" or kind == "quest" or kind == "combat" then
			for _, side in { -1, 1 } do
				piece(
					"Lens",
					C(base + V(side * 0.46, 2.4, 1.04)),
					V(0.23, 0.23, 0.23),
					soft,
					glow,
					Enum.PartType.Ball
				)
			end
			disk(base + V(0, 3.4, 0), 1.7, 0.24, shade, metal)
		else
			disk(base + V(0, 0.62, 0), 2, 0.23, shade, metal)
			disk(base + V(0, 0.79, 0), 1.74, 0.1, color, glow)
		end
	end
	world:SetAttribute("SceneryParts", #group:GetChildren())
end
return Art
