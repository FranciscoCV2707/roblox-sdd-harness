"""Capas locales optativas para la fusión por componentes. Fuentes cerradas, sin recursos remotos."""
from string import Template

TARGETS = {
    "iluminacion": "src/client/Grade23.client.luau",
    "camara": "src/client/Framing23.client.luau",
    "interaccion": "src/client/Focus23.client.luau",
    "botones": "src/client/Feedback23.client.luau",
    "senales": "src/client/Wayfinding23.client.luau",
    "audio": "src/client/Mix23.client.luau",
}
MAX_BYTES = 4096

# Las paletas comparten contraste moderado. Los acentos no sustituyen texto ni iconos.
# Nombre, tinte, contraste, saturación, FOV horizontal/vertical, acento, relleno de foco,
# grosor de pulsación, posición y longitud de la marca, cortes en dB (graves, medios, agudos).
PROFILES = {
    "a": ("Marfil", "fffdf6", 0.02, -0.02, 1, 4, "f8e9bf", 0.95, 2, 0.50, 0.32, (-1, 0, -1)),
    "b": ("Terracota", "fff4eb", 0.04, 0.02, -2, 2, "ffc696", 0.88, 3, 0.18, 0.25, (0, -1, -3)),
    "c": ("Bruma", "eef9ff", -0.02, -0.06, 3, 6, "aadfff", 0.93, 2, 0.80, 0.28, (-3, 0, -1)),
    "d": ("Lavanda", "f7f1ff", 0.05, -0.04, -1, 3, "dbbfff", 0.96, 3, 0.50, 0.56, (-2, -1, 0)),
    "e": ("Menta", "effff5", 0.03, 0.01, 2, 5, "a3f1d6", 0.91, 2, 0.26, 0.38, (-1, -2, -1)),
    "f": ("Alba", "fff0f1", 0.01, 0.04, 4, 7, "ffb5ba", 0.90, 3, 0.72, 0.42, (0, -2, -2)),
}

GRADE = '''local lighting = game:GetService("Lighting")
if lighting:FindFirstChild("HarnessGrade23") then return end
local grade = Instance.new("ColorCorrectionEffect")
grade.Name = "HarnessGrade23"
grade.TintColor = Color3.fromHex("$tint")
grade.Contrast = $contrast
grade.Saturation = $saturation
grade.Parent = lighting
script.Destroying:Connect(function()
	grade:Destroy()
end)
'''

FRAMING = '''local player = game:GetService("Players").LocalPlayer
local gui = game:GetService("GuiService")
local vr = game:GetService("VRService")
local watchers: { RBXScriptConnection } = {}
local original, applied = 0, 0
local owner: Camera? = nil

local function release()
	local camera = owner
	if camera and math.abs(camera.FieldOfView - applied) < 0.001 then
		camera.FieldOfView = original
	end
	owner = nil
end

local function refresh()
	local camera = workspace.CurrentCamera
	if not camera or camera.CameraType ~= Enum.CameraType.Custom or vr.VREnabled
		or gui.ReducedMotionEnabled or player:GetAttribute("VenueReducedMotion")
		or player:GetAttribute("ReducedMotion") then
		release()
		return
	end
	if owner == camera and math.abs(camera.FieldOfView - applied) >= 0.001 then
		-- Otro controlador tomó el encuadre.
		return
	end
	if owner ~= camera then
		original = camera.FieldOfView
		if original < 60 or original > 85 then return end
		owner = camera
	end
	local size = camera.ViewportSize
	local offset = if size.X < size.Y then $portrait else $landscape
	applied = original + offset
	camera.FieldOfView = applied
end

local function clear()
	for _, watch in watchers do watch:Disconnect() end
	table.clear(watchers)
	release()
end

local function bind()
	clear()
	local camera = workspace.CurrentCamera
	if camera then
		for _, key in { "CameraType", "ViewportSize" } do
			table.insert(watchers, camera:GetPropertyChangedSignal(key):Connect(refresh))
		end
	end
	refresh()
end

workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(bind)
player:GetAttributeChangedSignal("VenueReducedMotion"):Connect(refresh)
player:GetAttributeChangedSignal("ReducedMotion"):Connect(refresh)
gui:GetPropertyChangedSignal("ReducedMotionEnabled"):Connect(refresh)
vr:GetPropertyChangedSignal("VREnabled"):Connect(refresh)
script.Destroying:Connect(clear)
bind()
'''

FOCUS = '''local prompts = game:GetService("ProximityPromptService")
local root = workspace:WaitForChild("$root")
local active: ProximityPrompt? = nil
local mark: Highlight? = nil

local function clear()
	local old = mark
	if old then old:Destroy() end
	active, mark = nil, nil
end

prompts.PromptShown:Connect(function(prompt)
	local host = prompt.Parent
	if not host or not host:IsA("BasePart") or not host:IsDescendantOf(root) then return end
	clear()
	local focus = Instance.new("Highlight")
	focus.Name = "HarnessFocus23"
	focus.DepthMode = Enum.HighlightDepthMode.Occluded
	focus.OutlineColor = Color3.fromHex("$accent")
	focus.FillColor = focus.OutlineColor
	focus.FillTransparency = $fill
	focus.OutlineTransparency = 0.22
	focus.Adornee = host
	focus.Parent = host
	active, mark = prompt, focus
end)
prompts.PromptHidden:Connect(function(prompt)
	if prompt == active then clear() end
end)
root.DescendantRemoving:Connect(function(item)
	if item == active then clear() end
end)
script.Destroying:Connect(clear)
'''

