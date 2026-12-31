--!strict
-- Solo para una copia local de prueba. No debe formar parte de una entrega.
local run = game:GetService("RunService")
if not run:IsStudio() or not run:IsClient() or game.PlaceId ~= 0 or game.GameId ~= 0 then
	return
end

local player = game:GetService("Players").LocalPlayer
local frames: { number } = {}
local response: { number } = {}
local missed, maxPose, maxDelta = 0, 0, 0
local started: number? = nil
local moving = false
local previousVelocity: Vector3? = nil
type Joint = Motor6D | AnimationConstraint
local previousPose: { [Joint]: CFrame } = {}
local joints: { Joint } = {}
task.wait(2)
local avatar = player.Character
local controller = if avatar then avatar:FindFirstChildOfClass("Humanoid") else nil
local body = if avatar then avatar:FindFirstChild("HumanoidRootPart") else nil
if avatar then
	for _, child in avatar:GetDescendants() do
		if child:IsA("Motor6D") or child:IsA("AnimationConstraint") then
			table.insert(joints, child)
		end
	end
end

local function round(value: number): number
	return math.round(value * 100) / 100
end

for _ = 1, 360 do
	local dt = run.PreRender:Wait()
	if avatar ~= player.Character then
		warn("POLISH21 · Se reemplazó el personaje. Repite la prueba sin reaparecer.")
		return
	end
	table.insert(frames, math.max(0.01, round(dt * 1000)))
	for _, joint in joints do
		local pose = joint.Transform
		local prior = previousPose[joint]
		if prior then
			local _, angle = prior:ToObjectSpace(pose):ToAxisAngle()
			maxPose = math.max(maxPose, math.abs(math.deg(angle)))
		end
		previousPose[joint] = pose
	end
	if controller and body and body:IsA("BasePart") then
		local velocity = body.AssemblyLinearVelocity
		local last = previousVelocity
		if last then
			maxDelta = math.max(maxDelta, (velocity - last).Magnitude)
		end
		previousVelocity = velocity
		local requested = controller.MoveDirection.Magnitude > 0.1
		local speed = Vector3.new(velocity.X, 0, velocity.Z).Magnitude
		-- Desde la intención del Humanoid en reposo hasta el primer movimiento local.
		if requested and not moving and last and Vector3.new(last.X, 0, last.Z).Magnitude < 1 then
			started = os.clock()
		end
		moving = requested
		if started then
			local elapsed = os.clock() - started
			if speed >= 1 then
				table.insert(response, round(elapsed * 1000))
				started = nil
			elseif elapsed >= 0.5 then
				missed += 1
				started = nil
			elseif not requested then
				started = nil
			end
		end
	end
end

-- El recuento se hace una vez, fuera de la ventana de medición.
local parts, collidable, lights, particles = 0, 0, 0, 0
for _, item in workspace:GetDescendants() do
	if item:IsA("BasePart") then
		parts += 1
		if item.CanCollide then
			collidable += 1
		end
	elseif item:IsA("Light") and item.Enabled and item.Shadows then
		lights += 1
	elseif item:IsA("ParticleEmitter") and item.Enabled then
		particles += item.Rate * item.Lifetime.Max
	end
end
local data = {
	place_sha256 = "__PLACE_SHA256__",
	frame_ms = frames,
	response_ms = response,
	missed = missed,
	joints = #joints,
	max_pose_deg = round(maxPose),
	max_speed_delta = round(maxDelta),
	memory_mb = round(game:GetService("Stats"):GetTotalMemoryUsageMb()),
	parts = parts,
	collidable = collidable,
	shadow_lights = lights,
	particles = round(particles),
}
print("POLISH21 " .. game:GetService("HttpService"):JSONEncode(data))
