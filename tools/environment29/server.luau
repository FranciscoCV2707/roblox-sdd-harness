--!strict
-- Geometría anclada. Las animaciones decorativas se calculan en cada cliente.
local lighting = game:GetService("Lighting")
local root = Instance.new("Folder")
root.Name = "GameEnvironment"
local v, rgb = Vector3.new, Color3.fromRGB
local road = rgb(242, 207, 157)
local leaf = rgb(64, 158, 109)
local accent = rgb(255, 175, 72)
local timber = rgb(106, 67, 66)
local build = {}

local function group(parent: Instance, name: string): Model
	local model = Instance.new("Model")
	model.Name = name
	model.Parent = parent
	return model
end

local function piece(
	parent: Instance,
	name: string,
	size: Vector3,
	pos: Vector3,
	color: Color3,
	solid: boolean?
): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Size = size
	part.Position = pos
	part.Color = color
	part.Anchored = true
	part.CanCollide = solid == true
	part.CanTouch = false
	part.CanQuery = solid == true
	part.Material = Enum.Material.SmoothPlastic
	part.Parent = parent
	return part
end

function build.light(style: string)
	local dark, warm, fog = style == "moonlight", style == "sunset", style == "mist"
	lighting.Brightness = if dark then 1 else 2
	lighting.Ambient = if dark
		then rgb(68, 79, 132)
		elseif warm then rgb(133, 104, 137)
		else rgb(116, 126, 145)
	lighting.OutdoorAmbient = if warm
		then rgb(162, 137, 155)
		else lighting.Ambient:Lerp(rgb(170, 195, 223), 0.25)
	local sky = lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	sky.Density = if fog then 0.44 else 0.27
	sky.Color = if warm then rgb(255, 199, 161) else rgb(191, 213, 235)
	sky.Decay = if dark then rgb(60, 65, 120) else rgb(135, 155, 182)
	sky.Haze = if fog then 2.4 else 0.9
	sky.Parent = lighting
end

function build.world(biome: string, width: number, depth: number, seed: number)
	local ice, dunes, plaza = biome == "snow", biome == "dunes", biome == "plaza"
	local base = if ice
		then rgb(209, 230, 244)
		elseif dunes then rgb(235, 175, 109)
		elseif plaza then rgb(194, 127, 100)
		else leaf:Lerp(road, 0.25)
	local ground = piece(root, "Ground", v(width, 2, depth), v(0, -0.5, 0), base, true)
	ground.Material = if ice
		then Enum.Material.Snow
		elseif dunes then Enum.Material.Sand
		elseif plaza then Enum.Material.Cobblestone
		else Enum.Material.Grass
	local spawn = workspace:FindFirstChild("Spawn")
	if spawn and spawn:IsA("SpawnLocation") then
		spawn.Transparency = 1
	end
	local backdrop = group(root, "Horizon")
	local radius = math.clamp(math.min(width, depth) * 0.12, 4, 24)
	for i = 1, 12 do
		local angle = math.rad(seed % 360 + i * 30)
		local x, z = math.cos(angle), math.sin(angle)
		local edge = v(x * width, 0, z * depth) / (2 * math.max(math.abs(x), math.abs(z)))
		local ridge = edge + edge.Unit * (radius * 1.25)
		local scale = 1.3 + ((seed % 79 + i * 13) % 17) / 10
		local rock = piece(
			backdrop,
			"Ridge",
			v(radius * 1.7, radius * scale, radius * 1.7),
			ridge,
			base:Lerp(rgb(94, 106, 159), 0.52)
		)
		rock.CFrame *= CFrame.Angles(0.1, angle, 0.55)
		rock.Material = if ice then Enum.Material.Snow else Enum.Material.Slate
		local shrub = group(root, "Plant" .. i)
		local p = edge * 0.83 + v(0, 0.5, 0)
		if dunes or plaza then
			local pot = piece(shrub, "Clay", v(2.3, 1.35, 2.3), p + v(0, 0.66, 0), rgb(184, 85, 64))
			pot.Material = Enum.Material.Brick
			p += v(0, 1.25, 0)
		else
			local h = 2 + scale
			piece(shrub, "Trunk", v(0.85, h, 0.85), p + v(0, h / 2, 0), timber).Material = Enum.Material.Wood
			for tier = 0, 2 do
				local size = 5 - tier * 1.15
				local crown = piece(
					shrub,
					"Crown",
					v(size, 2.6, size),
					p + v(0, h + tier * 1.64, 0),
					leaf:Lerp(base, tier * 0.38)
				)
				crown.CFrame *= CFrame.Angles(0, angle + tier * 0.41, 0)
				if not ice then
					crown.Shape = Enum.PartType.Ball
				end
			end
			p += v(x, 0, z)
		end
		for j = -1, 1 do
			local frame = CFrame.new(p) * CFrame.Angles(0, angle, j * 0.54)
			local blade = piece(shrub, "Blade", v(0.55, 2, 0.38), p, leaf:Lerp(accent, 0.16 * (j + 1)))
			blade.CFrame = frame * CFrame.new(0, 1, 0)
			blade.CastShadow = false
		end
	end
