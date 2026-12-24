-- Exclusivo de copias locales de QA con dos clientes.
return function(a, b, measure, report)
	local function step(player, action)
		return measure:InvokeClient(player, { faro = action })
	end
	for expected = 0, 2 do
		local first, second = step(a, "sync"), step(b, "sync")
		assert(
			first.ready
				and second.ready
				and first.slot ~= second.slot
				and first.score == expected
				and second.score == expected,
			"Plazas o etapa equivocadas"
		)
		step(a, "hint")
		step(b, "hint")
		local left, right = step(a, "sync"), step(b, "sync")
		assert(left.hint == second.symbol and right.hint == first.symbol, "Pistas no entregadas")
		step(a, "confirm")
		step(b, "confirm")
		assert(
			step(a, "sync").score == expected + 1 and step(b, "sync").score == expected + 1,
			"No avanzó la pareja"
		)
	end
	local lamp = assert(workspace:FindFirstChild("Beacon"))
	local light = assert(lamp:FindFirstChildOfClass("PointLight"))
	report.victory = light.Enabled
	step(a, "vote")
	report.firstWaits = step(b, "sync").score == 3
	step(b, "vote")
	report.replay = step(a, "sync").score == 0 and step(b, "sync").score == 0 and not light.Enabled
	return { gui = "HarnessUI", attributes = {} }
end
