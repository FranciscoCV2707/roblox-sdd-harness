--!strict
local Players = game:GetService("Players")
local config = require(game:GetService("ReplicatedStorage").Shared.Config)
local Rules = require(script.Parent.Rules)
local World = require(script.Parent.World)
local Hooks = require(script.Parent.Hooks)
local stations = World.spawn(config)
type State = Rules.State
type Session = {
	state: State,
	ready: boolean,
	contributed: boolean,
	played: boolean,
	last: number,
	survived: number,
	nextHit: number,
	cart: VehicleSeat?,
	angle: number,
	seatTime: number,
	inputAt: number,
	accelerate: boolean,
}
local sessions: { [Player]: Session } = {}
local shared = Rules.new(1)
local throttle = Instance.new("RemoteEvent")
throttle.Name = "CourseDrive"
throttle.Parent = game:GetService("ReplicatedStorage")
throttle.OnServerEvent:Connect(function(player: Player, active: unknown)
	local session = sessions[player]
	if not session or not session.cart or type(active) ~= "boolean" then
		return
	end
	local now = workspace:GetServerTimeNow()
	if now - session.inputAt < 0.06 then
		return
	end
	session.inputAt = now
	session.accelerate = active
end)
local function paint(player: Player, s: State, status: string)
	player:SetAttribute("Status", status)
	player:SetAttribute("GoalIndex", s.index)
	player:SetAttribute("GoalCount", s.count)
	player:SetAttribute("Inventory", s.inventory)
	player:SetAttribute("Score", s.score)
	player:SetAttribute("Round", s.round)
	player:SetAttribute("Restart", s.restart)
	player:SetAttribute("Won", s.won)
end

local function park(session: Session)
	if session.cart then
		session.cart:Destroy()
	end
	session.cart = nil
	session.angle = 0
	session.accelerate = false
end

local function actor(player: Player, session: Session, target: Vector3): Humanoid?
	local character = player.Character
	local human = character and character:FindFirstChildOfClass("Humanoid")
	local part = character and character:FindFirstChild("HumanoidRootPart")
	if
		part
		and part:IsA("BasePart")
		and Rules.access(
			human ~= nil and human.Health > 0,
			session.ready and Hooks.ready(player),
			(part.Position - target).Magnitude
		)
	then
		return human
	end
	return nil
end

local function attempt(player: Player, index: number, now: number)
	local session = sessions[player]
	if not session or not session.ready then
		return
	end
	local s = session.state
	if s.index ~= index or s.won then
		return
	end
	local goal = config.goals[index]
	if goal.requires ~= "" and player:GetAttribute("Done_" .. goal.requires) ~= true then
		return
	end
	local station = stations[index]
	local target = if goal.kind == "race" and s.count % 2 == 1
		then station.Position + Vector3.new(0, 0, 10)
		else station.Position
	if not actor(player, session, target) then
		return
	end
	if not Rules.act(s, config, index, now) then
		return
	end
	session.contributed = true
	session.played = true
	local finished = s.index ~= index
	for member, peer in sessions do
		if peer.state == s and peer.ready then
			if finished then
				park(peer)
				peer.survived = 0
				peer.nextHit = now + 1.5
				local credit = Rules.credit(peer.contributed, peer.played, s.won, goal.reward)
				if credit ~= nil and Hooks.ready(member) then
					Hooks.progress(member, index, s.score, s.inventory, s.won, credit)
				end
				peer.contributed = false
			end
			paint(member, s, if finished then goal.line else "")
		end
	end
end

for i, station in stations do
	local prompt = station:FindFirstChild("Use") :: ProximityPrompt
	prompt.Triggered:Connect(function(player: Player)
		local session = sessions[player]
		local now = workspace:GetServerTimeNow()
		if not session or not session.ready or now - session.last < 0.22 then
			return
		end
		session.last = now
		if session.state.index ~= i then
			return
		end
		local kind = config.goals[i].kind
		if kind == "race" or kind == "survive" then
			return
		end
		local human = actor(player, session, station.Position)
		if not human then
			return
		end
		if kind == "drive" then
			if not session.cart then
				session.seatTime = now
				session.cart = World.cart(station, human)
			end
			return
		end
		attempt(player, i, now)
	end)
end

local function join(player: Player)
	if sessions[player] then
		return
	end
	local s = if config.cooperative then shared else Rules.new(1)
	local session: Session = {
		state = s,
		ready = false,
		contributed = false,
		played = false,
		last = 0,
		survived = 0,
		nextHit = 0,
		cart = nil,
		angle = 0,
		seatTime = 0,
		inputAt = 0,
		accelerate = false,
	}
	sessions[player] = session
	local ok = Hooks.join(player)
	if sessions[player] ~= session then
		return
	end
	if not ok then
		player:Kick("No se pudo abrir la sesión. Vuelve a intentarlo.")
		return
	end
	local persistence: any = Hooks
	if not config.cooperative and persistence.memory ~= nil then
		persistence.resume(player, s)
	end
	session.ready = true
	session.nextHit = workspace:GetServerTimeNow() + 1.5
	paint(player, s, "")
end
Players.PlayerRemoving:Connect(function(player: Player)
	local session = sessions[player]
	if not session then
		return
	end
	park(session)
	sessions[player] = nil
	if next(sessions) == nil then
		shared = Rules.new(1)
	end
	Hooks.leave(player)
end)
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do
	task.spawn(join, player)
end

local function tickPlayer(player: Player, session: Session, now: number, dt: number)
	if not session.ready then
		return
	end
	local s = session.state
	if Rules.reset(s, now) then
		local slot = 0
		for member, peer in sessions do
			if peer.state == s and peer.ready then
				peer.contributed = false
				peer.played = false
				peer.survived = 0
				peer.nextHit = now + 1.5
				paint(member, s, "")
				if member.Character then
					local x, z = Rules.spawnPoint(slot, config.cooperative)
					member.Character:PivotTo(CFrame.new(x, 5, z))
					slot += 1
				end
			end
		end
	end
	if s.won then
		return
	end
	local i = s.index
	local goal = config.goals[i]
	local kind = goal.kind
	local station = stations[i]
	local pos = station.Position
	local human = actor(player, session, pos)
	if kind == "drive" and session.cart then
		local cart = session.cart
		if not human or cart.Occupant ~= human then
			if now - session.seatTime > 0.75 then
				park(session)
			end
			return
		end
		local speed = if session.accelerate and now - session.inputAt < 0.42 then 1 else 0
		session.angle += dt * speed * 2.7
		local a = session.angle
		cart.CFrame = CFrame.new(pos) * CFrame.Angles(0, a, 0) * CFrame.new(6, 2, 0)
		if a >= math.pi * 2 then
			session.angle -= math.pi * 2
			attempt(player, i, now)
		end
	elseif kind == "survive" then
		if human then
			session.survived += dt
			if session.survived >= 1 then
				session.survived = 0
				attempt(player, i, now)
			end
		else
			session.survived = 0
		end
	elseif kind == "race" then
		local target = if s.count % 2 == 0 then pos else pos + Vector3.new(0, 0, 10)
		local part = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		if part and part:IsA("BasePart") and (part.Position - target).Magnitude < 5 then
			attempt(player, i, now)
		end
	elseif kind == "combat" and human and now >= session.nextHit then
		session.nextHit = now + 1.6
		human:TakeDamage(9)
	end
end
game:GetService("RunService").Heartbeat:Connect(function(dt: number)
	local now = workspace:GetServerTimeNow()
	for player, session in sessions do
		tickPlayer(player, session, now, math.min(0.12, dt))
	end
end)
