--!strict
local storage = game:GetService("ReplicatedStorage")
local UI = require(storage.Shared.UI)
local remote = storage:WaitForChild("HarnessGame") :: RemoteEvent
local layer = UI.layer
local version = -1
local notice = UI.label("Tu jardín se borra al salir de la partida", 0.09, 0.29, 0.82, 0.15)
local controls: { [string]: TextButton } = {}
local function add(action: string, title: string, x: number, y: number, width: number)
	local button = UI.button(title, x, y, width, 0.10, function()
		remote:FireServer(action, version)
	end)
	button.Visible = false
	controls[action] = button
end
add("start", "Entendido · Crear", 0.25, 0.50, 0.50)
add("undo", "Deshacer", 0.025, 0.02, 0.30)
add("view", "Panorámica", 0.35, 0.02, 0.30)
add("ask", "Limpiar", 0.675, 0.02, 0.30)
add("cancel", "Cancelar", 0.10, 0.52, 0.38)
add("clear", "Sí, borrar todo", 0.52, 0.52, 0.38)
add("back", "Editar", 0.60, 0.02, 0.30)
local function pause(value: boolean)
	layer:SetAttribute("Paused", value)
end
local stop = UI.button("Pausa", 0.10, 0.02, 0.30, 0.10, function()
	pause(not layer:GetAttribute("Paused"))
end)
stop.Visible = false
layer:GetAttributeChangedSignal("Paused"):Connect(function()
	stop.Text = if layer:GetAttribute("Paused") then "Girar" else "Pausa"
end)
remote.OnClientEvent:Connect(function(id: number, mode: string, _board: { number }, history: number)
	if id < version then
		return
	end
	version = id
	for _, button in controls do
		button.Visible = false
	end
	layer:SetAttribute("Mode", mode)
	stop.Visible = mode == "view"
	notice.Visible = mode == "notice" or mode == "confirm"
	if mode == "notice" then
		controls.start.Visible = true
	elseif mode == "confirm" then
		notice.Text = "¿Vaciar todo el jardín y el historial?"
		controls.clear.Visible = true
		controls.cancel.Visible = true
	elseif mode == "view" then
		pause(false)
		controls.back.Visible = true
	else
		controls.view.Visible = true
		controls.ask.Visible = true
		controls.undo.Visible = true
		controls.undo.Interactable = history > 0
		controls.undo.TextTransparency = if history > 0 then 0 else 0.5
	end
end)
task.delay(0.25, function()
	remote:FireServer("sync")
end)
