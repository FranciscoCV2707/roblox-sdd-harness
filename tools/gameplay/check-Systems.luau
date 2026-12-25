local S = require("./Systems")
local recipes = {
	{ mode = "defense" },
	{
		mode = "fish",
		steps = { { gain = 2, cost = 0, wait = 2, limit = 0 }, { gain = 4, cost = 2, wait = 0, limit = 3 } },
	},
}
for waves = 1, 12 do
	local s = S.new()
	assert(not S.act(s, recipes, 2, 1, 0) and not S.act(s, recipes, 1, 2, 0))
	for w = 1, waves do
		assert(S.act(s, recipes, 1, 1, 0))
		assert(S.act(s, recipes, 1, 2, 0))
		assert(not S.act(s, recipes, 1, 2, 0))
		for i = 1, 90 do
			S.tick(s, waves)
		end
		assert(s.wave == w and s.hp > 0)
	end
	assert(s.index == 2 and not S.act(s, recipes, 1, 1, 0))
	assert(S.act(s, recipes, 2, 1, 1))
	assert(not S.act(s, recipes, 2, 2, 2) and not S.act(s, recipes, 2, 2, 7))
	assert(S.act(s, recipes, 2, 1, 8) and S.act(s, recipes, 2, 2, 11))
	assert(s.index == 3 and not S.act(s, recipes, 2, 2, 12))
end
local s = S.new()
S.act(s, recipes, 1, 1, 1)
for w = 1, 3 do
	S.act(s, recipes, 1, 2, 2)
	for i = 1, 90 do
		S.tick(s, 6)
	end
end
assert(s.wave == 0 and s.hp == 3 and s.credits == 2 and s.index == 1)
local function recipe(mode)
	return {
		mode = mode,
		steps = {
			{ gain = 1, cost = 0, wait = 0, limit = 0 },
			{ gain = 1, cost = 1, wait = 2, limit = 0 },
			{ gain = 3, cost = 1, wait = 0, limit = 6 },
		},
	}
end
local recipes2 = { recipe("talent"), recipe("faction"), recipe("fish"), recipe("farm"), recipe("sandbox") }
local function solve(branch)
	local player = S.new()
	for i, r in recipes2 do
		assert(not S.act(player, recipes2, i, 4, i * 10))
		assert(S.act(player, recipes2, i, 1, i * 10))
		assert(S.act(player, recipes2, i, if i <= 2 then branch else 2, i * 10 + 1))
		assert(not S.act(player, recipes2, i, 3, i * 10 + 2))
		assert(S.act(player, recipes2, i, 3, i * 10 + 3))
	end
	assert(player.fish == 3 and player.harvest >= 3 and player.index == 6)
	return player
end
local a, b = solve(2), solve(4)
assert(a.talent ~= b.talent and a.faction ~= b.faction and a.harvest > b.harvest)
assert(not S.place(a, -1) and not S.place(a, 1.5) and not S.place(a, 10))
assert(S.place(a, 1) and a.tiles[1] == 1 and b.tiles[1] == 0)
for i = 1, 3 do
	assert(S.place(a, 1))
end
assert(a.tiles[1] == 0)
local novice = S.new()
assert(not S.place(novice, 1))
local timed = { recipe("fish") }
assert(S.act(novice, timed, 1, 1, 0) and S.act(novice, timed, 1, 2, 1))
S.expire(novice, 10)
assert(novice.step == 1 and novice.stock == 0 and not S.act(novice, timed, 1, 3, 11))
assert(S.act(novice, timed, 1, 1, 12) and S.act(novice, timed, 1, 2, 13) and S.act(novice, timed, 1, 3, 20))
assert(novice.fish == 1 and novice.earned == 3)
print("PASS Systems")
