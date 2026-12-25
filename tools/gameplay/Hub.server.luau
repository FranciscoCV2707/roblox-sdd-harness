--!strict
-- Solo el servidor inicia las salas y concede hitos. No hay un remoto de finalización.
local Players = game:GetService("Players")
local config = require(game:GetService("ReplicatedStorage").Shared.Config)
local options: any = config
local function unlocked(player: Player, room: string): boolean
	local key = options.links and options.links[room]
	if not key then
		return true
	end
	if key == "plot" and player:GetAttribute("PowerOn") ~= nil then
		return player:GetAttribute("PowerOn") == true
	end
	if key == "inventory" and player:GetAttribute("HasTool") ~= nil then
		return player:GetAttribute("HasTool") == true
	end
	return player:GetAttribute("Done_" .. key) == true
end
local packs: any = require(script.Parent.Index)
local plaza = Instance.new("Folder")
plaza.Name = "Activities"
plaza.Parent = workspace
local v = Vector3.new
local ink, shade = Color3.fromHex(config.palette.ink), Color3.fromHex(config.palette.ground)
local cooldown: { [Player]: number } = {}
Players.PlayerRemoving:Connect(function(player)
	cooldown[player] = nil
end)
local function part(parent: Folder, name: string, pos: Vector3, size: Vector3, color: Color3): Part
	local p = Instance.new("Part")
	p.Name, p.Size, p.Position, p.Color = name, size, pos, color
	p.Anchored = true
	p.Material = Enum.Material.SmoothPlastic
	p.Parent = parent
	return p
end

local function gate(
	parent: Folder,
	id: string,
	pos: Vector3,
	title: string,
	target: Vector3,
	room: string,
	color: Color3
)
	local door = part(parent, id, pos, v(5, 0.6, 5), color)
	door.Material = Enum.Material.Neon
	local sign = Instance.new("BillboardGui")
	sign.Size, sign.StudsOffset = UDim2.fromOffset(126, 28), v(0, 3.4, 0)
	sign.MaxDistance = 46
	sign.Parent = door
	local label = Instance.new("TextLabel")
	label.Size, label.BackgroundColor3, label.TextColor3 = UDim2.fromScale(1, 1), ink, Color3.new(1, 1, 1)
	label.Font, label.TextSize, label.Text = Enum.Font.GothamBold, 14, title
	if options.links and options.links[room] then
		label.Text = title .. " · " .. options.links[room]
	end
	label.Parent = sign
	Instance.new("UICorner", label)
	local portal = Instance.new("ProximityPrompt")
	portal.ActionText = if room == "" then "Regresar" else "Visitar"
	portal.ObjectText, portal.HoldDuration = title, 0.2
	portal.MaxActivationDistance, portal.RequiresLineOfSight = 8, false
	portal.Parent = door
	portal.Triggered:Connect(function(player: Player)
		local model = player.Character
		local human = model and model:FindFirstChildOfClass("Humanoid")
		local base = model and model:FindFirstChild("HumanoidRootPart")
		if
			not model
			or not base
			or not base:IsA("BasePart")
			or not human
			or human.Health <= 0
			or human.SeatPart
		then
			return
		end
		if not unlocked(player, room) then
			return
		end
		local now = workspace:GetServerTimeNow()
		if not ((base.Position - pos).Magnitude <= 10 and now >= (cooldown[player] or 0)) then
			return
		end
		cooldown[player] = now + 0.7
		base.AssemblyLinearVelocity = Vector3.zero
		base.AssemblyAngularVelocity = Vector3.zero
		model:PivotTo(CFrame.new(target))
		player:SetAttribute("Activity", room)
	end)
end

local function watch(player: Player)
	player.CharacterAdded:Connect(function()
		player:SetAttribute("Activity", "")
	end)
end
Players.PlayerAdded:Connect(watch)
for _, user in Players:GetPlayers() do
	watch(user)
end
local function open(i: number, key: string, title: string, runtime: any)
	local room = Instance.new("Folder")
	room.Name = key
	room.Parent = plaza
	local origin = v(230 + 140 * ((i - 1) % 3), 0, -140 * math.floor((i - 1) / 3))
	local entry = v((i - 1) * 9, 0.32, 13)
	local color = Color3.fromHex(if i % 2 == 1 then config.palette.accent else config.palette.secondary)
	part(room, "Floor", origin - v(0, 1, 0), v(120, 2, 120), shade)
	local done = Instance.new("BindableEvent")
	done.Name = "Completed"
	done.Parent = room
	done.Event:Connect(function(player: Player)
		if player.Parent == Players and player:GetAttribute("Activity") == key then
			player:SetAttribute("Done_" .. key, true)
		end
	end)
	runtime.start(room, origin, config)
	gate(room, "Return", origin + v(0, 0.32, 54), "Volver a la ruta", entry + v(0, 4, -6), "", color)
	gate(plaza, "Gate_" .. key, entry, title, origin + v(0, 4, 48), key, color)
	room:SetAttribute("Ready", true)
end
for i, row in ipairs(packs) do
	open(i, row.key, row.title, row.runtime)
end
