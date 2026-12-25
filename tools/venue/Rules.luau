--!strict
-- La partida se comparte dentro de un servidor. Solo el adaptador conoce a los
-- jugadores y toma el reloj. Ninguna transición cede el hilo al actualizar la caja.
local Rules = {}

export type Ticket = {
	stage: string,
	group: number,
	meal: number,
	changeAt: number,
	deadline: number,
	lockUntil: number,
}
export type Session = {
	kind: string,
	round: number,
	status: string,
	target: number,
	progress: number,
	score: number,
	duration: number,
	endsAt: number,
	last: number,
	finished: number,
	tables: { Ticket },
	nextGroup: number,
	missed: number,
	patience: number,
	racks: { string },
	heat: { number },
	capacity: number,
	paidUntil: number,
	tech: boolean,
	upgrade: boolean,
	fuses: { boolean },
	strikeAt: number,
	power: boolean,
}

local function empty(): Ticket
	return { stage = "empty", group = 0, meal = 0, changeAt = 0, deadline = 0, lockUntil = 0 }
end

function Rules.new(kind: string, target: number, difficulty: string, round: number): Session
	assert(kind == "restaurant" or kind == "tycoon" or kind == "horror", "Unknown game")
	local hard, easy = difficulty == "hard", difficulty == "easy"
	local scale = if hard then 0.8 elseif easy then 1.4 else 1
	local goal = if kind == "horror"
		then 5
		elseif kind == "tycoon" then math.clamp(math.floor(target), 3, 6)
		else math.clamp(math.floor(target), 1, 30)
	return {
		kind = kind,
		round = round,
		status = "active",
		target = goal,
		progress = 0,
		score = if kind == "tycoon"
			then 20
			elseif kind == "horror" then (if hard then 3 elseif easy then 6 else 4)
			else 0,
		duration = math.ceil(
			scale * (if kind == "restaurant" then 65 + goal * 40 elseif kind == "tycoon" then 185 else 155)
		),
		endsAt = 0,
		last = 0,
		finished = 0,
		tables = { empty(), empty(), empty(), empty() },
		nextGroup = 10000 * round + 1,
		missed = 0,
		patience = math.floor(44 * scale),
		racks = { "off", "off", "locked", "locked", "locked", "locked" },
		heat = { 0, 0, 0, 0, 0, 0 },
		capacity = math.floor(30 * scale),
		paidUntil = 0,
		tech = false,
		upgrade = false,
		fuses = { false, false, false },
		strikeAt = 0,
		power = false,
	}
end

local function finish(s: Session, status: string, now: number)
	s.status, s.finished = status, now
end

function Rules.free(s: Session): boolean
	local count = s.progress
	for _, order in s.tables do
		if order.stage ~= "empty" then
			count += 1
		end
	end
	return count < s.target
end

function Rules.tick(s: Session, now: number)
	if s.status ~= "active" or not (now >= s.last and now < math.huge) then
		return
	end
	s.last = now
	if s.endsAt == 0 then
		return
	end
	if now >= s.endsAt then
		finish(s, "lost", now)
	elseif s.kind == "restaurant" then
		for i, order in s.tables do
			if order.stage == "empty" then
				continue
			end
			if order.stage == "served" and now >= order.changeAt then
				order.stage = "bill"
			elseif order.stage == "cooking" and now >= order.changeAt then
				order.stage = "ready"
			end
			if now >= order.deadline and order.stage ~= "bill" and order.stage ~= "served" then
				s.tables[i] = empty()
				s.missed += 1
				if s.missed >= 3 then
					finish(s, "lost", now)
					return
				end
			end
		end
	elseif s.kind == "tycoon" then
		local seconds = math.floor(now - s.paidUntil)
		if seconds < 1 then
			return
		end
		s.paidUntil += seconds
		for i, status in s.racks do
			if status == "active" then
				local uptime = if s.tech then seconds else math.min(seconds, s.capacity - s.heat[i])
				s.score += uptime * (if s.upgrade then 2 else 1)
				if not s.tech then
					s.heat[i] += uptime
					if s.heat[i] >= s.capacity then
						s.racks[i] = "hot"
					end
				end
			end
		end
	end
