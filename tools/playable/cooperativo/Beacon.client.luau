--!strict
local UI = require(game:GetService("ReplicatedStorage").Shared.UI)
game:GetService("RunService"):BindToRenderStep("Faro", Enum.RenderPriority.Camera.Value + 1, function()
	local camera = workspace.CurrentCamera
	if camera then
		local slot = UI.layer:GetAttribute("Cabin")
		local eye = if slot == 1
			then Vector3.new(-12, 6, -12)
			elseif slot == 2 then Vector3.new(12, 6, -12)
			else Vector3.new(0, 6, 0)
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame = CFrame.lookAt(eye, Vector3.new(0, 11, -30))
	end
end)
