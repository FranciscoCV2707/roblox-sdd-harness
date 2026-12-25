--!strict
local Profile = require("./Profile")
local count = 0
local function check(ok: boolean)
	count += 1
	assert(ok, "PROFILE-" .. count)
end
local now = 1000
local one = Profile.open(nil, "one", now)
check(one ~= nil and one.wins == 0)
assert(one, "Se esperaba un perfil")
check(Profile.open(one, "two", now + 3) == nil)
local old = { schema = 1, wins = 5, points = 10 }
local migrated = Profile.open(old, "one", now)
check(
	migrated ~= nil
		and migrated.xp == 10
		and migrated.coins == 0
		and migrated.schema == 3
		and next(migrated.state) == nil
		and old.points == 10
)
check(Profile.open({ schema = 100 }, "one", now) == nil)
check(Profile.open({ schema = 1, points = 3, wins = -1 }, "one", now) == nil)
check(Profile.open({ schema = 1, points = 3, wins = 0, extra = 3 }, "one", now) == nil)
check(Profile.open({ schema = 2, xp = true }, "one", now) == nil)
check(Profile.ready(one, now))
local after = Profile.award(one, 12, true)
assert(after, "Se esperaba un perfil")
check(after.wins == 1 and after.xp == 12 and after.coins == 12 and one.wins == 0)
check(Profile.award(after, -1, false) == nil)
check(Profile.award(after, math.huge, false) == nil)
local saved = Profile.save(one, after, now + 10, false)
assert(saved, "Se esperaba un perfil")
check(saved.revision == 1 and saved.xp == 12)
check(Profile.save(saved, after, now + 11, false) == nil)
check(Profile.save(nil, saved, now + 11, false) == nil)
check(not Profile.ready(saved, now + Profile.LEASE + 20))
local other = Profile.open(saved, "two", now + Profile.LEASE + 20)
assert(other, "Se esperaba un perfil")
check(other.xp == 12 and other.owner == "two")
check(Profile.save(other, saved, now + Profile.LEASE + 21, false) == nil)
check(Profile.save(saved, saved, now + Profile.LEASE + 21, false) == nil)
local released = Profile.save(other, other, now + Profile.LEASE + 21, true)
assert(released, "Se esperaba un perfil")
local back = Profile.open(released, "one", now + Profile.LEASE + 22)
check(back ~= nil and back.xp == 12 and back.owner == "one")
local attempts, delays = 0, 0
local function waitFor(n: number)
	delays += n
end
local fail = Profile.retry(function()
	attempts += 1
	error("offline")
end, waitFor)
check(fail == nil and attempts == 3 and delays == 3)
attempts = 0
local recovered = Profile.retry(function()
	attempts += 1
	if attempts < 2 then
		error("temporary")
	end
	return back
end, waitFor)
check(recovered ~= nil and attempts == 2)

-- Dos respuestas perdidas. El jugador gana más puntos mientras espera al almacén.
local persisted = table.clone(one)
local pending = table.clone(after)
attempts = 0
local confirmed = Profile.retry(function()
	attempts += 1
	local update = Profile.save(persisted, after, now + attempts, false, attempts > 1)
	if update == nil then
		return nil
	end
	persisted = update
	if attempts <= 2 then
		pending = assert(Profile.award(pending, 100, false))
		error("lost response")
	end
	return update
end, waitFor)
check(confirmed ~= nil and attempts == 3 and confirmed.revision == 1)
check(confirmed.xp == 12 and confirmed.expires == now + 1 + Profile.LEASE)
pending.revision, pending.expires = confirmed.revision, confirmed.expires
local final = Profile.save(persisted, pending, now + 5, true)
check(final ~= nil and final.xp == 212 and final.wins == 1 and final.owner == "")
check(Profile.save(persisted, after, now + 6, true, true) == nil)
check(Profile.save(persisted, after, persisted.expires, false, true) == nil)
check(Profile.save(other, after, now + 6, false, true) == nil)
for _, k in { "xp", "wins", "coins", "revision" } do
	local mismatch: any = table.clone(persisted)
	mismatch[k] += 1
	check(Profile.save(mismatch, after, now + 6, false, true) == nil)
end
print("PROFILE OK", count)
