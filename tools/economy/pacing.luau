-- CLI interno. El harness ya validó la configuración y las cotas de trabajo.
local process = require("@lune/process")
local serde = require("@lune/serde")
local mathLib = require("./economy_math")

local config = serde.decode("json", process.args[1])
local u, r, o = config.upgrade, config.rebirth, config.offline

local function simulate(pct)
	local levels, rebirths, warnings = {}, {}, {}
	local spent, elapsed = 0, 0
	local function safe(n)
		assert(n >= 0 and n <= 9007199254740991, "Curva fuera del intervalo exacto de Luau")
		return n
	end
	local function record(group, rows, position, amount, rate)
		local wait = safe(mathLib.secondsToEarn(amount, rate))
		local last = rows[#rows]
		local ratio = if last then safe(wait / last.wait) else nil
		if ratio and ratio >= 2 then
			table.insert(warnings, { group = group, step = position, ratio = ratio })
		end
		table.insert(rows, { step = position, price = amount, income = rate, wait = wait, ratio = ratio })
		return wait
	end
	local base = math.max(1, u.baseCost * pct / 100)
	for i = 0, u.levels - 1 do
		local price = safe(mathLib.levelCost(base, u.costGrowth, i))
		local rate = safe(config.baseIncome + i * u.incomePerLevel)
		spent = safe(spent + price)
		elapsed = safe(elapsed + record("upgrade", levels, i + 1, price, rate))
		levels[i + 1].spent = spent
	end
	local income = safe(config.baseIncome + u.levels * u.incomePerLevel)
	for i = 0, r.count - 1 do
		local rate = safe(income * mathLib.rebirthMultiplier(r.multiplierPerRebirth, i))
		local price = safe(
			mathLib.rebirthRequirement(math.max(1, r.baseRequirement * pct / 100), r.requirementGrowth, i)
		)
		record("rebirth", rebirths, i + 1, price, rate)
	end
	return {
		price_pct = pct,
		levels = levels,
		upgrade_seconds = elapsed,
		rebirths = rebirths,
		offline_cap = safe(mathLib.offlineIncome(o.maxHours * 3600, income, o.maxHours, o.efficiency)),
		spikes = warnings,
	}
end

local reports = {}
local ok = pcall(function()
	for _, pct in config.scenarios do
		table.insert(reports, simulate(pct))
	end
end)
print(serde.encode("json", if ok then reports else { error = "Revisa el rango de precios e ingresos" }))
