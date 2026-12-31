--!strict
-- OPTIONS --
local gui = game:GetService("GuiService")
local run = game:GetService("RunService")
local lighting = game:GetService("Lighting")
if hour >= 0 then
	lighting.ClockTime = hour
end
local magnitude = speed.Magnitude
if setWind then
	workspace.GlobalWind = speed
end
if magnitude == 0 and cycle == 0 and not effects then
	return
end
local root = workspace:WaitForChild("GameEnvironment")
local started = root:GetAttribute("Started")
local epoch = if typeof(started) == "number" then started else workspace:GetServerTimeNow()
local direction = if magnitude > 0 then speed.Unit else Vector3.zero

type Sheet = { anchor: CFrame, parts: { BasePart } }
local sheets: { [Instance]: Sheet } = {}
local foliage: { [BasePart]: CFrame } = {}
local emitters: { [ParticleEmitter]: BasePart } = {}

local function add(item: Instance)
	local parent = item.Parent
	if not parent then
		return
	end
	if item:IsA("ParticleEmitter") and parent:IsA("BasePart") then
		emitters[item] = parent
	elseif item:IsA("BasePart") and magnitude > 0 then
		if item.Name == "Blade" then
			foliage[item] = item.CFrame * CFrame.new(0, -1, 0)
		elseif not sheets[parent] and string.match(parent.Name, "^Paper%d+$") then
			local parts: { BasePart } = {}
			for i = 1, 8 do
				local strip = parent:FindFirstChild(tostring(i))
				if not strip or not strip:IsA("BasePart") then
					return
				end
				table.insert(parts, strip)
			end
			sheets[parent] = { anchor = parts[1].CFrame * CFrame.new(0, 0.1925, 0), parts = parts }
		end
	end
end

root.DescendantAdded:Connect(add)
root.DescendantRemoving:Connect(function(item: Instance)
	sheets[item] = nil
	if item:IsA("ParticleEmitter") then
		emitters[item] = nil
	elseif item:IsA("BasePart") then
		foliage[item] = nil
		if item.Parent then
			sheets[item.Parent] = nil
		end
	end
end)
for _, item in root:GetDescendants() do
	add(item)
end

local function gust(at: Vector3, now: number): number
	local d = at:Dot(direction)
	local wave = math.sin(now * 0.71 - d * 0.055)
	local ripple = math.sin(now * 1.42 - d * 0.11 + at.X * 0.15)
	return math.clamp(0.52 + wave * 0.33 + ripple * 0.18, 0, 1)
end

local parts: { BasePart } = {}
local frames: { CFrame } = {}
local function fold(sheet: Sheet, now: number, pressure: number)
	local joint = sheet.anchor
	local phase = now * 6 + joint.Position.X * 0.33
	for i, part in sheet.parts do
		local flutter = 1 + 1.1 * (i / 8) * math.sin(phase - i * 0.85)
		joint *= CFrame.Angles(pressure * flutter / 8, 0, 0)
		table.insert(parts, part)
		table.insert(frames, joint * CFrame.new(0, -0.1925, 0))
		joint *= CFrame.new(0, -0.385, 0)
	end
end

local elapsed = 0
local slow = 1
run.PreRender:Connect(function(dt: number)
	slow += dt
	elapsed += dt
	if elapsed < 1 / 30 then
		return
	end
	elapsed %= 1 / 30
	local now = workspace:GetServerTimeNow()
	if slow >= 0.2 then
		slow = 0
		if cycle > 0 then
			lighting.ClockTime = (hour + 24 * ((now - epoch) % cycle) / cycle) % 24
		end
		local view = workspace.CurrentCamera
		for emitter, part in emitters do
			emitter.Enabled = not gui.ReducedMotionEnabled
				and view ~= nil
				and (part.Position - view.CFrame.Position).Magnitude < 80
		end
	end
	local camera = workspace.CurrentCamera
	if not camera or magnitude == 0 then
		return
	end
	local eye = camera.CFrame.Position
	local calm = if gui.ReducedMotionEnabled then 0.16 else 1
	local amplitude = math.min(1, magnitude / 14) * calm
	workspace.GlobalWind = speed * (0.25 + 0.75 * gust(eye, now)) * calm
	table.clear(parts)
	table.clear(frames)
	for _, sheet in sheets do
		local p = sheet.anchor.Position
		local offset = p - eye
		if offset.Magnitude < 80 and offset:Dot(camera.CFrame.LookVector) > -5 then
			fold(sheet, now, gust(p, now) * sheet.anchor.LookVector:Dot(direction) * amplitude)
		end
	end
	for blade, base in foliage do
		local offset = base.Position - eye
		if offset.Magnitude < 60 and offset:Dot(camera.CFrame.LookVector) > -2 then
			local bend = amplitude * gust(base.Position, now) * 0.33
			local localDir = base:VectorToObjectSpace(direction)
			table.insert(parts, blade)
			table.insert(
				frames,
				base * CFrame.Angles(bend * localDir.Z, 0, -bend * localDir.X) * CFrame.new(0, 1, 0)
			)
		end
	end
	if #parts > 0 then
		workspace:BulkMoveTo(parts, frames, Enum.BulkMoveMode.FireCFrameChanged)
	end
end)
