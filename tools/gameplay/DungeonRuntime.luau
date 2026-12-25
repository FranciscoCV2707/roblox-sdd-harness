--!strict
local Dungeon = require(script.Parent.Dungeon)
local Players = game:GetService("Players")
local Runtime = {}
local V = Vector3.new

local function sign(part: Part, message: string, size: number)
	local board = Instance.new("BillboardGui")
	board.Size = UDim2.fromOffset(size, 38)
	board.Adornee = part
	board.StudsOffsetWorldSpace = V(0, 3, 0)
	board.MaxDistance = 38
	board.Parent = part
	local text = Instance.new("TextLabel")
	text.Size = UDim2.fromScale(1, 1)
	text.Text = message
	text.TextSize = 14
	text.TextWrapped = true
	text.Font = Enum.Font.GothamBold
	text.TextColor3 = Color3.new(1, 1, 1)
	text.BackgroundColor3 = Color3.fromRGB(18, 31, 46)
	text.Parent = board
	Instance.new("UICorner", text)
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local maze = Dungeon.generate(config.seed)
	local states: { [Player]: Dungeon.State } = {}
	local ink = Color3.fromHex(config.palette.ink)
	local accent = Color3.fromHex(config.palette.accent)
	local trim = Color3.fromHex(config.palette.secondary)
	local width = maze.width
	local cell = 13
	local half = cell * 0.5
	local function center(i: number): Vector3
		local col = (i - 1) % width
		local row = math.floor((i - 1) / width)
		return origin + V((col - 3) * cell, 0, (row - 3) * cell - 5)
	end
	local function piece(pos: Vector3, size: Vector3, color: Color3, solid: boolean): Part
		local part = Instance.new("Part")
		part.Name = if solid then "Wall" else "Beacon"
		part.Size, part.Position, part.Color = size, pos, color
		part.Material = if solid then Enum.Material.Concrete else Enum.Material.Neon
		part.Anchored, part.CanCollide, part.CanTouch = true, solid, false
		part.Parent = root
		return part
	end
	local function wall(pos: Vector3, lengthwise: boolean)
		local size = if lengthwise then V(1, 12, cell + 1) else V(cell + 1, 12, 1)
		piece(pos + V(0, 6, 0), size, ink:Lerp(trim, if lengthwise then 0.22 else 0.11), true)
	end
	for i, neighbors in maze.edges do
		local pos = center(i)
		if i <= width then
			wall(pos - V(0, 0, half), false)
		end
		if i % width == 1 then
			wall(pos - V(half, 0, 0), true)
		end
		if not neighbors[i + 1] then
			wall(pos + V(half, 0, 0), true)
		end
		if i ~= maze.entry and not neighbors[i + width] then
			wall(pos + V(0, 0, half), false)
		end
	end
	-- Una pista corta cada cinco salas. El jugador aún tiene que explorar entre ellas.
	for i = 1, #maze.route - 1, 5 do
		local here = center(maze.route[i])
		local diff = center(maze.route[i + 1]) - here
		local side = V(-diff.Z, 0, diff.X).Unit
		local tip = here + diff * 0.37 + V(0, 0.08, 0)
		piece(tip, V(0.65, 0.12, 0.65), trim, false)
		for _, direction in { -1, 1 } do
			piece(tip - diff * 0.065 + side * direction * 0.85, V(0.6, 0.12, 0.6), trim, false)
		end
	end
	local post = piece(center(maze.entry) + V(5, 1.8, 5), V(0.8, 3.6, 0.8), trim, false)
	sign(post, "Encuentra la llave y después el núcleo", 185)
	local function item(id: number, key: string, color: Color3)
		local pos = center(id)
		local gem = piece(pos + V(0, 2.8, 0), V(2.4, 2.4, 2.4), color, false)
		gem.CFrame = CFrame.new(gem.Position) * CFrame.Angles(0.7, 0.55, 0.8)
		local light = Instance.new("PointLight")
		light.Brightness, light.Range, light.Color = 2, 12, color
		light.Parent = gem
		local pickup = key == "key"
		sign(gem, if pickup then "Llave" else "Núcleo", 104)
		local prompt = Instance.new("ProximityPrompt")
		prompt.ActionText = if pickup then "Recoger llave" else "Desbloquear y salir"
		prompt.ObjectText = if pickup then "Laberinto" else "Requiere llave"
		prompt.MaxActivationDistance = 7
		prompt.HoldDuration = 0.3
		prompt.Parent = gem
		prompt.Triggered:Connect(function(player: Player)
			local character = player.Character
			local human = character and character:FindFirstChildOfClass("Humanoid")
			local part = human and human.RootPart
			if not human or human.Health <= 0 or human.Sit or not part or not character then
				return
			end
			local state = states[player] or Dungeon.new()
			if
				not Dungeon.act(
					state,
					key,
					(part.Position - gem.Position).Magnitude,
					workspace:GetServerTimeNow()
				)
			then
				return
			end
			states[player] = state
			player:SetAttribute("DungeonKey", state.hasKey)
			if pickup then
				local gui = player:FindFirstChildOfClass("PlayerGui")
				if gui then
					local feedback = Instance.new("BillboardGui")
					feedback.Name = "FoundKey"
					feedback.Adornee = part
					feedback.Size = UDim2.fromOffset(194, 34)
					feedback.StudsOffsetWorldSpace = V(0, 3, 0)
					feedback.AlwaysOnTop = true
					local label = Instance.new("TextLabel")
					label.Size = UDim2.fromScale(1, 1)
					label.Text = "Llave obtenida · busca el núcleo"
					label.Font = Enum.Font.GothamBold
					label.TextSize = 12
					label.TextColor3 = Color3.new(1, 1, 1)
					label.BackgroundColor3 = Color3.fromRGB(18, 31, 46)
					label.Parent = feedback
					feedback.Parent = gui
					game:GetService("Debris"):AddItem(feedback, 3)
				end
			else
				character:PivotTo(CFrame.new(origin + V(0, 4, 48)))
				completed:Fire(player)
			end
		end)
	end
	item(maze.key, "key", accent)
	item(maze.core, "core", trim)
	local remove = Players.PlayerRemoving:Connect(function(player: Player)
		states[player] = nil
	end)
	root.Destroying:Connect(function()
		remove:Disconnect()
		for player in states do
			player:SetAttribute("DungeonKey", nil)
		end
	end)
end

return Runtime
