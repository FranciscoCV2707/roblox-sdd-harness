--!strict
local Players = game:GetService("Players")
local Plot = require(script.Parent.Plot)
local Runtime = {}
local journal: any = if script.Parent.Parent then require(script.Parent.Parent.Hooks) else nil
local persistent: boolean = journal ~= nil and journal.memory ~= nil
local V = Vector3.new

local function block(parent: Instance, name: string, pos: Vector3, size: Vector3, color: Color3): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Size, part.Position, part.Color = size, pos, color
	part.Anchored, part.CanTouch, part.CanCollide, part.CanQuery = true, false, false, false
	part.Material = Enum.Material.SmoothPlastic
	part.Parent = parent
	return part
end

local function label(part: Part, title: string, color: Color3)
	local board = Instance.new("BillboardGui")
	board.Size = UDim2.fromOffset(190, 50)
	board.StudsOffsetWorldSpace = V(0, 4.4, 0)
	board.MaxDistance, board.AlwaysOnTop = 27, true
	board.Parent = part
	local caption = Instance.new("TextLabel")
	caption.Size = UDim2.fromScale(1, 1)
	caption.Font = Enum.Font.GothamBold
	caption.BackgroundColor3 = color
	caption.TextColor3 = Color3.new(1, 1, 1)
	caption.TextSize, caption.TextWrapped = 14, true
	caption.Text = title
	caption.Parent = board
	Instance.new("UICorner", caption)
end

