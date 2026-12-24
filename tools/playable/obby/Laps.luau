--!strict
local Laps = {}
export type Lap = { island: number, started: number, finish: number?, best: number? }

function Laps.new(now: number, best: number?): Lap
	return { island = 1, started = now, best = best, finish = nil }
end

function Laps.finish(lap: Lap, now: number): boolean
	if lap.island ~= 5 or lap.finish ~= nil or now < lap.started then
		return false
	end
	local elapsed = now - lap.started
	lap.finish = elapsed
	lap.best = math.min(lap.best or elapsed, elapsed)
	return true
end

return Laps
