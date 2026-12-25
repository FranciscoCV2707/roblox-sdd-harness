--!strict
local Combat = require("./Combat")
local arena = Combat.new()
local second = Combat.new()
assert(not Combat.act(arena, 1, "hit", 0, 10, true), "too far")
assert(not Combat.act(arena, 1, "hit", 0, 0 / 0, true), "nonfinite distance")
assert(not Combat.act(arena, 1, "hit", 0, 3, false), "dead")
assert(not Combat.act(arena, 1, "zap", 0, 1, true), "unknown action")
assert(not Combat.act(arena, 1, "pulse", 0, 1, true), "no starter energy")
assert(not Combat.act(arena, 1, "heal", 0, 1, true), "no free healing")
assert(next(arena.fighters) == nil, "rejected actions cannot start the battle")
assert(Combat.act(arena, 1, "hit", 0, 4, true), "opening strike")
assert(not Combat.act(arena, 1, "hit", 0, 4, true), "duplicate")
assert(Combat.act(arena, 2, "hit", 0, 1, true), "second player")
assert(arena.fighters[1].energy == 1 and arena.fighters[2].energy == 1, "separate energy")
assert(Combat.act(arena, 1, "guard", 2, 1, true), "shield")
assert(not Combat.act(arena, 1, "guard", 3, 1, true), "shield cooldown")
assert(Combat.wave(arena, 3) == 0, "telegraph before damage")
local raw = Combat.wave(arena, 4)
assert(raw > 0 and Combat.wave(arena, 4) == 0, "single damage wave")
assert(Combat.damage(arena, 1, raw, 4, 5) == 0, "guarded")
assert(Combat.damage(arena, 2, raw, 4, 5) == raw, "normal damage")
assert(Combat.damage(arena, 2, raw, 4, 25) == 0, "outside blast")
assert(Combat.damage(arena, 99, raw, 4, 1) == 0, "spectator")
local ok, healing = Combat.act(arena, 2, "heal", 5, 4, true)
assert(ok and healing > 0, "heal")
assert(not Combat.act(arena, 2, "heal", 6, 4, true), "heal cooldown")
assert(Combat.act(arena, 1, "hit", 5, 1, true), "charge one")
assert(Combat.act(arena, 1, "hit", 6, 1, true), "charge two")
assert(Combat.act(arena, 1, "hit", 7, 1, true), "charge three")
assert(Combat.act(arena, 1, "pulse", 7.75, 1, true), "pulse")
assert(Combat.wave(arena, 8) == 0, "stun delays wave")
assert(not Combat.claim(arena, 1), "no early reward")
local enraged = false
for t = 9, 60 do
	Combat.wave(arena, t)
	Combat.act(arena, 1, "hit", t, 1, true)
	if arena.health > 0 and Combat.phase(arena) == 2 then
		enraged = true
	end
	if arena.health == 0 then
		break
	end
end
assert(enraged and arena.health == 0 and second.health == Combat.MAX_HEALTH, "phase and independent arena")
assert(not Combat.act(arena, 2, "hit", 60, 1, true), "no damage after victory")
assert(Combat.claim(arena, 1) and Combat.claim(arena, 2), "contributors")
assert(not Combat.claim(arena, 1) and not Combat.claim(arena, 99), "single claim per contributor")
assert(not Combat.reset(arena, arena.restart - 0.001), "victory cooldown")
assert(
	Combat.reset(arena, arena.restart) and arena.health == Combat.MAX_HEALTH and not next(arena.fighters),
	"new boss"
)
assert(Combat.act(arena, 3, "hit", 90, 3, true), "start new battle")
Combat.leave(arena, 3)
assert(arena.health == Combat.MAX_HEALTH and not next(arena.fighters), "reset abandoned encounter")
print("PASS Combat")