end

function build.path(index: number, points: { Vector3 })
	local route = group(root, "Path" .. index)
	for i, p in points do
		local hub = piece(route, "Node" .. i, v(0.25, 6.1, 6.1), p - v(0, 0.045, 0), road, true)
		hub.Shape = Enum.PartType.Cylinder
		hub.CFrame *= CFrame.Angles(0, 0, math.pi / 2)
		if i > 1 then
			local a = points[i - 1]
			local center = (p + a) * 0.5
			local size = v(6, 0.25, (p - a).Magnitude)
			local span = piece(route, "Segment" .. (i - 1), size, center, road, true)
			span.CFrame = CFrame.lookAt(center, p) * CFrame.new(0, -0.07, 0)
			span.Material = Enum.Material.Sandstone
		end
	end
end

function build.lamp(index: number, at: Vector3)
	local model = group(root, "Lamp" .. index)
	piece(model, "Post", v(0.42, 6, 0.42), at + v(0, 3, 0), timber).Material = Enum.Material.Wood
	piece(model, "Base", v(1.1, 1, 1.1), at + v(0, 0.5, 0), timber)
	piece(model, "Cap", v(1.7, 0.3, 1.7), at + v(0, 7.55, 0), timber)
	local bulb = piece(model, "Lantern", v(1.2, 1.4, 1.2), at + v(0, 6.7, 0), accent)
	bulb.Material = Enum.Material.Neon
	local point = Instance.new("PointLight")
	point.Brightness = 1.65
	point.Range = 15
	point.Color = accent
	point.Shadows = false
	point.Parent = bulb
end

function build.banner(index: number, at: Vector3, count: number, yaw: number)
	local row = group(root, "Banner" .. index)
	local frame = CFrame.new(at) * CFrame.Angles(0, math.rad(yaw), 0)
	local radius = count * 1.6 + 0.35
	local cord = piece(row, "Cord", v(radius * 2, 0.1, 0.1), at, timber)
	cord.CFrame = frame
	if at.Y > 1 and at.Y <= 128 then
		for _, side in { -1, 1 } do
			local h = at.Y - 0.5
			local p = frame * v(side * radius, -h / 2, 0)
			piece(row, "Pole", v(0.28, h, 0.28), p, timber)
		end
	end
	local colors = { accent, leaf, rgb(228, 74, 128), rgb(125, 105, 229), road }
	for i = 1, count do
		local sheet = group(row, "Paper" .. i)
		sheet.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
		local color = colors[(i + index - 2) % #colors + 1]
		local x = (i - (count + 1) / 2) * 3.2
		for level = 1, 8 do
			local width = 2.65 - math.max(0, level - 4) * (if i % 2 == 0 then 0.53 else 0.26)
			local tone = if level == 2 or level == 7 then color:Lerp(rgb(255, 244, 219), 0.56) else color
			local strip = piece(sheet, tostring(level), v(width, 0.385, 0.045), at, tone)
			strip.CastShadow = false
			strip.CFrame = frame * CFrame.new(x, -(level - 0.5) * 0.385, 0)
		end
	end
end

function build.effect(index: number, at: Vector3, kind: string)
	local snow, glow = kind == "snow", kind == "fireflies"
	local anchor = piece(root, "Effect" .. index, v(14, 0.1, 14), at, accent)
	anchor.Transparency = 1
	local fx = Instance.new("ParticleEmitter")
	fx.Name = kind
	fx.Enabled = false
	fx.Rate = if snow then 11 else 5
	fx.Size = NumberSequence.new(if snow then 0.23 elseif glow then 0.14 else 0.31)
	fx.Speed = NumberRange.new(0.5, 1.2)
	fx.Lifetime = NumberRange.new(2.4, 4)
	fx.Color = ColorSequence.new(if snow then rgb(247, 252, 255) elseif glow then accent else road)
	fx.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.3, if kind == "dust" then 0.72 else 0.1),
		NumberSequenceKeypoint.new(1, 1),
	})
	fx.Acceleration = v(0, if snow then -3 else 0.1, 0)
	fx.SpreadAngle = Vector2.new(50, 50)
	fx.LightEmission = if glow then 1 else 0.3
	fx.Drag = 0.4
	fx.WindAffectsDrag = true
	fx.Parent = anchor
end

-- SCENE --
root:SetAttribute("Started", workspace:GetServerTimeNow())
root.Parent = workspace
