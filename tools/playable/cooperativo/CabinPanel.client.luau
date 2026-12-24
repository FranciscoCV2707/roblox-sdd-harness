--!strict
local storage = game:GetService("ReplicatedStorage")
local UI = require(storage.Shared.UI)
local remote = storage:WaitForChild("HarnessGame") :: RemoteEvent
local icons = { "≋  Ola", "◎  Espiral", "★  Estrella", "⚓  Ancla" }
local title = UI.label("Faro sumergido", 0.05, 0.04, 0.90, 0.08)
local mine = UI.label("Esclusa", 0.05, 0.14, 0.44, 0.095)
local peer = UI.label("Esperando", 0.51, 0.14, 0.44, 0.095)
local info = UI.label("Esperando al segundo buzo", 0.10, 0.50, 0.80, 0.09)
local bar = Instance.new("Frame")
UI.box(bar, 0.10, 0.60, 0, 0.015)
bar.BackgroundColor3 = UI.gold
local dial = 1
local id = -1
local deadline = 0
local instruction = "Esperando al segundo buzo"
local buttons: { TextButton } = {}
local function selectDial(choice: number)
	dial = choice
	for i, item in buttons do
		item.BackgroundColor3 = if i == dial then UI.gold else UI.pine
		item.TextColor3 = if i == dial then UI.ink else UI.paper
	end
end
for i, icon in icons do
	buttons[i] = UI.button(icon, 0.04 + (i - 1) * 0.232, 0.64, 0.221, 0.12, function()
		selectDial(i)
	end)
	buttons[i].Visible = false
end
local hint = UI.button("Enviar pista", 0.04, 0.79, 0.45, 0.14, function()
	remote:FireServer("hint", id, dial)
end)
local confirm = UI.button("Confirmar dial", 0.51, 0.79, 0.45, 0.14, function()
	remote:FireServer("confirm", id, dial)
end)
local vote = UI.button("Revancha", 0.28, 0.79, 0.44, 0.14, function()
	remote:FireServer("vote", id)
end)
hint.Visible, confirm.Visible, vote.Visible = false, false, false

type View = {
	id: number,
	score: number,
	slot: number,
	ready: boolean,
	symbol: number,
	hint: number?,
	voted: boolean?,
	confirmed: boolean?,
	message: string,
	untilTime: number,
}
remote.OnClientEvent:Connect(function(state: View)
	if state.id < id then
		return
	end
	local won = state.score == 3
	local play = state.ready and not won
	if state.id ~= id then
		selectDial(state.symbol)
	end
	id = state.id
	deadline = state.untilTime
	UI.layer:SetAttribute("Cabin", if state.ready then state.slot else 0)
	title.Text = if won then "¡Faro encendido!" else "Faro sumergido    ·    " .. state.score .. " / 3"
	mine.Text = "Tu pista  " .. icons[state.symbol]
	peer.Text = if state.hint then "Recibida  " .. icons[state.hint] else "Sin pista"
	for _, item in buttons do
		item.Visible = play
	end
	hint.Visible = play
	confirm.Visible = play and not state.confirmed
	vote.Visible = won and not state.voted
	if won then
		instruction = if state.voted then "Falta el voto del compañero" else "Voten para jugar de nuevo"
		UI.focus(vote)
	elseif not state.ready then
		instruction = "Esperando al segundo buzo"
	else
		instruction = if state.message ~= ""
			then state.message
			elseif state.confirmed then "Esperando al compañero"
			elseif state.hint then "Elige la pista recibida y confirma"
			else "Elige tu símbolo y envíalo"
		UI.focus(buttons[dial])
	end
end)
game:GetService("RunService").RenderStepped:Connect(function()
	local left = math.clamp(deadline - workspace:GetServerTimeNow(), 0, 5)
	bar.Size = UDim2.fromScale(left * 0.16, 0.015)
	info.Text = if left > 0 then string.format("%s  ·  %.1f s", instruction, left) else instruction
end)
remote:FireServer("sync")
