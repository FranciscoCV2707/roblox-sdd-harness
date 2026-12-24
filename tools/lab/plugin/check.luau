--!strict
local Snapshot = require("./Snapshot")
local serde = require("@lune/serde")
local assertions = 0
local function expect(value: boolean)
	assertions += 1
	assert(value, "Guard " .. assertions)
end
local function rejects(fn: any, ...: any)
	expect(not pcall(fn, ...))
end
local function piece(kind: string): any
	return {
		ClassName = kind,
		Parent = {},
		CanCollide = true,
		CanQuery = true,
		CanTouch = true,
		Enabled = true,
		Size = 17,
	}
end
local a, b, c = piece("Part"), piece("MeshPart"), piece("SpawnLocation")
local selection = { a, b, c }
local function read()
	return Snapshot.capture(selection)
end
local base = read()
local committed, cancelled, starts = 0, 0, 0
local function begin()
	starts += 1
	return "txn"
end
local function finish(id: string, pass: boolean)
	expect(id == "txn")
	if pass then
		committed += 1
	else
		cancelled += 1
	end
end
rejects(Snapshot.capture, {})
rejects(Snapshot.capture, { a, a })
rejects(Snapshot.capture, { piece("Workspace") })
rejects(Snapshot.capture, { piece("Model") })
local many = {}
for _ = 1, 128 do
	table.insert(many, piece("Part"))
end
expect(#Snapshot.capture(many) == 128)
table.insert(many, piece("Part"))
rejects(Snapshot.capture, many)
expect(#Snapshot.diff(base, Snapshot.capture({ b, c, a })) == 0)
rejects(Snapshot.diff, base, Snapshot.capture({ a, b, piece("SpawnLocation") }))
rejects(Snapshot.diff, base, Snapshot.capture({ a, b }))
local parent = b.Parent
b.Parent = {}
rejects(Snapshot.diff, base, read())
b.Parent = parent
a.CanTouch = false
b.CanCollide = false
b.CanQuery = false
c.Enabled = false
a.Size = 22
local reviewed = read()
local plan = Snapshot.diff(base, reviewed)
expect(#plan == 4 and plan[2].name == "CanQuery" and plan[3].name == "CanCollide")
rejects(Snapshot.restore, base, reviewed, read, function()
	return nil
end, finish)
c.Enabled = true
rejects(Snapshot.restore, base, reviewed, read, begin, finish)
expect(starts == 0 and not a.CanTouch)
c.Enabled = false
expect(Snapshot.restore(base, reviewed, read, begin, finish) == 4)
expect(committed == 1 and cancelled == 0 and #Snapshot.diff(base, read()) == 0 and a.Size == 22)
rejects(Snapshot.restore, base, base, read, begin, finish)
expect(Snapshot.restore(reviewed, base, read, begin, finish) == 4)
expect(not b.CanCollide and not b.CanQuery and not c.Enabled and not a.CanTouch)
-- Una escritura fallida después de otras válidas no debe dejar un cambio parcial.
table.freeze(c)
rejects(Snapshot.restore, base, reviewed, read, begin, finish)
expect(#Snapshot.diff(reviewed, read()) == 0 and committed == 2 and cancelled == 1)
rejects(Snapshot.restore, base, reviewed, read, function()
	selection = { b }
	return "txn"
end, finish)
expect(cancelled == 2 and not a.CanTouch)
print(serde.encode("json", { passed = true, assertions = assertions, studio = "pending" }))
