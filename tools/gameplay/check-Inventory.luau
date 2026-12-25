--!strict
local Inventory = require("./Inventory")
local a, b = Inventory.new(42), Inventory.new(66)
local t = 0
local function step(op: string): boolean
	t += 1
	return (Inventory.apply(a, 42, a.revision, op, t, 5))
end
assert(not step("craft") and not step("equip") and not step("buy"), "BAG-R1 no free equipment")
assert(not Inventory.apply(a, 66, 0, "mine", 8, 3), "BAG-R1 owner only")
assert(not Inventory.apply(a, 42, 0, "mine", 8, 25), "BAG-R1 require reach")
assert(not Inventory.apply(a, 42, 0, "mine", 8, 0 / 0), "BAG-R1 reject NaN")
assert(not step("give") and a.revision == 0, "BAG-R1 unknown action")
assert(step("mine") and a.ore == 1, "BAG-R2 mine one")
assert(not Inventory.apply(a, 42, 0, "mine", 10, 2), "BAG-R2 replay")
assert(not Inventory.apply(a, 42, 1, "mine", t + 0.01, 2), "BAG-R2 cooldown")
assert(step("trade") and a.wood == 1 and a.ore == 0, "BAG-R3 barter")
assert(step("mine") and not step("craft") and a.wood == 1 and a.ore == 1, "BAG-R3 reject partial cost")
assert(step("mine") and step("craft") and a.pick == 1 and a.ore == 0 and a.wood == 0, "BAG-R4 craft")
assert(step("equip") and a.equipped and not step("sell"), "BAG-R4 equipped not for sale")
assert(step("mine") and a.ore == 2, "BAG-R4 equipment bonus")
assert(step("equip") and not a.equipped and step("sell") and a.coins == 4, "BAG-R5 exchange")
assert(not step("sell") and a.coins == 4 and not step("equip"), "BAG-R5 no double sale")
assert(step("buy") and a.coins == 2 and a.wood == 1, "BAG-R5 purchase")
assert(b.ore == 0 and b.pick == 0 and b.coins == 0 and b.revision == 0, "BAG-R6 no shared resources")
for _ = 1, 10 do
	assert(step("mine"), "BAG-R7 stack")
end
assert(not step("mine") and a.ore == 12, "BAG-R7 stack limit")
for _ = 1, 7 do
	assert(step("trade"), "BAG-R7 wood")
end
assert(
	not step("buy") and not step("trade") and a.ore == 5 and a.coins == 2 and a.wood == 8,
	"BAG-R7 no charge if full"
)
assert(
	step("craft") and step("equip") and step("mine") and step("craft") and step("craft"),
	"BAG-R8 full tools"
)
assert(step("mine") and not step("craft") and a.ore == 3 and a.wood == 5, "BAG-R8 no materials lost")
assert(step("sell") and step("sell") and not step("sell") and a.pick == 1 and a.equipped, "BAG-R8 spare only")
print("PASS Inventory")
