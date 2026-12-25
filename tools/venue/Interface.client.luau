--!strict
-- HUD de las partidas continuas. Saldo, progreso, avisos y resultado vienen del servidor.
local store = game:GetService("ReplicatedStorage")
store:WaitForChild("Shared"):WaitForChild("Config")
local cfg = require(game:GetService("ReplicatedStorage").Shared.Config)
local venue = workspace:WaitForChild("Venue")
local player = game:GetService("Players").LocalPlayer
local root = player:WaitForChild("PlayerGui")
local service = game:GetService("GuiService")
local input = game:GetService("UserInputService")
local run = game:GetService("RunService")
local prompts = game:GetService("ProximityPromptService")
local audio = game:GetService("SoundService")
local restaurant, horror = cfg.venue == "restaurant", cfg.venue == "horror"
local function tr(es: string, en: string): string
	return if cfg.lang == "en" then en else es
end
local function metric(key: string): number
	return tonumber(venue:GetAttribute(key)) or 0
end
local function timeLeft(): string
	local ends = metric("EndsAt")
	if ends <= 0 then
		return "–:––"
	end
	local total = math.max(0, math.ceil(ends - workspace:GetServerTimeNow()))
	return string.format("%d:%02d", math.floor(total / 60), total % 60)
end

-- Solo se incorporan IDs aprobados al preparar la receta. El valor cero no inicia ninguna carga.
local voices: { [string]: Sound } = {}
local music, sfx, intensity = 60, 80, 0
local function volumes()
	for key, v in voices do
		v.Volume = if key == "music"
			then music / 200
			elseif key == "action" then music * intensity / 200
			else sfx / 125
	end
end
local ids: { [string]: number } =
	{ music = cfg.audio.music, action = cfg.audio.action, win = cfg.audio.win, lose = cfg.audio.lose }
for key, id in ids do
	if
		type(id) == "number"
		and id > 0
		and id % 1 == 0
		and (key == "music" or key == "action" or key == "win" or key == "lose")
	then
		local sound = Instance.new("Sound")
		sound.Name = "Venue_" .. key
		sound.SoundId = "rbxassetid://" .. string.format("%.0f", id)
		sound.Looped = key == "music" or key == "action"
		sound.Parent = audio
		voices[key] = sound
	end
end
volumes()
local function play(key: string)
	local v = voices[key]
	if v then
		v:Play()
	end
end
play("music")
play("action")
-- Se conservan la fase y el transporte al cambiar la mezcla o abrir el menú.
local function mix(dt: number)
	local lead, base = voices.action, voices.music
	if not lead then
		return
	end
	if base and base.IsLoaded and lead.IsLoaded and lead.TimeLength > 0 then
		local position = base.TimePosition % lead.TimeLength
		if math.abs(lead.TimePosition - position) > 0.12 then
			lead.TimePosition = position
		end
	end
	local target = if metric("EndsAt") > 0
			and venue:GetAttribute("Status") == "active"
			and not player:GetAttribute("VenuePanel")
		then 1
		else 0
	intensity += math.clamp(target - intensity, -dt * 2, dt * 2)
	lead.Volume = music * intensity / 200
end

local ink = Color3.fromHex(if restaurant then "251D21" elseif horror then "121923" else "102033")
local paper = Color3.fromHex("FFF9F0")
local muted = Color3.fromHex("D4D7D9")
local surface = ink:Lerp(paper, 0.105)
local function bright(hex: string): Color3
	local tint = Color3.fromHex(hex)
	if tint.R * 0.2126 + tint.G * 0.7152 + tint.B * 0.0722 < 0.63 then
		return tint:Lerp(paper, 0.66)
	end
	return tint
end
local accent, secondary = bright(cfg.palette.accent), bright(cfg.palette.secondary)
local titleFace = if restaurant
	then Enum.Font.Garamond
	elseif horror then Enum.Font.GothamBlack
	else Enum.Font.Code
local gui = Instance.new("ScreenGui")
gui.Name, gui.DisplayOrder, gui.ResetOnSpawn = "VenueHUD", 7, false
gui.Parent = root

local function box(
	parent: Instance,
	name: string,
	size: UDim2,
	position: UDim2,
	color: Color3,
	radius: number
): Frame
	local f = Instance.new("Frame")
	f.Name, f.Size, f.Position, f.BorderSizePixel, f.BackgroundColor3 = name, size, position, 0, color
	if radius > 0 then
		Instance.new("UICorner", f).CornerRadius = UDim.new(0, radius)
	end
	f.Parent = parent
	return f