local function tile(origin: Vector3, n: number): Vector3
	return origin + V(((n - 1) % 3 - 1) * 5.6, 0.15, math.floor((n - 1) / 3) * 5.6 - 6.6)
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local accent = Color3.fromHex(config.palette.accent)
	local ink = Color3.fromHex(config.palette.ink)
	local mint = Color3.fromHex(config.palette.secondary)
	local yard = Plot.new(config.players)
	local centers: { Vector3 } = {}
	local decks: { Folder } = {}
	local owners: { [number]: Player } = {}
	local function render(slot: number)
		local deck = decks[slot]
		deck:ClearAllChildren()
		local center = centers[slot]
		local lot = yard.lots[slot]
		local expected = lot.revision
		local owner = owners[slot]
		local function control(target: Part, verb: string, text: string, key: string, n: number)
			local prompt = Instance.new("ProximityPrompt")
			prompt.ActionText, prompt.ObjectText = verb, text
			prompt.RequiresLineOfSight = false
			prompt.MaxActivationDistance = 5.7
			prompt.HoldDuration = if key == "remove" then 0.75 else 0.25
			prompt.Parent = target
			prompt.Triggered:Connect(function(player: Player)
				local ch = player.Character
				local human = ch and ch:FindFirstChildOfClass("Humanoid")
				local part = ch and ch:FindFirstChild("HumanoidRootPart")
				if
					not part
					or not part:IsA("BasePart")
					or not human
					or human.Health <= 0
					or player.Parent ~= Players
					or target.Parent ~= deck
					or not root:IsDescendantOf(workspace)
					or (owner and owner ~= player)
				then
					return
				end
				if journal and not journal.ready(player) then
					return
				end
				local delta = part.Position - center
				if key ~= "claim" and not Plot.inside(delta.X, delta.Y, delta.Z) then
					return
				end
				if
					not Plot.apply(
						yard,
						slot,
						player.UserId,
						expected,
						key,
						n,
						workspace:GetServerTimeNow(),
						(part.Position - target.Position).Magnitude
					)
				then
					return
				end
				if persistent then
					if key == "claim" then
						journal.codec.restorePlot(
							journal.memory(player),
							lot,
							workspace:GetServerTimeNow(),
							Plot.seconds
						)
					end
					journal.update(player, journal.codec.plot(lot))
				end
				player:SetAttribute("PowerOn", next(lot.units) ~= nil)
				owners[slot] = player
				player:SetAttribute("PlotNumber", slot)
				player:SetAttribute("PlotCredits", lot.balance)
				render(slot)
				if key == "place" then
					completed:Fire(player)
				end
			end)
			if key == "collect" then
				prompt.Enabled = false
				local waitTime = math.max(0, lot.units[n].readyAt - workspace:GetServerTimeNow())
				task.delay(waitTime, function()
					if target.Parent == deck and yard.lots[slot].revision == expected then
						prompt.Enabled = true
					end
				end)
			end
		end
		local console = block(deck, "Control", center + V(0, 1.25, 8.5), V(4, 2.5, 1), ink)
		block(
			deck,
			"Light",
			console.Position + V(0, 0.5, 0.55),
			V(3.6, 0.3, 0.18),
			if owner then mint else accent
		).Material =
			Enum.Material.Neon
		if not owner then
			label(console, "Parcela " .. slot .. " · Libre\nAcércate al control", ink)
			control(console, "Reclamar", "Parcela " .. slot, "claim", 0)
			return
		end
		local direction = if lot.vertical then "Vertical" else "Horizontal"
		label(console, owner.Name .. " · " .. lot.balance .. " fichas\n" .. direction .. " · 2 celdas", ink)
		control(console, "Girar 90°", "Generador · " .. direction, "rotate", 0)
		for i = 1, 9 do
			local pos = tile(center, i)
			local second = Plot.pair(lot, i)
			local cell = block(deck, "Cell_" .. i, pos, V(5.32, 0.20, 5.32), if second then mint else ink)
			if second and lot.balance >= Plot.price then
				block(
					deck,
					"Guide",
					pos:Lerp(tile(center, second), 0.25) + V(0, 0.14, 0),
					if lot.vertical then V(0.35, 0.06, 1.9) else V(1.9, 0.06, 0.35),
					ink
				)
				control(
					cell,
					"Colocar · −" .. Plot.price,
					direction .. " · " .. lot.balance .. " fichas",
					"place",
					i
				)
			end
			local unit = lot.units[i]
			if unit then
				local endPos = tile(center, unit.second)
				local casing = block(
					deck,
					"Generator",
					pos:Lerp(endPos, 0.5) + V(0, 0.65, 0),
					if unit.second == i + 1 then V(10.1, 1.1, 3.8) else V(3.8, 1.1, 10.1),
					ink:Lerp(mint, 0.27)
				)
				casing.Material = Enum.Material.Metal
				local lamp = block(deck, "Charge", pos + V(0, 1.35, 0), V(2.6, 0.32, 2.6), mint)
				lamp.Material = Enum.Material.Neon
				local switch = block(deck, "Return", endPos + V(0, 1.35, 0), V(1.9, 0.32, 1.9), accent)
				control(
					lamp,
					"Cobrar · +" .. Plot.yieldCredits,
					"Producción · " .. Plot.seconds .. " s",
					"collect",
					i
				)
				control(switch, "Retirar · +" .. Plot.price, "Devolver generador", "remove", i)
			end
		end
	end

	local columns = math.ceil(math.sqrt(config.players))
	for slot = 1, config.players do
		local center = origin
			+ V(
				((slot - 1) % columns - (columns - 1) / 2) * 25,
				0,
				33 - math.floor((slot - 1) / columns) * 25
			)
		centers[slot] = center
		local deck = Instance.new("Folder")
		deck.Name = "Plot_" .. slot
		deck.Parent = root
		decks[slot] = deck
		block(root, "Border", center + V(0, 0.04, 0), V(20, 0.08, 20), ink:Lerp(mint, 0.13))
		render(slot)
	end
	local leaving = Players.PlayerRemoving:Connect(function(player: Player)
		local slot = Plot.release(yard, player.UserId)
		if slot and root.Parent then
			owners[slot] = nil
			render(slot)
		end
	end)
	local elapsed = 0
	local tickZones = game:GetService("RunService").Heartbeat:Connect(function(dt)
		elapsed += dt
		if elapsed < 0.25 then
			return
		end
		elapsed = 0
		for slot, player in owners do
			local part = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
			local entered = false
			if part and part:IsA("BasePart") then
				local delta = part.Position - centers[slot]
				entered = Plot.inside(delta.X, delta.Y, delta.Z)
			end
			if player:GetAttribute("PlotInside") ~= entered then
				player:SetAttribute("PlotInside", entered)
			end
		end
	end)
	root.Destroying:Connect(function()
		leaving:Disconnect()
		tickZones:Disconnect()
		for _, player in owners do
			player:SetAttribute("PlotNumber", nil)
			player:SetAttribute("PlotCredits", nil)
			player:SetAttribute("PlotInside", nil)
		end
	end)
end
return Runtime
