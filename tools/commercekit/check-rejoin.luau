-- Monta la carpeta de ensayo con tests/test_save12.py. Usa el mismo Hooks que exporta production.
local sim = require("./WorkshopFixture")
local V = sim.roblox.Vector3.new
local p = sim.player(41)
local history = {}
local revision = 0
sim.game.GameId = 1
sim.game.BindToClose = function() end
sim.services.RunService.IsStudio = function()
	return false
end
sim.services.ReplicatedStorage = { Shared = { Config = "./Config" } }
sim.services.HttpService = {
	GenerateGUID = function()
		revision += 1
		return "run" .. revision
	end,
}
sim.services.DataStoreService = {
	GetDataStore = function()
		return {
			UpdateAsync = function(_, key, apply)
				local after = apply(history[key])
				if after then
					history[key] = after
				end
				return after
			end,
		}
	end,
}
sim.task.spawn = function(callback, ...)
	-- Se ejecutan las escrituras inmediatas y se omite la espera del autoguardado.
	if select("#", ...) > 0 then
		callback(...)
	end
end
sim.script.Parent.Parent = { Hooks = "./Hooks" }
sim.script.Parent.Profile = "./Profile"
local Hooks = require("./Hooks")
local Plot = require("./PlotRuntime")
local Workshop = require("./InventoryRuntime")
local cfg = require("./Config")
local yard, bag = sim.room(), sim.room()
Plot.start(yard, V(0, 0, 0), cfg)
Workshop.start(bag, V(300, 0, 0), cfg)
assert(Hooks.join(p))
sim.trigger(sim.prompt(yard, "Control"), p)
sim.trigger(sim.prompt(yard, "Cell_1"), p)
for _, key in { "mine", "mine", "mine", "trade", "craft", "equip" } do
	sim.trigger(sim.prompt(bag, key), p)
end
assert(p.HasTool and p.PowerOn and p.PlotCredits == 12)
p.Done_plot = true
p.Done_inventory = true
Hooks.progress(p, 1, 10, 1, false, 10)
Hooks.update(p, { title = "pilot", decisions = "12", node = 2, pending = 1 })
Hooks.leave(p)
sim.services.Players.PlayerRemoving:Fire(p)
p.Parent = nil
local back = sim.player(41)
assert(Hooks.join(back))
assert(back.Done_plot and back.Done_inventory and back.HasTool and back.PowerOn)
assert(back.PreferredTitle == "pilot" and Hooks.memory(back).decisions == "12")
local state = {}
Hooks.resume(back, state)
assert(state.index == 2 and state.score == 10 and state.inventory == 1 and back.TotalXP == 10)
sim.trigger(sim.prompt(yard, "Control"), back)
assert(back.PlotCredits == 12 and not sim.prompt(yard, "Charge").Enabled)
sim.trigger(sim.prompt(yard, "Return"), back)
assert(not back.PowerOn and back.PlotCredits == 24)
sim.trigger(sim.prompt(bag, "mine"), back)
assert(Hooks.memory(back).ore == 2 and back.Character:FindFirstChild("MiningPick"))
sim.trigger(sim.prompt(bag, "equip"), back)
sim.trigger(sim.prompt(bag, "sell"), back)
assert(not back.HasTool)
Hooks.progress(back, 2, 30, 0, true, 20)
Hooks.leave(back)
local again = sim.player(41)
assert(Hooks.join(again))
Hooks.resume(again, state)
assert(state.index == 1 and state.inventory == 0 and again.TotalXP == 30 and again.TotalWins == 1)
assert(not again.HasTool and not again.PowerOn)
print("REJOIN OK")
