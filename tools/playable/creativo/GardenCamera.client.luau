--!strict
local UI = require(game:GetService("ReplicatedStorage").Shared.UI)
local input = game:GetService("UserInputService")
local angle = 0
local tracking: InputObject? = nil
local previous = 0
input.InputBegan:Connect(function(key: InputObject, consumed: boolean)
	if
		consumed
		or (
			key.UserInputType ~= Enum.UserInputType.Touch
			and key.UserInputType ~= Enum.UserInputType.MouseButton1
		)
	then
		return
	end
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local ray = camera:ViewportPointToRay(key.Position.X, key.Position.Y)
	if ray.Direction.Y < 0 then
		local hit = ray.Origin - ray.Direction * (ray.Origin.Y / ray.Direction.Y)
		if math.abs(hit.X) > 12 or math.abs(hit.Z) > 12 then
			tracking = key
			previous = key.Position.X
		end
	end
end)
input.InputChanged:Connect(function(key: InputObject)
	local held = tracking
	if
		held
		and (
			held == key
			or (
				held.UserInputType == Enum.UserInputType.MouseButton1
				and key.UserInputType == Enum.UserInputType.MouseMovement
			)
		)
	then
		angle -= (key.Position.X - previous) * 0.01
		previous = key.Position.X
	end
end)
input.InputEnded:Connect(function(key: InputObject)
	if key == tracking then
		tracking = nil
	end
end)
game:GetService("RunService")
	:BindToRenderStep("Garden", Enum.RenderPriority.Camera.Value + 1, function(dt: number)
		local camera = workspace.CurrentCamera
		if not camera then
			return
		end
		local view = UI.layer:GetAttribute("Mode") == "view"
		if view and not UI.layer:GetAttribute("Paused") and not tracking then
			angle += dt * 0.25
		end
		local size = camera.ViewportSize
		local radius = if view then 0.87 else 0.40
		local distance = math.max(43, 29 * size.Y / math.max(size.X, 1))
		camera.FieldOfView = 70
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame = CFrame.lookAt(
			Vector3.new(math.sin(angle) * radius, if view then 0.56 else 1, math.cos(angle) * radius)
				* distance,
			Vector3.zero
		)
	end)
