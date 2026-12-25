--!strict
local Actors = require("./Actors")
local start = assert(Actors.cell(0, 0), "test start")
local near = assert(Actors.cell(-2, 0), "test start")
local far = assert(Actors.cell(5, 0), "test start")
assert(Actors.cell(0, 42) == nil, "outside the field")
assert(Actors.cell(-1, -2) == nil, "solid wall")
assert(Actors.cell(0 / 0, 0) == nil, "invalid position")
assert(Actors.closest(0, 0) == start, "snap to cell")
local edges = Actors.routes(far)
local cell = near
local traversed = 0
while cell ~= far do
	local nextCell = edges[cell]
	assert(nextCell ~= nil and traversed < 169, "reachable target")
	local x, z = Actors.coords(cell)
	local u, v = Actors.coords(nextCell)
	assert(math.abs(x - u) + math.abs(z - v) == 1 and Actors.cell(u, v) == nextCell, "no diagonal shortcuts")
	traversed += 1
	cell = nextCell
end
assert(traversed > 7, "detour around central baffle")
for x = -6, 6 do
	for z = -6, 6 do
		local id = Actors.cell(x, z)
		if id then
			assert(id == far or edges[id], "all walkable cells reachable")
			assert(Actors.closest(x * 7, z * 7) == id, "inverse transform")
		end
	end
end
assert(Actors.sense(20, true, true, 1) == "sight", "in front")
assert(not Actors.sense(20, true, true, -1), "behind")
assert(not Actors.sense(8, false, false, 1), "hidden")
assert(Actors.sense(8, true, false, -1) == "noise", "footsteps around corner")
assert(not Actors.sense(0 / 0, true, true, 1), "invalid distance")
local guard = Actors.guard()
Actors.track(guard, 10, far)
assert(Actors.destination(guard, 12) == far, "short search")
assert(Actors.destination(guard, 14) == nil, "back on patrol")
assert(Actors.strike(guard, 10, 4, true, true) == 5, "companion shields")
assert(Actors.strike(guard, 10, 4, true, false) == 0, "cooldown")
assert(Actors.strike(guard, 12, 4, false, false) == 0, "wall blocks damage")
assert(Actors.strike(guard, 12, 8, true, false) == 0, "out of reach")
assert(Actors.strike(guard, 12, 2, true, false) == 10, "contact")
local worker = Actors.worker()
assert(not Actors.hire(worker, 2, 0, 12), "too far")
assert(Actors.hire(worker, 2, 0, 4), "order accepted")
assert(not Actors.hire(worker, 3, 0, 4), "only one owner")
assert(not Actors.repair(worker, 0, false), "must travel")
assert(not Actors.repair(worker, 5, true), "repair takes time")
assert(Actors.repair(worker, 8, true) == 2, "only owner credited")
assert(not Actors.repair(worker, 8, true), "one credit per job")
assert(not Actors.hire(worker, 2, 9, 4), "cooldown on machine")
assert(Actors.hire(worker, 3, 28, 4), "ready again")
Actors.cancel(worker, 2)
assert(worker.owner == 3, "unrelated disconnect")
Actors.cancel(worker, 3)
assert(not Actors.repair(worker, 32, true) and worker.owner == nil, "cancel on departure")
local mind = Actors.mind()
local action, speed = Actors.think(mind, 0, "noise", 1, 0, "alert")
assert(action == "investigate" and speed > 6)
assert(Actors.think(mind, 1, "sight", 2, 1, "alert") == "chase")
assert(Actors.think(mind, 3, nil, 1, 0, "alert") == "search")
assert(Actors.think(mind, 25, nil, 1, 0, "alert") == "rest")
assert(Actors.think(mind, 62, nil, 1, 0, "alert") == "patrol")
local _, quick = Actors.think(Actors.mind(), 5, "sight", 4, 4, "alert")
local _, slow = Actors.think(Actors.mind(), 5, "sight", 1, 0, "shy")
assert(slow < quick and quick <= 15)
print("PASS Actors")
