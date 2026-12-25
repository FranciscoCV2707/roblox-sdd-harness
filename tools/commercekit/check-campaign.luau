--!strict
local Profile = require("./Profile")
local base = { schema = 2, owner = "", expires = 0, revision = 4, xp = 32, wins = 1, coins = 14 }
local p = assert(Profile.open(base, "run", 100))
assert(p.xp == 32 and p.schema == 3 and next(p.state) == nil, "SAVE-01 migración desde la versión 2")
local lot = { balance = 18, vertical = true, units = { [1] = { second = 2 }, [6] = { second = 9 } } }
local a = assert(Profile.patch(p, Profile.plot(lot)))
local copy: any = { units = {}, cells = {} }
Profile.restorePlot(a.state, copy, 100, 10)
assert(copy.units[1].second == 2 and copy.cells[9] == 6 and copy.balance == 18 and copy.vertical)
assert(copy.units[6].readyAt == 110, "No concede producción mientras está desconectado")
local b = assert(Profile.patch(a, { pick = 1, ore = 2, wood = 0, coins = 4, equipped = true }))
local c = assert(
	Profile.patch(
		b,
		{ node = 4, pending = 0, decisions = "12", endings = string.rep("0", 3) .. "1", last = 4 }
	)
)
local d = assert(Profile.patch(c, { Done_plot = true, Done_story = true, title = "pioneer", checkpoint = 2 }))
assert(not a.state.pick and not b.state.node and not c.state.Done_plot)
local saved = assert(Profile.save(p, d, 101, false))
assert(Profile.save(saved, d, 102, false, true))
assert(not Profile.save(saved, c, 102, false, true), "Misma revisión con diferentes datos")
local released = assert(Profile.save(saved, saved, 103, true))
local back = assert(Profile.open(released, "new", 104))
assert(
	back.state.pick == 1 and back.state.equipped and back.state.endings == "0001" and back.state.Done_story
)
assert(back.state.title == "pioneer" and back.state.checkpoint == 2 and back.state.plot == a.state.plot)
assert(not Profile.open(saved, "other", 103))
assert(not Profile.save(saved, back, 104, false))
local route = {
	{ reward = 10, grant = 2, cost = 0 },
	{ reward = 15, grant = 1, cost = 2 },
	{
		reward = 25,
		cost = 1,
		grant = 0,
	},
}
local state: any = { index = 1 }
assert(
	Profile.resume(back.state, route, state)
		and state.index == 3
		and state.score == 25
		and state.inventory == 1
)
assert(not Profile.resume({ checkpoint = 3 }, route, state))
for _, bad in
	{
		{ plot = "290000000" },
		{ plot = "004000000" },
		{ plot = "234000000" },
		{ plot = "20" },
		{ plot = "000000000Z" },
		{ wood = 9 },
		{ ore = 13 },
		{ coins = -2 },
		{ equipped = true },
		{ pick = 4 },
		{ node = 65 },
		{ pending = 4 },
		{ decisions = "x" },
		{ endings = "1a" },
		{ title = "bad key" },
		{ Done_story = "true" },
		{ checkpoint = 129 },
		{ unknown = 42 },
		{ plotCredits = math.huge },
	}
do
	assert(not Profile.patch(p, bad), "Rojo ante datos corruptos")
end
assert(
	not Profile.open(
		{ schema = 2, state = {}, owner = "", expires = 0, revision = 0, xp = 10, wins = 0, coins = 0 },
		"bad",
		0
	)
)
local versionA, versionB = string.rep("a", 64), string.rep("b", 64)
local migrated = assert(Profile.patch(back, { routeID = versionA, storyID = versionA }))
Profile.align(migrated, versionA, versionA)
assert(migrated.state.checkpoint == 2 and migrated.state.node == 4)
Profile.align(migrated, versionB, versionA)
assert(migrated.state.checkpoint == 0 and not migrated.state.Done_plot and migrated.state.node == 4)
Profile.align(migrated, versionB, versionB)
assert(migrated.state.node == 1 and migrated.state.decisions == "" and migrated.state.pick == 1)
print("CAMPAIGN OK")
