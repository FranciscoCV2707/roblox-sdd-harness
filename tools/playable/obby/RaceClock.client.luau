--!strict
local storage = game:GetService("ReplicatedStorage")
local UI = require(storage.Shared.UI)
local remote = storage:WaitForChild("HarnessGame") :: RemoteEvent
local clock = UI.label("Sendero de nubes", 0.03, 0.02, 0.44, 0.087)
local best = UI.label("Salta de isla en isla", 0.50, 0.02, 0.47, 0.087)
local button = UI.button("Repetir", 0.3, 0.7, 0.4, 0.12, function()
	remote:FireServer("restart")
end)
button.Visible = false
local island = 1
local start: number? = nil
local finish: number? = nil
remote.OnClientEvent:Connect(function(i: number, time: number, final: number?, record: number?)
	island, start, finish = i, time, final
	best.Text = if record then string.format("Mejor · %.2f s", record) else "Meta en la isla 5"
	button.Visible = final ~= nil
	if final then
		UI.focus(button)
	end
end)
game:GetService("RunService").RenderStepped:Connect(function()
	if start then
		local elapsed = finish or math.max(workspace:GetServerTimeNow() - (start :: number), 0)
		clock.Text = string.format("%d / 5    ·    %.2f s", island, elapsed)
	end
end)
remote:FireServer("sync")
