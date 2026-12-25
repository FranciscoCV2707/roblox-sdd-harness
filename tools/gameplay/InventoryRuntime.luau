--!strict
local Inventory = require(script.Parent.Inventory)
local Players = game:GetService("Players")
local V, C = Vector3.new, CFrame.new
local Runtime = {}
local journal: any = if script.Parent.Parent then require(script.Parent.Parent.Hooks) else nil
local persistent: boolean = journal ~= nil and journal.memory ~= nil
type Session = { bag: Inventory.Bag, caption: TextLabel?, gear: Model?, notice: string }

local function show(player: Player, session: Session, ink: Color3)
	local bag = session.bag
	local caption = session.caption
	if not caption or not caption.Parent then
		local gui = player:FindFirstChildOfClass("PlayerGui")
		if not gui then
			return
		end
		local layer = Instance.new("ScreenGui")
		layer.Name = "WorkshopBag"
		layer.ResetOnSpawn = false
		layer.Parent = gui
		local card = Instance.new("TextLabel")
		card.AnchorPoint = Vector2.new(0.5, 1)
		card.Position = UDim2.new(0.5, 0, 1, -12)
		card.Size = UDim2.new(0.77, 0, 0, 58)
		card.TextWrapped, card.TextScaled = true, true
		card.Font = Enum.Font.GothamBold
		card.TextColor3 = Color3.new(1, 1, 1)
		card.BackgroundColor3 = ink
		card.Parent = layer
		Instance.new("UISizeConstraint", card).MaxSize = Vector2.new(490, 58)
		Instance.new("UICorner", card)
		Instance.new("UITextSizeConstraint", card).MaxTextSize = 15
		session.caption = card
		caption = card
	end
	if not caption then
		return
	end
	local title = string.format(
		"Mineral %d/12 · Madera %d/8 · Picos %d/3%s · Fichas %d",
		bag.ore,
		bag.wood,
		bag.pick,
		if bag.equipped then " ★" else "",
		bag.coins
	)
	local text = title .. "\n" .. session.notice
	if caption.Text ~= text then
		caption.Text = text
	end
	caption.Visible = true
end

local function hide(session: Session)
	if session.caption then
		session.caption.Visible = false
	end
	if session.gear then
		session.gear:Destroy()
		session.gear = nil
	end
end

local function wear(player: Player, session: Session, accent: Color3)
	local ch = player.Character
	if not ch or not session.bag.equipped then
		if session.gear then
			session.gear:Destroy()
			session.gear = nil
		end
		return
	end
	if session.gear and session.gear.Parent == ch then
		return
	end
	local torso = ch:FindFirstChild("UpperTorso") or ch:FindFirstChild("Torso")
	if not torso or not torso:IsA("BasePart") then
		return
	end
	local body = torso :: BasePart
	local gear = Instance.new("Model")
	gear.Name = "MiningPick"
	local base = body.CFrame * C(0, 0, body.Size.Z / 2 + 0.24) * CFrame.Angles(0, 0, math.rad(37))
	local function piece(name: string, size: Vector3, pose: CFrame, color: Color3)
		local part = Instance.new("Part")
		part.Name = name
		part.Size, part.CFrame, part.Color = size, pose, color
		part.CanQuery, part.CanTouch, part.CanCollide = false, false, false
		part.Massless = true
		local weld = Instance.new("WeldConstraint")
		weld.Part0, weld.Part1 = body, part
		weld.Parent = part
		part.Parent = gear
	end
	piece("Grip", V(0.17, 2.6, 0.17), base, Color3.fromRGB(143, 87, 57))
	piece("Head", V(1.85, 0.31, 0.31), base * C(0, 1.06, 0), accent)
	gear.Parent = ch
	session.gear = gear
end