end
local function text(
	parent: Instance,
	name: string,
	value: string,
	x: number,
	y: number,
	w: number,
	h: number,
	fontSize: number,
	tone: Color3
): TextLabel
	local t = Instance.new("TextLabel")
	t.Name, t.Text, t.Font = name, value, Enum.Font.GothamMedium
	t.Size = if w > 0 then UDim2.fromOffset(w, h) else UDim2.new(1, w, 0, h)
	t.Position, t.BackgroundTransparency = UDim2.fromOffset(x, y), 1
	t.TextColor3, t.TextWrapped, t.TextScaled = tone, true, true
	local clamp = Instance.new("UITextSizeConstraint")
	clamp.MaxTextSize, clamp.MinTextSize = fontSize, 10
	clamp.Parent = t
	t.Parent = parent
	return t
end
local function button(
	parent: Instance,
	name: string,
	value: string,
	x: number,
	y: number,
	w: number,
	h: number,
	primary: boolean
): TextButton
	local b = Instance.new("TextButton")
	b.Name, b.Text, b.Font = name, value, Enum.Font.GothamBold
	b.Size, b.Position = UDim2.fromOffset(w, h), UDim2.fromOffset(x, y)
	b.TextColor3, b.BackgroundColor3 = if primary then ink else paper, if primary then accent else surface
	b.TextSize, b.TextWrapped = if primary then 19 else 16, true
	Instance.new("UICorner", b).CornerRadius = UDim.new(0, if horror then 3 else 12)
	b.Parent = parent
	return b
end
local size = UDim2.fromScale(1, 1)
local panel = box(gui, "Live", UDim2.new(1, -16, 0, 80), UDim2.new(0.5, 0, 0, 8), ink, 14)
panel.AnchorPoint = Vector2.new(0.5, 0)
Instance.new("UISizeConstraint", panel).MaxSize = Vector2.new(570, 80)
local title = text(panel, "Objective", "", 12, 6, -90, 26, 17, paper)
title.TextXAlignment, title.Font = Enum.TextXAlignment.Left, Enum.Font.GothamBold
local bar = box(panel, "Track", UDim2.new(1, -91, 0, 5), UDim2.fromOffset(12, 37), surface, 5)
local fill = box(bar, "Progress", UDim2.fromScale(0, 1), UDim2.new(), accent, 5)
local counter = text(panel, "Counter", "", 12, 46, -91, 25, 14, secondary)
counter.TextXAlignment = Enum.TextXAlignment.Left
local menu = button(panel, "Menu", tr("Menú", "Menu"), 0, 11, 60, 58, false)
menu.Position = UDim2.new(1, -69, 0, 11)
local hint = text(panel, "Detail", "", 0, 84, 0, 30, 15, paper)
hint.BackgroundTransparency, hint.BackgroundColor3 = 0.14, ink
Instance.new("UICorner", hint).CornerRadius = UDim.new(0, 10)
local layer = box(gui, "Overlay", size, UDim2.new(), ink, 0)
layer.Active, layer.BackgroundTransparency = true, 0.52
local card =
	box(layer, "Sheet", UDim2.fromOffset(410, 332), UDim2.fromScale(0.5, 0.5), ink, if horror then 4 else 22)
card.AnchorPoint = Vector2.new(0.5, 0.5)
local scale = Instance.new("UIScale")
scale.Parent = card
local function fit()
	local s = layer.AbsoluteSize
	scale.Scale = math.clamp(math.min((s.X - 12) / 410, (s.Y - 10) / 332), 0.4, 1.15)
end
fit()
box(card, "Accent", UDim2.fromOffset(54, 4), UDim2.fromOffset(178, 11), accent, 3)
local function sheet(name: string): Frame
	local page = box(card, name, size, UDim2.new(), ink, 0)
	page.BackgroundTransparency = 1
	return page
end
local home, tutorial, settings, stats, shop, results =
	sheet("Home"), sheet("Guide"), sheet("Preferences"), sheet("Journal"), sheet("Shop"), sheet("Results")
local pages = { home, tutorial, settings, stats, shop, results }
local tag = if restaurant
	then tr("SERVICIO", "SERVICE")
	elseif horror then tr("EXTRACCIÓN", "EXTRACTION")
	else tr("CENTRO DE DATOS", "DATA CENTER")
