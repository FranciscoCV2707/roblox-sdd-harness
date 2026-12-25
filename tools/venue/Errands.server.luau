--!strict
-- Misiones secundarias compartidas, una cadena por ronda sin ventajas de pago.
local recipe: any = require(script.Parent.Generated)
local venue = workspace:WaitForChild("Venue")
local progress: { number } = {}
local prompts: { ProximityPrompt } = {}
local unlock: { number } = {}
local rev = 0

local function display()
	local complete = true
	for slot, p in prompts do
		local index = recipe.next(slot, progress)
		local row = recipe.steps[index]
		if row then
			complete = false
			p.ObjectText = string.format("%d / %d", progress[index] or 0, row.count)
			p.ActionText = row.label
			p.HoldDuration = row.hold
		end
		p.Enabled = index ~= nil
			and os.clock() >= (unlock[slot] or 0)
			and venue:GetAttribute("Status") == "active"
	end
	venue:SetAttribute("ErrandsDone", complete)
end

for _, step in recipe.steps do
	local slot = step.station
	if prompts[slot] then
		continue
	end
	local booth = Instance.new("Part")
	booth.Name = "SideQuest" .. slot
	booth.Anchored = true
	booth.CanCollide = false
	booth.Size = Vector3.new(2.2, 2.5, 1.4)
	booth.Position = Vector3.new(if slot % 2 == 0 then 22 else -22, 1.25, if slot > 2 then -17 else 17)
	booth.Material = Enum.Material.Metal
	booth.Color = Color3.fromRGB(48, 78, 95)
	booth.Parent = venue
	local p = Instance.new("ProximityPrompt")
	p.MaxActivationDistance = 8
	p.RequiresLineOfSight = false
	p.Parent = booth
	prompts[slot] = p
	local started: { [Player]: number } = {}
	p.PromptButtonHoldBegan:Connect(function(player)
		local body = player.Character
		if body and (body:GetPivot().Position - booth.Position).Magnitude <= 9 then
			started[player] = os.clock()
		end
	end)
	p.Triggered:Connect(function(player)
		local body = player.Character
		local index = recipe.next(slot, progress)
		local now = os.clock()
		if
			not (
				body
				and index
				and p.Enabled
				and now >= (unlock[slot] or 0)
				and venue:GetAttribute("Status") == "active"
			)
		then
			return
		end
		if (body:GetPivot().Position - booth.Position).Magnitude > 9 then
			return
		end
		local row = recipe.steps[index]
		if row.hold > 0 and (not started[player] or now - started[player] + 0.18 < row.hold) then
			return
		end
		table.clear(started)
		progress[index] = (progress[index] or 0) + 1
		unlock[slot] = now + row.wait + 0.4
		local ticket = rev
		display()
		if venue:GetAttribute("ErrandsDone") then
			for _, participant in game:GetService("Players"):GetPlayers() do
				participant:SetAttribute("VenueNotice", "★ " .. row.label)
			end
		end
		task.delay(row.wait + 0.42, function()
			if ticket == rev then
				display()
			end
		end)
	end)
	game:GetService("Players").PlayerRemoving:Connect(function(player)
		started[player] = nil
	end)
	venue:GetAttributeChangedSignal("Round"):Connect(function()
		table.clear(started)
	end)
end
venue:GetAttributeChangedSignal("Round"):Connect(function()
	rev += 1
	table.clear(progress)
	table.clear(unlock)
	display()
end)
venue:GetAttributeChangedSignal("Status"):Connect(display)
display()
