	end
	prompt.Triggered:Connect(qaHandler)
	if game:GetService("RunService"):IsStudio() and game.PlaceId == 0 and game.GameId == 0 then
		local invoke = Instance.new("BindableFunction")
		invoke.Name = "CourseQA" .. i
		invoke.OnInvoke = qaHandler
		invoke.Parent = game:GetService("ServerStorage")
	end
end
