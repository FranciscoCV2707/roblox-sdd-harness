--!strict
-- Se comparan las referencias de instancia. Dos piezas homónimas siguen siendo diferentes.
local Snapshot = {}

type Row = {
	part: any,
	parent: any,
	kind: string,
	flags: { [string]: boolean },
}
export type State = { Row }
type Patch = { part: any, name: string, before: boolean, after: boolean }

function Snapshot.capture(parts: { any }): State
	assert(#parts >= 1 and #parts <= 128, "Selecciona directamente de 1 a 128 piezas.")
	local rows: State = {}
	local seen = {}
	for _, part in parts do
		local kind = part.ClassName
		assert(
			kind == "Part" or kind == "MeshPart" or kind == "SpawnLocation",
			"Selecciona solo Part, MeshPart o SpawnLocation."
		)
		assert(part.Parent and not seen[part], "Pieza sin padre o repetida.")
		seen[part] = true
		local flags: { [string]: boolean } = {
			CanTouch = part.CanTouch,
			CanCollide = part.CanCollide,
			CanQuery = part.CanQuery,
		}
		if kind == "SpawnLocation" then
			flags.Enabled = part.Enabled
		end
		assert(not flags.CanCollide or flags.CanQuery, "Combinación de colisión y consulta incompatible.")
		table.insert(rows, { part = part, parent = part.Parent, kind = kind, flags = flags })
	end
	return rows
end

function Snapshot.diff(target: State, actual: State): { Patch }
	assert(#target == #actual, "Cambió la cantidad de piezas seleccionadas.")
	local entries: { [any]: Row } = {}
	for _, row in actual do
		entries[row.part] = row
	end
	local result: { Patch } = {}
	for _, row in target do
		local live = entries[row.part]
		assert(
			live and live.parent == row.parent and live.kind == row.kind,
			"Cambió una pieza o su padre. Revisa la selección."
		)
		-- Quitar colisión antes de desactivar consultas. Activar consultas antes de habilitar colisión.
		local function stage(name: string)
			local before, after = live.flags[name], row.flags[name]
			if before ~= after then
				table.insert(result, { part = row.part, name = name, before = before, after = after })
			end
		end
		if not row.flags.CanCollide then
			stage("CanCollide")
		end
		stage("CanQuery")
		if row.flags.CanCollide then
			stage("CanCollide")
		end
		stage("CanTouch")
		if row.kind == "SpawnLocation" then
			stage("Enabled")
		end
	end
	return result
end

function Snapshot.restore(
	base: State,
	reviewed: State,
	read: () -> State,
	begin: () -> string?,
	finish: (string, boolean) -> ()
): number
	local function verify()
		assert(
			#Snapshot.diff(reviewed, read()) == 0,
			"Cambios posteriores al diagnóstico. Repite el diagnóstico."
		)
	end
	verify()
	local changes = Snapshot.diff(base, reviewed)
	assert(#changes > 0, "Nada que restaurar.")
	local id = begin()
	assert(id, "Otra herramienta está usando el historial. Vuelve a diagnosticar.")
	local attempted = 0
	local ok, err = pcall(function()
		verify()
		for i, change in changes do
			assert(change.part[change.name] == change.before, "La propiedad cambió durante la operación.")
			attempted = i
			change.part[change.name] = change.after
		end
		assert(#Snapshot.diff(base, read()) == 0, "La restauración no coincide con la referencia.")
		finish(id, true)
	end)
	if not ok then
		-- Nunca usar Undo global. Solo revertir escrituras propias, en orden inverso.
		for i = attempted, 1, -1 do
			local change = changes[i]
			pcall(function()
				if change.part[change.name] == change.after then
					change.part[change.name] = change.before
				end
			end)
		end
		local cancelled = pcall(finish, id, false)
		local restored = pcall(verify)
		assert(
			cancelled and restored,
			"No se confirmó la reversión. Revisa la copia local antes de guardar."
		)
		error("Operación cancelada. " .. tostring(err))
	end
	return #changes
end

return Snapshot
