local S = require("./Systems")
local recipes = {
	{ mode = "defense" },
	{ mode = "fish", steps = { { gain = 2, cost = 0, wait = 2, limit = 0 }, { gain = 4, cost = 2, wait = 0, limit = 3 } } },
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
print("PASS Systems")
