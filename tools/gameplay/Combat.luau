--!strict
local Combat = { MAX_HEALTH = 260, RANGE = 21 }
export type Fighter = {
	nextAction: number,
	shield: number,
	healAt: number,
	guardAt: number,
	energy: number,
	damage: number,
	claimed: boolean,
}
export type Arena = {
	fighters: { [number]: Fighter },
	health: number,
	nextWave: number,
	stunUntil: number,
	stunReady: number,
	restart: number,
}

function Combat.new(): Arena
	return {
		fighters = {},
		health = Combat.MAX_HEALTH,
		nextWave = 0,
		stunUntil = 0,
		stunReady = 0,
		restart = 0,
	}
end
function Combat.phase(arena: Arena): number
	return if arena.health > Combat.MAX_HEALTH / 2 then 1 else 2
end
function Combat.act(
	arena: Arena,
	user: number,
	action: string,
	now: number,
	distance: number,
	alive: boolean
): (boolean, number)
	if
		not (alive and now >= 0 and now < math.huge and distance >= 0 and distance <= 9 and arena.health > 0)
	then
		return false, 0
	end
	local fighter = arena.fighters[user]
	if not fighter then
		if action ~= "hit" then
			return false, 0
		end
		fighter =
			{ nextAction = 0, shield = 0, healAt = 0, guardAt = 0, energy = 0, damage = 0, claimed = false }
	end
	if now < fighter.nextAction or (arena.nextWave > 0 and now >= arena.nextWave) then
		return false, 0
	end
	local dealt, heal = 0, 0
	if action == "hit" then
		dealt = 12
		fighter.energy = math.min(5, fighter.energy + 1)
	elseif action == "pulse" and fighter.energy >= 3 then
		fighter.energy -= 3
		dealt = 35
		if now >= arena.stunReady then
			arena.stunUntil, arena.stunReady = now + 2, now + 8
			arena.nextWave = math.max(arena.nextWave, arena.stunUntil + 1.5)
		end
	elseif action == "guard" and now >= fighter.guardAt and fighter.energy >= 1 then
		fighter.energy -= 1
		fighter.shield, fighter.guardAt = now + 2.5, now + 5
	elseif action == "heal" and now >= fighter.healAt and fighter.energy >= 1 then
		fighter.energy -= 1
		fighter.healAt = now + 9
		heal = 32
	else
		return false, 0
	end
	if not next(arena.fighters) then
		arena.nextWave = now + 4
	end
	arena.fighters[user] = fighter
	fighter.nextAction = now + 0.6
	fighter.damage += math.min(arena.health, dealt)
	arena.health = math.max(0, arena.health - dealt)
	if arena.health == 0 then
		arena.restart = now + 12
	end
	return true, heal
end
function Combat.wave(arena: Arena, now: number): number
	if arena.health <= 0 or not next(arena.fighters) or not (now >= arena.nextWave and now < math.huge) then
		return 0
	end
	local strong = Combat.phase(arena) == 2
	arena.nextWave = now + (if strong then 3 else 4)
	return if strong then 25 else 15
end
function Combat.damage(arena: Arena, user: number, base: number, now: number, distance: number): number
	local fighter = arena.fighters[user]
	if fighter and now >= fighter.shield and distance >= 0 and distance <= Combat.RANGE then
		return base
	end
	return 0
end
function Combat.claim(arena: Arena, user: number): boolean
	local f = arena.fighters[user]
	if f and arena.health == 0 and f.damage > 0 and not f.claimed then
		f.claimed = true
		return true
	end
	return false
end
local function fresh(arena: Arena)
	table.clear(arena.fighters)
	arena.health = Combat.MAX_HEALTH
	arena.nextWave, arena.stunUntil, arena.stunReady, arena.restart = 0, 0, 0, 0
end
function Combat.reset(arena: Arena, now: number): boolean
	if arena.health ~= 0 or not (now >= arena.restart and now < math.huge) then
		return false
	end
	fresh(arena)
	return true
end
function Combat.leave(arena: Arena, user: number)
	arena.fighters[user] = nil
	if not next(arena.fighters) and arena.health > 0 then
		fresh(arena)
	end
end
return Combat