local round = text(home, "Round", tag, 20, 23, -40, 22, 14, accent)
local gameTitle = text(home, "Title", cfg.title, 20, 50, -40, 67, if restaurant then 50 else 37, paper)
gameTitle.Font = titleFace
local goal = text(home, "Goal", "", 20, 119, -40, 27, 15, muted)
local start = button(home, "Play", tr("Jugar", "Play"), 20, 157, 370, 54, true)
local showGuide = button(home, "Tutorial", tr("Cómo jugar", "How to play"), 20, 220, 181, 44, false)
local showSettings = button(home, "Settings", tr("Ajustes", "Settings"), 209, 220, 181, 44, false)
local showStats = button(home, "Stats", tr("Mi partida", "My game"), 20, 272, 181, 44, false)
local showShop = button(home, "Store", tr("Apoyo", "Support"), 209, 272, 181, 44, false)

local function heading(page: Frame, label: string): TextButton
	text(page, "Heading", label, 20, 25, -40, 34, 24, paper).Font = Enum.Font.GothamBold
	return button(page, "Back", tr("Volver", "Back"), 20, 268, 370, 47, false)
end
local guideBack = heading(tutorial, tr("Cómo jugar", "How to play"))
local instructions = if restaurant
	then {
		tr(
			"Abre Mesas. Arrastra el grupo a una mesa libre o selecciona ambos.",
			"Open Tables. Drag the party to an open table or select both."
		),
		tr(
			"Ve a la mesa, toma la orden y usa la cocina del mismo número.",
			"Walk to the table, take the order and use its numbered stove."
		),
		tr(
			"Vuelve a servir y cobra cuando terminen. Tres grupos perdidos cierran el local.",
			"Serve at the table and collect after the meal. Three lost parties end the shift."
		),
	}
	elseif horror then {
		tr(
			"Encuentra los tres fusibles. El grupo comparte las piezas.",
			"Find all three fuses. Everyone shares the parts."
		),
		tr(
			"Vigila al perseguidor. Evita el contacto para conservar vidas.",
			"Watch for the pursuer. Evade contact to preserve lives."
		),
		tr(
			"Activa el panel y alcanza la salida antes de agotar el tiempo.",
			"Activate the panel and reach the exit before the timer ends."
		),
	}
	else {
		tr(
			"Instala los dos primeros racks. Cada uno cuesta 10 créditos.",
			"Install the first two racks. Each costs 10 credits."
		),
		tr(
			"Enfría los equipos calientes. Con 20 créditos contrata al técnico.",
			"Cool overheated racks. Hire a technician for 20 credits."
		),
		tr(
			"Amplía el centro por 30 créditos e instala los racks que falten.",
			"Expand for 30 credits, then install the remaining racks."
		),
	}
for i, row in instructions do
	text(tutorial, "Step" .. i, "0" .. i, 16, 59 + (i - 1) * 55, 45, 48, 20, accent).Font = Enum.Font.Code
	text(tutorial, "Tip" .. i, row, 68, 59 + (i - 1) * 55, 322, 48, 16, paper).TextXAlignment =
		Enum.TextXAlignment.Left
end
local bindings = text(
	tutorial,
	"Bindings",
	tr(
		"E  ·  Interactuar      C  ·  Cámara      M  ·  Menú",
		"E  ·  Interact      C  ·  Camera      M  ·  Menu"
	),
	20,
	226,
	-40,
	28,
	14,
	secondary
)
local function device()
	local last = input:GetLastInputType()
	if last.Name:match("^Gamepad") then
		bindings.Text =
			tr("A · Acción   R3 · Cámara   ↑ · Menú", "A · Action   R3 · Camera   ↑ · Menu")
	elseif last == Enum.UserInputType.Touch then
		bindings.Text = tr("Toca los avisos junto al personaje.", "Tap the prompts near your character.")
	else
		bindings.Text = tr(
			"E  ·  Interactuar      C  ·  Cámara      M  ·  Menú",
			"E  ·  Interact      C  ·  Camera      M  ·  Menu"
		)
	end
end
local settingsBack = heading(settings, tr("Ajustes", "Settings"))
local musicKey = button(settings, "Music", "", 20, 71, 370, 50, false)
local effectsKey = button(settings, "Effects", "", 20, 128, 370, 50, false)
local motionKey = button(settings, "Motion", "", 20, 185, 370, 50, false)
local function labels()
	local none = tr("Sin audio autorizado", "No approved audio")
	musicKey.Text = tr("Música", "Music")
		.. "    ·    "
		.. (if voices.music or voices.action then tostring(music) .. "%" else none)
	effectsKey.Text = tr("Efectos", "Effects")
		.. "    ·    "
		.. (if voices.win or voices.lose then tostring(sfx) .. "%" else none)
	motionKey.Text = if player:GetAttribute("VenueReducedMotion")
		then tr("Movimiento reducido", "Reduced motion")
		else tr("Movimiento normal", "Full motion")
	musicKey.Interactable = voices.music ~= nil or voices.action ~= nil
	effectsKey.Interactable = voices.win ~= nil or voices.lose ~= nil
	volumes()