end

local function service(s: Session, verb: string, i: number, now: number, group: number?): boolean
	local order = s.tables[i]
	if not order or now < order.lockUntil then
		return false
	end
	if verb == "seat" and (group ~= s.nextGroup or order.stage ~= "empty") then
		return false
	end
	if (verb == "seat" or verb == "table") and order.stage == "empty" and Rules.free(s) then
		order.group = s.nextGroup
		order.meal = (s.nextGroup - 1) % 4 + 1
		s.nextGroup += 1
		order.stage, order.deadline = "seated", now + s.patience
	elseif verb == "table" and order.stage == "seated" then
		order.stage = "ordered"
	elseif verb == "stove" and order.stage == "ordered" then
		order.stage, order.changeAt = "cooking", now + 3
	elseif verb == "table" and order.stage == "ready" then
		order.stage, order.changeAt = "served", now + 2
	elseif verb == "table" and order.stage == "bill" then
		s.score += 15 + math.max(0, math.floor((order.deadline - now) * 0.5))
		s.progress += 1
		s.tables[i] = empty()
	else
		return false
	end
	s.tables[i].lockUntil = now + 0.35
	return true
end

local function manage(s: Session, verb: string, i: number): boolean
	if verb == "rack" and s.racks[i] == "hot" then
		s.racks[i], s.heat[i] = "active", 0
	elseif verb == "rack" and s.racks[i] == "off" and s.score >= 10 then
		s.racks[i] = "active"
		s.score -= 10
		s.progress += 1
	elseif verb == "tech" and i == 1 and not s.tech and s.progress == 2 and s.score >= 20 then
		s.tech = true
		s.score -= 20
		for j, _ in s.racks do
			if s.racks[j] == "hot" then
				s.racks[j] = "active"
			end
			s.heat[j] = 0
		end
	elseif verb == "upgrade" and i == 1 and s.tech and not s.upgrade and s.score >= 30 then
		s.upgrade = true
		s.score -= 30
		for j = 3, 6 do
			s.racks[j] = "off"
		end
	else
		return false
	end
	return true
end

local function escape(s: Session, verb: string, i: number): boolean
	if verb == "fuse" and s.fuses[i] == false then
		s.fuses[i] = true
	elseif verb == "panel" and i == 1 and s.progress == 3 then
		s.power = true
	elseif verb ~= "exit" or i ~= 1 or not s.power then
		return false
	end
	s.progress += 1
	return true
end

function Rules.act(s: Session, verb: string, i: number, now: number, group: number?): boolean
	if not (i >= 1 and i <= 6 and i % 1 == 0 and now >= s.last and now < math.huge) then
		return false
	end
	Rules.tick(s, now)
	if s.status ~= "active" then
		return false
	end
	local accepted = if s.kind == "restaurant"
		then service(s, verb, i, now, group)
		elseif s.kind == "tycoon" then manage(s, verb, i)
		else escape(s, verb, i)
	if not accepted then
		return false
	end
	if s.endsAt == 0 then
		s.endsAt = now + s.duration
		s.paidUntil = now
		s.strikeAt = now + 9
	end
	if s.progress >= s.target then
		finish(s, "won", now)
	end
	return true
end

function Rules.strike(s: Session, now: number): boolean
	if not (now >= s.last and now < math.huge) then
		return false
	end
	Rules.tick(s, now)
	if s.kind ~= "horror" or s.status ~= "active" or s.power or s.endsAt == 0 or now < s.strikeAt then
		return false
	end
	s.score -= 1
	s.strikeAt = now + 9
	if s.score == 0 then
		finish(s, "lost", now)
	end
	return true
end

return Rules
