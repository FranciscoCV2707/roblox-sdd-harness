--!strict
-- El perfil Luau de los juegos no declara la global exclusiva de plugins de Studio.
-- selene: allow(undefined_variable)
local host = plugin
if not host then
	return
end
local Selection = game:GetService("Selection")
local History = game:GetService("ChangeHistoryService")
local RunService = game:GetService("RunService")
local Snapshot = require(script.Parent.Snapshot)
local toolbar = host:CreateToolbar("Guard")
local baseline: Snapshot.State? = nil
local reviewed: Snapshot.State? = nil
local watches: { RBXScriptConnection } = {}

local function invalidate()
	reviewed = nil
	for _, watch in watches do
		watch:Disconnect()
	end
	table.clear(watches)
end

local function forget()
	invalidate()
	baseline = nil
end

local function read(): Snapshot.State
	assert(
		RunService:IsStudio()
			and RunService:IsEdit()
			and not RunService:IsRunning()
			and game.PlaceId == 0
			and game.GameId == 0,
		"Usa una copia local sin publicar en modo de edición."
	)
	local parts = Selection:Get()
	local rows = Snapshot.capture(parts)
	for _, item in parts do
		assert(
			item:IsA("BasePart") and item:IsDescendantOf(workspace) and not item.Locked,
			"Solo piezas desbloqueadas de Workspace."
		)
		assert(#item:GetJoints() == 0 and #item:GetConnectedParts(false) == 0, "Se detectó una unión.")
		assert(not item:FindFirstChildOfClass("TouchTransmitter"), "Hay contacto activo en la selección.")
	end
	return rows
end

local function watch(signal: RBXScriptSignal)
	table.insert(watches, signal:Connect(invalidate))
end

local function diagnose()
	invalidate()
	local base = assert(baseline, "Primero registra una selección de referencia.")
	local live = read()
	local changes = Snapshot.diff(base, live)
	if #changes == 0 then
		print("Guard · La selección coincide con la referencia.")
		return
	end
	for _, change in changes do
		print("Guard ·", change.part, change.name, change.before, "→", change.after)
	end
	watch(Selection.SelectionChanged)
	for _, row in live do
		watch(row.part.Changed)
		watch(row.part.AncestryChanged)
		watch(row.part.ChildAdded)
		watch(row.part.ChildRemoved)
	end
	reviewed = live
	print("Guard · Cambios propuestos", #changes)
end

local function restore()
	local base = assert(baseline, "Primero registra la referencia.")
	local live = assert(reviewed, "Diagnostica la selección actual antes de restaurar.")
	invalidate()
	local n = Snapshot.restore(base, live, read, function()
		return History:TryBeginRecording("GuardRestore", "Guard · Restaurar propiedades")
	end, function(id, commit)
		History:FinishRecording(
			id,
			if commit then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel
		)
	end)
	print("Guard · Propiedades restauradas", n)
end

local function button(id: string, title: string, tip: string, fn: () -> ())
	local action = toolbar:CreateButton("SDDGuard" .. id, tip, "", title)
	action.ClickableWhenViewportHidden = false
	action.Click:Connect(function()
		action:SetActive(false)
		local ok, err = pcall(fn)
		if not ok then
			invalidate()
			warn("Guard · " .. tostring(err))
		end
	end)
end

button("Capture", "Registrar", "Conservar las propiedades de las piezas seleccionadas en memoria", function()
	assert(not baseline, "Olvida la referencia anterior antes de registrar otra.")
	local rows = read()
	baseline = rows
	print("Guard · Piezas registradas", #rows)
end)
button("Review", "Diagnóstico", "Ver en Salida los cambios de la selección", diagnose)
button("Restore", "Restaurar", "Restablecer únicamente las propiedades diagnosticadas", restore)
button("Forget", "Olvidar", "Borrar la referencia en memoria", function()
	forget()
	print("Guard · Referencia eliminada.")
end)
host.Unloading:Connect(forget)
