--!strict
local World = require(script.Parent.World)
local Islands = {}
local V = Vector3.new
local rgb = Color3.fromRGB

function Islands.point(i: number): Vector3
	return V(0, 0, -(i - 1) * 64)
end

function Islands.build(): { Part }
	local islands: { Part } = {}
	for i = 1, 5 do
		local center = Islands.point(i)
		islands[i] = World.part(
			"Isla" .. i,
			V(20, 3, 20),
			center - V(0, 1.5, 0),
			rgb(189, 210, 187),
			Enum.Material.Slate
		)
		World.part("Roca", V(14, 4, 14), center - V(0, 5, 0), rgb(125, 159, 154), Enum.Material.Rock)
		local pole =
			World.part("Faro" .. i, V(1, 11, 1), center + V(-7, 5.5, 0), rgb(68, 87, 106), Enum.Material.Wood)
		local sign = Instance.new("BillboardGui")
		sign.Size = UDim2.fromOffset(64, 44)
		sign.StudsOffset = V(0, 4, 0)
		sign.MaxDistance = 90
		sign.Parent = pole
		local number = Instance.new("TextLabel")
		number.Size = UDim2.fromScale(1, 1)
		number.Text = tostring(i)
		number.TextScaled = true
		number.TextColor3 = rgb(255, 248, 179)
		number.BackgroundColor3 = rgb(25, 61, 76)
		number.Font = Enum.Font.GothamBold
		number.Parent = sign
		if i == 5 then
			for x = 1, 6 do
				for y = 1, 3 do
					local flag = World.part(
						"Meta",
						V(1, 1, 0.2),
						center + V(x - 7, y + 7, 0),
						if (x + y) % 2 == 0 then rgb(255, 255, 255) else rgb(15, 22, 30),
						Enum.Material.SmoothPlastic
					)
					flag.CanCollide = false
				end
			end
		else
			for j = 1, 4 do
				local shift = (i - 1) * (if j % 2 == 1 then -0.6 else 0.6)
				World.part(
					"Puente",
					V(12 - i, 1, 7),
					center + V(shift, -0.5, -17 - (j - 1) * 10),
					rgb(191, 130 + i * 9, 84),
					Enum.Material.WoodPlanks
				)
			end
		end
	end
	World.spawn(0)
	return islands
end

return Islands
