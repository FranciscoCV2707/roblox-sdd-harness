-- Adaptador de la demo. Se carga exclusivamente en la copia temporal de QA.
return function(a, measure, report, character)
	local options =
		{ gui = "Turno", attributes = { stage = "NextStation", balance = "Balance", sales = "Sales" } }
	local function action(name)
		task.wait(0.35)
		local handle = assert(game.ServerStorage:FindFirstChild("QA_" .. name), "Falta " .. name)
		local target = assert(handle:FindFirstChild("Station"), "Falta estación").Value
		character(a).CFrame = target.CFrame * CFrame.new(0, 1.8, 3.3)
		handle:Invoke(a)
	end

	action("Antena")
	assert(a:GetAttribute("NextStation") == "PC", "La antena no aceptó el pedido")
	local previous = a.Character
	a:LoadCharacterAsync()
	character(a)
	report.respawned = a.Character ~= previous
	task.wait(0.5)
	local resumed = measure:InvokeClient(a, options)
	report.resumedStage = resumed.stage
	report.hudAfterRespawn = resumed.hud
	local duplicates = 0
	for i = 1, 3 do
		if i > 1 then
			action("Antena")
		end
		action("PC")
		local readyAt = a:GetAttribute("ReadyAt")
		assert(a:GetAttribute("NextStation") == "Caja" and readyAt > 0, "Error de PC")
		task.wait(math.max(0, readyAt - workspace:GetServerTimeNow()))
		action("Caja")
		local balance = a:GetAttribute("Balance")
		assert(balance == i * 10, "Saldo incorrecto")
		action("Caja")
		if a:GetAttribute("Balance") ~= balance then
			duplicates += 1
		end
	end
	action("Pico")
	report.duplicateCredits = duplicates
	report.purchased = a:GetAttribute("HasPico")
	return options
end