end
labels()
musicKey.Activated:Connect(function()
	music = (music + 20) % 120
	labels()
end)
effectsKey.Activated:Connect(function()
	sfx = (sfx + 20) % 120
	labels()
	play(if voices.win then "win" else "lose")
end)
motionKey.Activated:Connect(function()
	player:SetAttribute("VenueReducedMotion", not player:GetAttribute("VenueReducedMotion"))
	labels()
end)
local statsBack = heading(stats, tr("Mi partida", "My game"))
local tally = text(stats, "Achievements", "", 20, 62, -40, 41, 17, accent)
local journal = text(stats, "Details", "", 24, 108, -48, 148, 17, paper)
journal.TextXAlignment = Enum.TextXAlignment.Left

local shopBack = heading(
	shop,
	if run:IsStudio()
		then tr("Ensayo sin Robux", "Practice without Robux")
		else tr("Apoyo opcional", "Optional support")
)
local noShop = text(
	shop,
	"Unavailable",
	tr("Sin ofertas para esta partida.", "No offers for this game."),
	40,
	84,
	-80,
	120,
	16,
	muted
)
-- Conserva la validación de precios y las compras en el controlador nativo. Nunca se recompra aquí.
local products: ScrollingFrame? = nil
local nativeBalance: TextButton? = nil
local balanceLabel = text(shop, "SupportBalance", "", 20, 60, -40, 27, 16, accent)
local function refreshBalance()
	-- En Studio el saldo simulado vive en el botón original. Solo se refleja su valor visible.
	local source = nativeBalance
	local caption = if source then string.match(source.Text, "★.*") else nil
	balanceLabel.Text = caption or ""
end
local function attach(support: Instance)
	if support.Name ~= "Support" or not support:IsA("ScreenGui") then
		return
	end
	support.Enabled = false
	local frame = support:FindFirstChildOfClass("ScrollingFrame")
	if not frame then
		return
	end
	frame.AnchorPoint = Vector2.new(0.5, 0)
	nativeBalance = support:FindFirstChildOfClass("TextButton")
	refreshBalance()
	frame.Position, frame.Size = UDim2.new(0.5, 0, 0, 93), UDim2.fromOffset(330, 166)
	frame.Visible = shop.Visible
	frame.Parent = shop
	products = frame
	noShop.Visible = false
end
local complete = text(results, "ResultTitle", "", 20, 51, -40, 71, 38, accent)
complete.Font = titleFace
local summary = text(results, "Summary", "", 20, 128, -40, 82, 19, paper)
local resume = button(results, "Return", tr("Continuar", "Continue"), 20, 251, 370, 57, true)
local current: Frame? = nil
local started = false
if cfg.monetization == "free" then
	showShop.Visible = false
	showStats.Size = UDim2.fromOffset(370, 44)
end
local function page(target: Frame?, selected: TextButton?)
	current = target
	local modal = target ~= nil
	layer.Visible = modal
	panel.Visible = not modal and not player:GetAttribute("VenueOverhead")
	for _, p in pages do
		p.Visible = p == target
	end
	if products then
		products.Visible = target == shop
	end
	player:SetAttribute("VenuePanel", modal)
	prompts.Enabled = not modal and not player:GetAttribute("VenueOverhead")
	if input:GetLastInputType().Name:match("^Gamepad") then
		service.SelectedObject = selected
	end
end
local function main()
	page(home, start)
end
local function enter()
	started = true
	start.Text = tr("Continuar", "Resume")
	page(nil, nil)
end
start.Activated:Connect(enter)
resume.Activated:Connect(main)
menu.Activated:Connect(main)
showGuide.Activated:Connect(function()
	device()
	page(tutorial, guideBack)
end)
showStats.Activated:Connect(function()
	page(stats, statsBack)
end)
showSettings.Activated:Connect(function()
	page(settings, motionKey)
end)
showShop.Activated:Connect(function()
	page(shop, shopBack)
end)
for _, b in { guideBack, statsBack, settingsBack, shopBack } do
	b.Activated:Connect(main)
end
local function key(event: InputObject, used: boolean)
	if input:GetFocusedTextBox() or player:GetAttribute("VenueOverhead") then
		return
	end
	if event.KeyCode == Enum.KeyCode.ButtonB and current then
		if current ~= home then
			main()
		elseif started then
			enter()
		end
	elseif not used and (event.KeyCode == Enum.KeyCode.M or event.KeyCode == Enum.KeyCode.DPadUp) then
		if current == home and started then
			enter()
		else
			main()
		end
	end
end

