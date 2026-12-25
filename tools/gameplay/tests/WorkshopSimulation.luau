-- Las pruebas de Python ejecutan este escenario con los adaptadores de la versión en curso.
local sim = require("./WorkshopFixture")
local PlotRuntime = require("./PlotRuntime")
local InventoryRuntime = require("./InventoryRuntime")
local V = sim.roblox.Vector3.new
local config = { players = 16, palette = { ink = "112837", accent = "FFBB64", secondary = "79E6C6" } }
local a, b = sim.player(7), sim.player(8)

local plots = sim.room()
PlotRuntime.start(plots, V(0, 0, 0), config)
local old = sim.prompt(plots, "Control")
sim.trigger(old, a)
old.Triggered:Fire(b)
assert(a.PlotCredits == 24 and not b.PlotNumber, "Only the first claimant owns the lot")
local placement = sim.prompt(plots, "Cell_1")
sim.trigger(placement, b)
assert(not b.points and a.PlotCredits == 24 and a.PlotInside, "Only the owner can place")
a.human.Health = 0
sim.trigger(placement, a)
assert(not a.points and a.PlotCredits == 24, "A dead character may not build")
a.human.Health = 100
sim.trigger(placement, a)
assert(a.points == 1 and a.PlotCredits == 12, "Exactly one completion on placement")
assert(not sim.prompt(plots, "Charge").Enabled, "No early income")
sim.trigger(sim.prompt(plots, "Charge"), a, 11)
assert(a.PlotCredits == 18, "Collect once")
sim.trigger(sim.prompt(plots, "Return"), a)
assert(a.PlotCredits == 30, "Deconstruction releases cells and refunds")
sim.services.Players.PlayerRemoving:Fire(a)
sim.trigger(sim.prompt(plots, "Control"), b)
assert(b.PlotCredits == 24, "The new owner starts with a clean wallet")
b.part.Position = V(500, 1, 0)
sim.advance(1)
assert(not b.PlotInside, "Exiting removes the zone flag")
plots:Destroy()
assert(not b.PlotNumber, "Removing the room clears attributes")

local market = sim.room()
InventoryRuntime.start(market, V(300, 0, 0), config)
local function action(key)
	sim.trigger(sim.prompt(market, key), a)
end
local function card()
	return a.gui:FindFirstChild("WorkshopBag"):FindFirstChild("TextLabel")
end
for _ = 1, 3 do
	action("mine")
end
assert(card().Text:find("Mineral 3/12"), "Three items stack")
action("trade")
action("craft")
assert(a.points == 2, "Crafting reports a milestone")
action("equip")
assert(a.Character:FindFirstChild("MiningPick") and a.points == 3, "Equipping applies a visible pick")
action("mine")
assert(card().Text:find("Mineral 2/12"), "Equipment doubles the yield")
action("equip")
action("sell")
assert(card().Text:find("Fichas 4"), "Merchant grants four credits")
a.part.Position = V(0, 3, 0)
sim.advance(1)
assert(not card().Visible, "Leaving hides the inventory")
sim.prompt(market, "buy").Triggered:Fire(a)
assert(not card().Visible and card().Text:find("Fichas 4"), "A remote purchase is rejected")
action("buy")
assert(card().Text:find("Fichas 2") and card().Text:find("Madera 1/8"), "Returning preserves the wallet")
market:Destroy()
assert(not a.gui:FindFirstChild("WorkshopBag"), "Destroying removes the HUD")
assert(
	sim.services.Players.PlayerRemoving:empty() and sim.services.RunService.Heartbeat:empty(),
	"No stale listeners"
)
print("PASS WorkshopSimulation")