# Un solo registro por objeto, incluso si la réplica llega durante el recorrido inicial.
TRACK = '''local tracked: { [Instance]: () -> () } = {}
local count = 0
local function remove(item: Instance)
	local cleanup = tracked[item]
	if cleanup then
		tracked[item] = nil
		count -= 1
		cleanup()
	end
end

local function add(item: Instance)
	if tracked[item] or count >= $limit then return end
$attach
	count += 1
end

root.DescendantAdded:Connect(add)
root.DescendantRemoving:Connect(remove)
for _, item in root:GetDescendants() do add(item) end
script.Destroying:Connect(function()
	for item in tracked do remove(item) end
end)
'''

BUTTON = '''	local button = item
	if not button:IsA("GuiButton") then return end
	local edge = Instance.new("UIStroke")
	edge.Name = "HarnessFeedback23"
	edge.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	edge.Color = Color3.fromHex("$accent")
	edge.Parent = button
	local function update()
		local pressed = button.GuiState == Enum.GuiState.Press
		edge.Enabled = button.Interactable and (pressed or button.GuiState == Enum.GuiState.Hover
			or gui.SelectedObject == button)
		edge.Thickness = if pressed then $thickness else 1
		edge.Transparency = if pressed then 0 else 0.2
	end
	local state = button:GetPropertyChangedSignal("GuiState"):Connect(update)
	local selection = gui:GetPropertyChangedSignal("SelectedObject"):Connect(update)
	update()
	tracked[item] = function()
		state:Disconnect()
		selection:Disconnect()
		edge:Destroy()
	end'''

SIGN = '''	if not item:IsA("BillboardGui") then return end
	local dash = Instance.new("Frame")
	dash.Name = "HarnessWayfinding23"
	dash.AnchorPoint = Vector2.new(0.5, 1)
	dash.Position = UDim2.new($align, 0, 1, -1)
	dash.Size = UDim2.new($span, 0, 0, 2)
	dash.BorderSizePixel = 0
	dash.BackgroundColor3 = Color3.fromHex("$accent")
	dash.ZIndex = 2
	dash.Parent = item
	tracked[item] = function() dash:Destroy() end'''

MIX = '''	if not item:IsA("SoundGroup") or not item:IsDescendantOf(root)
		or not tags:HasTag(item, tag) or item:FindFirstChildOfClass("EqualizerSoundEffect") then return end
	local eq = Instance.new("EqualizerSoundEffect")
	eq.Name = "HarnessMix23"
	eq.LowGain, eq.MidGain, eq.HighGain = $low, $mid, $high
	eq.Parent = item
	tracked[item] = function() eq:Destroy() end'''

TEMPLATES = {
    "iluminacion": GRADE,
    "camara": FRAMING,
    "interaccion": FOCUS,
    "botones": ('''local gui = game:GetService("GuiService")
local player = game:GetService("Players").LocalPlayer
local root = player:WaitForChild("PlayerGui"):WaitForChild("$hud")
''' + TRACK.replace("$attach", BUTTON).replace("$limit", "32")),
    "senales": ('''local root = workspace:WaitForChild("$root")
''' + TRACK.replace("$attach", SIGN).replace("$limit", "32")),
    "audio": ('''local root = game:GetService("SoundService")
local tags = game:GetService("CollectionService")
local tag = "HarnessOwnedSFX"
''' + TRACK.replace("$attach", MIX).replace("$limit", "4") + '''tags:GetInstanceAddedSignal(tag):Connect(add)
tags:GetInstanceRemovedSignal(tag):Connect(remove)
'''),
}


def render(family, slot, key):
    """Los puntos indican solo el porcentaje de comprobaciones estáticas superadas."""
    root, hud = {"venue": ("Venue", "VenueHUD"), "campaign": ("Course", "CourseHUD")}[family]
    name, tint, contrast, sat, landscape, portrait, accent, fill, thickness, align, span, gains = PROFILES[slot]
    source = "--!strict\n" + Template(TEMPLATES[key]).substitute(
        root=root, hud=hud, tint=tint, contrast=contrast, saturation=sat, landscape=landscape,
        portrait=portrait, accent=accent, fill=fill, thickness=thickness, align=align, span=span,
        low=gains[0], mid=gains[1], high=gains[2])
    size = len(source.encode("utf8"))
    forbidden = ("rbxasset", "HttpService", "require(", "RemoteEvent", "RemoteFunction", "RenderStepped",
                 "Heartbeat", "BindToRenderStep", "loadstring", "--!nocheck")
    checks = [source.startswith("--!strict\n"), size <= MAX_BYTES, not any(s in source for s in forbidden)]
    if not all(checks):
        raise ValueError("Se incumplió el presupuesto o el aislamiento de la capa " + key)
    reasons = [f"{size} de {MAX_BYTES} bytes. Modo estricto, sin recursos externos ni actualización por fotograma.",
               "El porcentaje refleja controles técnicos. La valoración de jugadores queda pendiente."]
    return source, dict(name=name, score=100 * sum(checks) // len(checks), reasons=reasons,
                        metrics=dict(bytes=size, checks=len(checks)))