local states: { [string]: string } = {
	empty = tr("Libre", "Empty"),
	seated = tr("Tomar orden", "Take order"),
	ordered = tr("Cocinar", "Cook"),
	cooking = tr("En cocina", "Cooking"),
	ready = tr("Servir", "Serve"),
	served = tr("Comiendo", "Eating"),
	bill = tr("Cobrar", "Collect"),
	off = tr("Disponible", "Available"),
	hot = tr("Caliente", "Hot"),
	locked = tr("Bloqueado", "Locked"),
	active = tr("Activo", "Active"),
}
local points = if horror
	then tr("Vidas", "Lives")
	elseif restaurant then tr("Caja", "Till")
	else tr("Créditos", "Credits")
local function progress(): string
	return tostring(metric("Progress")) .. " / " .. tostring(metric("Target"))
end
local function inventory()
	local rows = {}
	local base = if restaurant then "Table" elseif horror then "Fuse" else "Rack"
	local prefix = if restaurant then tr("Mesa", "Table") elseif horror then tr("Fusible", "Fuse") else "Rack"
	for i = 1, if restaurant then 4 elseif horror then 3 else 6 do
		local part = venue:FindFirstChild(base .. i)
		if part then
			local state = tostring(part:GetAttribute("Stage"))
			table.insert(rows, prefix .. " " .. i .. "     ·     " .. (states[state] or "—"))
		end
	end
	tally.Text = tr("Victorias ", "Wins ")
		.. tostring(player:GetAttribute("TotalWins") or player:GetAttribute("VenueWins") or 0)
		.. "   /   "
		.. tr("Acciones ", "Actions ")
		.. tostring(player:GetAttribute("VenueActions") or 0)
	local nextRank = tonumber(player:GetAttribute("CareerNext")) or 1
	table.insert(
		rows,
		tr("Rango ", "Rank ")
			.. tostring(player:GetAttribute("CareerRank") or 1)
			.. (if nextRank == 0 then "  ★" else tr("  ·  Meta ", "  ·  Goal ") .. nextRank)
	)
	journal.Text = table.concat(rows, "\n")
end
local seenAt = -5
local function update()
	local count = progress()
	local balance = points .. " " .. metric("Score")
	local limit = timeLeft()
	title.Text = tostring(venue:GetAttribute("Hint") or cfg.title)
	counter.Text = count .. "   ·   " .. balance .. "   ·   " .. limit
	fill.Size = UDim2.fromScale(math.clamp(metric("Progress") / math.max(1, metric("Target")), 0, 1), 1)
	round.Text = tag .. "    /    " .. tr("RONDA ", "ROUND ") .. metric("Round")
	goal.Text = if metric("EndsAt") > 0 then counter.Text else title.Text
	local notice = player:GetAttribute("VenueNotice")
	hint.Text = if notice
			and notice ~= ""
			and os.clock() - seenAt < 3
		then tostring(notice)
		else tostring(venue:GetAttribute("Detail") or "")
	hint.Visible = hint.Text ~= ""
	if current == stats then
		inventory()
	elseif current == shop then
		refreshBalance()
	end
end
local function result()
	local status = venue:GetAttribute("Status")
	update()
	if status == "won" or status == "lost" then
		local won = status == "won"
		complete.Text = if won then tr("¡Lo lograste!", "You did it!") else tr("Fin de ronda", "Round over")
		summary.Text = round.Text .. "\n" .. progress() .. "   ·   " .. points .. " " .. metric("Score")
		play(if won then "win" else "lose")
		page(results, resume)
	end
end
main()
result()
local function loadShop()
	local native = root:FindFirstChild("Support")
	if native then
		attach(native)
	end
end
loadShop()
local elapsed = 0
local links = {
	layer:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit),
	venue:GetAttributeChangedSignal("Status"):Connect(result),
	player:GetAttributeChangedSignal("VenueNotice"):Connect(function()
		seenAt = os.clock()
		update()
	end),
	player:GetAttributeChangedSignal("VenueOverhead"):Connect(function()
		panel.Visible = not current and not player:GetAttribute("VenueOverhead")
	end),
	run.Heartbeat:Connect(function(dt)
		mix(dt)
		elapsed += dt
		if elapsed >= 0.25 then
			elapsed = 0
			update()
			if not products then
				loadShop()
			end
		end
	end),
	input.InputBegan:Connect(key),
}
script.Destroying:Connect(function()
	for _, link in links do
		link:Disconnect()
	end
	for _, v in voices do
		v:Destroy()
	end
	player:SetAttribute("VenuePanel", false)
	prompts.Enabled = true
	gui:Destroy()
end)
