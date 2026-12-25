--!strict
-- Valores de prueba locales. No se deben publicar.
return {
	music = { base = "rbxassetid://1", pulse = "rbxassetid://2", lead = "rbxassetid://3" },
	effects = { click = "rbxassetid://4", wind = "rbxassetid://5" },
	ambient = { wind = true },
	states = { calm = { base = 1 }, race = { base = 0.3, pulse = 0.7, lead = 1 } },
	initial = "calm",
	duration = 8,
	bpm = 120,
}
