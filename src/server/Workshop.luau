--!strict
-- Maqueta autónoma con piezas de Studio. El origen está en el umbral del ciber.
local Workshop = {}
local v = Vector3.new
local rgb = Color3.fromRGB
local ink = rgb(26, 42, 63)
local slate = rgb(59, 81, 106)
local cream = rgb(245, 225, 182)
local mint = rgb(94, 246, 179)
local sky = rgb(62, 189, 255)
local amber = rgb(255, 173, 63)
local violet = rgb(184, 154, 255)

function Workshop.build(): { [string]: Part }
	local scene = Instance.new("Model")
	scene.Name = "SUDO_Demo"

	local function block(name: string, pos: Vector3, size: Vector3, color: Color3, lit: boolean?): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.Position = pos
		p.Size = size
		p.Color = color
		p.Material = lit and Enum.Material.Neon or Enum.Material.SmoothPlastic
		p.CanCollide = not lit
		p.Parent = scene
		return p
	end

	local function sign(base: Part, label: string, color: Color3)
		local gui = Instance.new("BillboardGui")
		gui.Size = UDim2.fromScale(5.6, 1.4)
		gui.StudsOffsetWorldSpace = v(0, 4.3, 0)
		gui.MaxDistance = 55
		gui.Parent = base
		local text = Instance.new("TextLabel")
		text.BackgroundColor3 = ink
		text.BorderSizePixel = 0
		text.TextColor3 = color
		text.Text = label
		text.Font = Enum.Font.GothamBold
		text.TextScaled = true
		text.Size = UDim2.fromScale(1, 1)
		text.Parent = gui
		Instance.new("UICorner").Parent = text
	end

	block("Suelo", v(0, -0.5, -24), v(56, 1, 48), slate)
	block("Fondo", v(0, 5.5, -47.5), v(56, 11, 1), ink)
	block("Luz", v(0, 9.7, -46.9), v(56, 0.25, 0.1), mint, true)
	for _, x in ipairs({ -27.5, 27.5 }) do
		block("Muro", v(x, 2, -24), v(1, 4, 48), ink)
		block("Luz", v(x, 4, -24), v(1, 0.1, 48), sky, true)
	end
	local spawn = Instance.new("SpawnLocation")
	spawn.Anchored = true
	spawn.Neutral = true
	spawn.Duration = 0
	spawn.Size = v(7, 0.2, 5)
	spawn.Position = v(0, 0.1, -5)
	spawn.Transparency = 1
	spawn.Parent = scene

	local antenna = block("Antena", v(-7, 1.3, -18), v(3, 2.6, 3), ink)
	block("Mástil", v(-7, 3.5, -18), v(0.3, 2.2, 0.3), cream)
	block("Pedido", v(-7, 4, -18), v(1.4, 1.4, 1.4), sky, true)
	sign(antenna, "1 · Antena", sky)

	local pc = block("PC", v(0, 1.3, -24), v(4.6, 2.6, 3), ink)
	block("Monitor", v(0, 3.6, -24), v(3, 2, 2), cream)
	block("Pantalla", v(0, 3.65, -22.98), v(2.5, 1.5, 0.08), ink)
	block("Cursor", v(-0.75, 3.4, -22.92), v(0.45, 0.12, 0.06), mint, true)
	block("Teclado", v(0, 2.67, -22.55), v(2.7, 0.15, 0.75), cream)
	sign(pc, "2 · PC", mint)

	local till = block("Caja", v(7, 1.3, -18), v(3.5, 2.6, 3), ink)
	block("Registradora", v(7, 3.1, -18), v(2.5, 1, 2), cream)
	block("Ticket", v(7, 3.8, -18.3), v(1, 0.55, 0.1), amber, true)
	sign(till, "3 · Caja", amber)

	local pico = block("Pico", v(14, 1, -24), v(3.6, 2, 3.6), ink)
	block("Base", v(14, 2, -24), v(3.6, 0.12, 3.6), violet, true)
	block("PicoBot", v(14, 3.3, -24), v(2.1, 2.3, 1.6), ink)
	block("Panza", v(14, 2.95, -23.17), v(1.45, 1.15, 0.14), cream)
	block("PicoNaranja", v(14, 3.65, -23.06), v(0.52, 0.22, 0.45), amber)
	for _, side in ipairs({ -1, 1 }) do
		block("Ojo", v(14 + side * 0.46, 4, -23.17), v(0.22, 0.34, 0.1), mint, true)
		block("Ala", v(14 + side * 1.2, 3.05, -24), v(0.38, 1, 1), ink)
		block("Pie", v(14 + side * 0.55, 2.18, -23.65), v(0.82, 0.24, 1.25), amber)
	end
	sign(pico, "4 · Pico", violet)
	scene.Parent = workspace
	return { Antena = antenna, PC = pc, Caja = till, Pico = pico }
end

return Workshop
