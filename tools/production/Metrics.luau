--!strict
-- Los eventos se emiten exclusivamente después de una acción aceptada por el servidor.
local AnalyticsService = game:GetService("AnalyticsService")
local inStudio = game:GetService("RunService"):IsStudio()
local Metrics = {}

local function count(key: string, delta: number)
	local value = script:GetAttribute(key)
	script:SetAttribute(key, (if type(value) == "number" then value else 0) + delta)
end

local function send(key: string, fn: () -> ())
	count(key, 1)
	if not inStudio then
		local ok = pcall(fn)
		if not ok then
			count("Failed", 1)
		end
	end
end

local function step(player: Player, n: number, label: string)
	send("Step" .. n, function()
		AnalyticsService:LogOnboardingFunnelStepEvent(player, n, label)
	end)
end

function Metrics.join(player: Player)
	step(player, 1, "Start")
end

function Metrics.goal(player: Player, index: number, total: number)
	-- Agrupa campañas largas en nueve hitos, siempre con un último paso de victoria.
	local n = math.min(total, 9)
	local mark = math.floor(index * n / total)
	if mark > math.floor((index - 1) * n / total) then
		step(player, mark + 1, if index == total then "Finish" else "Stage" .. mark)
	end
end

function Metrics.items(player: Player, index: number, cost: number, grant: number, balance: number)
	-- Una sola transacción por objetivo del equipo. El saldo recibido ya incluye el cambio.
	local sku = "Goal" .. index
	local category = Enum.AnalyticsEconomyTransactionType.Gameplay.Name
	if cost > 0 then
		count("Spent", cost)
		send("Uses", function()
			AnalyticsService:LogEconomyEvent(
				player,
				Enum.AnalyticsEconomyFlowType.Sink,
				"Materials",
				cost,
				balance - grant,
				category,
				sku
			)
		end)
	end
	if grant > 0 then
		count("Granted", grant)
		send("Grants", function()
			AnalyticsService:LogEconomyEvent(
				player,
				Enum.AnalyticsEconomyFlowType.Source,
				"Materials",
				grant,
				balance,
				category,
				sku
			)
		end)
	end
end

return Metrics
