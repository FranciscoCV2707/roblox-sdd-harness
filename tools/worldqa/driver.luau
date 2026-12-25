-- Run from the command bar in local Edit, never in a published game.
local run = game:GetService("RunService")
assert(
	run:IsStudio() and not run:IsRunning() and game.PlaceId == 0 and game.GameId == 0,
	"Abre la copia de QA en Edit."
)
local ticket = "__TICKET__"
assert(
	game:GetService("ServerScriptService"):FindFirstChild(ticket),
	"La copia de QA no corresponde a este diseño."
)
local service = game:GetService("StudioTestService")
local count = tonumber("__COUNT__")
local result = if count == 1
	then service:ExecutePlayModeAsync(ticket)
	else service:ExecuteMultiplayerTestAsync(count, ticket)
assert(type(result) == "string", "Falta el informe de Studio.")
print("RBX_RESULT=" .. result)
return result
