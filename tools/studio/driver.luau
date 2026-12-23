-- Ejecutar en Edit desde Studio MCP o la barra de comandos. No modifica el lugar.
local run = game:GetService("RunService")
assert(
	run:IsStudio() and not run:IsRunning() and game.PlaceId == 0 and game.GameId == 0,
	"Abre la copia local de QA en Edit"
)
local ticket = "__TICKET__"
assert(
	game:GetService("ServerScriptService"):FindFirstChild(ticket),
	"La copia de QA no corresponde a esta ejecución"
)
local result = game:GetService("StudioTestService"):ExecuteMultiplayerTestAsync(2, ticket)
assert(type(result) == "string", "El servidor no devolvió un informe")
print("RBX_RESULT=" .. result)
return result
