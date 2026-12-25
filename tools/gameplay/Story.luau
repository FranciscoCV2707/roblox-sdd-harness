--!strict
local Story = {}
export type Choice = { label: string, target: number, mission: string? }
export type Graph = { { line: string, choices: { Choice } } }
export type State = { node: number, pending: number, ready: number, finals: { [number]: boolean } }

function Story.sample(): Graph
	return {
		{
			line = "La red se apagó. ¿A quién vas a ayudar?",
			choices = {
				{ label = "Rescatar al equipo", target = 2, mission = "Enciende la señal de rescate" },
				{ label = "Salvar el archivo", target = 3, mission = "Recupera la copia del archivo" },
			},
		},
		{
			line = "La señal llegó a tiempo. El equipo vuelve a casa.",
			choices = {
				{ label = "Abrir un refugio", target = 4 },
				{ label = "Conservar la memoria", target = 5 },
			},
		},
		{
			line = "Los planos están a salvo. ¿Qué construimos?",
			choices = {
				{ label = "Un museo", target = 5 },
				{ label = "Un refugio", target = 4 },
			},
		},
		{ line = "Final del refugio · la comunidad vuelve a reunirse.", choices = {} },
		{ line = "Final del museo · los viajeros aprenderán de ti.", choices = {} },
	}
end

function Story.new(): State
	return { node = 1, pending = 0, ready = 0, finals = {} }
end

-- Las consolas 1 a 3 eligen una rama. Sus balizas 4 a 6 completan la misión pendiente.
function Story.act(graph: Graph, s: State, key: number, distance: number, now: number): boolean
	if
		not (
			distance >= 0
			and distance <= 9
			and now >= s.ready
			and now < math.huge
			and key % 1 == 0
			and key >= 1
			and key <= 6
		)
	then
		return false
	end
	local choices = graph[s.node].choices
	if #choices == 0 then
		if key ~= 1 then
			return false
		end
		s.node = 1
	else
		if s.pending ~= 0 and key ~= s.pending + 3 then
			return false
		end
		local choice = choices[if s.pending > 0 then s.pending else key]
		if not choice then
			return false
		end
		if choice.mission and s.pending == 0 then
			s.pending = key
		else
			s.node, s.pending = choice.target, 0
			if #graph[s.node].choices == 0 then
				s.finals[s.node] = true
			end
		end
	end
	s.ready = now + 0.4
	return true
end

return Story