function Runtime.start(root: Folder, origin: Vector3, config: any)
	local completed = root:WaitForChild("Completed") :: BindableEvent
	local sessions: { [Player]: Session } = {}
	local accent = Color3.fromHex(config.palette.accent)
	local secondary = Color3.fromHex(config.palette.secondary)
	local ink = Color3.fromHex(config.palette.ink)
	local oak = Color3.fromRGB(154, 103, 68)
	local function shape(name: string, pos: Vector3, size: Vector3, color: Color3, mat: Enum.Material): Part
		local part = Instance.new("Part")
		part.Name, part.Anchored, part.Position, part.Size = name, true, origin + pos, size
		part.CanTouch, part.CanCollide, part.CanQuery = false, false, false
		part.Color, part.Material = color, mat
		part.Parent = root
		return part
	end
	local function station(op: string, x: number, z: number, title: string, verb: string, color: Color3)
		local base = V(x, 0, z)
		shape("Counter", base + V(0, 0.95, 0), V(5, 1.9, 3), ink, Enum.Material.WoodPlanks)
		local target = shape(op, base + V(0, 2, 0), V(5.4, 0.24, 3.4), color, Enum.Material.Metal)
		local sign = Instance.new("BillboardGui")
		sign.Size = UDim2.fromOffset(140, 40)
		sign.MaxDistance = 26
		sign.StudsOffsetWorldSpace = V(0, 4.4, 0)
		sign.Parent = target
		local text = Instance.new("TextLabel")
		text.Size = UDim2.fromScale(1, 1)
		text.BackgroundColor3 = ink
		text.TextColor3 = Color3.new(1, 1, 1)
		text.Text, text.TextSize, text.Font = title, 14, Enum.Font.GothamBold
		text.TextWrapped = true
		text.Parent = sign
		Instance.new("UICorner", text)
		local prompt = Instance.new("ProximityPrompt")
		prompt.ObjectText = title
		prompt.ActionText = verb
		prompt.HoldDuration = if op == "sell" then 0.7 else 0.35
		prompt.MaxActivationDistance = 6.5
		prompt.RequiresLineOfSight = false
		prompt.Parent = target
		prompt.Triggered:Connect(function(player: Player)
			local ch = player.Character
			local human = ch and ch:FindFirstChildOfClass("Humanoid")
			local part = ch and ch:FindFirstChild("HumanoidRootPart")
			local session = sessions[player]
			if
				not session
				or (journal and not journal.ready(player))
				or not human
				or human.Health <= 0
				or not part
				or not part:IsA("BasePart")
				or player.Parent ~= Players
				or not target:IsDescendantOf(workspace)
			then
				return
			end
			local dist = (part.Position - target.Position).Magnitude
			if dist > 7 then
				return
			end
			local bag = session.bag
			local ok, note =
				Inventory.apply(bag, player.UserId, bag.revision, op, workspace:GetServerTimeNow(), dist)
			session.notice = note
			show(player, session, ink)
			if ok then
				if persistent then
					journal.update(
						player,
						{ ore = bag.ore, wood = bag.wood, pick = bag.pick, coins = bag.coins, equipped = bag.equipped }
					)
				end
				player:SetAttribute("HasTool", bag.pick > 0)
				wear(player, session, accent)
				if op == "craft" or (op == "equip" and bag.equipped) then
					completed:Fire(player)
				end
			end
		end)
	end
	station("mine", -15, 31, "1 · Mina", "Extraer mineral", secondary)
	station("trade", 0, 31, "2 · Trueque", "1 mineral → 1 madera", secondary)
	station("craft", 15, 31, "3 · Fabricar pico", "2 minerales + 1 madera", secondary)
	station("equip", 15, 13, "Equipamiento", "Equipar o guardar", accent)
	station("sell", 0, 13, "Mercader", "Vender pico · +4 fichas", accent)
	station("buy", -15, 13, "Aserradero", "Comprar madera · −2 fichas", accent)

	for i = -1, 1 do
		local crystal = shape(
			"Vein",
			V(-15 + i, 3.2, 31),
			V(0.8, if i == 0 then 2.9 else 2, 0.8),
			secondary,
			Enum.Material.Glass
		)
		crystal.CFrame *= CFrame.Angles(0, 0.4, math.rad(-i * 18))
		shape("Timber", V(-15, 2.6, 13 + i * 0.9), V(4, 0.8, 0.8), oak, Enum.Material.Wood)
		shape("Coin", V(i * 1.1, 2.45, 13), V(0.8, 0.6, 0.8), accent, Enum.Material.Metal)
	end
	shape("Goods", V(0, 2.6, 31), V(3, 1, 1.6), oak, Enum.Material.Wood)
	for _, z in { 13, 31 } do
		shape("Grip", V(15, 2.4, z), V(3.4, 0.4, 0.4), oak, Enum.Material.Wood)
		shape("Head", V(16.4, 2.4, z), V(0.55, 0.6, 2.6), accent, Enum.Material.Metal)
	end
	shape("Merchant", V(0, 1.8, 10), V(2, 3.6, 1.4), secondary, Enum.Material.Fabric)
	shape("Face", V(0, 4.35, 10), V(1.6, 1.55, 1.4), oak, Enum.Material.SmoothPlastic)
	shape("Cap", V(0, 5.2, 10), V(2.35, 0.3, 2.1), accent, Enum.Material.Fabric)
	for _, side in { -1, 1 } do
		shape("Eye", V(0.32 * side, 4.45, 10.73), V(0.16, 0.23, 0.1), ink, Enum.Material.SmoothPlastic)
	end

	local time = 0
	local heartbeat = game:GetService("RunService").Heartbeat:Connect(function(dt)
		time += dt
		if time < 0.25 then
			return
		end
		time = 0
		for _, player in Players:GetPlayers() do
			local part = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
			local s = sessions[player]
			if part and part:IsA("BasePart") and (part.Position - origin - V(0, 0, 23)).Magnitude <= 32 then
				if not s then
					if journal and not journal.ready(player) then
						continue
					end
					local fresh: Session = {
						bag = Inventory.new(player.UserId),
						caption = nil,
						gear = nil,
						notice = "Extrae 3 minerales · Cambia uno por madera y fabrica un pico",
					}
					if persistent then
						local saved = journal.memory(player)
						local bag = fresh.bag
						bag.ore, bag.wood, bag.pick = saved.ore or 0, saved.wood or 0, saved.pick or 0
						bag.coins, bag.equipped = saved.coins or 0, saved.equipped == true
						player:SetAttribute("HasTool", bag.pick > 0)
					end
					sessions[player] = fresh
					s = fresh
				end
				show(player, s, ink)
				wear(player, s, accent)
			elseif s then
				hide(s)
			end
		end
	end)
	local leaving = Players.PlayerRemoving:Connect(function(player: Player)
		sessions[player] = nil
	end)
	root.Destroying:Connect(function()
		heartbeat:Disconnect()
		leaving:Disconnect()
		for _, s in sessions do
			hide(s)
			if s.caption and s.caption.Parent then
				s.caption.Parent:Destroy()
			end
		end
	end)
end
return Runtime
