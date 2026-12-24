--!strict
-- Adaptador de servidor para utilería estática. El ancla y la lógica pertenecen al juego.
local ArtMount = {}
local mounted: { [BasePart]: Model } = {}
local allowed: { [string]: boolean } = {
	Model = true,
	Folder = true,
	MeshPart = true,
	Part = true,
	SurfaceAppearance = true,
	Decal = true,
	Texture = true,
}

local function check(node: Instance)
	assert(allowed[node.ClassName], "Clase ajena al arte estático: " .. node.ClassName)
	assert(node.Archivable, "La plantilla contiene objetos que no se pueden clonar")
end

local function clearMetadata(node: Instance)
	for _, tag in node:GetTags() do
		node:RemoveTag(tag)
	end
	for key in node:GetAttributes() do
		node:SetAttribute(key, nil)
	end
end

local function prepare(copy: Model, anchor: BasePart, width: number)
	copy.Name = "ArtVisual"
	clearMetadata(copy)
	local parts = 0
	for _, node in copy:GetDescendants() do
		check(node)
		clearMetadata(node)
		if node:IsA("BasePart") then
			parts += 1
			node.Anchored = true
			node.CanCollide = false
			node.CanTouch = false
			node.CanQuery = false
		end
	end
	assert(parts > 0, "El modelo no contiene piezas")
	local _, size = copy:GetBoundingBox()
	assert(size.X > 0 and size.X < math.huge, "Ancho de origen inválido")
	copy:ScaleTo(copy:GetScale() * width / size.X)
	local box, scaled = copy:GetBoundingBox()
	assert(math.abs(scaled.X - width) <= width * 0.001, "Studio no pudo ajustar el tamaño")
	local target = anchor.CFrame * CFrame.new(0, (anchor.Size.Y + scaled.Y) / 2, 0)
	-- Centrar la base real incluso cuando el pivote está desplazado.
	copy:PivotTo(target * box:ToObjectSpace(copy:GetPivot()))
end

function ArtMount.mount(anchor: BasePart, template: Model, width: number): Model
	assert(anchor:IsA("BasePart") and anchor.Anchored, "Se necesita un soporte estático")
	assert(template.ClassName == "Model" and not anchor:IsDescendantOf(template), "Plantilla inválida")
	assert(width > 0 and width < math.huge, "Ancho inválido")
	check(template)
	for _, node in template:GetDescendants() do
		check(node)
	end
	local copy = template:Clone() :: Model
	local ok, reason = pcall(function()
		prepare(copy, anchor, width)
		copy.Destroying:Once(function()
			if mounted[anchor] == copy then
				mounted[anchor] = nil
			end
		end)
		copy.Parent = anchor
	end)
	if not ok then
		copy:Destroy()
		error(tostring(reason), 2)
	end
	local previous = mounted[anchor]
	mounted[anchor] = copy
	if previous and previous.Parent == anchor then
		previous:Destroy()
	end
	return copy
end

function ArtMount.unmount(anchor: BasePart): boolean
	local previous = mounted[anchor]
	mounted[anchor] = nil
	if previous and previous.Parent == anchor then
		previous:Destroy()
		return true
	end
	return false
end

return table.freeze(ArtMount)
